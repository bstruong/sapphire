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
