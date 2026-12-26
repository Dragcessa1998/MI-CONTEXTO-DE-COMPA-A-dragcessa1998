"""API del onboarding. Las acciones se validan aquí y el agente avanza en segundo plano."""

from __future__ import annotations

import os
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, EmailStr, Field

from agent.guardrails import PromptSecurityError, validate_user_prompt
from auth_models import UserRecord, UserRole
from data.pipelines.agent_ops import PEOPLE, OpsStore
from data.pipelines.onboarding.agent import OnboardingAgent, StaleAction
from data.pipelines.onboarding.stages import HR_DEPARTMENT, AccessDenied
from security import get_current_user, require_roles

REPO_ROOT = Path(__file__).resolve().parents[3]
STATE_DIR = Path(os.getenv("AGENT_STATE_DIR", str(REPO_ROOT / "data" / "checkpoints"))).resolve()

router = APIRouter(prefix="/api/onboarding", tags=["onboarding"])


@lru_cache(maxsize=1)
def get_agent() -> OnboardingAgent:
    agent = OnboardingAgent(STATE_DIR / "onboarding.sqlite3", OpsStore(STATE_DIR / "onboarding-ops.sqlite3"))
    agent.recover()
    return agent


Agent = Annotated[OnboardingAgent, Depends(get_agent)]
User = Annotated[UserRecord, Depends(get_current_user)]
Manager = Annotated[UserRecord, Depends(require_roles(UserRole.MANAGER, UserRole.ADMIN))]


def people_team(user: Manager) -> UserRecord:
    if PEOPLE.get(str(user.email), {}).get("department") != HR_DEPARTMENT:
        raise HTTPException(status_code=403, detail="Solo el equipo de RR. HH. puede usar esta sección")
    return user


HR = Annotated[UserRecord, Depends(people_team)]


class NewHire(BaseModel):
    model_config = ConfigDict(extra="forbid")  # ni documento de identidad, ni banco, ni salario

    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    position: str
    department: str
    office: Literal["Valencia", "Miami"]
    manager: str
    start_date: date


class Answers(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str
    answers: list[int] = Field(max_length=10)


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str
    decision: Literal["approve", "reject"]
    comment: str = Field(default="", max_length=500)


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=3, max_length=500)


def http_error(exc: Exception) -> HTTPException:
    if isinstance(exc, KeyError):
        return HTTPException(status_code=404, detail=exc.args[0])
    if isinstance(exc, PermissionError):
        return HTTPException(status_code=403, detail=str(exc))
    if isinstance(exc, AccessDenied):
        return HTTPException(status_code=409, detail={"message": str(exc), "missing": exc.missing})
    return HTTPException(status_code=409 if isinstance(exc, StaleAction) else 400, detail=str(exc))


ERRORS = (KeyError, PermissionError, ValueError, AccessDenied)


def quietly(action: Any, *args: Any) -> None:
    """Entre la validación y la ejecución otro clic pudo resolver el paso: se ignora sin efectos."""
    try:
        action(*args)
    except StaleAction:
        pass


@router.post("", status_code=status.HTTP_202_ACCEPTED)
def create(payload: NewHire, tasks: BackgroundTasks, agent: Agent, _user: HR) -> dict[str, str]:
    try:
        oid = agent.create(**payload.model_dump())
    except ERRORS as exc:
        raise http_error(exc) from exc
    tasks.add_task(agent.advance, oid)
    return {"id": oid}


@router.get("")
def list_all(agent: Agent, _user: HR) -> list[dict[str, Any]]:
    return agent.list()


@router.get("/pending")
def pending_for_me(agent: Agent, user: Manager) -> list[dict[str, Any]]:
    """Etapas que esperan la decisión de quien consulta."""
    return [item for item in agent.list() if str(user.email) in agent.approver_for(item["id"])]


@router.get("/me")
def my_onboarding(agent: Agent, user: User) -> dict[str, Any]:
    try:
        return agent.current_step(agent.id_for(str(user.email)))
    except ERRORS as exc:
        raise http_error(exc) from exc


@router.post("/me/answers", status_code=status.HTTP_202_ACCEPTED)
def my_answers(payload: Answers, tasks: BackgroundTasks, agent: Agent, user: User) -> dict[str, str]:
    try:
        oid = agent.id_for(str(user.email))
        agent.validate_answers(oid, str(user.email), payload.token, payload.answers)
    except ERRORS as exc:
        raise http_error(exc) from exc
    tasks.add_task(quietly, agent.answer, oid, str(user.email), payload.token, payload.answers)
    return {"status": "processing"}


@router.post("/me/questions")
def my_question(payload: Question, agent: Agent, user: User) -> dict[str, Any]:
    try:
        return agent.ask(agent.id_for(str(user.email)), validate_user_prompt(payload.question, source="onboarding"))
    except PromptSecurityError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ERRORS as exc:
        raise http_error(exc) from exc


@router.post("/{oid}/decision", status_code=status.HTTP_202_ACCEPTED)
def decide(oid: str, payload: Decision, tasks: BackgroundTasks, agent: Agent, user: Manager) -> dict[str, str]:
    args = (oid, str(user.email), payload.token, payload.decision, payload.comment)
    try:
        agent.validate_decision(*args)
    except ERRORS as exc:
        raise http_error(exc) from exc
    tasks.add_task(quietly, agent.decide, *args)
    return {"status": "processing"}


@router.post("/{oid}/access-request")
def request_access(oid: str, agent: Agent, _user: HR) -> dict[str, Any]:
    try:
        return {"requested": list(agent.request_access(oid))}
    except ERRORS as exc:
        raise http_error(exc) from exc


@router.get("/{oid}/audit")
def audit(oid: str, agent: Agent, _user: HR) -> list[dict[str, Any]]:
    return agent.ops.audit_events(oid)
