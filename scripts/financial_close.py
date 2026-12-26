"""Punto de entrada del cron del cierre financiero.

  python scripts/financial_close.py                 # solo actúa desde el tercer día hábil, 06:00 en Valencia
  python scripts/financial_close.py --month 2026-11 # fuerza un mes (demo)
  python scripts/financial_close.py --seed          # genera los CSV de ejemplo del último mes completo
"""

from __future__ import annotations

import argparse
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "services" / "api")]

from data.pipelines.financial_close.calc import VALENCIA, close_is_due, closing_month  # noqa: E402
from data.pipelines.financial_close.seed import generate  # noqa: E402
from routes.financial_close import DATA_DIR, get_close  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--month")
    parser.add_argument("--seed", action="store_true")
    args = parser.parse_args()
    now = datetime.now(UTC)
    today = now.astimezone(VALENCIA).date()
    if args.seed:
        print(generate(DATA_DIR, today))
        return 0
    if not args.month and not close_is_due(now):
        print("Todavía no es el tercer día hábil a las 06:00 (hora de Valencia).")
        return 0
    try:
        result = get_close().run(args.month or closing_month(today))
    except KeyError as exc:
        print(exc.args[0], file=sys.stderr)
        return 1
    print(f"{result['run_id']}: {result['status']} (versión {result['version']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
