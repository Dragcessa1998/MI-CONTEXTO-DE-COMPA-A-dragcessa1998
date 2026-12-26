"""Genera los tres CSV del mes de cierre con las cifras exactas del briefing de Nexova."""

from __future__ import annotations

import csv
from datetime import date
from decimal import Decimal
from pathlib import Path

from data.pipelines.financial_close.calc import closing_month

CLIENTS = (
    "Lumatek Software", "Grupo Almenar Retail", "Finvalia Servicios", "Orbita Cloud",
    "Mercadia Hogar", "Caudal Seguros", "Brightpine Tech", "Harborline Finance",
)

BUDGET = [
    ("España", "seleccion", "ingresos", "EUR", "300000"),
    ("Estados Unidos", "soporte", "ingresos", "USD", "190000"),
    ("España", "formacion", "ingresos", "EUR", "120000"),
    ("España", "seleccion", "plataforma_busqueda", "EUR", "-26000"),
    ("España", "seleccion", "evaluacion_psicometrica", "EUR", "-11400"),
    ("España", "formacion", "salas_formacion", "EUR", "-5040"),
    ("España", "general", "nomina", "EUR", "-380000"),
    ("España", "general", "alquiler", "EUR", "-18000"),
    ("España", "general", "marketing", "EUR", "-12000"),
    ("España", "general", "viajes", "EUR", "-6000"),
    ("Estados Unidos", "soporte", "telefonia_soporte", "USD", "-2850"),
    ("Estados Unidos", "general", "nomina", "USD", "-95000"),
    ("Estados Unidos", "general", "alquiler", "USD", "-14000"),
]

OPERATIONS = [
    ("seleccion", "procesos_cerrados", "25", "26"),
    ("seleccion", "honorario_medio_eur", "12000", "12000"),
    ("soporte", "horas_facturadas", "4750", "4200"),
    ("soporte", "tarifa_hora_usd", "40", "40"),
    ("formacion", "dias_impartidos", "15", "12"),
    ("formacion", "ingreso_medio_dia_eur", "8000", "8000"),
]


def _ledger_rows() -> list[tuple[str, str, str, str, str, str]]:
    """(país, línea, categoría, descripción, moneda, importe)"""
    es, us = "España", "Estados Unidos"
    rows = [
        (es, "seleccion", "ingresos", f"Honorarios de selección · {CLIENTS[i % 6]} · proceso {i + 1}", "EUR", "12000")
        for i in range(26)
    ]
    rows += [
        (us, "soporte", "ingresos", f"Soporte externalizado · {client} · {hours} horas", "USD", str(hours * 40))
        for client, hours in (("Brightpine Tech", 1500), ("Harborline Finance", 1100), ("Orbita Cloud", 900), ("Lumatek Software", 700))
    ]
    rows += [
        (es, "formacion", "ingresos", f"Formación corporativa · {client} · {days} días", "EUR", str(days * 8000))
        for client, days in (("Grupo Almenar Retail", 4), ("Finvalia Servicios", 3), ("Mercadia Hogar", 3), ("Caudal Seguros", 2))
    ]
    for country, line, category, supplier, unit, price, currency, quantities in (
        (es, "seleccion", "plataforma_busqueda", "JobReach Pro", "licencia", "702.00", "EUR", (25, 15)),
        (es, "seleccion", "evaluacion_psicometrica", "AssessPro", "evaluación", "39.52", "EUR", (160, 140)),
        (es, "formacion", "salas_formacion", "Espacios Turia", "día", "428.40", "EUR", (7, 5)),
        (us, "soporte", "telefonia_soporte", "VoxCloud Contact", "puesto", "100.70", "USD", (18, 12)),
    ):
        rows += [
            (country, line, category, f"{supplier} · {unit} · precio unitario {price} · cantidad {quantity}",
             currency, str(-Decimal(price) * quantity))
            for quantity in quantities
        ]
    rows += [
        (es, "general", "nomina", "Nómina agregada España · retribuciones", "EUR", "-295000"),
        (es, "general", "nomina", "Nómina agregada España · cotizaciones", "EUR", "-88000"),
        (es, "general", "alquiler", "Alquiler oficina Valencia · primera quincena", "EUR", "-9000"),
        (es, "general", "alquiler", "Alquiler oficina Valencia · segunda quincena", "EUR", "-9000"),
        (es, "general", "marketing", "Campañas digitales", "EUR", "-7400"),
        (es, "general", "marketing", "Eventos y contenidos", "EUR", "-5000"),
        (us, "general", "nomina", "Nómina agregada Estados Unidos · retribuciones", "USD", "-81000"),
        (us, "general", "nomina", "Nómina agregada Estados Unidos · cotizaciones", "USD", "-13000"),
        (us, "general", "alquiler", "Alquiler oficina Miami · primera quincena", "USD", "-7000"),
        (us, "general", "alquiler", "Alquiler oficina Miami · segunda quincena", "USD", "-7000"),
    ]
    return rows


def _write(path: Path, header: list[str], rows: list[list[str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def generate(root: Path, today: date) -> Path:
    month = closing_month(today)
    target = root / month
    target.mkdir(parents=True, exist_ok=True)
    _write(
        target / "ledger.csv",
        ["entry_id", "date", "country", "business_line", "category", "description", "currency", "amount", "source_ref"],
        [
            [f"L{i:04d}", f"{month}-{(i * 7) % 28 + 1:02d}", country, line, category, description, currency, amount,
             f"ERP-{month.replace('-', '')}-{i:04d}"]
            for i, (country, line, category, description, currency, amount) in enumerate(_ledger_rows(), 1)
        ],
    )
    _write(target / "budget.csv", ["month", "country", "business_line", "category", "currency", "amount"],
           [[month, *row] for row in BUDGET])
    _write(target / "operations.csv", ["month", "business_line", "metric", "value"],
           [[month, line, f"{metric}_{kind}", value]
            for line, metric, budget, actual in OPERATIONS
            for kind, value in (("presupuesto", budget), ("real", actual))])
    return target
