#!/usr/bin/env python3
"""QA: Bet 4.3a budget render extract. Run: uv run python scripts/qa_dashboard_budget_render.py"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    print("QA: budget render extract (Bet 4.3a)")
    bud = (ROOT / "app/api/dashboard/budget.py").read_text(encoding="utf-8")
    init = (ROOT / "app/api/dashboard/__init__.py").read_text(encoding="utf-8")
    assert "def _render_budget_html" in bud
    assert "def _render_budget_html" not in init
    assert "from app.api.dashboard.budget import _render_budget_html" in init
    from app.api.dashboard import _render_budget_html
    from app.api.dashboard.budget import _render_budget_html as src

    assert _render_budget_html is src
    print("[PASS] budget render extract OK")
    sys.exit(0)


if __name__ == "__main__":
    main()
