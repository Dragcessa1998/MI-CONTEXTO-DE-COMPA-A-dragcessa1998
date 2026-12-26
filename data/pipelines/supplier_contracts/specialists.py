"""Especialistas de precios y de contratos: identidad, herramientas y contrato de entrada y salida propios."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from data.pipelines.agent_ops import AgentIdentity, OpsStore, Tool, ToolAgent
from data.pipelines.supplier_contracts import calc
from data.pipelines.supplier_contracts.calc import number, percent
from data.pipelines.supplier_contracts.ingest import Catalog, Price, Term

PricingTask = Literal["history", "increase", "impact", "alternatives"]
ContractTask = Literal["price_revision", "deadlines", "early_exit"]


class PricingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    supplier_id: str
    tasks: list[PricingTask] = Field(min_length=1)


class ContractRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    supplier_id: str
    tasks: list[ContractTask] = Field(min_length=1)
    increase: Decimal | None = None  # % que se evalúa; si falta, la cláusula se explica sin veredicto


class Finding(BaseModel):
    """Afirmación comprobable: siempre lleva de dónde sale."""

    id: str
    text: str
    sources: list[str] = Field(min_length=1)
    data: dict[str, str] = Field(default_factory=dict)


class SpecialistReport(BaseModel):
    agent: str
    findings: list[Finding] = Field(default_factory=list)
    missing: list[str] = Field(default_factory=list)


class _Specialist:
    identity: AgentIdentity
    system: str

    def __init__(self, catalog: Catalog, ops: OpsStore, tool_agent: ToolAgent) -> None:
        self.catalog, self.ops, self._tool_agent = catalog, ops, tool_agent

    def _tools(self, request: Any, report: SpecialistReport) -> dict[str, Any]:
        raise NotImplementedError

    def run(self, run_id: str, request: Any) -> SpecialistReport:
        """El modelo elige qué herramientas usar; las tareas pedidas que omita se completan siempre."""
        report = SpecialistReport(agent=self.identity.id)
        actions = self._tools(request, report)
        done: set[str] = set()

        def runner(name: str):
            def call(**_: Any) -> list[dict[str, Any]]:
                if name not in done:
                    done.add(name)
                    self.ops.audit(self.identity, run_id, "tool_used", tool=name, supplier=request.supplier_id)
                    actions[name]()
                return [f.model_dump() for f in report.findings] + [{"missing": m} for m in report.missing]
            return call

        nothing = {"type": "object", "properties": {}}
        self._tool_agent(
            system=self.system,
            user=f"Proveedor {request.supplier_id}. Tareas: {', '.join(request.tasks)}.",
            tools={name: Tool(f"Obtiene «{name}» del proveedor", nothing, runner(name)) for name in actions},
            finish=nothing, max_calls=len(actions),
        )
        for task in request.tasks:
            runner(task)()
        return report


class PricingSpecialist(_Specialist):
    identity = AgentIdentity("agent:supplier-pricing", frozenset({"prices:read"}))
    system = "Eres el especialista de precios de Nexova. Usa solo tus herramientas para reunir lo que piden y llama a finish."

    def last_two(self, supplier_id: str) -> tuple[Price, Price] | None:
        self.identity.require("prices:read")
        history = self.catalog.prices.get(supplier_id, [])
        return (history[-2], history[-1]) if len(history) >= 2 else None

    def last_change(self, supplier_id: str) -> Decimal | None:
        pair = self.last_two(supplier_id)
        return calc.change_percentage(pair[0].unit_price, pair[1].unit_price) if pair else None

    def _tools(self, request: PricingRequest, report: SpecialistReport) -> dict[str, Any]:
        supplier = self.catalog.suppliers[request.supplier_id]
        pair = self.last_two(supplier.id)

        def need_pair() -> tuple[Price, Price] | None:
            note = f"No hay dos meses de precios de {supplier.name}; no se calcula ninguna variación."
            if pair is None and note not in report.missing:
                report.missing.append(note)
            return pair

        def history() -> None:
            rows = self.catalog.prices.get(supplier.id, [])
            if not rows:
                report.missing.append(f"No hay histórico de precios de {supplier.name}.")
                return
            first, last = rows[0], rows[-1]
            spend = calc.money(last.unit_price * last.volume * 12)
            report.findings.append(Finding(
                id="historico",
                text=(f"Pagamos {number(last.unit_price)} {last.currency} por {last.unit} con un volumen de {number(last.volume)} al mes "
                      f"({number(spend)} {last.currency} al año). En {first.month} eran {number(first.unit_price)} {first.currency}."),
                sources=[row.ref for row in rows], data={"unit_price": str(last.unit_price), "annual_spend": str(spend)}))

        def increase() -> None:
            if not need_pair():
                return
            before, now = pair
            change = calc.change_percentage(before.unit_price, now.unit_price)
            above = calc.exceeds_threshold(change)
            report.findings.append(Finding(
                id="variacion",
                text=(f"{supplier.name} pasó de {number(before.unit_price)} a {number(now.unit_price)} {now.currency} en {now.month} "
                      f"({percent(change)}); {'supera' if above else 'no supera'} el umbral del 3 %."),
                sources=[before.ref, now.ref], data={"change": str(change), "above": str(above)}))

        def impact() -> None:
            if not need_pair():
                return
            before, now = pair
            value = calc.annual_impact(before.unit_price, now.unit_price, now.volume)
            euros = f" ({number(calc.to_eur(value, 'USD'))} EUR a 1 USD = 0,92 EUR)" if now.currency == "USD" else ""
            report.findings.append(Finding(
                id="impacto",
                text=(f"La última variación de {supplier.name} supone {number(value)} {now.currency} al año{euros}: "
                      f"{number(now.unit_price - before.unit_price)} {now.currency} × {number(now.volume)} al mes × 12."),
                sources=[before.ref, now.ref], data={"annual": str(value), "currency": now.currency}))

        def alternatives() -> None:
            current = self.catalog.prices.get(supplier.id, [])
            others = [(other, self.catalog.prices[other.id][-1]) for other in self.catalog.suppliers.values()
                      if other.id != supplier.id and (other.category, other.country) == (supplier.category, supplier.country) and self.catalog.prices.get(other.id)]
            if not others or not current:
                report.missing.append(f"No hay otro proveedor de «{supplier.category}» en {supplier.country} con el que comparar {supplier.name}.")
                return
            for other, price in others:
                difference = calc.change_percentage(current[-1].unit_price, price.unit_price)
                report.findings.append(Finding(
                    id=f"alternativa_{other.id.lower().replace('-', '_')}",
                    text=(f"{other.name} cobra {number(price.unit_price)} {price.currency} por {price.unit} en {price.month}, "
                          f"{percent(difference)} respecto a {supplier.name}. Sin contrato: es un precio de cotización o compra puntual."),
                    sources=[other.ref, price.ref, current[-1].ref], data={"supplier": other.name, "price": str(price.unit_price)}))

        return {"history": history, "increase": increase, "impact": impact, "alternatives": alternatives}


class ContractSpecialist(_Specialist):
    identity = AgentIdentity("agent:supplier-contracts", frozenset({"contracts:read"}))
    system = "Eres el especialista de contratos de Nexova. Usa solo tus herramientas para reunir lo que piden y llama a finish."

    def __init__(self, catalog: Catalog, ops: OpsStore, tool_agent: ToolAgent, today: date) -> None:
        super().__init__(catalog, ops, tool_agent)
        self.today = today

    def term(self, supplier_id: str, name: str) -> Term | None:
        self.identity.require("contracts:read")
        contract = self.catalog.contracts.get(supplier_id)
        return contract.terms.get(name) if contract else None

    def maximum(self, supplier_id: str) -> Decimal | None:
        """Subida máxima permitida en %, o None si el contrato no permite saberlo."""
        term = self.term(supplier_id, "revision")
        if term is None or term.uncertain:
            return None
        kind, value = term.value.split("|")
        return min(calc.US_CPI, Decimal(value)) if kind == "cpi" else Decimal(value)

    def deadlines(self, supplier_id: str) -> tuple[date, date | None] | None:
        expiry, notice = self.term(supplier_id, "expiry"), self.term(supplier_id, "notice")
        if expiry is None or expiry.uncertain:
            return None
        end = date.fromisoformat(expiry.value)
        return end, None if notice is None or notice.uncertain else calc.notice_deadline(end, int(notice.value.split("|")[0]))

    def annual_value_eur(self, supplier_id: str) -> Decimal | None:
        term = self.term(supplier_id, "annual_value")
        if term is None or term.uncertain:
            return None
        currency, amount = term.value.split("|")
        return calc.to_eur(Decimal(amount), currency)

    def _tools(self, request: ContractRequest, report: SpecialistReport) -> dict[str, Any]:
        supplier = self.catalog.suppliers[request.supplier_id]

        def need(name: str, label: str) -> Term | None:
            term = self.term(supplier.id, name)
            if supplier.id not in self.catalog.contracts:
                note = f"{supplier.name} no tiene contrato: solo hay cotizaciones o compras puntuales."
            elif term is None:
                note = f"El contrato de {supplier.name} no incluye cláusula de {label}."
            elif term.uncertain:
                note = f"La cláusula de {label} de {supplier.name} se ha leído con dudas ({term.ref}); hay que revisarla a mano."
            else:
                return term
            if note not in report.missing:
                report.missing.append(note)
            return None

        def price_revision() -> None:
            term = need("revision", "revisión de precio")
            if not term:
                return
            maximum, kind = self.maximum(supplier.id), term.value.split("|")[0]
            rule = {"fixed": "el precio es fijo durante toda la vigencia",
                    "cpi": f"el máximo aplicable es el {number(maximum)} % (IPC de Estados Unidos, con tope del {term.value.split('|')[1]} %)",
                    "cap": f"el máximo anual es el {number(maximum)} %"}[kind]
            allowed = None if request.increase is None else request.increase <= maximum
            verdict = "" if allowed is None else (
                f" Una subida del {percent(request.increase).lstrip('+')} {'está permitida' if allowed else 'no está permitida'}.")
            report.findings.append(Finding(
                id="revision", text=f"Según el contrato, {rule}.{verdict} Cita: «{term.quote}»", sources=[term.ref],
                data={"allowed": str(allowed), "maximum": str(maximum)}))
            if "60 días de antelación" in term.quote:
                report.missing.append("No consta si el proveedor comunicó la subida con los 60 días de antelación que exige la cláusula.")

        def deadlines() -> None:
            expiry, notice = need("expiry", "vencimiento"), need("notice", "preaviso")
            if not expiry:
                return
            end, limit = self.deadlines(supplier.id)
            text, sources = f"El contrato vence el {end:%d/%m/%Y} (quedan {(end - self.today).days} días).", [expiry.ref]
            if limit:
                left, renewal = (limit - self.today).days, notice.value.split("|")[1]
                state = f"quedan {left} días" if left >= 0 else "el plazo ya ha pasado"
                text += f" El último día para avisar de que no se renueva es el {limit:%d/%m/%Y} ({state})."
                if renewal != "0":
                    text += f" Sin aviso, se renueva solo por {renewal} meses."
                sources.append(notice.ref)
                text += f" Cita: «{notice.quote}»"
            report.findings.append(Finding(id="plazos", text=text, sources=sources, data={"expiry": end.isoformat(), "notice": limit.isoformat() if limit else ""}))

        def early_exit() -> None:
            term = need("exit", "salida anticipada")
            if not term:
                return
            kind, value = term.value.split("|")
            rule = {"none": "sin penalización", "months": f"con una penalización de {value} meses de cuota",
                    "remaining": f"con una penalización del {value} % de las cuotas restantes"}[kind]
            report.findings.append(Finding(id="salida", text=f"Se puede salir antes de tiempo {rule}. Cita: «{term.quote}»", sources=[term.ref]))

        return {"price_revision": price_revision, "deadlines": deadlines, "early_exit": early_exit}
