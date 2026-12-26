"""Crea las cuentas de demostración del briefing con rol de gestor.

  DEMO_PASSWORD='...' python scripts/seed_demo_users.py

Es idempotente: no cambia la contraseña de una cuenta que ya existe. No funciona con APP_ENV=production.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "services" / "api")]

from auth_models import UserCreate, UserRole, UserUpdate  # noqa: E402
from auth_service import create_user, get_user_by_email, update_user  # noqa: E402
from data.pipelines.agent_ops import PEOPLE  # noqa: E402


def seed_demo_users(password: str) -> list[str]:
    if os.getenv("APP_ENV") == "production":
        raise RuntimeError("Las cuentas de demostración no se crean en producción")
    created = []
    for email, person in PEOPLE.items():
        if get_user_by_email(email) is None:
            user, _ = create_user(UserCreate(email=email, password=password, name=person["name"]))
            update_user(user.id, UserUpdate(role=UserRole.MANAGER))
            created.append(email)
    return created


if __name__ == "__main__":
    if not os.getenv("DEMO_PASSWORD"):
        raise SystemExit("Define DEMO_PASSWORD (8 caracteres o más) antes de crear las cuentas.")
    print("\n".join(seed_demo_users(os.environ["DEMO_PASSWORD"])) or "Las cuentas ya existían.")
