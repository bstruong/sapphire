"""Statements HTMX helpers (list rows). Renders/routes follow in later Bet 4.4 slices."""

from __future__ import annotations

from typing import Any

from app.db.connection import get_db_connection
from app.db.repository import list_recent_statements


def _statement_row_dict(account: Any, statement: Any, txn_count: int) -> dict[str, Any]:
    """Serialize one statement list row (no transaction bodies)."""
    return {
        "statement_id": str(statement.statement_id),
        "account_id": str(account.account_id),
        "institution": account.institution,
        "account_type": account.account_type.value,
        "account_mask": account.account_mask,
        "start_date": statement.statement_start_date.isoformat(),
        "end_date": statement.statement_end_date.isoformat(),
        "year": statement.statement_end_date.year,
        "transaction_count": txn_count,
    }


def _statement_rows(*, limit: int = 10) -> list[dict[str, Any]]:
    """Newest statements (header fields and row counts only, no transactions)."""
    with get_db_connection() as conn:
        recent = list_recent_statements(conn, limit=limit)
    return [
        _statement_row_dict(account, statement, txn_count)
        for account, statement, txn_count in recent
    ]


def _group_statements_by_year(
    rows: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Group statement rows into newest-first year buckets for the history UI."""
    by_year: dict[int, list[dict[str, Any]]] = {}
    for row in rows:
        by_year.setdefault(int(row["year"]), []).append(row)
    return [
        {"year": year, "count": len(by_year[year]), "statements": by_year[year]}
        for year in sorted(by_year.keys(), reverse=True)
    ]
