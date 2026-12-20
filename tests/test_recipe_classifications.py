"""Batch 17：固定代碼、跨層一致性、LLM 回傳篩選、舊契約相容（離線）。"""
import json
import re
from datetime import date
from pathlib import Path
import pytest
import yaml
from pydantic import ValidationError
from fastapi.testclient import TestClient
from backend.main import create_app
from backend.recipe_classifications import CUISINES, METHODS
from backend.recipe_schemas import RecipeRequest
from backend.recipe_rules import validate_candidate, SYSTEM, PROMPT_VERSION
from backend.models import Base
from scripts.check_structure import operations, tables

ROOT=Path(__file__).resolve().parents[1]
BASE={"title":"測試食譜","difficulty":"easy","minutes":12,
      "ingredients":[{"name":"番茄","quantity":1,"unit":"顆"}],
      "steps":["測試步驟"],"kitchenware_ids":[1],"warnings":[],
      "cuisine_codes":["japanese"],"method_codes":["steam"]}
FOODS=[{"id":1,"name":"番茄","expiry_date":date(2026,12,15)}]
TOOLS=[{"id":1,"name":"電鍋"}]

def validate(raw=BASE, restrictions=(), **filters):
    req=RecipeRequest(servings=2,**filters).model_dump()
    return validate_candidate(raw,req,FOODS,TOOLS,restrictions)

@pytest.mark.parametrize("field",["cuisine_codes","method_codes"])
def test_bad_codes(field):
    valid="japanese" if field=="cuisine_codes" else "steam"
    for values in (None,valid,[True],["unknown"],[valid,valid],[valid]*13):
        with pytest.raises(ValidationError):
            RecipeRequest(servings=2,**{field:values})
        with pytest.raises(ValidationError):
            validate({**BASE,field:values})

def test_legacy_empty_and_unrestricted():
    body=RecipeRequest(servings=2)
    assert body.cuisine_codes==body.method_codes==[]
    old={k:v for k,v in BASE.items() if not k.endswith("_codes")}
    assert validate(old)["cuisine_codes"]==[]
    assert validate(old,cuisine_codes=["japanese"]) is None
    assert validate(old,method_codes=["steam"]) is None
    assert validate(BASE)["method_codes"]==["steam"]

def test_selection_semantics():
    assert validate(cuisine_codes=["thai","japanese"],method_codes=["boil","steam"])
    assert validate(cuisine_codes=["thai"],method_codes=["steam"]) is None
    assert validate(cuisine_codes=["japanese"],method_codes=["boil"]) is None
    assert validate({**BASE,"cuisine_codes":["japanese","thai"]},cuisine_codes=["japanese"]) is None
    assert validate({**BASE,"cuisine_codes":["thai","japanese"]})["cuisine_codes"]==["japanese","thai"]

def test_old_safety_still_applies():
    assert validate(cuisine_codes=["japanese"],restrictions=[{"kind":"allergen","name":"番茄"}]) is None
    assert validate({**BASE,"kitchenware_ids":[99]},method_codes=["steam"]) is None
    assert validate({**BASE,"ingredients":[{"name":"洋蔥","quantity":1,"unit":"顆"}]},allow_missing=False) is None

