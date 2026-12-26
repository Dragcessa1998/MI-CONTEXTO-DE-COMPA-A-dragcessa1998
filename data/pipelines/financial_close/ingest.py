"""Ingesta de solo lectura: normaliza, conserva el origen y aparta lo dudoso."""

from __future__ import annotations

import csv
import hashlib
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

CURRENCY = {"España": "EUR", "Estados Unidos": "USD"}
LINES = {"seleccion", "soporte", "formacion", "general"}
_SUPPLIER = re.compile(r"^(?P<supplier>.+?) · (?P<unit>.+?) · precio unitario (?P<price>[\d.]+) · cantidad (?P<quantity>\d+)$")

ItemKey = tuple[str, str, str]  # país, línea de negocio, categoría


@dataclass(frozen=True)
class Entry:
    entry_id: str
    date: str
    key: ItemKey
    currency: str
    amount: Decimal
    source_ref: str
    supplier: str | None = None
    unit: str | None = None
    unit_price: Decimal | None = None
    quantity: Decimal | None = None


@dataclass(frozen=True)
class Budget:
    key: ItemKey
    currency: str
    amount: Decimal
    ref: str


@dataclass(frozen=True)
class Uncertain:
    ref: str
    reason: str
    key: ItemKey | None = None


@dataclass
class CloseData:
    month: str
    digest: str
    entries: list[Entry] = field(default_factory=list)
    budget: list[Budget] = field(default_factory=list)
    operations: dict[str, tuple[Decimal, str]] = field(default_factory=dict)
    uncertain: list[Uncertain] = field(default_factory=list)
    clients: set[str] = field(default_factory=set)  # solo para comprobar que no se filtran


def _rows(path: Path) -> list[tuple[int, dict[str, str]]]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as handle:
        return [(i, {k: (v or "").strip() for k, v in row.items() if k}) for i, row in enumerate(csv.DictReader(handle), 2)]


def _decimal(raw: str) -> Decimal | None:
    try:
        value = Decimal(raw)
    except InvalidOperation:
        return None
    return value if value.is_finite() else None


def _entry_problem(row: dict[str, str], amount: Decimal | None, month: str, repeated: bool) -> str | None:
    if not row.get("entry_id"):
        return "falta entry_id"
    if repeated:
        return "entry_id repetido"
    if amount is None:
        return "importe vacío o no numérico"
    try:
        day = date.fromisoformat(row.get("date", ""))
    except ValueError:
        return "fecha no válida"
    if day.strftime("%Y-%m") != month:
        return "fecha fuera del mes de cierre"
    if row.get("country") not in CURRENCY or row.get("business_line") not in LINES or not row.get("category"):
        return "país, línea o categoría desconocidos"
    if row.get("currency") != CURRENCY[row["country"]]:
        return "la moneda no corresponde al país"
    if (row["category"] == "ingresos") != (amount > 0):
        return "el signo no corresponde al tipo de movimiento"
    if not row.get("source_ref"):
        return "falta la referencia de origen"
    if row["category"] == "nomina" and "agregada" not in row.get("description", "").lower():
        return "movimiento de nómina no agregado"
    return None


def load(directory: Path) -> CloseData:
    month = directory.name
    digest = hashlib.sha256()
    for name in ("ledger.csv", "budget.csv", "operations.csv"):
        path = directory / name
        digest.update(name.encode() + (path.read_bytes() if path.exists() else b"-"))
    data = CloseData(month=month, digest=digest.hexdigest())
    for name in ("ledger.csv", "budget.csv", "operations.csv"):
        if not (directory / name).exists():
            data.uncertain.append(Uncertain(name, "no se ha recibido el archivo"))

    ledger = _rows(directory / "ledger.csv")
    seen = Counter(row.get("entry_id") for _, row in ledger)
    for number, row in ledger:
        amount = _decimal(row.get("amount", ""))
        key = (row.get("country", ""), row.get("business_line", ""), row.get("category", ""))
        parts = row.get("description", "").split(" · ")
        if row.get("category") == "ingresos" and len(parts) >= 2:
            data.clients.add(parts[1])
        problem = _entry_problem(row, amount, month, seen[row.get("entry_id")] > 1)
        if problem:
            data.uncertain.append(Uncertain(row.get("entry_id") or f"ledger.csv:{number}", problem, key))
            continue
        # La descripción no pasa de aquí: puede contener nombres de clientes.
        match = _SUPPLIER.match(row.get("description", "")) if amount < 0 else None
        data.entries.append(Entry(
            row["entry_id"], row["date"], key, row["currency"], amount, row["source_ref"],
            match["supplier"] if match else None,
            match["unit"] if match else None,
            Decimal(match["price"]) if match else None,
            Decimal(match["quantity"]) if match else None,
        ))

    for number, row in _rows(directory / "budget.csv"):
        amount = _decimal(row.get("amount", ""))
        key = (row.get("country", ""), row.get("business_line", ""), row.get("category", ""))
        ref = f"budget.csv:{number}"
        if amount is None or row.get("month") != month or row.get("currency") != CURRENCY.get(key[0]):
            data.uncertain.append(Uncertain(ref, "presupuesto incompleto o de otro mes", key))
        else:
            data.budget.append(Budget(key, row["currency"], amount, ref))

    for number, row in _rows(directory / "operations.csv"):
        value, ref = _decimal(row.get("value", "")), f"operations.csv:{number}"
        if value is None or row.get("month") != month:
            data.uncertain.append(Uncertain(ref, "indicador operativo incompleto o de otro mes"))
        else:
            data.operations[f"{row['business_line']}.{row['metric']}"] = (value, ref)
    return data
