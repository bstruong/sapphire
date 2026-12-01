#!/usr/bin/env python3
"""QA: Bet 4.4a statements helpers. Run: uv run python scripts/qa_dashboard_statements_helpers.py"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    print("QA: statements helpers (Bet 4.4a)")
    st = (ROOT / "app/api/dashboard/statements.py").read_text(encoding="utf-8")
    init = (ROOT / "app/api/dashboard/__init__.py").read_text(encoding="utf-8")
    assert "def _statement_row_dict" in st and "def _statement_rows" in st
    assert "def _group_statements_by_year" in st
    assert "def _statement_row_dict" not in init
    assert "def _statement_rows" not in init
    assert "def _group_statements_by_year" not in init
    assert "from app.api.dashboard.statements import" in init
    from app.api.dashboard import _statement_rows
    from app.api.dashboard.statements import _statement_rows as src

    assert _statement_rows is src
    print("[PASS] statements helpers extract OK")
    sys.exit(0)


if __name__ == "__main__":
    main()
