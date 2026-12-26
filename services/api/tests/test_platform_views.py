"""Lo que necesitan las vistas del backoffice añadidas al integrar los módulos."""

import pytest
from fastapi.testclient import TestClient

from auth_service import get_user_by_email
from data.pipelines.agent_ops import OpsStore, email_of
from data.pipelines.financial_close.agent import FinancialClose
from main import app
from routes import financial_close as close_routes
from routes import supplier_contracts as supplier_routes
from scripts.seed_demo_users import seed_demo_users

PASSWORD = "DemoPassword-2026!"


@pytest.fixture
def demo(tmp_path, monkeypatch):
    monkeypatch.setattr(supplier_routes, "STATE_DIR", tmp_path)
    supplier_routes._desk_for.cache_clear()
    close = FinancialClose(close_routes.DATA_DIR, tmp_path / "close.sqlite3", OpsStore(":memory:"),
                           tool_agent=lambda **_: None)
    app.dependency_overrides[close_routes.get_close] = lambda: close
    seed_demo_users(PASSWORD)
    with TestClient(app) as client:
        def headers(name: str) -> dict[str, str]:
            reply = client.post("/auth/login", json={"email": email_of(name), "password": PASSWORD})
            return {"Authorization": f"Bearer {reply.json()['access_token']}"}
        yield client, headers
    app.dependency_overrides.pop(close_routes.get_close)
    close.close()
    supplier_routes._desk_for.cache_clear()


def test_demo_users_are_managers_and_never_seeded_in_production(monkeypatch):
    assert len(seed_demo_users(PASSWORD)) == 9
    assert seed_demo_users(PASSWORD) == []
    assert get_user_by_email(email_of("Tom Reeves")).role.value == "manager"
    monkeypatch.setenv("APP_ENV", "production")
    with pytest.raises(RuntimeError):
        seed_demo_users(PASSWORD)


def test_close_months_follow_the_run(demo):
    client, headers = demo
    tom = headers("Tom Reeves")
    assert client.get("/api/financial-close/months", headers=tom).json()[0]["status"] == "not_started"
    month = client.get("/api/financial-close/months", headers=tom).json()[0]["month"]
    assert client.post(f"/api/financial-close/{month}/run", headers=tom).status_code == 202
    assert client.get("/api/financial-close/months", headers=tom).json()[0]["status"] == "waiting_for_review"


def test_second_approver_finds_the_communication(demo):
    client, headers = demo
    javier, laura = headers("Javier Almeida"), headers("Laura Mendoza")
    supplier = client.get("/api/supplier-contracts/suppliers", headers=javier).json()[0]
    draft = client.post("/api/supplier-contracts/communications", headers=javier, json={"supplier_id": supplier["id"]}).json()
    assert [c["id"] for c in client.get("/api/supplier-contracts/communications", headers=laura).json()] == [draft["id"]]
    assert client.get("/api/supplier-contracts/communications", headers=headers("Tom Reeves")).status_code == 403


def test_forecast_needs_a_manager(demo):
    client, headers = demo
    body = client.get("/api/sales-forecast", headers=headers("Tom Reeves")).json()
    assert len(body["predictions"]) == body["metrics"]["test_period"]["months"] == 24
    assert client.get("/api/sales-forecast").status_code == 401
