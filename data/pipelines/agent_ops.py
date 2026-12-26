"""Piezas comunes de los agentes internos: identidad, auditoría, buzón de salida y LLM con herramientas."""

from __future__ import annotations

import json
import os
import re
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from threading import RLock
from typing import Any

from openai import OpenAI, OpenAIError


# Directorio de personas del briefing. El correo es la identidad que valida el login;
# el nombre del perfil no sirve para autorizar porque cada usuario puede editar el suyo.
PEOPLE: dict[str, dict[str, str]] = {
    "laura.mendoza@nexova.example": {"name": "Laura Mendoza", "title": "CEO", "department": "Dirección"},
    "javier.almeida@nexova.example": {"name": "Javier Almeida", "title": "Operations Manager", "department": "Selección de Talento"},
    "marcos.ibanez@nexova.example": {"name": "Marcos Ibáñez", "title": "Sales Director", "department": "Ventas"},
    "elena.vargas@nexova.example": {"name": "Elena Vargas", "title": "Training Manager", "department": "Formación Corporativa"},
    "roberto.diaz@nexova.example": {"name": "Roberto Díaz", "title": "Support Manager", "department": "Soporte al Cliente"},
    "patricia.solis@nexova.example": {"name": "Patricia Solís", "title": "HR Manager", "department": "RR. HH."},
    "carmen.ruiz@nexova.example": {"name": "Carmen Ruiz", "title": "Marketing Manager", "department": "Marketing"},
    "sergio.molina@nexova.example": {"name": "Sergio Molina", "title": "CTO", "department": "Tecnología"},
    "tom.reeves@nexova.example": {"name": "Tom Reeves", "title": "Senior Sales Analyst", "department": "Ventas"},
}


def email_of(name: str) -> str:
    return next(email for email, person in PEOPLE.items() if person["name"] == name)


