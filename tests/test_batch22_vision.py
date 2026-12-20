"""Batch22 contract, vision endpoint isolation, validated candidate-only workflow."""
from contextlib import contextmanager
from unittest.mock import patch
import io
import os
from pathlib import Path
import pytest
from PIL import Image
from fastapi.testclient import TestClient
from backend import ai_provider, recognition, ingredients
from backend.recognition_rules import validate_result
from backend.main import create_app
from backend.errors import APIError
from backend.models import OCRRecord

def test_missing_confidence_and_alternatives():
    result=validate_result({"items":[{"name":" 雞蛋 "},{"name":"高麗菜","confidence":None,"alternatives":["白菜","白菜","高麗菜"]},{"name":"番茄","confidence":0,"alternatives":[]}]})
    assert result=={"items":[{"name":"雞蛋","confidence":None,"alternatives":[],"expiry_date":None},{"name":"高麗菜","confidence":None,"alternatives":["白菜"],"expiry_date":None},{"name":"番茄","confidence":0,"alternatives":[],"expiry_date":None}]}
    assert validate_result({"items":[]})=={"items":[]}

@pytest.mark.parametrize("item",[{"name":"蛋","confidence":True},{"name":"蛋","confidence":"0.9"},{"name":"蛋","confidence":1.1},
    {"name":"蛋","alternatives":None},{"name":"蛋","alternatives":["a","b","c","d"]},{"name":"蛋","extra":"private"},
    {"confidence":None},{"name":"蛋","confidence":float("inf")}])
def test_bad_candidate(item):
    with pytest.raises(ValueError): validate_result({"items":[item]})

def test_receipt_never_sets_expiry():
    src={"items":[{"name":"雞蛋","expiry_date":"2026-12-30"}]}
    assert validate_result(src)["items"][0]["expiry_date"]=="2026-12-30"
    assert validate_result(src,mode="receipt")["items"][0]["expiry_date"] is None

def test_separate_provider_keys():
    env={"AI_ENABLED":"1","AI_BASE_URL":"https://text.example.invalid/v1","AI_API_KEY":"text-key","AI_TEXT_MODEL":"text","AI_VISION_MODEL":"vision"}
    with patch.dict(os.environ,env,clear=True):
        assert ai_provider.model_config(True)==(env["AI_BASE_URL"],"vision","text-key")
        os.environ["AI_VISION_BASE_URL"]="https://vision.example.invalid/v1"
        assert ai_provider.model_config(True)==("https://vision.example.invalid/v1","vision","")
        os.environ["AI_VISION_API_KEY"]="vision-key"
        assert ai_provider.model_config(True)==("https://vision.example.invalid/v1","vision","vision-key")
        assert ai_provider.model_config(False)==(env["AI_BASE_URL"],"text","text-key")
        os.environ["AI_VISION_BASE_URL"]="http://outside.example.invalid/v1"
        with pytest.raises(APIError): ai_provider.model_config(True)
        os.environ["AI_ENABLED"]="0"
        with pytest.raises(APIError): ai_provider.model_config(True)

def test_recognize_no_inventory_write_and_old_contract(monkeypatch):
    from types import SimpleNamespace
    app=create_app();client=TestClient(app)
    raw=io.BytesIO();Image.new("RGB",(20,20)).save(raw,"PNG")
    files={"file":("sample.png",raw.getvalue(),"image/png")}
    path="/api/v1/ingredients/recognize"
    assert client.post(path,files=files).status_code==401
    claims=object();app.dependency_overrides[ingredients.Member.__metadata__[0].dependency]=lambda:claims
    stored=[]
    @contextmanager
    def authorized(received):
        assert received is claims
        yield SimpleNamespace(add=stored.append),SimpleNamespace(id=71),None
    monkeypatch.setattr(recognition,"authorized",authorized)
    def generate(system,data,image):
        assert data=={"mode":"receipt"} and image[0]=="image/jpeg"
        return {"items":[{"name":"雞蛋","expiry_date":"2026-12-30"},{"name":"高麗菜","confidence":0.6}]},"synthetic-test"
    monkeypatch.setattr(recognition.ai_provider,"generate",generate)
    r=client.post(path+"?mode=receipt",files=files)
    assert r.status_code==200
    data=r.json()["data"]
    assert data["items"][0]=={"name":"雞蛋","confidence":None,"alternatives":[],"expiry_date":None}
    assert len(data["items"])==2
    assert len(stored)==1 and isinstance(stored[0],OCRRecord) and stored[0].user_id==71 and stored[0].result_json==data
    root=Path(__file__).resolve().parents[1]
    for batch in (21,22):
        assert client.get(f"/openapi-batch{batch}.yaml").content==(root/f"docs/FreshChef_API_V1.3.6_Batch{batch}.yaml").read_bytes()
    schema=client.get("/openapi.json").json()["components"]["schemas"]["Recognition"]
    assert schema["properties"]["items"]["items"]["properties"]["confidence"]["nullable"] is True
