#!/usr/bin/env python3
"""QA: Bet 4.2 overview route. Run: uv run python scripts/qa_dashboard_overview_route.py"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    print("QA: overview sub-router (Bet 4.2)")
    ov = (ROOT / "app/api/dashboard/overview.py").read_text(encoding="utf-8")
    init = (ROOT / "app/api/dashboard/__init__.py").read_text(encoding="utf-8")
    assert "def get_account_overview" in ov
    assert "def get_account_overview" not in init
    assert "include_router(overview_router)" in init
    assert "def _render_overview_html" in ov
    assert "def _overview_history_context" in ov
    from app.api.app import create_app

    app = create_app()
    assert app.url_path_for("get_account_overview") == "/api/v1/dashboard/overview"
    assert app.url_path_for("serve_dashboard") == "/dashboard"
    print("[PASS] overview sub-router OK")
    sys.exit(0)


if __name__ == "__main__":
    main()
