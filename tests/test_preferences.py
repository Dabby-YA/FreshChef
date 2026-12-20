"""Batch20 deterministic scoring, safety priority, real SQL isolation and API contract."""
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from pydantic import ValidationError
from fastapi.testclient import TestClient
from backend.preferences import PreferenceProfile, load_profile, LIMIT
from backend.recipe_rules import rank_recipes
from backend.recipe_schemas import RecipeRequest
from backend.meal_plan_schemas import MealPlanInput
from backend.meal_plan_rules import build_plan, NoFeasiblePlan
from backend import batch03_recipes as pilot
from backend.batch03_core import expected
from backend.main import create_app
from test_meal_plan_schemas import seed_offers

def recipe(title, names, *, cuisine=(), method=(), ident=None):
    return dict(title=title,ingredients=[dict(name=n,ingredient_id=ident) for n in names],
                cuisine_codes=cuisine,method_codes=method)

def test_features_and_neutral():
    p=PreferenceProfile()
    p.add(5,"番茄炒蛋",["番茄","雞蛋","鹽","水","食用油"],["taiwanese"],["stir_fry"])
    p.add(1,"鹽烤鮭魚",["鮭魚","鹽"],["japanese"],["bake"])
    assert p.score("番茄炒蛋",["牛番茄"]) > p.score("其他",["牛番茄"]) > 0
    assert p.score("其他",["西紅柿"]) == p.score("其他",["番茄"])
    assert p.score("其他",["鮭魚"]) < 0
    assert p.score("其他",["鹽","水","食用油"]) == 0
    assert p.score("其他",[],["taiwanese"]) > 0 > p.score("其他",[],["japanese"])
    assert p.score("其他",[],methods=["stir_fry"]) > 0 > p.score("其他",[],methods=["bake"])
    for rating in (None,0,6,True,"5",3):
        q=PreferenceProfile();q.add(rating,"菜",["番茄"])
        assert q.score("菜",["牛番茄"])==0
    q=PreferenceProfile();q.add(5,"菜",["豆腐","板豆腐","豆腐"])
    assert q.score("其他",["豆腐"]) == q.score("其他",["板豆腐","豆腐"])
    assert q.score("其他",["豆漿"]) == 0
    before=q.score("菜",["豆腐"])
    q.add(5,"菜",["豆腐"])
    assert q.score("菜",["豆腐"])>before
    q.add(1,"菜",["豆腐"]);q.add(1,"菜",["豆腐"])
    assert q.score("菜",["豆腐"])==0

def test_final_sort_same_urgent_and_cold_start():
    p=PreferenceProfile();p.add(5,"喜歡",["番茄"]);p.add(1,"不喜歡",["魚"])
    today=date(2026,12,19);foods=[dict(id=1,expiry_date=today)]
    hated=recipe("不喜歡",["魚"]);liked=recipe("喜歡",["番茄"])
    urgent=recipe("即期",["魚"],ident=1);neutral=recipe("其他",["豆腐"])
    data={"prioritize_expiring":True,"count":4}
    assert rank_recipes([hated,neutral,liked,urgent],data,foods,today,preferences=p)==[urgent,liked,neutral,hated]
    assert rank_recipes([hated,neutral,liked,urgent],data,foods,today,preferences=PreferenceProfile())==[urgent,hated,neutral,liked]
    assert rank_recipes([hated,liked],{**data,"prioritize_expiring":False},foods,today)==[hated,liked]

def test_pilot_actual_candidate_priority_and_privacy():
    today=date(2026,12,19)
    req=RecipeRequest(servings=1,count=1,cuisine_codes=["taiwanese"],method_codes=["stir_fry"]).model_dump(exclude_none=True)
    tools=[dict(id=1,name="炒鍋")]
    foods=[dict(id=i,name=n,expiry_date=today+timedelta(days=6)) for i,n in enumerate(
        ["番茄","雞蛋","高麗菜","蒜頭","杏鮑菇","胡椒","食用油","鹽"],1)]
    p=PreferenceProfile();p.add(5,"蒜炒高麗菜",["高麗菜","蒜頭"],["taiwanese"],["stir_fry"])
    p.add(1,"番茄炒蛋",["番茄","雞蛋"],["taiwanese"],["stir_fry"])
    seen=[]
    def predict(ctx):
        seen.append(ctx)
        assert set(ctx)=={"inventory","expiring","cuisine","method","difficulty","equipment","allergies","avoid","max_missing","candidates"}
        return expected(ctx)
    result,_=pilot.recommend_candidates(req,foods,tools,[],today,predict=predict,preferences=p)
    assert result["recipes"][0]["title"]=="蒜炒高麗菜"
    assert [c["id"] for c in seen[0]["candidates"]]==["R02"]
    cold,_=pilot.recommend_candidates(req,foods,tools,[],today,predict=expected)
    assert cold["recipes"][0]["title"]=="番茄炒蛋"
    # No positive score overrides expiry, an explicit allergy, or no missing.
    foods[0]["expiry_date"]=today
    result,_=pilot.recommend_candidates(req,foods,tools,[],today,predict=expected,preferences=p)
    assert result["recipes"][0]["title"]=="番茄炒蛋"
    def forbidden(_):pytest.fail("model should not run")
    assert pilot.recommend_candidates(req,foods,tools,[{"kind":"allergen","name":"蛋"}],today,predict=forbidden,preferences=p)[0]=={"recipes":[]}
    assert pilot.recommend_candidates({**req,"allow_missing":False},[],tools,[],today,predict=forbidden,preferences=p)[0]=={"recipes":[]}
    # The actual model can decline; do not replace with a fake result.
    no=dict(status="no_match",recipe_id=None,missing_ingredients=[],used_expiring=[],reason_code="constraints_not_met")
    assert pilot.recommend_candidates(req,foods,tools,[],today,predict=lambda _:no,preferences=p)[0]=={"recipes":[]}

