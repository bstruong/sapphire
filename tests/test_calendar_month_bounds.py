"""Unit tests for shared ``calendar_month_bounds`` (Bet 3.2)."""

from __future__ import annotations

from datetime import date

import pytest

from app.db.dates import calendar_month_bounds
from app.db.history import _month_bounds as history_month_bounds
from app.models.exceptions import TokenError
from app.spend.suggest import _month_bounds as suggest_month_bounds


def test_calendar_month_bounds_mid_year() -> None:
    assert calendar_month_bounds(2026, 10) == (
        date(2026, 10, 1),
        date(2026, 11, 1),
    )


def test_calendar_month_bounds_december_rolls_year() -> None:
    assert calendar_month_bounds(2026, 12) == (
        date(2026, 12, 1),
        date(2027, 1, 1),
    )


def test_history_and_suggest_share_calendar_math() -> None:
    assert history_month_bounds(2026, 1) == calendar_month_bounds(2026, 1)
    assert suggest_month_bounds(2026, 1) == calendar_month_bounds(2026, 1)


def test_history_invalid_month_raises_value_error() -> None:
    with pytest.raises(ValueError, match="month"):
        history_month_bounds(2026, 13)


def test_suggest_invalid_month_raises_token_error() -> None:
    with pytest.raises(TokenError, match="pie_month"):
        suggest_month_bounds(2026, 13)
