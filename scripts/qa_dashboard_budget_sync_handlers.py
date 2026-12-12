#!/usr/bin/env python3
"""QA: Bet 5 sync handlers on budget paths.

Run: uv run python scripts/qa_dashboard_budget_sync_handlers.py
"""

from __future__ import annotations

import inspect
import sys

from fastapi.testclient import TestClient

from app.api.app import create_app
from app.api.dashboard import budget as budget_mod


def check(label: str, ok: bool) -> None:
    print(("[PASS]" if ok else "[FAIL]") + f" {label}")
    if not ok:
        raise SystemExit(1)


def main() -> None:
    print("QA: dashboard sync I/O (Bet 5 — budget)\n" + "-" * 60)
    for name in ("get_budget", "post_budget_envelope", "post_budget_assign"):
        check(
            f"1. {name} is sync",
            not inspect.iscoroutinefunction(getattr(budget_mod, name)),
        )
    client = TestClient(create_app())
    res = client.get("/api/v1/dashboard/budget")
    check("2. /budget without HX-Request fails loud (400)", res.status_code == 400)
    res2 = client.post(
        "/api/v1/dashboard/budget/assign",
        data={
            "envelope_id": "00000000-0000-0000-0000-000000000001",
            "amount_usd": "10",
        },
    )
    check(
        "3. /budget/assign without HX-Request fails loud (400)", res2.status_code == 400
    )
    print("-" * 60)
    print("All Bet 5 budget sync checks passed.")
    sys.exit(0)


if __name__ == "__main__":
    main()
