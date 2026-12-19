"""Batch 17 密碼修訂：所有身份及密碼更新入口共用 4～128 字元限制。"""
from contextlib import contextmanager
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient
from pydantic import ValidationError
from werkzeug.security import check_password_hash

from backend.main import create_app
from backend.schemas import AdminLogin, ChangePassword, Login, Register, ResetPassword
from scripts import create_admin

ROOT = Path(__file__).resolve().parents[1]
CASES = [
    (Register, {"email": "p@example.invalid", "display_name": "測試"}, "password"),
    (Login, {"email": "p@example.invalid"}, "password"),
    (ResetPassword, {"reset_token": "test-token"}, "new_password"),
    (ChangePassword, {"new_password": "test"}, "current_password"),
    (ChangePassword, {"current_password": "test"}, "new_password"),
    (AdminLogin, {"username": "test-admin"}, "password"),
]


@pytest.mark.parametrize("model,base,field", CASES)
@pytest.mark.parametrize("password", ["1234", "Ab9!", "a" * 128])
def test_valid_password(model, base, field, password):
    assert getattr(model(**{**base, field: password}), field) == password


@pytest.mark.parametrize("model,base,field", CASES)
@pytest.mark.parametrize("password", ["", "123", "a" * 129, 1234])
def test_invalid_password(model, base, field, password):
    with pytest.raises(ValidationError):
        model(**{**base, field: password})


def test_swagger_contract():
    spec = TestClient(create_app()).get("/openapi.json").json()
    assert spec["info"]["version"] == "1.3.6"
    assert sum(len(methods) for methods in spec["paths"].values()) == 61
    for model, _, field in CASES:
        prop = spec["components"]["schemas"][model.__name__]["properties"][field]
        runtime = model.model_json_schema()["properties"][field]
        assert prop["minLength"] == runtime["minLength"] == 4
        assert prop["maxLength"] == runtime["maxLength"] == 128
    historical = yaml.safe_load((ROOT / "docs/FreshChef_API_V1.3.5.yaml").read_text(encoding="utf-8"))
    assert historical["components"]["schemas"]["Register"]["properties"]["password"]["minLength"] == 8


@pytest.mark.parametrize("path,data", [
    ("/auth/register", {"email": "p@example.invalid", "display_name": "測試"}),
    ("/auth/login", {"email": "p@example.invalid"}),
    ("/admin/login", {"username": "test-admin"}),
])
def test_http_rejects_short_password(path, data):
    # 無資料庫請求：Pydantic 驗證應先拒絕。
    r = TestClient(create_app()).post("/api/v1" + path, json={**data, "password": "123"})
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_admin_create_hashes_four_char_password(monkeypatch):
    created = []

    class FakeSession:
        def add(self, admin):
            created.append(admin)

    @contextmanager
    def transaction():
        yield FakeSession()

    monkeypatch.setattr("builtins.input", lambda _: "test-admin")
    monkeypatch.setattr(create_admin, "getpass", lambda _: "Ab9!")
    monkeypatch.setattr(create_admin, "transaction", transaction)
    create_admin.main()
    assert len(created) == 1
    assert created[0].username == "test-admin"
    assert created[0].password_hash != "Ab9!"
    assert check_password_hash(created[0].password_hash, "Ab9!")


def test_admin_create_rejects_short_and_mismatch(monkeypatch):
    monkeypatch.setattr("builtins.input", lambda _: "test-admin")

    def unexpected():
        pytest.fail("invalid password must not touch DB")

    monkeypatch.setattr(create_admin, "transaction", unexpected)
    for values in [iter(["123"]), iter(["Ab9!", "Ab8!"])]:
        monkeypatch.setattr(create_admin, "getpass", lambda _: next(values))
        with pytest.raises(SystemExit, match="輸入不合法"):
            create_admin.main()


def test_frontend_inputs():
    member = (ROOT / "frontend/src/member.ts").read_text(encoding="utf-8")
    admin = (ROOT / "frontend/src/admin.ts").read_text(encoding="utf-8")
    assert 'minlength="4" maxlength="128"' in member
    assert 'minlength="4" maxlength="128"' in admin
    assert "密碼（至少 4 字元）" in member
    assert 'minlength="8"' not in member
