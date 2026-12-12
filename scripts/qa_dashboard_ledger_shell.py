#!/usr/bin/env python3
"""QA: Bet 4.5 ledger block helpers. Run: uv run python scripts/qa_dashboard_ledger_shell.py"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    print("QA: ledger block helpers (Bet 4.5)")
    led = (ROOT / "app/api/dashboard/ledger.py").read_text(encoding="utf-8")
    init = (ROOT / "app/api/dashboard/__init__.py").read_text(encoding="utf-8")
    assert "def _ledger_block(" in led
    assert "def _ledger_blocks_for_run(" in led
    assert "def _ledger_blocks_recent(" in led
    assert "def _ledger_block(" not in init
    assert "def _ledger_blocks_for_run(" not in init
    assert "def _ledger_blocks_recent(" not in init
    from app.api.dashboard import _ledger_blocks_recent
    from app.api.dashboard.ledger import _ledger_blocks_recent as src

    assert _ledger_blocks_recent is src
    print("[PASS] ledger block helpers OK")
    sys.exit(0)


if __name__ == "__main__":
    main()
