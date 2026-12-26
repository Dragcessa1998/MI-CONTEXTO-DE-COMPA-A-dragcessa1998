"""Genera proveedores, histórico de precios y contratos PDF según el briefing de Nexova."""

from __future__ import annotations

import csv
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from data.pipelines.supplier_contracts.calc import money
from data.pipelines.supplier_contracts.pdf import write_pdf

ES, US = "España", "Estados Unidos"
SUPPLIERS = [
    ("NX-S01", "JobReach Pro", ES, "Plataforma de búsqueda de candidatos", "EUR"),
    ("NX-S02", "TalentPool Network", ES, "Plataforma de búsqueda de candidatos", "EUR"),
    ("NX-S03", "AssessPro", ES, "Evaluación psicométrica", "EUR"),
    ("NX-S04", "MindMetrics", ES, "Evaluación psicométrica", "EUR"),
    ("NX-S05", "VoxCloud Contact", US, "Telefonía para soporte", "USD"),
    ("NX-S06", "RingStack", US, "Telefonía para soporte", "USD"),
    ("NX-S07", "Espacios Turia", ES, "Salas de formación", "EUR"),
    ("NX-S08", "Miami Training Rooms", US, "Salas de formación", "USD"),
]
# proveedor: producto, unidad, precio base, volumen mensual, variación del último mes en %
PRICES = {
    "NX-S01": ("Licencia de reclutador", "licencia/mes", "650", 40, 8),
    "NX-S02": ("Licencia de reclutador", "licencia/mes", "610", 0, 0),
    "NX-S03": ("Evaluación psicométrica", "evaluación", "38", 300, 4),
    "NX-S04": ("Evaluación psicométrica", "evaluación", "35", 0, 0),
    "NX-S05": ("Puesto de agente", "puesto/mes", "95", 30, 6),
    "NX-S06": ("Puesto de agente", "puesto/mes", "89", 0, 0),
    "NX-S07": ("Sala de formación", "día", "420", 12, 2),
    "NX-S08": ("Training room", "día", "480", 4, 0),
}
# Variaciones de los 11 primeros meses de NX-S03 y NX-S07: siempre dentro de ±1 % mensual
# y con el precio base en el mes anterior a la carga.
_WOBBLE = [Decimal(x) for x in ("1.000", "1.005", "1.000", "0.995", "1.000", "1.005", "1.010", "1.005", "1.000", "0.995", "1.000")]


def months_until(last: date, count: int = 12) -> list[str]:
    index = last.year * 12 + last.month - 1
    return [f"{i // 12}-{i % 12 + 1:02d}" for i in range(index - count + 1, index + 1)]


