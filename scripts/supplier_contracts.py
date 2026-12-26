"""Proveedores y contratos desde la terminal.

  python scripts/supplier_contracts.py --seed               # datos de ejemplo con fechas relativas a hoy
  python scripts/supplier_contracts.py --alerts             # lo que ejecuta el cron cada día
  python scripts/supplier_contracts.py --ask "¿JobReach Pro puede subirnos un 8%?"
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "services" / "api")]

from data.pipelines.supplier_contracts.seed import generate  # noqa: E402
from routes.supplier_contracts import DATA_DIR, get_desk, today  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--seed", action="store_true")
    group.add_argument("--alerts", action="store_true")
    group.add_argument("--ask")
    args = parser.parse_args()
    if args.seed:
        print(generate(DATA_DIR, today()))
    elif args.alerts:
        for alert in get_desk().check_alerts():
            print(f"[{'nuevo' if alert['new'] == 'true' else 'ya enviado'}] {alert['subject']}")
    else:
        print(get_desk().ask(args.ask)["text"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
