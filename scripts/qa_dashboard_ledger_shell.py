#!/usr/bin/env python3
"""QA: Bet 4.5a ledger module shell. Run: uv run python scripts/qa_dashboard_ledger_shell.py"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    print("QA: ledger module shell (Bet 4.5a)")
    led = (ROOT / "app/api/dashboard/ledger.py").read_text(encoding="utf-8")
    assert "def _ledger_block(" in led
    from app.api.dashboard.ledger import _ledger_block

    assert callable(_ledger_block)
    print("[PASS] ledger module shell OK")
    sys.exit(0)


if __name__ == "__main__":
    main()
