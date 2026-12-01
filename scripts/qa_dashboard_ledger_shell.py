#!/usr/bin/env python3
"""QA: Bet 4.5a/b ledger _ledger_block. Run: uv run python scripts/qa_dashboard_ledger_shell.py"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    print("QA: ledger _ledger_block extract (Bet 4.5)")
    led = (ROOT / "app/api/dashboard/ledger.py").read_text(encoding="utf-8")
    init = (ROOT / "app/api/dashboard/__init__.py").read_text(encoding="utf-8")
    assert "def _ledger_block(" in led
    assert "def _ledger_block(" not in init
    assert "from app.api.dashboard.ledger import _ledger_block" in init
    from app.api.dashboard import _ledger_block
    from app.api.dashboard.ledger import _ledger_block as src

    assert _ledger_block is src
    print("[PASS] ledger _ledger_block extract OK")
    sys.exit(0)


if __name__ == "__main__":
    main()
