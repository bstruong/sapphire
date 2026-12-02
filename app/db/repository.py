"""Repository for append-only raw extraction and canonical persistence in PostgreSQL."""

from __future__ import annotations

import logging
from collections.abc import Sequence

import psycopg

from app.db.account_writes import get_or_create_account
from app.db.raw_persist import (  # noqa: F401 — Bet 8 re-exports
    persist_extraction_run,
    persist_raw_extraction,
    persist_raw_pages,
    persist_raw_payload,
    update_run_status,
)
from app.db.raw_reads import (  # noqa: F401 — Bet 8 re-exports
    get_canonical_ingest_by_sha256,
    get_extraction_run,
    get_raw_pages,
    get_raw_payload_by_sha256,
)
from app.db.statement_reads import (  # noqa: F401 — Bet 8 re-exports
    _load_statement_summary,
    _row_to_statement_tuple,
    get_canonical_statement,
    get_run_statements,
    get_statement_holdings,
    list_accounts_with_statements,
    list_recent_statements,
    list_statement_history,
    list_statement_years,
)
from app.models.canonical import (
    Account,
    BrokerageSummary,
    CanonicalStatement,
    CanonicalTransaction,
    CreditCardSummary,
    DepositorySummary,
    Holding,
)
from app.models.enums import (
    RunStatus,
)

logger = logging.getLogger(__name__)


# ── Raw Extraction Persistence (Append-Only) ──────────────────────────


def persist_canonical_statement(
    conn: psycopg.Connection,
    account: Account,
    statement: CanonicalStatement,
    summary: DepositorySummary | CreditCardSummary | BrokerageSummary,
    transactions: Sequence[CanonicalTransaction],
    holdings: Sequence[Holding] = (),
) -> None:
    """Atomically persist statement, domain sidecar, transactions, and holdings."""
    from app.db.statement_persist import (
        _insert_canonical_rows,
        _validate_canonical_persist,
    )

    _validate_canonical_persist(
        conn, account, statement, summary, transactions, holdings
    )

    # 4. Get or create canonical account entity
    persisted_account = get_or_create_account(conn, account)

    with conn.cursor() as cur:
        _insert_canonical_rows(
            cur,
            persisted_account.account_id,
            statement,
            summary,
            transactions,
            holdings,
        )

    # 8. Mark extraction run as canonically persisted
    update_run_status(conn, statement.run_id, RunStatus.CANONICAL_PERSISTED)
    logger.info(
        "Canonical statement persisted successfully",
        extra={"statement_id": str(statement.statement_id)},
    )


# ── Query Utilities ────────────────────────────────────────────────────
