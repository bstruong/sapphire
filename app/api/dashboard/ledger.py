"""Ledger HTMX helpers (block builders). Suggest/routes follow in later Bet 4.5 slices."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from app.db.connection import get_db_connection
from app.db.repository import (
    get_canonical_statement,
    get_run_statements,
    get_statement_holdings,
    list_recent_statements,
)
from app.models.exceptions import TokenError
from app.presentation.liquidity import (
    liquidity_class_for_domain,
    liquidity_label,
)
from app.spend.categories import (
    get_labels_by_transaction_ids,
    list_spend_categories,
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


def _ledger_blocks_for_run(run_id: UUID) -> list[dict[str, Any]]:
    """Build templated ledger dicts for every statement on a run."""
    blocks: list[dict[str, Any]] = []
    with get_db_connection() as conn:
        categories = list_spend_categories(conn)
        for account, statement, _txn_count in get_run_statements(conn, run_id):
            loaded = get_canonical_statement(conn, statement.statement_id)
            if loaded is None:
                continue
            _stmt, _summary, transactions = loaded
            holdings = get_statement_holdings(conn, statement.statement_id)
            labels = get_labels_by_transaction_ids(
                conn, [txn.transaction_id for txn in transactions]
            )
            blocks.append(
                _ledger_block(
                    account,
                    statement,
                    transactions,
                    holdings,
                    spend_labels=labels,
                    spend_categories=categories,
                )
            )
    return blocks


def _ledger_blocks_recent(*, limit: int = 5) -> list[dict[str, Any]]:
    """Build templated ledger dicts for the newest statements."""
    blocks: list[dict[str, Any]] = []
    with get_db_connection() as conn:
        categories = list_spend_categories(conn)
        recent = list_recent_statements(conn, limit=limit)
        for account, statement, _txn_count in recent:
            loaded = get_canonical_statement(conn, statement.statement_id)
            if loaded is None:
                continue
            _stmt, _summary, transactions = loaded
            holdings = get_statement_holdings(conn, statement.statement_id)
            labels = get_labels_by_transaction_ids(
                conn, [txn.transaction_id for txn in transactions]
            )
            blocks.append(
                _ledger_block(
                    account,
                    statement,
                    transactions,
                    holdings,
                    spend_labels=labels,
                    spend_categories=categories,
                )
            )
    return blocks


def _parse_pie_form_year_month(pie_year: str, pie_month: str) -> tuple[int, int]:
    try:
        year = int(str(pie_year).strip())
        month = int(str(pie_month).strip())
    except (TypeError, ValueError) as exc:
        raise TokenError("PIE_MONTH_INVALID: pie_year/pie_month must be ints") from exc
    if year < 1970 or year > 2100 or month < 1 or month > 12:
        raise TokenError("PIE_MONTH_INVALID: out of range")
    return year, month


def _parse_optional_statement_id(raw: str) -> UUID | None:
    stripped = str(raw or "").strip()
    if not stripped:
        return None
    try:
        return UUID(stripped)
    except ValueError as exc:
        raise TokenError(f"Invalid statement_id: {stripped}") from exc


def _optional_pie_year_month(
    pie_year: str, pie_month: str
) -> tuple[int | None, int | None]:
    """Parse month fields when present; empty pair is allowed for statement scope."""
    y_raw = str(pie_year or "").strip()
    m_raw = str(pie_month or "").strip()
    if not y_raw and not m_raw:
        return None, None
    return _parse_pie_form_year_month(y_raw, m_raw)
