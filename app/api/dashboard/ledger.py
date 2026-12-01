"""Ledger HTMX helpers (block builders). Suggest/routes follow in later Bet 4.5 slices."""

from __future__ import annotations

from typing import Any

from app.presentation.liquidity import (
    liquidity_class_for_domain,
    liquidity_label,
)


def _ledger_block(
    account: Any,
    statement: Any,
    transactions: Any,
    holdings: Any,
    *,
    spend_labels: dict[Any, Any] | None = None,
    spend_categories: list[Any] | None = None,
) -> dict[str, Any]:
    """Build one ledger card dict, including liquid vs non-liquid label."""
    liq = liquidity_class_for_domain(account.account_domain)
    labels = spend_labels or {}
    return {
        "institution": account.institution,
        "account_type": account.account_type.value,
        "account_domain": account.account_domain.value,
        "liquidity_class": liq,
        "liquidity_label": liquidity_label(liq),
        "account_mask": account.account_mask,
        "statement_id": str(statement.statement_id),
        "start_date": statement.statement_start_date.isoformat(),
        "end_date": statement.statement_end_date.isoformat(),
        "opening_balance_cents": statement.opening_balance_cents,
        "closing_balance_cents": statement.closing_balance_cents,
        "net_change_cents": statement.net_change_cents,
        "spend_categories": [
            {"slug": cat.slug, "display_name": cat.display_name}
            for cat in (spend_categories or [])
        ],
        "transactions": [
            {
                "transaction_id": str(txn.transaction_id),
                "post_date": txn.post_date.isoformat(),
                "category": txn.transaction_category.value,
                "description": txn.description,
                "payee": txn.payee,
                "amount_cents": txn.amount_cents,
                "spend_category_slug": (
                    labels[txn.transaction_id].slug
                    if txn.transaction_id in labels
                    else ""
                ),
                "spend_category_display": (
                    labels[txn.transaction_id].display_name
                    if txn.transaction_id in labels
                    else "Uncategorized"
                ),
            }
            for txn in transactions
        ],
        "holdings": [
            {
                "symbol": holding.symbol,
                "description": holding.description,
                "quantity_nanos": holding.quantity_nanos,
                "market_value_cents": holding.market_value_cents,
            }
            for holding in holdings
        ],
    }
