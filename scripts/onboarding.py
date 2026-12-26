"""Onboarding desde la terminal.

  python scripts/onboarding.py --seed       # tres incorporaciones de prueba
  python scripts/onboarding.py --follow-up  # recordatorios y escalados (cron)
  python scripts/onboarding.py --graph      # diagrama Mermaid del grafo real
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "services" / "api")]

from data.pipelines.onboarding.seed import seed  # noqa: E402
from routes.onboarding import get_agent  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group(required=True)
    for flag in ("--seed", "--follow-up", "--graph"):
        group.add_argument(flag, action="store_true")
    args = parser.parse_args()
    agent = get_agent()
    if args.seed:
        for name, oid in seed(agent, date.today()).items():
            print(name, oid)
    elif args.follow_up:
        print(f"{agent.follow_up()} avisos nuevos")
    else:
        print(agent.graph.get_graph().draw_mermaid())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
