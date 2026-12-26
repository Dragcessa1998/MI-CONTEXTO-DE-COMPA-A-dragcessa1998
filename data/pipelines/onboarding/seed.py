"""Tres incorporaciones ficticias: Valencia, Miami y una bloqueada en confidencialidad con el plazo vencido."""

from __future__ import annotations

from datetime import date, timedelta

from data.pipelines.agent_ops import email_of
from data.pipelines.onboarding.agent import OnboardingAgent
from data.pipelines.onboarding.stages import HR_LEAD

HIRES = (
    ("Lucía Ferrando", "lucia.ferrando@nexova.example", "Consultor de selección", "Selección de Talento", "Valencia", "Javier Almeida"),
    ("Daniel Brooks", "daniel.brooks@nexova.example", "SDR", "Ventas", "Miami", "Marcos Ibáñez"),
    ("Nuria Campos", "nuria.campos@nexova.example", "Consultor de selección", "Selección de Talento", "Valencia", "Javier Almeida"),
)


def seed(agent: OnboardingAgent, today: date) -> dict[str, str]:
    ids = {}
    for name, email, position, department, office, manager in HIRES:
        blocked = name == "Nuria Campos"
        oid = agent.create(name=name, email=email, position=position, department=department, office=office, manager=manager,
                           start_date=today - timedelta(days=7 if blocked else 0))
        agent.advance(oid)
        if blocked:
            agent.decide(oid, email_of(HR_LEAD), "1:approval:0", "approve")
        ids[name] = oid
    return ids
