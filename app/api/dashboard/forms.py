"""Light HTMX Form models for repeated dashboard clusters (Bet 6)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class SuggestRunForm(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pie_year: str = ""
    pie_month: str = ""
    statement_id: str = ""


class SuggestPanelForm(BaseModel):
    model_config = ConfigDict(extra="forbid")

    batch_id: str = ""
    pie_year: str = ""
    pie_month: str = ""
    statement_id: str = ""
    vault_available: str = "0"


class SuggestAcceptForm(SuggestPanelForm):
    group_key: str = ""
    slug: str = ""


class SuggestRejectForm(SuggestPanelForm):
    group_key: str = ""
