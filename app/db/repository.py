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
    from app.db.statement_persist import _validate_canonical_persist

    _validate_canonical_persist(
        conn, account, statement, summary, transactions, holdings
    )

    # 4. Get or create canonical account entity
    persisted_account = get_or_create_account(conn, account)

    # 5. Insert statement
    statement_query = """
    INSERT INTO statements (
        statement_id, account_id, run_id, raw_payload_id,
        statement_start_date, statement_end_date,
        opening_balance_cents, closing_balance_cents, net_change_cents
    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s);
    """
    with conn.cursor() as cur:
        cur.execute(
            statement_query,
            (
                str(statement.statement_id),
                str(persisted_account.account_id),
                str(statement.run_id),
                str(statement.raw_payload_id),
                statement.statement_start_date,
                statement.statement_end_date,
                statement.opening_balance_cents,
                statement.closing_balance_cents,
                statement.net_change_cents,
            ),
        )

        # 6. Insert sidecar
        if isinstance(summary, DepositorySummary):
            cur.execute(
                """
                INSERT INTO statement_depository_summaries (
                    statement_id, deposits_cents, withdrawals_cents, interest_paid_cents, fees_cents
                ) VALUES (%s, %s, %s, %s, %s);
                """,
                (
                    str(summary.statement_id),
                    summary.deposits_cents,
                    summary.withdrawals_cents,
                    summary.interest_paid_cents,
                    summary.fees_cents,
                ),
            )
        elif isinstance(summary, CreditCardSummary):
            cur.execute(
                """
                INSERT INTO statement_credit_summaries (
                    statement_id, previous_balance_cents, payments_credits_cents,
                    purchases_cents, cash_advances_cents, balance_transfers_cents,
                    fees_charged_cents, interest_charged_cents, new_balance_cents,
                    minimum_payment_due_cents, payment_due_date
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
                """,
                (
                    str(summary.statement_id),
                    summary.previous_balance_cents,
                    summary.payments_credits_cents,
                    summary.purchases_cents,
                    summary.cash_advances_cents,
                    summary.balance_transfers_cents,
                    summary.fees_charged_cents,
                    summary.interest_charged_cents,
                    summary.new_balance_cents,
                    summary.minimum_payment_due_cents,
                    summary.payment_due_date,
                ),
            )
        elif isinstance(summary, BrokerageSummary):
            cur.execute(
                """
                INSERT INTO statement_brokerage_summaries (
                    statement_id, opening_cash_cents, closing_cash_cents,
                    opening_portfolio_cents, closing_portfolio_cents,
                    realized_gains_cents, unrealized_gains_cents,
                    income_dividends_cents, transfers_in_cents, transfers_out_cents
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
                """,
                (
                    str(summary.statement_id),
                    summary.opening_cash_cents,
                    summary.closing_cash_cents,
                    summary.opening_portfolio_cents,
                    summary.closing_portfolio_cents,
                    summary.realized_gains_cents,
                    summary.unrealized_gains_cents,
                    summary.income_dividends_cents,
                    summary.transfers_in_cents,
                    summary.transfers_out_cents,
                ),
            )

        # 7. Insert transactions
        txn_query = """
        INSERT INTO transactions (
            transaction_id, statement_id, post_date, transaction_date,
            amount_cents, description, transaction_category, balance_after_cents,
            payee
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s);
        """
        for txn in transactions:
            cur.execute(
                txn_query,
                (
                    str(txn.transaction_id),
                    str(txn.statement_id),
                    txn.post_date,
                    txn.transaction_date,
                    txn.amount_cents,
                    txn.description,
                    txn.transaction_category.value,
                    txn.balance_after_cents,
                    txn.payee,
                ),
            )

        holding_query = """
        INSERT INTO holdings (
            holding_id, statement_id, as_of_date, symbol, description,
            quantity_nanos, market_value_cents, cost_basis_cents
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s);
        """
        for holding in holdings:
            cur.execute(
                holding_query,
                (
                    str(holding.holding_id),
                    str(holding.statement_id),
                    holding.as_of_date,
                    holding.symbol,
                    holding.description,
                    holding.quantity_nanos,
                    holding.market_value_cents,
                    holding.cost_basis_cents,
                ),
            )

    # 8. Mark extraction run as canonically persisted
    update_run_status(conn, statement.run_id, RunStatus.CANONICAL_PERSISTED)
    logger.info(
        "Canonical statement persisted successfully",
        extra={"statement_id": str(statement.statement_id)},
    )


# ── Query Utilities ────────────────────────────────────────────────────
