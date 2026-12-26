"""Cálculo de las cifras trazables y redacción del informe con la estructura del briefing."""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from data.pipelines.financial_close import calc
from data.pipelines.financial_close.ingest import CURRENCY, CloseData, ItemKey

LINE_LABELS = {"seleccion": "Selección de talento", "soporte": "Soporte externalizado", "formacion": "Formación corporativa"}
CATEGORY_LABELS = {
    "plataforma_busqueda": "Plataforma de búsqueda (JobReach Pro)",
    "evaluacion_psicometrica": "Evaluación psicométrica (AssessPro)",
    "salas_formacion": "Salas de formación (Espacios Turia)",
    "telefonia_soporte": "Telefonía de soporte (VoxCloud Contact)",
    "nomina": "Nómina", "alquiler": "Alquiler de oficinas", "marketing": "Marketing",
    "viajes": "Viajes y desplazamientos",
}
METRIC_LABELS = {
    "horas_facturadas": "horas facturadas", "tarifa_hora_usd": "tarifa por hora",
    "dias_impartidos": "días de formación impartidos", "ingreso_medio_dia_eur": "ingreso medio por día",
    "procesos_cerrados": "procesos cerrados", "honorario_medio_eur": "honorario medio por proceso",
}
PLACEHOLDER = re.compile(r"\{([a-z0-9_.-]+)\}")


@dataclass(frozen=True)
class Figure:
    id: str
    label: str
    value: Decimal
    unit: str  # EUR, USD, % o "" para cantidades
    sources: tuple[str, ...]  # entry_id, budget.csv:fila u operations.csv:fila
    formula: str = "suma"

    def text(self) -> str:
        if self.unit == "%":
            return f"{_number(self.value.quantize(Decimal('0.1'), ROUND_HALF_UP), signed=True)} %"
        return f"{_number(self.value)} {self.unit}".strip()

    def as_dict(self) -> dict[str, Any]:
        return {"id": self.id, "label": self.label, "value": str(self.value), "unit": self.unit,
                "text": self.text(), "sources": list(self.sources), "formula": self.formula}


@dataclass(frozen=True)
class Item:
    id: str
    label: str
    key: ItemKey
    status: str  # ok, uncertain, missing, no_budget
    relevant: bool


@dataclass
class Close:
    month: str
    figures: dict[str, Figure] = field(default_factory=dict)
    items: list[Item] = field(default_factory=list)

    def add(self, fid: str, label: str, value: Decimal, unit: str, sources: Iterable[str], formula: str = "suma") -> Figure:
        figure = Figure(fid, label, value, unit, tuple(dict.fromkeys(sources)), formula)
        self.figures[fid] = figure
        return figure


def _number(value: Decimal, signed: bool = False) -> str:
    text = f"{value:+,.2f}" if signed else f"{value:,.2f}"
    text = text.rstrip("0").rstrip(".") if signed or value == value.to_integral_value() else text
    return text.replace(",", "_").replace(".", ",").replace("_", ".").replace("-", "−")


_COUNTRY_CODE = {"España": "es", "Estados Unidos": "us"}


def item_id(key: ItemKey) -> str:
    country, line, category = key
    return f"ingresos.{line}" if category == "ingresos" else f"gastos.{_COUNTRY_CODE.get(country, 'otro')}.{category}"


def item_label(key: ItemKey) -> str:
    return LINE_LABELS[key[1]] if key[2] == "ingresos" else CATEGORY_LABELS.get(key[2], key[2])


