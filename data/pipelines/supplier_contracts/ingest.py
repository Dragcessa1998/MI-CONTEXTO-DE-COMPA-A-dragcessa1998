"""Ingesta con origen: fila del CSV para cada precio; cláusula y página para cada término."""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from pypdf import PdfReader

from data.pipelines.agent_ops import redact


@dataclass(frozen=True)
class Supplier:
    id: str
    name: str
    country: str
    category: str
    currency: str
    ref: str


@dataclass(frozen=True)
class Price:
    supplier_id: str
    product: str
    unit: str
    currency: str
    month: str
    unit_price: Decimal
    volume: Decimal
    ref: str


@dataclass(frozen=True)
class Term:
    """Término extraído. `uncertain` obliga a revisarlo a mano: no se usa para concluir nada."""

    name: str
    value: str
    contract: str
    clause: int
    page: int
    quote: str
    uncertain: bool = False

    @property
    def ref(self) -> str:
        return f"{self.contract}, cláusula {self.clause}, página {self.page}"


@dataclass
class Contract:
    id: str
    supplier_id: str
    terms: dict[str, Term] = field(default_factory=dict)


@dataclass
class Catalog:
    suppliers: dict[str, Supplier] = field(default_factory=dict)
    prices: dict[str, list[Price]] = field(default_factory=dict)
    contracts: dict[str, Contract] = field(default_factory=dict)  # por proveedor
    problems: list[str] = field(default_factory=list)


_CLAUSE = re.compile(r"(?:Cláusula|Clause) (\d+)\. ([^.]+)\. ")
_TITLES = {
    "vencimiento": "expiry", "expiry": "expiry",
    "renovación y preaviso": "notice", "renewal and notice": "notice",
    "revisión de precio": "revision", "price revision": "revision",
    "salida anticipada": "exit", "early termination": "exit",
    "valor anual estimado": "annual_value", "estimated annual value": "annual_value",
}
# Las cláusulas de facturación (cuentas y contactos) no están en _TITLES: se descartan al leer.


def _expiry(text: str) -> list[str]:
    found = [datetime.strptime(raw, "%d/%m/%Y").date() for raw in re.findall(r"\b(\d{2}/\d{2}/\d{4})\b", text)]
    months = {name: i for i, name in enumerate(("January", "February", "March", "April", "May", "June", "July", "August",
                                                "September", "October", "November", "December"), 1)}
    found += [date(int(year), months[month], int(day)) for month, day, year in re.findall(r"\b([A-Z][a-z]+) (\d{1,2}), (\d{4})\b", text) if month in months]
    return [day.isoformat() for day in found]


def _notice(text: str) -> list[str]:
    days = re.findall(r"(\d+) (?:días antes del vencimiento|days before the expiry)", text)
    renewal = re.search(r"renueva automáticamente por (\d+) meses|renews automatically for (\d+) months", text)
    return [f"{value}|{next(filter(None, renewal.groups())) if renewal else 0}" for value in days]


def _revision(text: str) -> list[str]:
    caps = re.findall(r"(?:máximo del|maximum of) (\d+(?:[.,]\d+)?) ?%", text)
    kind = "cpi" if re.search(r"Consumer Price Index|\bIPC\b", text) else "cap"
    found = [f"{kind}|{value.replace(',', '.')}" for value in caps]
    return found + (["fixed|0"] if re.search(r"permanecerá fijo|remain fixed", text) else [])


def _exit(text: str) -> list[str]:
    found = [f"months|{n}" for n in re.findall(r"penalización de (\d+) meses de cuota", text)]
    found += [f"remaining|{n}" for n in re.findall(r"penalty of (\d+)% of the remaining fees", text)]
    return found + (["none|0"] if re.search(r"sin penalización|without penalty", text) else [])


def _annual_value(text: str) -> list[str]:
    return [f"{currency}|{re.sub(r'[.,]', '', amount)}" for currency, amount in re.findall(r"\b(EUR|USD) (\d{1,3}(?:[.,]\d{3})+)\b", text)]


_EXTRACT = {"expiry": _expiry, "notice": _notice, "revision": _revision, "exit": _exit, "annual_value": _annual_value}


def read_contract(path: Path) -> Contract:
    contract_id, _, supplier_id = path.stem.partition("_")
    contract = Contract(contract_id, supplier_id)
    clauses: list[list] = []  # [número, título, página, texto]
    for page_number, page in enumerate(PdfReader(path).pages, 1):
        text = re.sub(r"\s+", " ", page.extract_text() or "")
        marks = list(_CLAUSE.finditer(text))
        if clauses:  # texto antes de la primera cláusula: continuación de la página anterior
            clauses[-1][3] += " " + text[:marks[0].start() if marks else None]
        for mark, following in zip(marks, [*marks[1:], None]):
            clauses.append([int(mark[1]), mark[2].strip().lower(), page_number, text[mark.end():following.start() if following else None]])
    for number, title, page_number, body in clauses:
        name = _TITLES.get(title)
        if not name:
            continue
        try:
            values = _EXTRACT[name](body)
        except ValueError:
            values = []
        # Fiable solo si la cláusula aparece una vez y da un único valor.
        uncertain = len(values) != 1 or name in contract.terms
        contract.terms[name] = Term(name, values[0] if values else "", contract_id, number, page_number, redact(body.strip()), uncertain)
    return contract


def _rows(path: Path) -> list[tuple[str, dict[str, str]]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return [(f"{path.name}:{i}", row) for i, row in enumerate(csv.DictReader(handle), 2)]


def load(root: Path) -> Catalog:
    catalog = Catalog()
    for ref, row in _rows(root / "suppliers.csv"):
        catalog.suppliers[row["supplier_id"]] = Supplier(row["supplier_id"], row["name"], row["country"], row["category"], row["currency"], ref)
    for ref, row in _rows(root / "price_history.csv"):
        try:
            price, volume = Decimal(row["unit_price"]), Decimal(row["monthly_volume"])
            supplier = catalog.suppliers[row["supplier_id"]]
            if not (price.is_finite() and price > 0 and volume.is_finite() and volume >= 0 and row["currency"] == supplier.currency):
                raise ValueError
        except (InvalidOperation, KeyError, TypeError, ValueError):
            catalog.problems.append(f"{ref}: precio, volumen, moneda o proveedor no válidos; excluido")
            continue
        catalog.prices.setdefault(supplier.id, []).append(
            Price(supplier.id, row["product"], row["unit"], row["currency"], row["month"], price, volume, ref))
    for history in catalog.prices.values():
        history.sort(key=lambda item: item.month)
    for path in sorted((root / "contracts").glob("*.pdf")):
        contract = read_contract(path)
        catalog.contracts[contract.supplier_id] = contract
        catalog.problems += [f"{term.ref}: extracción dudosa de «{term.name}»; revisar a mano" for term in contract.terms.values() if term.uncertain]
    return catalog