def _contracts(today: date) -> dict[str, list[list[str]]]:
    def es(days: int) -> str:
        return (today + timedelta(days=days)).strftime("%d/%m/%Y")

    def en(days: int) -> str:
        day = today + timedelta(days=days)
        month = ("January", "February", "March", "April", "May", "June", "July", "August", "September",
                 "October", "November", "December")[day.month - 1]
        return f"{month} {day.day}, {day.year}"

    return {
        "CT-NX-01_NX-S01.pdf": [[
            "CONTRATO DE SERVICIOS CT-NX-01 entre Nexova y JobReach Pro (documento ficticio)",
            "Cláusula 1. Objeto. Licencias de reclutador de la plataforma de búsqueda de candidatos.",
            f"Cláusula 2. Vencimiento. El contrato vence el {es(80)}.",
            "Cláusula 3. Renovación y preaviso. El contrato se renueva automáticamente por 12 meses salvo aviso por escrito al menos 60 días antes del vencimiento.",
        ], [
            "Cláusula 4. Revisión de precio. El precio podrá revisarse una vez al año, con un incremento máximo del 3 %, comunicado con 60 días de antelación.",
            "Cláusula 5. Salida anticipada. El cliente podrá rescindir el contrato antes del vencimiento con una penalización de 3 meses de cuota.",
            "Cláusula 6. Valor anual estimado. EUR 312.000.",
            "Cláusula 7. Facturación y contacto. Pago en la cuenta ES91 2100 0418 4502 0005 1332. Contacto: Marta Ferrer Soler, marta.ferrer@jobreach.example, +34 612 345 678.",
        ]],
        "CT-NX-02_NX-S03.pdf": [[
            "CONTRATO DE SERVICIOS CT-NX-02 entre Nexova y AssessPro (documento ficticio)",
            "Cláusula 1. Objeto. Evaluaciones psicométricas en línea.",
            f"Cláusula 2. Vencimiento. El contrato vence el {es(240)}.",
            "Cláusula 3. Renovación y preaviso. La no renovación se comunicará al menos 30 días antes del vencimiento.",
        ], [
            "Cláusula 4. Revisión de precio. El precio podrá revisarse una vez al año, con un incremento máximo del 5 %.",
            "Cláusula 5. Valor anual estimado. EUR 136.800.",
            "Cláusula 6. Facturación y contacto. Pago en la cuenta ES79 2100 0813 6101 2345 6789. Contacto: Andreu Llopis Mira, andreu.llopis@assesspro.example, +34 623 456 789.",
        ]],
        "CT-NX-03_NX-S05.pdf": [[
            "SERVICE AGREEMENT CT-NX-03 between Nexova and VoxCloud Contact (fictitious document)",
            "Clause 1. Purpose. Cloud telephony seats for the support service.",
            f"Clause 2. Expiry. This agreement expires on {en(400)}.",
            "Clause 3. Renewal and notice. Non-renewal must be notified at least 90 days before the expiry date.",
        ], [
            "Clause 4. Price revision. Prices may be revised once a year in line with the United States Consumer Price Index, up to a maximum of 4%.",
            "Clause 5. Early termination. The customer may terminate early with a penalty of 50% of the remaining fees.",
            "Clause 6. Estimated annual value. USD 34,200.",
            "Clause 7. Billing and contact. Payment to account number 000123456789, routing number 021000021. Contact: Daniel Whitmore, daniel.whitmore@voxcloud.example, +1 305 555 0142.",
        ]],
        "CT-NX-04_NX-S07.pdf": [[
            "CONTRATO DE SERVICIOS CT-NX-04 entre Nexova y Espacios Turia (documento ficticio)",
            "Cláusula 1. Objeto. Alquiler de salas de formación en Valencia.",
            f"Cláusula 2. Vencimiento. El contrato vence el {es(25)}.",
            "Cláusula 3. Renovación y preaviso. La no renovación se comunicará al menos 15 días antes del vencimiento.",
        ], [
            "Cláusula 4. Revisión de precio. El precio permanecerá fijo durante toda la vigencia del contrato.",
            "Cláusula 5. Salida anticipada. El cliente podrá rescindir el contrato en cualquier momento sin penalización.",
            "Cláusula 6. Valor anual estimado. EUR 60.480.",
            "Cláusula 7. Facturación y contacto. Pago en la cuenta ES60 0049 1500 0512 3456 7892. Contacto: Neus Ribera Pons, neus.ribera@espaciosturia.example, +34 634 567 890.",
        ]],
    }


def _write(path: Path, header: list[str], rows: list[tuple]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def generate(root: Path, today: date) -> Path:
    (root / "contracts").mkdir(parents=True, exist_ok=True)
    _write(root / "suppliers.csv", ["supplier_id", "name", "country", "category", "currency"], SUPPLIERS)
    currency = {row[0]: row[4] for row in SUPPLIERS}
    rows = []
    for supplier, (product, unit, base, volume, change) in PRICES.items():
        for i, month in enumerate(months_until(today)):
            price = Decimal(base)
            if i == 11:
                price = money(price * (100 + change) / 100)
            elif supplier in {"NX-S03", "NX-S07"}:
                price = money(price * _WOBBLE[i])
            rows.append((supplier, product, unit, currency[supplier], month, f"{price:.2f}", volume))
    _write(root / "price_history.csv", ["supplier_id", "product", "unit", "currency", "month", "unit_price", "monthly_volume"], rows)
    for name, pages in _contracts(today).items():
        (root / "contracts" / name).write_bytes(write_pdf(pages))
    return root
