#!/usr/bin/env python3
"""QA: Bet 4.5 ledger render helpers. Run: uv run python scripts/qa_dashboard_ledger_render.py"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    print("QA: ledger render helpers (Bet 4.5)")
    led = (ROOT / "app/api/dashboard/ledger.py").read_text(encoding="utf-8")
    init = (ROOT / "app/api/dashboard/__init__.py").read_text(encoding="utf-8")
    assert "def _render_suggest_panel(" in led
    assert "def _render_ledger_html(" in led
    assert "def _render_suggest_panel(" not in init
    assert "def _render_ledger_html(" not in init
    from app.api.dashboard import _render_ledger_html
    from app.api.dashboard.ledger import _render_ledger_html as src

    assert _render_ledger_html is src
    print("[PASS] ledger render helpers OK")
    sys.exit(0)


if __name__ == "__main__":
    main()
