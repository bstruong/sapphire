#!/usr/bin/env python3
"""QA: Bet 6 Form models (suggest + label/budget).

Run: uv run python scripts/qa_dashboard_suggest_forms.py
"""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.api.app import create_app
from app.api.dashboard.forms import BudgetAssignForm, SpendLabelForm, SuggestRunForm

ROOT = Path(__file__).resolve().parents[1]


def check(label: str, ok: bool) -> None:
    print(("[PASS]" if ok else "[FAIL]") + f" {label}")
    if not ok:
        raise SystemExit(1)


def main() -> None:
    print("QA: dashboard Form models (Bet 6)\n" + "-" * 60)
    ledger = (ROOT / "app/api/dashboard/ledger.py").read_text(encoding="utf-8")
    budget = (ROOT / "app/api/dashboard/budget.py").read_text(encoding="utf-8")
    check("1. forms.py exists", (ROOT / "app/api/dashboard/forms.py").is_file())
    check(
        "2. suggest + label + budget handlers wired",
        "Annotated[SuggestRunForm, Form()]" in ledger
        and "Annotated[SpendLabelForm, Form()]" in ledger
        and "Annotated[BudgetAssignForm, Form()]" in budget,
    )
    check("3. no app/schemas/", not (ROOT / "app/schemas").exists())
    try:
        SuggestRunForm.model_validate({"bogus": "1"})
        check("4. unknown fields fail loud", False)
    except ValidationError:
        check("4. unknown fields fail loud", True)
    try:
        SpendLabelForm.model_validate({"transaction_id": "a"})  # missing statement_id
        check("5. SpendLabelForm requires statement_id", False)
    except ValidationError:
        check("5. SpendLabelForm requires statement_id", True)
    check(
        "6. BudgetAssignForm keeps amount_usd string (cents via parser)",
        BudgetAssignForm(envelope_id="e", amount_usd="12.34").amount_usd == "12.34",
    )
    client = TestClient(create_app())
    res = client.post(
        "/api/v1/dashboard/ledger/suggest/accept",
        data={"batch_id": "bad", "group_key": "g", "slug": "s"},
        headers={"HX-Request": "true"},
    )
    check("7. bad suggest batch_id → 400", res.status_code == 400)
    print("-" * 60 + "\nAll Bet 6 Form model checks passed.")
    sys.exit(0)


if __name__ == "__main__":
    main()