def test_weekly_order_budget_diversity_snapshot():
    offers=seed_offers();tools={"炒鍋","電鍋"};budget=Decimal(1500)
    cold=build_plan(budget,2,tools,[],offers)
    assert build_plan(budget,2,tools,[],offers,preferences=PreferenceProfile())==cold
    p=PreferenceProfile();p.add(5,"地瓜豆腐蔬菜餐",["地瓜","板豆腐"],["taiwanese"],["steam"])
    total,days,purchases=build_plan(budget,2,tools,[],offers,preferences=p)
    assert days[0]["title"]=="地瓜豆腐蔬菜餐"
    assert (total,purchases)==(cold[0],cold[2])
    assert len({d["title"] for d in days})==7 and total<=budget
    assert sorted(d["day"] for d in days)==list(range(1,8))
    # A tighter ceiling allows equal-diversity alternatives with different mixes.
    low_budget=Decimal(950)
    a=build_plan(low_budget,2,tools,[],offers)
    b=build_plan(low_budget,2,tools,[],offers,preferences=p)
    assert len(set(d["title"] for d in a[1]))==len(set(d["title"] for d in b[1]))
    assert sorted(d["title"] for d in a[1])!=sorted(d["title"] for d in b[1])
    assert sum(p.score(d["title"],[i["name"] for i in d["ingredients"]]) for d in b[1]) > sum(p.score(d["title"],[i["name"] for i in d["ingredients"]]) for d in a[1])
    assert b[0]<=low_budget
    _,limited,_=build_plan(budget,2,{"電鍋"},[{"kind":"allergen","name":"黃豆"}],offers,preferences=p)
    assert {d["title"] for d in limited}=={"雞胸地瓜蔬菜餐"}
    with pytest.raises(NoFeasiblePlan):build_plan(Decimal(1),2,tools,[],offers,preferences=p)

def test_sql_owner_recent_and_edits():
    # Execute actual ORM select expressions against a small relational fixture.
    # PostgreSQL API integration is separately exercised in test_pg_recipes.
    engine=create_engine("sqlite://")
    with engine.begin() as c:
        for stmt in (
            "CREATE TABLE recipes(id INTEGER PRIMARY KEY,user_id INTEGER,title TEXT)",
            "CREATE TABLE cooking_history(id INTEGER PRIMARY KEY,user_id INTEGER,recipe_id INTEGER,rating INTEGER,created_at TEXT)",
            "CREATE TABLE recipe_ingredients(recipe_id INTEGER,user_id INTEGER,name TEXT)",
            "CREATE TABLE recipe_cuisines(recipe_id INTEGER,cuisine_code TEXT)",
            "CREATE TABLE recipe_methods(recipe_id INTEGER,method_code TEXT)",
            "INSERT INTO recipes VALUES (1,1,'本會員料理'),(2,2,'他人料理'),(3,1,'較舊料理')",
            "INSERT INTO recipe_ingredients VALUES (1,1,'番茄'),(1,2,'鮭魚'),(2,2,'鮭魚'),(3,1,'南瓜')",
            "INSERT INTO recipe_cuisines VALUES (1,'taiwanese'),(2,'japanese')",
            "INSERT INTO recipe_methods VALUES (1,'stir_fry'),(2,'bake')",
            "INSERT INTO cooking_history VALUES (1,1,3,1,'2020'),(2,2,2,5,'2026'),(3,1,2,5,'2027'),(4,1,3,NULL,'2028')",
        ):c.execute(text(stmt))
        c.execute(text("INSERT INTO cooking_history VALUES (:id,1,1,5,'2025')"),[{"id":i+10} for i in range(LIMIT)])
    with Session(engine) as s:
        p=load_profile(s,1)
        assert p.score("本會員料理",["番茄"],["taiwanese"],["stir_fry"])>0
        assert p.score("較舊料理",["南瓜"])==0
        assert p.score("他人料理",["鮭魚"],["japanese"],["bake"])==0
        assert load_profile(s,2).score("他人料理",["鮭魚"])>0
        s.execute(text("UPDATE cooking_history SET rating=NULL WHERE user_id=1 AND recipe_id=1"))
        p=load_profile(s,1)
        assert p.score("本會員料理",["番茄"])==0 and p.score("較舊料理",["南瓜"])<0
        s.execute(text("UPDATE cooking_history SET rating=5 WHERE id=1"))
        assert load_profile(s,1).score("較舊料理",["南瓜"])>0
        assert load_profile(s,3).score("較舊料理",["南瓜"])==0

@pytest.mark.parametrize("schema,data",[(RecipeRequest,{"servings":1}),(MealPlanInput,{"people":1,"budget":1000})])
def test_flag_optional_strict(schema,data):
    assert schema(**data).use_preferences is True
    assert schema(**data,use_preferences=False).use_preferences is False
    for invalid in (None,1,0,"false","true",[],{}):
        with pytest.raises(ValidationError):schema(**data,use_preferences=invalid)

def test_current_contract():
    client=TestClient(create_app())
    root=Path(__file__).resolve().parents[1]
    assert client.get("/openapi-batch20.yaml").content==(root/"docs/FreshChef_API_V1.3.6_Batch20.yaml").read_bytes()
    spec=client.get("/openapi.json").json()
    for schema in ("RecipeRequest","MealPlanInput"):
        s=spec["components"]["schemas"][schema]
        assert s["properties"]["use_preferences"]["default"] is True
        assert "use_preferences" not in s["required"]
