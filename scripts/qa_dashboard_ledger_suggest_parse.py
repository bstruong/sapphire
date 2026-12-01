#!/usr/bin/env python3
"""QA: Bet 4.5 suggest parse helpers. Run: uv run python scripts/qa_dashboard_ledger_suggest_parse.py"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    print("QA: ledger suggest parse helpers (Bet 4.5)")
    led = (ROOT / "app/api/dashboard/ledger.py").read_text(encoding="utf-8")
    init = (ROOT / "app/api/dashboard/__init__.py").read_text(encoding="utf-8")
    for name in (
        "_parse_pie_form_year_month",
        "_parse_optional_statement_id",
        "_optional_pie_year_month",
    ):
        assert f"def {name}(" in led
        assert f"def {name}(" not in init
    from app.api.dashboard import _parse_optional_statement_id
    from app.api.dashboard.ledger import _parse_optional_statement_id as src

    assert _parse_optional_statement_id is src
    print("[PASS] ledger suggest parse helpers OK")
    sys.exit(0)


if __name__ == "__main__":
    main()