def compute(data: CloseData) -> Close:
    """Todas las cifras del cierre. Mismos datos, mismas cifras."""
    close = Close(data.month)
    budgets = {item.key: item for item in data.budget}
    flagged = {item.key for item in data.uncertain if item.key}
    keys = list(budgets) + sorted({entry.key for entry in data.entries} - set(budgets))
    for key in keys:
        iid, label, currency = item_id(key), item_label(key), CURRENCY[key[0]]
        sign = 1 if key[2] == "ingresos" else -1  # los gastos se muestran en positivo
        entries = [entry for entry in data.entries if entry.key == key]
        relevant = False
        if key in budgets:
            close.add(f"{iid}.presupuesto", f"{label}: presupuesto", budgets[key].amount * sign, currency, [budgets[key].ref])
        if entries:
            refs = [entry.entry_id for entry in entries]
            actual = close.add(f"{iid}.real", f"{label}: real", calc.total(e.amount for e in entries) * sign, currency, refs)
            if key in budgets:
                budget = close.figures[f"{iid}.presupuesto"]
                sources = [*actual.sources, *budget.sources]
                close.add(f"{iid}.desviacion", f"{label}: desviación", calc.absolute_deviation(actual.value, budget.value), currency, sources, "real − presupuesto")
                percentage = calc.percentage_deviation(actual.value, budget.value)
                if percentage is not None:
                    close.add(f"{iid}.porcentaje", f"{label}: desviación en %", percentage, "%", sources, "(real − presupuesto) / presupuesto × 100")
                    relevant = calc.is_relevant(percentage)
            priced = [entry for entry in entries if entry.unit_price is not None]
            if priced and len(priced) == len(entries) and len({entry.unit_price for entry in priced}) == 1:
                quantity = close.add(f"{iid}.cantidad", f"{label}: cantidad facturada", calc.total(e.quantity for e in priced), "", refs)
                close.add(f"{iid}.precio", f"{label}: precio unitario facturado", priced[0].unit_price, currency, refs, "precio unitario de los movimientos")
                if key in budgets:
                    budget = close.figures[f"{iid}.presupuesto"]
                    close.add(f"{iid}.precio_implicito", f"{label}: precio que implica el presupuesto con esa cantidad",
                              calc.implied_unit_value(budget.value, quantity.value), currency, [*refs, *budget.sources], "presupuesto / cantidad facturada")
        status = "missing" if not entries else "no_budget" if key not in budgets else "uncertain" if key in flagged else "ok"
        close.items.append(Item(iid, label, key, status, relevant))

    for name, (value, ref) in data.operations.items():
        base, _, kind = name.rpartition("_")
        line, _, metric = base.partition(".")
        unit = metric.rsplit("_", 1)[-1].upper() if metric.endswith(("_eur", "_usd")) else ""
        close.add(f"operaciones.{name}", f"{LINE_LABELS.get(line, line)}: {METRIC_LABELS.get(metric, metric)} ({kind})", value, unit, [ref], "indicador operativo")
        actual, budget = data.operations.get(f"{base}_real"), data.operations.get(f"{base}_presupuesto")
        if kind == "real" and budget and budget[0] != 0:
            close.add(f"operaciones.{base}_variacion", f"{LINE_LABELS.get(line, line)}: variación de {METRIC_LABELS.get(metric, metric)}",
                      calc.percentage_deviation(actual[0], budget[0]), "%", [ref, budget[1]], "(real − presupuesto) / presupuesto × 100")

    _consolidate(close)
    return close


def _consolidate(close: Close) -> None:
    """Totales en EUR. El presupuesto comparable excluye las partidas sin dato real."""
    values: dict[tuple[str, str], Figure] = {}
    for group in ("ingresos", "gastos"):
        items = [item for item in close.items if item.id.startswith(group)]
        for kind, suffix, chosen in (
            ("real", "real", [item for item in items if item.status != "missing"]),
            ("presupuesto", "presupuesto", items),
            ("comparable", "presupuesto", [item for item in items if item.status != "missing"]),
        ):
            figures = [close.figures[f"{item.id}.{suffix}"] for item in chosen if f"{item.id}.{suffix}" in close.figures]
            for figure in figures:
                if figure.unit == "USD" and suffix != "comparable":
                    close.add(f"{figure.id}_eur", f"{figure.label} en EUR", calc.to_eur(figure.value, "USD"), "EUR", figure.sources, "importe en USD × 0,92")
            values[group, kind] = close.add(
                f"consolidado.{group}.{kind}", f"Consolidado, {group}: {kind}",
                calc.total(calc.to_eur(figure.value, figure.unit) for figure in figures), "EUR",
                [ref for figure in figures for ref in figure.sources], "suma en EUR (1 USD = 0,92 EUR)")
    for kind in ("real", "presupuesto", "comparable"):
        income, costs = values["ingresos", kind], values["gastos", kind]
        values["resultado", kind] = close.add(f"consolidado.resultado.{kind}", f"Consolidado, resultado: {kind}", income.value - costs.value, "EUR",
                                              [*income.sources, *costs.sources], "ingresos − gastos")
    for group in ("ingresos", "gastos", "resultado"):
        actual, budget = values[group, "real"], values[group, "comparable"]
        close.add(f"consolidado.{group}.desviacion", f"Consolidado, {group}: desviación", actual.value - budget.value, "EUR",
                  [*actual.sources, *budget.sources], "real − presupuesto comparable")


def evidence_for(close: Close, item: Item) -> list[str]:
    """Cifras que pueden sostener la explicación de una partida."""
    ids = [f"{item.id}.{name}" for name in ("porcentaje", "desviacion", "cantidad", "precio", "precio_implicito")]
    if item.key[2] == "ingresos":
        ids += [fid for fid in close.figures if fid.startswith(f"operaciones.{item.key[1]}.")]
    return [fid for fid in ids if fid in close.figures]


def fill(close: Close, text: str) -> str:
    return PLACEHOLDER.sub(lambda match: close.figures[match[1]].text(), text)