_SENSITIVE = (
    ("IBAN", re.compile(r"\b[A-Z]{2}\d{2}(?:[ -]?[A-Z0-9]{4}){3,7}(?:[ -]?[A-Z0-9]{1,3})?\b")),
    ("CUENTA", re.compile(r"\b(?:account|routing|cuenta|swift|bic)\b[^.;\n]{0,20}?[:# ]\s*[A-Z0-9-]*\d[A-Z0-9-]{4,}", re.I)),
    ("DOCUMENTO", re.compile(r"\b(?:\d{8}[ -]?[A-Z]|[XYZ][ -]?\d{7}[ -]?[A-Z]|\d{3}-\d{2}-\d{4}|[A-Z]{3}\d{6})\b", re.I)),
    ("CORREO", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    ("TELÉFONO", re.compile(r"(?<![\w-])\+\d{1,3}(?:[ .()-]*\d){8,11}\b")),
    ("SALARIO", re.compile(r"\b(?:salario|sueldo|salary)\b[^.;\n]{0,30}?\d[\d.,]*(?:\s*(?:EUR|USD|€|\$))?", re.I)),
)


def redact(text: str) -> str:
    for label, pattern in _SENSITIVE:
        text = pattern.sub(f"[{label} OCULTO]", text)
    return text


def redact_tree(value: Any) -> Any:
    if isinstance(value, str):
        return redact(value)
    if isinstance(value, dict):
        return {key: redact_tree(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact_tree(item) for item in value]
    return value


@dataclass(frozen=True)
class AgentIdentity:
    """Identidad propia de un agente; solo puede hacer lo que figura en `scopes`."""

    id: str
    scopes: frozenset[str]

    def require(self, scope: str) -> None:
        if scope not in self.scopes:
            raise PermissionError(f"{self.id} no tiene el permiso {scope}")


class OpsStore:
    """Auditoría y buzón de salida. El buzón no envía correos: es la cola que leería un conector."""

    def __init__(self, path: Path | str) -> None:
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(path), check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._lock = RLock()
        with self._lock, self._db:
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS audit (id INTEGER PRIMARY KEY, at TEXT, actor TEXT,"
                " actor_type TEXT, run_id TEXT, action TEXT, details TEXT)"
            )
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS outbox (id INTEGER PRIMARY KEY, at TEXT, run_id TEXT,"
                " recipient TEXT, subject TEXT, body TEXT, dedupe TEXT UNIQUE)"
            )

    def audit(self, actor: AgentIdentity | str, run_id: str, action: str, **details: Any) -> None:
        automated = isinstance(actor, AgentIdentity)
        with self._lock, self._db:
            self._db.execute(
                "INSERT INTO audit (at, actor, actor_type, run_id, action, details) VALUES (?,?,?,?,?,?)",
                (
                    datetime.now(UTC).isoformat(),
                    actor.id if automated else actor,
                    "automated_process" if automated else "person",
                    run_id,
                    action,
                    json.dumps(redact_tree(details), ensure_ascii=False, default=str),
                ),
            )

    def send(self, run_id: str, recipient: str, subject: str, body: str, dedupe: str) -> bool:
        """Encola un mensaje una sola vez por clave `dedupe`; devuelve False si ya existía."""
        with self._lock, self._db:
            cursor = self._db.execute(
                "INSERT OR IGNORE INTO outbox (at, run_id, recipient, subject, body, dedupe) VALUES (?,?,?,?,?,?)",
                (datetime.now(UTC).isoformat(), run_id, recipient, redact(subject), redact(body), dedupe),
            )
            return cursor.rowcount == 1

    def audit_events(self, run_id: str | None = None) -> list[dict[str, Any]]:
        return self._rows("audit", run_id)

    def outbox(self, run_id: str | None = None) -> list[dict[str, Any]]:
        return self._rows("outbox", run_id)

    def _rows(self, table: str, run_id: str | None) -> list[dict[str, Any]]:
        where, params = ("WHERE run_id = ?", (run_id,)) if run_id else ("", ())
        with self._lock:
            rows = self._db.execute(f"SELECT * FROM {table} {where} ORDER BY id", params).fetchall()
        return [dict(row) for row in rows]

    def close(self) -> None:
        with self._lock:
            self._db.close()


@dataclass(frozen=True)
class Tool:
    description: str
    parameters: dict[str, Any]
    run: Callable[..., Any]


ToolAgent = Callable[..., dict[str, Any] | None]


def llm_enabled() -> bool:
    key = os.getenv("OPENAI_API_KEY", "")
    return bool(key) and not key.startswith("replace-with")


def run_tool_agent(
    *,
    system: str,
    user: str,
    tools: dict[str, Tool],
    finish: dict[str, Any],
    max_calls: int = 6,
    client: Any = None,
) -> dict[str, Any] | None:
    """Bucle acotado: el modelo elige herramientas hasta llamar a `finish`.

    Devuelve None si no hay modelo, falla o agota las consultas; quien llama aplica
    entonces su alternativa determinista. Los prompts no se guardan en ningún sitio.
    """
    if client is None:
        if not llm_enabled():
            return None
        # Con un servidor local (OPENAI_BASE_URL) la respuesta puede tardar más de 30 s.
        client = OpenAI(timeout=float(os.getenv("OPENAI_TIMEOUT", "30")), max_retries=1)
    specs = [
        {"type": "function", "function": {"name": name, "description": tool.description, "parameters": tool.parameters}}
        for name, tool in tools.items()
    ]
    specs.append({"type": "function", "function": {
        "name": "finish", "description": "Entrega la respuesta final.", "parameters": finish,
    }})
    messages: list[Any] = [
        {"role": "system", "content": system},
        {"role": "user", "content": redact(user)},
    ]
    calls = 0
    try:
        for _ in range(max_calls + 1):
            response = client.chat.completions.create(
                model=os.getenv("OPENAI_GENERATION_MODEL", "gpt-5.6-luna"),
                messages=messages,
                tools=specs,
                tool_choice="required",
            )
            message = response.choices[0].message
            if not message.tool_calls:
                return None
            messages.append(message.model_dump(exclude_none=True))
            for call in message.tool_calls:
                arguments = json.loads(call.function.arguments or "{}")
                if call.function.name == "finish":
                    return arguments
                calls += 1
                if calls > max_calls:
                    result: Any = {"error": "Límite de consultas alcanzado; llama a finish."}
                elif call.function.name not in tools:
                    result = {"error": "Herramienta desconocida"}
                else:
                    try:
                        result = tools[call.function.name].run(**arguments)
                    except (KeyError, TypeError, ValueError) as exc:
                        result = {"error": str(exc)}
                messages.append({
                    "role": "tool",
                    "tool_call_id": call.id,
                    "content": json.dumps(redact_tree(result), ensure_ascii=False, default=str),
                })
    except (OpenAIError, json.JSONDecodeError):
        return None
    return None
