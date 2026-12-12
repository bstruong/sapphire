#!/usr/bin/env python3
"""QA: Bet 4.2a overview helpers. Run: uv run python scripts/qa_dashboard_overview_helpers.py"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    print("QA: overview helpers (Bet 4.2a)")
    ov = (ROOT / "app/api/dashboard/overview.py").read_text(encoding="utf-8")
    init = (ROOT / "app/api/dashboard/__init__.py").read_text(encoding="utf-8")
    assert "def _overview_accounts" in ov and "def _sum_closing_for_liquidity" in ov
    assert "def _parse_pie_year_month" in ov
    assert "def _parse_pie_year_month" not in init
    assert "def _overview_accounts" not in init
    assert "from app.api.dashboard.overview import" in init
    from app.api.dashboard import _overview_accounts
    from app.api.dashboard.overview import _overview_accounts as src

    assert _overview_accounts is src
    print("[PASS] overview helpers extract OK")
    sys.exit(0)


if __name__ == "__main__":
    main()
