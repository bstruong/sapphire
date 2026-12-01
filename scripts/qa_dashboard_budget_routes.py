#!/usr/bin/env python3
"""QA: Bet 4.3b/c budget surface routes. Run: uv run python scripts/qa_dashboard_budget_routes.py"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    print("QA: budget surface routes (Bet 4.3b/c)")
    bud = (ROOT / "app/api/dashboard/budget.py").read_text(encoding="utf-8")
    init = (ROOT / "app/api/dashboard/__init__.py").read_text(encoding="utf-8")
    assert "async def get_budget" in bud and "async def post_budget_envelope" in bud
    assert (
        "async def get_budget" not in init
        and "async def post_budget_envelope" not in init
    )
    assert "include_router(budget_router)" in init
    assert "async def post_budget_assign" in bud and "async def post_budget_assign" not in init
    from app.api.app import create_app

    app = create_app()
    assert app.url_path_for("get_budget") == "/api/v1/dashboard/budget"
    assert (
        app.url_path_for("post_budget_envelope") == "/api/v1/dashboard/budget/envelopes"
    )
    assert app.url_path_for("post_budget_assign") == "/api/v1/dashboard/budget/assign"
    print("[PASS] budget surface routes OK")
    sys.exit(0)


if __name__ == "__main__":
    main()
