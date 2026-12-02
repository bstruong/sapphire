"""Bet 6: suggest HTMX Form models — fail-loud contracts."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.api.dashboard.forms import (
    SuggestAcceptForm,
    SuggestPanelForm,
    SuggestRejectForm,
    SuggestRunForm,
)


def test_suggest_run_form_defaults_and_forbids_extra() -> None:
    form = SuggestRunForm()
    assert form.pie_year == "" and form.statement_id == ""
    with pytest.raises(ValidationError):
        SuggestRunForm.model_validate({"pie_year": "2024", "bogus": "1"})


def test_suggest_accept_reject_panel_forbid_extra() -> None:
    form = SuggestAcceptForm(batch_id="b", group_key="g", slug="groceries")
    assert form.slug == "groceries" and form.vault_available == "0"
    with pytest.raises(ValidationError):
        SuggestRejectForm.model_validate({"batch_id": "x", "unknown": "nope"})
    with pytest.raises(ValidationError):
        SuggestPanelForm.model_validate({"batch_id": "x", "extra": "1"})
