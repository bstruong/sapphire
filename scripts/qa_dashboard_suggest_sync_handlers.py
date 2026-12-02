#!/usr/bin/env python3
"""QA: Bet 5 sync handlers on ledger suggest/label paths.

Run: uv run python scripts/qa_dashboard_suggest_sync_handlers.py
"""

from __future__ import annotations

import inspect
import sys

from fastapi.testclient import TestClient

from app.api.app import create_app
from app.api.dashboard import ledger as ledger_mod


def check(label: str, ok: bool) -> None:
    print(("[PASS]" if ok else "[FAIL]") + f" {label}")
    if not ok:
        raise SystemExit(1)


def main() -> None:
    print("QA: dashboard sync I/O (Bet 5 — suggest/label)\n" + "-" * 60)
    for name in (
        "post_ledger_suggest_run",
        "post_ledger_suggest_accept",
        "post_ledger_suggest_reject",
        "post_ledger_suggest_accept_all_rules",
        "post_ledger_suggest_reject_all_vault",
        "post_ledger_spend_label",
    ):
        check(
            f"1. {name} is sync",
            not inspect.iscoroutinefunction(getattr(ledger_mod, name)),
        )

    client = TestClient(create_app())
    res = client.post("/api/v1/dashboard/ledger/suggest/run")
    check("2. suggest/run without HX-Request fails loud (400)", res.status_code == 400)
    res2 = client.post(
        "/api/v1/dashboard/ledger/label",
        data={
            "transaction_id": "00000000-0000-0000-0000-000000000001",
            "statement_id": "00000000-0000-0000-0000-000000000002",
            "spend_category_slug": "groceries",
        },
    )
    check(
        "3. ledger/label without HX-Request fails loud (400)", res2.status_code == 400
    )

    print("-" * 60)
    print("All Bet 5 suggest/label sync checks passed.")
    sys.exit(0)


if __name__ == "__main__":
    main()
