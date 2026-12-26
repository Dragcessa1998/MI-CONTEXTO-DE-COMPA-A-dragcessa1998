"""API de proveedores y contratos para Javier Almeida y Laura Mendoza."""

from __future__ import annotations

import os
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any, Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field

from auth_models import UserRecord, UserRole
from data.pipelines.agent_ops import OpsStore, email_of
from data.pipelines.supplier_contracts.service import CEO, OWNER, SupplierDesk
from security import require_roles

REPO_ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = Path(os.getenv("SUPPLIER_CONTRACTS_DATA_DIR", str(REPO_ROOT / "data" / "seeds" / "supplier_contracts"))).resolve()
STATE_DIR = Path(os.getenv("AGENT_STATE_DIR", str(REPO_ROOT / "data" / "checkpoints"))).resolve()

router = APIRouter(prefix="/api/supplier-contracts", tags=["supplier-contracts"])


def today() -> date:
    return datetime.now(ZoneInfo("Europe/Madrid")).date()


@lru_cache(maxsize=1)
def _desk_for(day: date) -> SupplierDesk:
    """Una instancia por día: los plazos dependen de la fecha."""
    # Nombres de clientes que nunca deben llegar a un proveedor, separados por «|».
    clients = {name.strip() for name in os.getenv("NEXOVA_CLIENT_NAMES", "").split("|") if name.strip()}
    return SupplierDesk(DATA_DIR, STATE_DIR / "supplier-contracts.sqlite3", OpsStore(STATE_DIR / "supplier-contracts-ops.sqlite3"),
                        today=day, clients=clients)


def get_desk() -> SupplierDesk:
    return _desk_for(today())


def operations_user(user: Annotated[UserRecord, Depends(require_roles(UserRole.MANAGER, UserRole.ADMIN))]) -> UserRecord:
    if str(user.email) not in {email_of(OWNER), email_of(CEO)}:
        raise HTTPException(status_code=403, detail="Solo Operaciones y Dirección pueden usar esta sección")
    return user


Desk = Annotated[SupplierDesk, Depends(get_desk)]
User = Annotated[UserRecord, Depends(operations_user)]


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=3, max_length=500)


class Draft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    supplier_id: str
    note: str = Field(default="", max_length=1000)


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["approve", "reject"]
    comments: str = Field(default="", max_length=1000)


@router.get("/suppliers")
def list_suppliers(desk: Desk, _user: User) -> list[dict[str, str]]:
    return [{"id": supplier.id, "name": supplier.name} for supplier in desk.catalog.suppliers.values()]


@router.post("/ask")
def ask(payload: Question, desk: Desk, _user: User) -> dict[str, Any]:
    return desk.ask(payload.question)


@router.post("/alerts/run", status_code=status.HTTP_202_ACCEPTED)
def run_alerts(tasks: BackgroundTasks, desk: Desk, _user: User) -> dict[str, str]:
    tasks.add_task(desk.check_alerts)
    return {"status": "running"}


@router.get("/alerts")
def list_alerts(desk: Desk, _user: User) -> list[dict[str, Any]]:
    return desk.ops.outbox("alerts")


@router.get("/communications")
def list_communications(desk: Desk, _user: User) -> list[dict[str, Any]]:
    return desk.list_communications()


@router.post("/communications", status_code=status.HTTP_201_CREATED)
def draft_communication(payload: Draft, desk: Desk, _user: User) -> dict[str, Any]:
    try:
        return desk.draft(payload.supplier_id, payload.note)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Proveedor no encontrado") from exc


@router.get("/communications/{cid}")
def read_communication(cid: str, desk: Desk, _user: User) -> dict[str, Any]:
    try:
        return desk.get(cid)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Comunicación no encontrada") from exc


@router.post("/communications/{cid}/decision")
def decide_communication(cid: str, payload: Decision, desk: Desk, user: User) -> dict[str, Any]:
    try:
        return desk.decide(cid, str(user.email), payload.decision, payload.comments)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Comunicación no encontrada") from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/audit/{run_id}")
def read_audit(run_id: str, desk: Desk, _user: User) -> list[dict[str, Any]]:
    return desk.ops.audit_events(run_id)
