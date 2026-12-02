"""Bet 6: label/budget HTMX Form models."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.api.dashboard.forms import BudgetAssignForm, BudgetEnvelopeForm, SpendLabelForm


def test_spend_label_form_requires_ids() -> None:
    with pytest.raises(ValidationError):
        SpendLabelForm.model_validate({"transaction_id": "t"})
    form = SpendLabelForm(transaction_id="t", statement_id="s")
    assert form.spend_category_slug == ""


def test_budget_forms_forbid_extra_and_keep_usd_string() -> None:
    env = BudgetEnvelopeForm(name="Rent")
    assert env.name == "Rent"
    assign = BudgetAssignForm(envelope_id="e", amount_usd="50.00")
    assert assign.amount_usd == "50.00"
    with pytest.raises(ValidationError):
        BudgetAssignForm.model_validate(
            {"envelope_id": "e", "amount_usd": "1", "extra": "x"}
        )
