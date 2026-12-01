#!/usr/bin/env python3
"""QA: Bet 4.4d statements/audit routes. Run: uv run python scripts/qa_dashboard_statements_routes.py"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    print("QA: statements/audit sub-router (Bet 4.4d)")
    st = (ROOT / "app/api/dashboard/statements.py").read_text(encoding="utf-8")
    init = (ROOT / "app/api/dashboard/__init__.py").read_text(encoding="utf-8")
    assert "async def get_statements" in st and "async def get_audit" in st
    assert "async def get_statement_history" in st
    assert "async def get_statements" not in init and "async def get_audit" not in init
    assert "async def get_statement_history" not in init
    assert "include_router(statements_router)" in init
    from app.api.app import create_app

    app = create_app()
    assert app.url_path_for("get_statements") == "/api/v1/dashboard/statements"
    assert app.url_path_for("get_audit") == "/api/v1/dashboard/audit"
    assert (
        app.url_path_for("get_statement_history")
        == "/api/v1/dashboard/statements/history"
    )
    print("[PASS] statements/audit sub-router OK")
    sys.exit(0)


if __name__ == "__main__":
    main()
