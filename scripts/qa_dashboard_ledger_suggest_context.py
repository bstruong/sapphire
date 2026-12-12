#!/usr/bin/env python3
"""QA: Bet 4.5 suggest idle context. Run: uv run python scripts/qa_dashboard_ledger_suggest_context.py"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    print("QA: ledger suggest idle context (Bet 4.5)")
    led = (ROOT / "app/api/dashboard/ledger.py").read_text(encoding="utf-8")
    init = (ROOT / "app/api/dashboard/__init__.py").read_text(encoding="utf-8")
    assert "def _default_suggest_year_month(" in led
    assert "def _suggest_context_idle(" in led
    assert "def _suggest_context_from_batch(" in led
    assert "def _default_suggest_year_month(" not in init
    assert "def _suggest_context_idle(" not in init
    assert "def _suggest_context_from_batch(" not in init
    from app.api.dashboard import _suggest_context_idle
    from app.api.dashboard.ledger import _suggest_context_idle as src

    assert _suggest_context_idle is src
    print("[PASS] ledger suggest idle context OK")
    sys.exit(0)


if __name__ == "__main__":
    main()
