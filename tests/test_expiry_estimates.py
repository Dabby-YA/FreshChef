"""Batch21: conservative reminder rules and authenticated preview contract."""
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from backend.expiry_estimates import estimate_expiry, VERSION
from backend.main import create_app
from backend import ingredients

TODAY=date(2026,12,20)
BUY=date(2026,12,18)

@pytest.mark.parametrize("name,storage,days,opened",[
    ("高麗菜","refrigerated",7,None),("菠菜","refrigerated",2,None),
    ("小白菜","refrigerated",2,None),("紅蘿蔔","refrigerated",14,None),
    ("牛番茄","room_temperature",2,None),("雞蛋","refrigerated",14,None),
    ("雞胸肉","refrigerated",1,None),("豬肉片","refrigerated",1,None),
    ("板豆腐","refrigerated",3,TODAY),
])
def test_rules(name,storage,days,opened):
    result=estimate_expiry(" "+name+" ",storage,BUY,opened,today=TODAY)
    base=opened or BUY
    assert result["estimated_date"]==(base+timedelta(days=days-1)).isoformat()
    assert result["days"]==days and result["reference_date"]==base.isoformat()
    assert result["rule_version"]==VERSION and result["source_url"].startswith("https://")
    assert "適用條件" in result["basis"] and "不是有效期限" in result["warning"]

@pytest.mark.parametrize("name,storage,buy,opened",[
    ("蛋","refrigerated",BUY,None),("雞蛋糕","refrigerated",BUY,None),
    ("雞胸肉","frozen",BUY,None),("牛番茄","refrigerated",BUY,None),
    ("板豆腐","refrigerated",BUY,None),("板豆腐","refrigerated",BUY,BUY-timedelta(days=1)),
    ("雞蛋","refrigerated",TODAY+timedelta(days=1),None),
    ("高麗菜","refrigerated",BUY,TODAY+timedelta(days=1)),
    ("紅蘿蔔","refrigerated",date.max,None),
])
def test_unknown(name,storage,buy,opened):
    result=estimate_expiry(name,storage,buy,opened,today=date.max if buy==date.max else TODAY)
    assert result["estimated_date"] is None
    assert set(result)=={"estimated_date","basis","warning"}

def test_leap_day_and_no_clamp():
    result=estimate_expiry("菠菜","refrigerated",date(2024,2,28),None,today=TODAY)
    assert result["estimated_date"]=="2024-02-29"

def test_api_preview_and_auth(monkeypatch):
    app=create_app()
    client=TestClient(app)
    path="/api/v1/ingredients/estimate-expiry"
    payload={"name":"雞胸肉","storage":"refrigerated","purchase_date":BUY.isoformat()}
    assert client.post(path,json=payload).status_code==401
    claims=object()
    app.dependency_overrides[ingredients.Member.__metadata__[0].dependency]=lambda:claims
    @contextmanager
    def authorized_only(received):
        assert received is claims
        yield None # no session: preview must not modify database
    monkeypatch.setattr(ingredients,"authorized",authorized_only)
    monkeypatch.setattr(ingredients,"today_tw",lambda:TODAY)
    response=client.post(path,json=payload)
    assert response.status_code==200
    assert response.json()["data"]["estimated_date"]==BUY.isoformat()
    assert client.post(path,json={**payload,"name":"蛋"}).json()["data"]["estimated_date"] is None
    assert client.post(path,json={**payload,"storage":"other"}).status_code==400
    root=Path(__file__).resolve().parents[1]
    assert client.get("/openapi-batch21.yaml").content==(root/"docs/FreshChef_API_V1.3.6_Batch21.yaml").read_bytes()
    assert client.get("/openapi-batch20.yaml").status_code==200
    spec=client.get("/openapi.json").json()["components"]["schemas"]["ExpiryResult"]
    assert set(("source_url","rule_version","reference_date","days")) <= set(spec["properties"])
    assert set(spec["required"])=={"estimated_date","warning"}
