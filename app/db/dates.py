"""Calendar helpers shared by history and spend (no monetary math)."""

from __future__ import annotations

from datetime import date


def calendar_month_bounds(year: int, month: int) -> tuple[date, date]:
    """Return half-open ``[start, end)`` dates for one calendar month.

    Caller validates ``year`` / ``month``. December rolls ``end`` into January
    of the next year.
    """
    start = date(year, month, 1)
    if month == 12:
        end = date(year + 1, 1, 1)
    else:
        end = date(year, month + 1, 1)
    return start, end
