"""Fachada: preguntas, alertas y comunicaciones a proveedores con aprobación humana."""

from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path
from threading import RLock
from typing import Any, Literal, TypedDict
from uuid import uuid4

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from data.pipelines.agent_ops import AgentIdentity, OpsStore, ToolAgent, email_of, redact, run_tool_agent
from data.pipelines.supplier_contracts import calc
from data.pipelines.supplier_contracts.ingest import load
from data.pipelines.supplier_contracts.specialists import ContractSpecialist, PricingSpecialist
from data.pipelines.supplier_contracts.supervisor import Supervisor, render, strip_restricted

OWNER, CEO = "Javier Almeida", "Laura Mendoza"
MONITOR = AgentIdentity("agent:supplier-monitor", frozenset({"alerts:send"}))
WRITER = AgentIdentity("agent:supplier-writer", frozenset({"communications:draft", "communications:send-approved"}))


class CommunicationState(TypedDict, total=False):
    id: str
    supplier_id: str
    subject: str
    body: str
    required: list[str]
    approved: list[str]
    status: str
    comments: str
    notice: str | None


class SupplierDesk:
    def __init__(self, data_root: Path, checkpoint: Path, ops: OpsStore, *, today: date,
                 clients: set[str] = frozenset(), tool_agent: ToolAgent = run_tool_agent) -> None:
        self.ops, self.today, self.clients = ops, today, set(clients)
        self.catalog = load(data_root)
        self.pricing = PricingSpecialist(self.catalog, ops, tool_agent)
        self.contracts = ContractSpecialist(self.catalog, ops, tool_agent, today)
        self.supervisor = Supervisor(self.catalog, ops, self.pricing, self.contracts, tool_agent, self.clients)
        checkpoint.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(checkpoint), check_same_thread=False)
        self._lock = RLock()
        builder = StateGraph(CommunicationState)
        builder.add_node("approval", self._approval)
        builder.add_node("send", self._send)
        builder.add_edge(START, "approval")
        builder.add_conditional_edges("approval", lambda s: s["status"], {"pending": "approval", "approved": "send", "rejected": END})
        builder.add_edge("send", END)
        self.communications = builder.compile(checkpointer=SqliteSaver(self._db), name="nexova-supplier-communication")

    def ask(self, question: str) -> dict[str, Any]:
        answer = self.supervisor.ask(question)
        return {**answer, "text": render(answer)}

    # --- alertas -----------------------------------------------------------

    def check_alerts(self) -> list[dict[str, str]]:
        """Calcula los avisos de hoy y envía a Javier los que no se hayan enviado antes."""
        MONITOR.require("alerts:send")
        alerts: list[dict[str, str]] = []

        def add(kind: str, supplier_id: str, subject: str, key: str, body: str) -> None:
            new = self.ops.send("alerts", email_of(OWNER), subject, body, f"{kind}:{supplier_id}:{key}")
            alerts.append({"kind": kind, "supplier_id": supplier_id, "subject": subject, "body": body, "new": str(new).lower()})
            if new:
                self.ops.audit(MONITOR, "alerts", "alert_sent", kind=kind, supplier=supplier_id, key=key)

        for supplier in self.catalog.suppliers.values():
            pair, change = self.pricing.last_two(supplier.id), self.pricing.last_change(supplier.id)
            if change is not None and change > 0:
                maximum = self.contracts.maximum(supplier.id)
                above, forbidden = calc.exceeds_threshold(change), maximum is not None and change > maximum
                if above or forbidden:
                    detail = self.supervisor.ask(f"¿{supplier.name} puede subirnos el precio?")
                    subject = (f"{supplier.name}: subida del {calc.percent(change).lstrip('+')}"
                               + (", no permitida por el contrato" if forbidden else ", permitida por el contrato" if maximum is not None else ", sin contrato que la limite"))
                    add("price_increase" if above else "contract_breach", supplier.id, subject, pair[1].month, render(detail))
            dates = self.contracts.deadlines(supplier.id)
            if dates:
                expiry, notice = dates
                level = calc.expiry_alert_level(expiry, self.today)
                ref = self.contracts.term(supplier.id, "expiry").ref
                if level:
                    add("expiry", supplier.id, f"{supplier.name}: el contrato vence el {expiry:%d/%m/%Y}", f"{expiry}:{level}", f"Aviso de {level} días. Origen: {ref}.")
                if notice and calc.notice_alert_due(notice, self.today):
                    ref = self.contracts.term(supplier.id, "notice").ref
                    add("notice", supplier.id, f"{supplier.name}: último día para avisar, {notice:%d/%m/%Y}", str(notice), f"Quedan {(notice - self.today).days} días. Origen: {ref}.")
        return alerts

    # --- comunicaciones ----------------------------------------------------

    def approvers(self, supplier_id: str) -> list[str]:
        """Javier siempre; Laura también por encima de 150.000 EUR o si el valor no se conoce."""
        value = self.contracts.annual_value_eur(supplier_id)
        if value is None and supplier_id not in self.catalog.contracts:
            return [OWNER]
        return [OWNER, CEO] if value is None or value > calc.DOUBLE_APPROVAL_EUR else [OWNER]

    def draft(self, supplier_id: str, note: str = "") -> dict[str, Any]:
        WRITER.require("communications:draft")
        supplier = self.catalog.suppliers[supplier_id]
        change, term = self.pricing.last_change(supplier_id), self.contracts.term(supplier_id, "revision")
        maximum, pair = self.contracts.maximum(supplier_id), self.pricing.last_two(supplier_id)
        lines = [f"Estimado equipo de {supplier.name}:", ""]
        if change is not None and maximum is not None and change > maximum:
            lines.append(f"El precio de {pair[1].month} ha pasado de {calc.number(pair[0].unit_price)} a {calc.number(pair[1].unit_price)} {pair[1].currency} "
                         f"({calc.percent(change)}). La cláusula {term.clause} del contrato {term.contract} dice: «{term.quote}» "
                         "Les pedimos que ajusten el precio a lo acordado.")
        else:
            lines.append("Nos gustaría revisar con ustedes las condiciones económicas actuales del servicio.")
        clean, excluded = strip_restricted(redact(note.strip()), self.clients)
        if clean:
            lines += ["", clean]
        lines += ["", "Un saludo,", "Operaciones, Nexova"]
        cid = f"comm-{uuid4().hex[:12]}"
        state: CommunicationState = {
            "id": cid, "supplier_id": supplier_id, "subject": f"Condiciones económicas de {supplier.name}", "body": "\n".join(lines),
            "required": self.approvers(supplier_id), "approved": [], "status": "pending",
            "notice": "Se han excluido datos de candidatos o de clientes de la nota." if excluded else None,
        }
        self.ops.audit(WRITER, cid, "communication_drafted", supplier=supplier_id, required=state["required"], excluded=excluded)
        with self._lock:
            self.communications.invoke(state, self._config(cid))
        return self.get(cid)

    @staticmethod
    def _config(cid: str) -> dict[str, Any]:
        return {"configurable": {"thread_id": cid}}

    def _approval(self, state: CommunicationState) -> dict[str, Any]:
        answer = interrupt({"required": state["required"], "approved": state["approved"]})
        if answer["decision"] == "reject":
            return {"status": "rejected", "comments": answer["comments"]}
        approved = [*state["approved"], answer["name"]]
        return {"approved": approved, "status": "approved" if set(state["required"]) <= set(approved) else "pending"}

    def _send(self, state: CommunicationState) -> dict[str, Any]:
        WRITER.require("communications:send-approved")
        # El destinatario es el identificador: la dirección de contacto es sensible y la resuelve el conector de correo.
        self.ops.send(state["id"], f"supplier:{state['supplier_id']}", state["subject"], state["body"], f"{state['id']}:send")
        self.ops.audit(WRITER, state["id"], "communication_sent", approved=state["approved"])
        return {"status": "sent"}

    def get(self, cid: str) -> dict[str, Any]:
        values = self.communications.get_state(self._config(cid)).values
        if not values:
            raise KeyError("Comunicación no encontrada")
        return dict(values)

    def list_communications(self) -> list[dict[str, Any]]:
        """Las más recientes primero, para que cada aprobador encuentre lo que le espera."""
        drafted = [event["run_id"] for event in self.ops.audit_events() if event["action"] == "communication_drafted"]
        return [self.get(cid) for cid in reversed(drafted)]

    def decide(self, cid: str, email: str, decision: Literal["approve", "reject"], comments: str = "") -> dict[str, Any]:
        with self._lock:
            state = self.get(cid)
            name = next((n for n in state["required"] if email_of(n) == email), None)
            if name is None:
                raise PermissionError("No eres aprobador de esta comunicación")
            if state["status"] != "pending" or name in state["approved"]:
                raise ValueError("Esta comunicación ya no espera tu decisión")
            self.ops.audit(email.split("@")[0], cid, f"communication_{decision}")
            self.communications.invoke(Command(resume={"decision": decision, "name": name, "comments": redact(comments)}), self._config(cid))
            return self.get(cid)

    def close(self) -> None:
        self._db.close()
