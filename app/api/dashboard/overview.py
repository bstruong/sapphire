"""Overview HTMX helpers (accounts + liquidity sums). History/route follow later."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from app.db.connection import get_db_connection
from app.db.repository import list_recent_statements
from app.models.exceptions import TokenError
from app.presentation.liquidity import liquidity_class_for_domain, liquidity_label


def _overview_accounts(*, limit: int = 50) -> list[dict[str, Any]]:
    """Latest statement per account for the overview table (no txn rows)."""
    rows: list[dict[str, Any]] = []
    seen_accounts: set[UUID] = set()
    with get_db_connection() as conn:
        recent = list_recent_statements(conn, limit=limit)
        for account, statement, _txn_count in recent:
            if account.account_id in seen_accounts:
                continue
            seen_accounts.add(account.account_id)
            liq = liquidity_class_for_domain(account.account_domain)
            rows.append(
                {
                    "statement_id": str(statement.statement_id),
                    "institution": account.institution,
                    "account_type": account.account_type.value,
                    "account_domain": account.account_domain.value,
                    "liquidity_class": liq,
                    "liquidity_label": liquidity_label(liq),
                    "account_mask": account.account_mask,
                    "start_date": statement.statement_start_date.isoformat(),
                    "end_date": statement.statement_end_date.isoformat(),
                    "opening_balance_cents": statement.opening_balance_cents,
                    "closing_balance_cents": statement.closing_balance_cents,
                    "net_change_cents": statement.net_change_cents,
                }
            )
    return rows


def _sum_closing_for_liquidity(
    accounts: list[dict[str, Any]], liquidity_class: str
) -> int:
    """Sum closing balances for one liquidity bucket (integer cents only)."""
    total = 0
    for row in accounts:
        if row["liquidity_class"] != liquidity_class:
            continue
        closing = row["closing_balance_cents"]
        if not isinstance(closing, int):
            raise TokenError(
                f"closing_balance_cents must be int, got {type(closing).__name__}"
            )
        total += closing
    return total


def _parse_pie_year_month(
    *,
    year: int | None,
    month: int | None,
    available: list[str],
) -> tuple[int, int] | None:
    """Resolve pie calendar month; default to latest available spend month."""
    if year is not None or month is not None:
        if year is None or month is None:
            raise TokenError("PIE_MONTH_INCOMPLETE: year and month are both required")
        if type(year) is not int or type(month) is not int:
            raise TokenError("PIE_MONTH_INVALID: year and month must be int")
        if month < 1 or month > 12:
            raise TokenError("PIE_MONTH_INVALID: month must be 1..12")
        return year, month
    if not available:
        return None
    latest = available[-1]
    y_str, m_str = latest.split("-", 1)
    return int(y_str), int(m_str)
