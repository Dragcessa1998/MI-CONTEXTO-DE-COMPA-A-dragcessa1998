"""Resultados del modelo de previsión de ventas para el backoffice."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends

from auth_models import UserRole
from security import require_roles

EVAL_DIR = Path(__file__).resolve().parents[3] / "data" / "eval"

router = APIRouter(
    prefix="/api/sales-forecast",
    tags=["sales-forecast"],
    dependencies=[Depends(require_roles(UserRole.MANAGER, UserRole.ADMIN))],
)


@router.get("")
def read_forecast() -> dict[str, Any]:
    """Métricas y predicciones del periodo de prueba, tal como las generó el entrenamiento."""
    metrics = json.loads((EVAL_DIR / "sales_forecast_metrics.json").read_text(encoding="utf-8"))
    with (EVAL_DIR / "sales_forecast_predictions.csv").open(encoding="utf-8", newline="") as source:
        predictions = [
            {"month": row["month"], **{key: float(value) for key, value in row.items() if key != "month"}}
            for row in csv.DictReader(source)
        ]
    keys = ("rmse_usd", "rmse_percent_of_mean_revenue", "k2_score", "prediction_band_coverage_percent", "test_period")
    return {"metrics": {key: metrics[key] for key in keys}, "predictions": predictions}
