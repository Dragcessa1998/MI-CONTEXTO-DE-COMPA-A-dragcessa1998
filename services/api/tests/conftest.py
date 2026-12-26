"""Shared fixtures for the Supplier Directory API."""

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from tinydb import Query


API_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(API_DIR))
sys.path.insert(0, str(REPO_ROOT))

import database  # noqa: E402
import agent.memory as agent_memory  # noqa: E402
import routes.agent as agent_routes  # noqa: E402
from agent.memory import MemoryCoordinator  # noqa: E402
from agent.memory_store import SQLiteMemoryStore  # noqa: E402
from main import app  # noqa: E402
from routes.rfp_events import rfp_event_broker  # noqa: E402
from agent.guardrails import guardrail_events  # noqa: E402
from rate_limit import model_rate_limiter  # noqa: E402
from incident_service import clear_incident_summary_cache  # noqa: E402
from main import app  # noqa: E402
from routes.suppliers import clear_supplier_list_cache  # noqa: E402


@pytest.fixture(autouse=True)
def isolated_database(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Give each test a real, isolated TinyDB file and close it afterwards."""
    if database._db is not None:
        database._db.close()
    database._db = None
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "suppliers.db.json")
    monkeypatch.setenv("JWT_SECRET", "test-secret-that-is-longer-than-thirty-two-characters")
    monkeypatch.setenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")
    clear_supplier_list_cache()
    clear_incident_summary_cache()
    monkeypatch.setenv("PIPELINE_BACKEND", "local")
    monkeypatch.setenv(
        "PIPELINE_LOCAL_SOURCE",
        str(REPO_ROOT / "data" / "raw" / "telemetry_events.sample.json"),
    )
    monkeypatch.setenv("PIPELINE_STATE_DIR", str(tmp_path / "pipeline-state"))
    monkeypatch.setenv("PREFECT_HOME", str(tmp_path / "prefect-home"))
    monkeypatch.setenv("PASSWORD_RESET_EXPIRE_MINUTES", "30")

    yield

    if database._db is not None:
        database._db.close()
    database._db = None
    clear_supplier_list_cache()
    clear_incident_summary_cache()


@pytest.fixture(autouse=True)
def isolated_rfp_event_broker():
    rfp_event_broker.reset()
    yield
    rfp_event_broker.reset()


@pytest.fixture(autouse=True)
def isolated_ai_security_state():
    guardrail_events.clear()
    model_rate_limiter.reset()
    yield
    guardrail_events.clear()
    model_rate_limiter.reset()


@pytest.fixture(autouse=True)
def isolated_agent_memory(tmp_path, monkeypatch: pytest.MonkeyPatch):
    store = SQLiteMemoryStore(tmp_path / "agent-memory.sqlite3")
    coordinator = MemoryCoordinator(store)
    monkeypatch.setattr(agent_memory, "memory_store", store)
    monkeypatch.setattr(agent_memory, "memory_coordinator", coordinator)
    monkeypatch.setattr(agent_routes, "memory_store", store)
    monkeypatch.setattr(agent_routes, "memory_coordinator", coordinator)
    return store


@pytest.fixture
def anonymous_client() -> TestClient:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def client(anonymous_client: TestClient) -> TestClient:
    """Authenticated client used by the Supplier Directory acceptance suite."""
    registration = anonymous_client.post(
        "/users",
        json={
            "email": "supplier-tests@nexova.example",
            "password": "SupplierTests-2026!",
            "name": "Supplier Test Operator",
        },
    )
    assert registration.status_code == 201
    database.users_table().update({"role": "manager"}, Query().id == registration.json()["id"])
    login = anonymous_client.post(
        "/auth/login",
        json={
            "email": "supplier-tests@nexova.example",
            "password": "SupplierTests-2026!",
        },
    )
    assert login.status_code == 200
    anonymous_client.headers["Authorization"] = f"Bearer {login.json()['access_token']}"
    return anonymous_client
