"""Etapas, plazos, aprobadores y accesos tal como los define el briefing de Nexova."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

HR_LEAD = "Patricia Solís"
HR_DEPARTMENT = "RR. HH."
DEPARTMENTS = ("Selección de Talento", "Ventas", "Soporte al Cliente", "Formación Corporativa", "Marketing", HR_DEPARTMENT, "Tecnología")
OFFICES = {"Valencia": ZoneInfo("Europe/Madrid"), "Miami": ZoneInfo("America/New_York")}
END_OF_DAY = time(18)

Kind = Literal["paperwork", "content", "close"]


@dataclass(frozen=True)
class Stage:
    number: int
    name: str
    kind: Kind
    day: int  # día hábil desde la fecha de inicio (el día 1 es el de inicio)
    document: str | None = None
    pass_mark: int = 80
    manager_approval: bool = False


STAGES = (
    Stage(1, "Bienvenida y trámites", "paperwork", 1),
    Stage(2, "Acuerdo de confidencialidad", "paperwork", 2),
    Stage(3, "La empresa", "content", 3, "empresa"),
    Stage(4, "Cómo operamos", "content", 4, "operaciones"),
    Stage(5, "Tu función", "content", 6, "funcion", manager_approval=True),
    Stage(6, "Cómo trabajamos", "content", 7, "herramientas"),
    Stage(7, "Lineamientos", "content", 7, "lineamientos", pass_mark=100),
    Stage(8, "Accesos y cierre", "close", 8),
)
BY_NUMBER = {stage.number: stage for stage in STAGES}

# Puestos con documento de función aprobado.
POSITIONS = {"Consultor de selección": "funcion-consultor-seleccion", "SDR": "funcion-sdr"}
POSITION_DEPARTMENT = {"Consultor de selección": "Selección de Talento", "SDR": "Ventas"}

SYSTEMS = {
    "Selección de Talento": ("ATS", "HubSpot"), "Ventas": ("HubSpot",), "Soporte al Cliente": ("helpdesk",),
    "Formación Corporativa": ("HubSpot",), "Marketing": ("HubSpot",), HR_DEPARTMENT: (), "Tecnología": ("helpdesk",),
}
ACCESS_REQUIRES = (2, 7)


class AccessDenied(Exception):
    def __init__(self, missing: list[str]) -> None:
        super().__init__("Falta completar: " + "; ".join(missing))
        self.missing = missing


def check_access(completed: list[int]) -> None:
    """Regla no negociable: sin confidencialidad firmada y lineamientos superados no hay accesos."""
    missing = [f"etapa {n}, {BY_NUMBER[n].name}" for n in ACCESS_REQUIRES if n not in completed]
    if missing:
        raise AccessDenied(missing)


def business_day(start: date, number: int) -> date:
    # ponytail: solo descuenta fines de semana; añadir festivos de cada oficina si hacen falta.
    day = start
    while day.weekday() >= 5:
        day += timedelta(days=1)
    for _ in range(number - 1):
        day += timedelta(days=1)
        while day.weekday() >= 5:
            day += timedelta(days=1)
    return day


def deadline(stage: Stage, start: date, office: str) -> datetime:
    return datetime.combine(business_day(start, stage.day), END_OF_DAY, OFFICES[office])