def render(close: Close, data: CloseData, explanations: list[dict[str, Any]], version: int, comments: list[str], detail: list[str]) -> str:
    fig = close.figures

    def cell(fid: str) -> str:
        return fig[fid].text() if fid in fig else "—"

    def flag(item: Item) -> str:
        return {"missing": "**Sin registros**", "uncertain": "Provisional: hay registros dudosos",
                "no_budget": "Sin presupuesto"}.get(item.status, "Relevante" if item.relevant else "")

    incomes = [item for item in close.items if item.key[2] == "ingresos"]
    costs = [item for item in close.items if item.key[2] != "ingresos"]
    missing = [item for item in close.items if item.status == "missing"]
    relevant = [item for item in close.items if item.relevant]
    doubtful = len(data.uncertain)
    out = [
        f"# Cierre financiero de Nexova · {close.month}", "",
        f"Versión {version}. Cada cifra se puede rastrear en el anexo.", "",
        "## 1. Resumen ejecutivo", "",
        f"- Ingresos consolidados: {cell('consolidado.ingresos.real')}, frente a {cell('consolidado.ingresos.comparable')} presupuestados.",
        f"- Gastos consolidados registrados: {cell('consolidado.gastos.real')}, frente a {cell('consolidado.gastos.comparable')} comparables.",
        f"- Resultado {'provisional' if missing or doubtful else 'del mes'}: {cell('consolidado.resultado.real')}.",
        f"- Desviaciones relevantes: {', '.join(item.label for item in relevant) or 'ninguna'}.",
        f"- Datos faltantes: {', '.join(item.label for item in missing) or 'ninguno'}; registros dudosos: {doubtful}.", "",
        "## 2. Resultado consolidado en EUR", "",
        "| Concepto | Presupuesto total | Presupuesto comparable | Real | Desviación |", "|---|---:|---:|---:|---:|",
        *[f"| {group.capitalize()} | " + " | ".join(cell(f"consolidado.{group}.{kind}") for kind in ("presupuesto", "comparable", "real", "desviacion")) + " |"
          for group in ("ingresos", "gastos", "resultado")], "",
        "El presupuesto comparable excluye las partidas sin datos reales. Tipo de cambio: 1 USD = 0,92 EUR.", "",
        "## 3. Ingresos por línea de negocio", "",
        "| Línea | Presupuesto | Real | Real en EUR | Desviación | Estado |", "|---|---:|---:|---:|---:|---|",
        *[f"| {item.label} | {cell(f'{item.id}.presupuesto')} | {cell(f'{item.id}.real')} | "
          f"{cell(f'{item.id}.real_eur') if f'{item.id}.real_eur' in fig else cell(f'{item.id}.real')} | {cell(f'{item.id}.porcentaje')} | {flag(item)} |"
          for item in incomes], "",
        "## 4. Gastos por país", "",
    ]
    for country in CURRENCY:
        out += [f"### {country} ({CURRENCY[country]})", "", "| Partida | Presupuesto | Real | Desviación | Estado |", "|---|---:|---:|---:|---|",
                *[f"| {item.label} | {cell(f'{item.id}.presupuesto')} | {cell(f'{item.id}.real')} | {cell(f'{item.id}.porcentaje')} | {flag(item)} |"
                  for item in costs if item.key[0] == country], ""]
    out += ["## 5. Desviaciones relevantes", ""]
    for explanation in explanations:
        out += [f"### {explanation['label']} ({cell(explanation['item_id'] + '.porcentaje')})", "",
                f"**Hipótesis:** {fill(close, explanation['text'])}", "",
                "Cifras que la sostienen: " + "; ".join(f"{fig[fid].label}, {fig[fid].text()} `{fid}`" for fid in explanation["figures"]) + ".", ""]
    if not explanations:
        out += ["Ninguna partida supera el umbral del 5 %.", ""]
    out += ["## 6. Datos faltantes o dudosos", ""]
    out += [f"- **{item.label}**: hay presupuesto ({cell(f'{item.id}.presupuesto')}), pero ningún movimiento válido. No se trata como 0 ni como desviación." for item in missing]
    out += [f"- `{item.ref}`: {item.reason}. Excluido de los totales." for item in data.uncertain]
    if not missing and not doubtful:
        out.append("No se han detectado.")
    if comments:
        out += ["", "## Respuesta a la revisión", "", *[f"- Comentario: {comment}" for comment in comments]]
        for iid in detail:
            item = next(item for item in close.items if item.id == iid)
            out += ["", f"Detalle solicitado de {item.label}:", "", "| Movimiento | Fecha | Importe |", "|---|---|---:|",
                    *[f"| `{e.entry_id}` | {e.date} | {_number(abs(e.amount))} {e.currency} |" for e in data.entries if e.key == item.key]]
        if not detail:
            out += ["", "El comentario no menciona ninguna partida concreta, así que no se ha añadido detalle."]
    out += ["", "## 7. Anexo de trazabilidad", "", "| Cifra | Valor | Cálculo | Orígenes |", "|---|---:|---|---|",
            *[f"| `{f.id}` | {f.text()} | {f.formula} | {', '.join(f.sources)} |" for f in fig.values()], ""]
    return "\n".join(out)
