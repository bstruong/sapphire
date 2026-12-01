#!/usr/bin/env python3
"""QA: Bet 4.4c statements render wire. Run: uv run python scripts/qa_dashboard_statements_render.py"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    print("QA: statements render wire (Bet 4.4c)")
    st = (ROOT / "app/api/dashboard/statements.py").read_text(encoding="utf-8")
    init = (ROOT / "app/api/dashboard/__init__.py").read_text(encoding="utf-8")
    assert "def _render_statements_html" in st
    assert "def _render_statement_history_html" in st
    assert "def _render_statements_html" not in init
    assert "def _render_statement_history_html" not in init
    assert "_render_statements_html" in init
    from app.api.dashboard import _render_statements_html
    from app.api.dashboard.statements import _render_statements_html as src

    assert _render_statements_html is src
    print("[PASS] statements render wire OK")
    sys.exit(0)


if __name__ == "__main__":
    main()
