"""API del cierre financiero: ejecución en segundo plano, revisión de Tom y consulta de orígenes."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field

from auth_models import UserRecord, UserRole
from data.pipelines.agent_ops import OpsStore, email_of
from data.pipelines.financial_close.agent import RECIPIENTS, REVIEWER, FinancialClose
from security import require_roles

REPO_ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = Path(os.getenv("FINANCIAL_CLOSE_DATA_DIR", str(REPO_ROOT / "data" / "seeds" / "financial_close"))).resolve()
STATE_DIR = Path(os.getenv("AGENT_STATE_DIR", str(REPO_ROOT / "data" / "checkpoints"))).resolve()

router = APIRouter(prefix="/api/financial-close", tags=["financial-close"])


@lru_cache(maxsize=1)
def get_close() -> FinancialClose:
    return FinancialClose(DATA_DIR, STATE_DIR / "financial-close.sqlite3", OpsStore(STATE_DIR / "financial-close-ops.sqlite3"))


Runtime = Annotated[FinancialClose, Depends(get_close)]


def reviewer(user: Annotated[UserRecord, Depends(require_roles(UserRole.MANAGER, UserRole.ADMIN))]) -> UserRecord:
    if str(user.email) != email_of(REVIEWER):
        raise HTTPException(status_code=403, detail=f"Solo {REVIEWER} puede revisar el cierre")
    return user


Reviewer = Annotated[UserRecord, Depends(reviewer)]


class ReviewDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["approve", "reject"]
    comments: str = Field(default="", max_length=2000)


@router.get("/months")
def list_months(
    runtime: Runtime, _user: Annotated[UserRecord, Depends(require_roles(UserRole.MANAGER, UserRole.ADMIN))],
) -> list[dict[str, str]]:
    """Meses con datos y situación de su cierre; no expone cifras."""
    months = []
    for path in sorted((p for p in runtime.data_root.iterdir() if p.is_dir()), reverse=True):
        try:
            state = runtime.get(f"close-{path.name}")["status"] or "running"
        except KeyError:
            state = "not_started"
        months.append({"month": path.name, "run_id": f"close-{path.name}", "status": state})
    return months


@router.post("/{month}/run", status_code=status.HTTP_202_ACCEPTED)
def run_close(month: str, tasks: BackgroundTasks, runtime: Runtime, _user: Reviewer) -> dict[str, str]:
    if month not in {path.name for path in runtime.data_root.iterdir() if path.is_dir()}:
        raise HTTPException(status_code=404, detail="No hay datos de ese mes")
    tasks.add_task(runtime.run, month)
    return {"run_id": f"close-{month}", "status": "running"}


@router.get("/runs/{run_id}")
def read_close(
    run_id: str, runtime: Runtime, user: Annotated[UserRecord, Depends(require_roles(UserRole.MANAGER, UserRole.ADMIN))],
) -> dict[str, Any]:
    email = str(user.email)
    try:
        result = runtime.get(run_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Cierre no encontrado") from exc
    allowed = email == email_of(REVIEWER) or (
        result["status"] == "distributed" and email in {email_of(name) for name in RECIPIENTS})
    if not allowed:
        raise HTTPException(status_code=403, detail="El informe no está disponible para ti")
    return result


@router.post("/runs/{run_id}/review")
def review_close(run_id: str, payload: ReviewDecision, runtime: Runtime, user: Reviewer) -> dict[str, Any]:
    try:
        return runtime.decide(run_id, str(user.email), payload.decision, payload.comments)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Cierre no encontrado") from exc
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/runs/{run_id}/figures/{figure_id}")
def read_figure(run_id: str, figure_id: str, runtime: Runtime, _user: Reviewer) -> dict[str, Any]:
    try:
        return runtime.trace(run_id, figure_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Cifra o cierre no encontrados") from exc


@router.get("/runs/{run_id}/audit")
def read_audit(run_id: str, runtime: Runtime, _user: Reviewer) -> list[dict[str, Any]]:
    return runtime.ops.audit_events(run_id)
