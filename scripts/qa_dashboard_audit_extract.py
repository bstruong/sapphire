#!/usr/bin/env python3
"""QA: Bet 4.7 audit/status extract + thin aggregate.

Run: uv run python scripts/qa_dashboard_audit_extract.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def check(label: str, ok: bool) -> None:
    print(("[PASS]" if ok else "[FAIL]") + f" {label}")
    if not ok:
        raise SystemExit(1)


def main() -> None:
    print("QA: dashboard audit extract (Bet 4.7)\n" + "-" * 60)
    pkg = ROOT / "app" / "api" / "dashboard"
    init = (pkg / "__init__.py").read_text(encoding="utf-8")
    audit = (pkg / "audit.py").read_text(encoding="utf-8")

    check(
        "1. no legacy app/api/dashboard.py monolith file",
        not (ROOT / "app/api/dashboard.py").exists(),
    )
    owns = (
        '"/status"' in audit
        and "/frontier-audit" in audit
        and "/analyze" in audit
        and "def get_status" in audit
        and "def frontier_audit" in audit
        and "def analyze_question" in audit
    )
    check("2. audit.py owns status + frontier-audit + analyze", owns)
    thin = (
        "include_router(audit_router)" in init
        and "/frontier-audit" not in init
        and "/analyze" not in init
        and '"/status"' not in init
        and "def serve_dashboard" in init
    )
    check("3. __init__.py is thin aggregate (no leftover surface routes)", thin)

    from fastapi.testclient import TestClient

    from app.api.app import create_app

    app = create_app()
    check(
        "4. URLs unchanged for status / frontier-audit / analyze / dashboard",
        app.url_path_for("get_status") == "/api/v1/dashboard/status"
        and app.url_path_for("frontier_audit") == "/api/v1/dashboard/frontier-audit"
        and app.url_path_for("analyze_question") == "/api/v1/dashboard/analyze"
        and app.url_path_for("serve_dashboard") == "/dashboard",
    )

    client = TestClient(create_app())
    res = client.post("/api/v1/dashboard/frontier-audit", data={"group_by": "month"})
    check(
        "5. frontier-audit without HX-Request fails loud (400)", res.status_code == 400
    )

    fake = {
        "group_by_column": "transaction_category",
        "totals": {
            "total_transactions": 2,
            "total_deposits_cents": 150000,
            "total_purchases_cents": 0,
            "total_withdrawals_cents": 4000,
        },
        "per_group": [],
    }
    with patch("app.api.dashboard.audit.get_financial_summary", return_value=fake):
        res_ok = client.post(
            "/api/v1/dashboard/frontier-audit",
            data={"group_by": "transaction_category"},
            headers={"HX-Request": "true"},
        )
    check(
        "6. frontier-audit HTMX happy path returns HTML fragment",
        res_ok.status_code == 200
        and "text/html" in res_ok.headers.get("content-type", "")
        and "$1,500.00" in res_ok.text,
    )

    print("-" * 60 + "\n[PASS] dashboard audit extract OK")
    sys.exit(0)


if __name__ == "__main__":
    main()
