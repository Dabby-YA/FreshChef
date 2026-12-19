"""Batch19 評價嚴格驗證、重送指紋向後相容、API 及 owner query。"""
import hashlib,json
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
import pytest
from pydantic import ValidationError
from fastapi.testclient import TestClient
from backend.recipe_schemas import CookingRating,CompleteRecipe
from backend.recipe_rules import completion_hash
from backend.security import Claims
from backend import recipes
from backend.main import create_app
from backend.errors import APIError

UUID="123e4567-e89b-42d3-a456-426614174000"
BASE={"request_id":UUID,"consumptions":[{"ingredient_id":1,"stock_status":"remaining"}]}

@pytest.mark.parametrize("value",[None,1,2,3,4,5])
def test_valid(value):
    assert CookingRating(rating=value).rating==value
    assert CompleteRecipe(**BASE,rating=value).rating==value

@pytest.mark.parametrize("value",[0,6,-1,True,False,"5",3.5,5.0,[],{}])
def test_invalid(value):
    with pytest.raises(ValidationError): CookingRating(rating=value)
    with pytest.raises(ValidationError): CompleteRecipe(**BASE,rating=value)

def test_missing_extra():
    with pytest.raises(ValidationError): CookingRating()
    with pytest.raises(ValidationError): CookingRating(rating=2,user_id=1)

def test_hash_compatibility():
    old=hashlib.sha256(json.dumps({"recipe_id":7,"consumptions":[(1,"remaining")]},separators=(",",":")).encode()).hexdigest()
    assert completion_hash(CompleteRecipe(**BASE),7)[1]==old
    assert completion_hash(CompleteRecipe(**BASE,rating=None),7)[1]==old
    assert completion_hash(CompleteRecipe(**BASE,rating=5),7)[1]!=old
    assert completion_hash(CompleteRecipe(**BASE,rating=5),7)!=completion_hash(CompleteRecipe(**BASE,rating=4),7)

def test_owner_and_no_stock_side_effect(monkeypatch):
    own=SimpleNamespace(id=11,rating=None)
    rows={11:own}
    seen=[]
    class Session:
        def scalar(self,query):
            from sqlalchemy.dialects import postgresql
            stmt=query.compile(dialect=postgresql.dialect())
            assert "cooking_history.user_id = " in str(stmt) and "FOR UPDATE" in str(stmt)
            seen.append(stmt.params)
            return rows.get(stmt.params["id_1"]) if stmt.params["user_id_1"]==7 else None
        def flush(self): pass
    @contextmanager
    def authorized(claims):
        yield Session(),SimpleNamespace(id=claims.ident),None
    monkeypatch.setattr(recipes,"authorized",authorized)
    user=Claims("user",7,"");other=Claims("user",8,"")
    assert recipes.rate_cooking(11,CookingRating(rating=5),user)["data"]=={"cooking_id":11,"rating":5}
    with pytest.raises(APIError) as exc: recipes.rate_cooking(11,CookingRating(rating=None),other)
    assert exc.value.status==404 and own.rating==5
    assert recipes.rate_cooking(11,CookingRating(rating=None),user)["data"]["rating"] is None
    assert len(seen)==3

def test_contract():
    root=Path(__file__).resolve().parents[1]
    client=TestClient(create_app())
    assert client.get("/openapi-batch19.yaml").content==(root/"docs/FreshChef_API_V1.3.6_Batch19.yaml").read_bytes()
    assert client.get("/openapi-v1.3.6.yaml").content==(root/"docs/FreshChef_API_V1.3.6.yaml").read_bytes()
    spec=client.get("/openapi.json").json()
    assert spec["paths"]["/recipes/history/{cooking_id}/rating"]["put"]["x-api-id"]=="API-061"
    assert spec["components"]["schemas"]["CookingRating"]["required"]==["rating"]