def test_catalog_sync():
    sql=(ROOT/"database/002_recipe_classifications.sql").read_text()
    ts=(ROOT/"frontend/src/recipes.ts").read_text()
    spec=yaml.safe_load((ROOT/"docs/FreshChef_API_V1.3.6.yaml").read_text())
    old=yaml.safe_load((ROOT/"docs/FreshChef_API_V1.3.5.yaml").read_text())
    assert operations(spec)==operations(old) and len(operations(spec))==60
    assert set(tables(sql))=={"cuisine_styles","cooking_methods","recipe_cuisines","recipe_methods"}
    assert set(tables(sql))<=set(Base.metadata.tables)
    for field,variable,master,cat in (("cuisine_codes","cuisines","cuisine_styles",CUISINES),("method_codes","methods","cooking_methods",METHODS)):
        assert len(cat)==12
        assert json.loads(re.search(rf"export const {variable}=(.*?);",ts).group(1))==cat
        values=sql.split(f"INSERT INTO {master}(code, name, sort_order) VALUES")[1].split(";")[0]
        assert dict(re.findall(r"\('([^']+)', '([^']+)', \d+\)",values))==cat
        for schema in ("Recipe","RecipeRequest"):
            prop=spec["components"]["schemas"][schema]["properties"][field]
            assert set(prop["items"]["enum"])==set(cat)
            assert field not in spec["components"]["schemas"][schema]["required"]
    # 原有的其他 API operation 物件完全相同，僅食譜推薦/詳細/歷史範例擴充。
    for path in old["paths"]:
        if path not in ("/recipes/recommendations","/recipes/{id}","/recipes/history"):
            assert old["paths"][path]==spec["paths"][path]

def test_swagger_and_historical_contract():
    client=TestClient(create_app())
    assert client.get("/openapi.yaml").content==(ROOT/"docs/FreshChef_API_V1.3.5.yaml").read_bytes()
    assert client.get("/openapi-v1.3.6.yaml").content==(ROOT/"docs/FreshChef_API_V1.3.6.yaml").read_bytes()
    spec=client.get("/openapi.json").json()
    assert spec["info"]["version"]=="1.3.6"
    assert "cuisine_codes" in spec["components"]["schemas"]["RecipeRequest"]["properties"]
    assert PROMPT_VERSION=="recipe-v2-batch17"
    assert all(field in SYSTEM for field in ("cuisine_codes","method_codes","cuisine_catalog","method_catalog"))


def test_recommend_pipeline_with_provider_double(monkeypatch):
    """不連 DB；驗證實際推薦函式向模型傳送選擇、重讀 snapshot、拒絕錯誤候選。"""
    from contextlib import contextmanager
    from types import SimpleNamespace
    from backend import recipes
    from backend.errors import APIError

    saved=[]
    phases=[]
    class Session:
        def add(self,row):
            row.id=17
            saved.append(row)
        def flush(self):
            pass
    @contextmanager
    def authorized(_claims):
        yield Session(),SimpleNamespace(id=5),None
    def snapshot(_session,uid,data,today):
        assert uid==5
        phases.append(today)
        return FOODS,TOOLS,[]
    def generate(system,context):
        assert context["cuisine_codes"]==["japanese","thai"]
        assert context["method_codes"]==["steam"]
        assert context["cuisine_catalog"]==CUISINES
        assert context["method_catalog"]==METHODS
        assert "member_ids" not in context and "ingredient_ids" not in context and "use_preferences" not in context
        return {"recipes":[{**BASE,"cuisine_codes":["italian"]},BASE]},"provider-double"
    def save(_s,uid,recid,recipe):
        assert (uid,recid)==(5,17)
        saved.append(recipe)
        return {"id":25,**recipe}
    monkeypatch.setattr(recipes,"authorized",authorized)
    monkeypatch.setattr(recipes,"snapshot",snapshot)
    from backend.preferences import PreferenceProfile
    monkeypatch.setattr(recipes,"load_profile",lambda s,uid:PreferenceProfile())
    monkeypatch.setattr(recipes,"save_recipe",save)
    monkeypatch.setattr(recipes.ai_provider,"generate",generate)
    body=RecipeRequest(servings=2,cuisine_codes=["thai","japanese"],method_codes=["steam"])
    out=recipes.recommend(body,None)
    assert len(phases)==2 and len(saved)==2
    assert out["data"][0]["cuisine_codes"]==["japanese"]
    assert saved[0].prompt_version==PROMPT_VERSION
    assert saved[0].request_json["cuisine_codes"]==["japanese","thai"]
    saved.clear()
    monkeypatch.setattr(recipes.ai_provider,"generate",lambda *_:({"recipes":[{**BASE,"method_codes":["invalid"]}]},"provider-double"))
    with pytest.raises(APIError) as err:
        recipes.recommend(body,None)
    assert err.value.status==503 and saved==[]
