#!/usr/bin/env python3
"""QA: Bet 7 underscore-prefixed include partials.

Run: uv run python scripts/qa_dashboard_partial_underscore.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TPL = ROOT / "app" / "templates"


def check(label: str, ok: bool) -> None:
    print(("[PASS]" if ok else "[FAIL]") + f" {label}")
    if not ok:
        raise SystemExit(1)


def main() -> None:
    print("QA: dashboard _ partial naming (Bet 7)\n" + "-" * 60)
    check(
        "1. _overview_history.html exists", (TPL / "_overview_history.html").is_file()
    )
    check(
        "2. _ledger_suggest_panel.html exists",
        (TPL / "_ledger_suggest_panel.html").is_file(),
    )
    check(
        "3. old unprefixed partial filenames removed",
        not (TPL / "overview_history.html").exists()
        and not (TPL / "ledger_suggest_panel.html").exists(),
    )
    overview = (TPL / "account_overview.html").read_text(encoding="utf-8")
    batch = (TPL / "upload_batch_result.html").read_text(encoding="utf-8")
    ledger = (TPL / "ledger_result.html").read_text(encoding="utf-8")
    py = (ROOT / "app/api/dashboard/ledger.py").read_text(encoding="utf-8")
    check(
        "4. includes and get_template use _ names",
        '{% include "_overview_history.html" %}' in overview
        and '{% include "_overview_history.html" %}' in batch
        and '{% include "_ledger_suggest_panel.html" %}' in ledger
        and "_ledger_suggest_panel.html" in py,
    )
    check(
        "5. shells unchanged (dashboard.html / account_overview.html present)",
        (TPL / "dashboard.html").is_file()
        and (TPL / "account_overview.html").is_file(),
    )
    from fastapi.testclient import TestClient

    from app.api.app import create_app

    res = TestClient(create_app()).get("/api/v1/dashboard/overview")
    check("6. overview without HX-Request fails loud (400)", res.status_code == 400)
    print("-" * 60 + "\nAll Bet 7 partial naming checks passed.")
    sys.exit(0)


if __name__ == "__main__":
    main()
