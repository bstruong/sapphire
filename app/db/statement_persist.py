"""Canonical statement persist helpers extracted from repository (Bet 8).

Keep explicit ``Connection`` args. Callers may import from here or via
temporary re-exports on ``app.db.repository``.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from uuid import UUID

import psycopg

from app.db.account_writes import get_or_create_account
from app.db.raw_persist import update_run_status
from app.models.canonical import (
    Account,
    BrokerageSummary,
    CanonicalStatement,
    CanonicalTransaction,
    CreditCardSummary,
    DepositorySummary,
    Holding,
)
from app.models.enums import AccountDomain, RunStatus
from app.models.exceptions import PersistenceError

logger = logging.getLogger(__name__)


def _validate_canonical_persist(
    conn: psycopg.Connection,
    account: Account,
    statement: CanonicalStatement,
    summary: DepositorySummary | CreditCardSummary | BrokerageSummary,
    transactions: Sequence[CanonicalTransaction],
    holdings: Sequence[Holding],
) -> None:
    """Validate domain/sidecar/payload/ref invariants before canonical inserts."""
    # 1. Validate domain matching between account and sidecar
    if account.account_domain == AccountDomain.DEPOSITORY:
        if not isinstance(summary, DepositorySummary):
            raise PersistenceError(
                f"Account domain depository requires DepositorySummary, got {type(summary).__name__}"
            )
    elif account.account_domain == AccountDomain.REVOLVING_CREDIT:
        if not isinstance(summary, CreditCardSummary):
            raise PersistenceError(
                f"Account domain revolving_credit requires CreditCardSummary, got {type(summary).__name__}"
            )
        if statement.opening_balance_cents != summary.previous_balance_cents:
            raise PersistenceError(
                f"statement opening ({statement.opening_balance_cents}) != summary previous ({summary.previous_balance_cents})"
            )
        if statement.closing_balance_cents != summary.new_balance_cents:
            raise PersistenceError(
                f"statement closing ({statement.closing_balance_cents}) != summary new ({summary.new_balance_cents})"
            )
    elif account.account_domain == AccountDomain.CUSTODIAL_BROKERAGE:
        if not isinstance(summary, BrokerageSummary):
            raise PersistenceError(
                f"Account domain custodial_brokerage requires BrokerageSummary, got {type(summary).__name__}"
            )
        if statement.opening_balance_cents != summary.opening_cash_cents:
            raise PersistenceError(
                f"statement opening ({statement.opening_balance_cents}) != summary opening cash ({summary.opening_cash_cents})"
            )
        if statement.closing_balance_cents != summary.closing_cash_cents:
            raise PersistenceError(
                f"statement closing ({statement.closing_balance_cents}) != summary closing cash ({summary.closing_cash_cents})"
            )
    else:
        raise PersistenceError(f"Unsupported account domain: {account.account_domain}")

    if holdings and account.account_domain != AccountDomain.CUSTODIAL_BROKERAGE:
        raise PersistenceError(
            "Holdings are only valid for custodial brokerage statements."
        )

    # 2. Validate denormalized raw_payload_id consistency
    with conn.cursor() as cur:
        cur.execute(
            "SELECT raw_payload_id FROM extraction_runs WHERE run_id = %s;",
            (str(statement.run_id),),
        )
        run_row = cur.fetchone()
        if not run_row:
            raise PersistenceError(
                f"Extraction run {statement.run_id} not found in database."
            )
        db_payload_id = UUID(str(run_row[0]))
        if statement.raw_payload_id != db_payload_id:
            raise PersistenceError(
                f"statement.raw_payload_id ({statement.raw_payload_id}) does not match "
                f"extraction_runs.raw_payload_id ({db_payload_id})"
            )

    # 3. Validate transaction references and sidecar statement_id
    if summary.statement_id != statement.statement_id:
        raise PersistenceError(
            f"summary.statement_id ({summary.statement_id}) does not match statement.statement_id ({statement.statement_id})"
        )
    for txn in transactions:
        if txn.statement_id != statement.statement_id:
            raise PersistenceError(
                f"transaction.statement_id ({txn.statement_id}) does not match statement.statement_id ({statement.statement_id})"
            )


def _insert_canonical_rows(
    cur: psycopg.Cursor,
    account_id: UUID,
    statement: CanonicalStatement,
    summary: DepositorySummary | CreditCardSummary | BrokerageSummary,
    transactions: Sequence[CanonicalTransaction],
    holdings: Sequence[Holding],
) -> None:
    """Insert statement row, domain sidecar, transactions, and holdings."""
    cur.execute(
        """
        INSERT INTO statements (
            statement_id, account_id, run_id, raw_payload_id,
            statement_start_date, statement_end_date,
            opening_balance_cents, closing_balance_cents, net_change_cents
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s);
        """,
        (
            str(statement.statement_id),
            str(account_id),
            str(statement.run_id),
            str(statement.raw_payload_id),
            statement.statement_start_date,
            statement.statement_end_date,
            statement.opening_balance_cents,
            statement.closing_balance_cents,
            statement.net_change_cents,
        ),
    )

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

    for txn in transactions:
        cur.execute(
            """
            INSERT INTO transactions (
                transaction_id, statement_id, post_date, transaction_date,
                amount_cents, description, transaction_category, balance_after_cents,
                payee
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s);
            """,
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

    for holding in holdings:
        cur.execute(
            """
            INSERT INTO holdings (
                holding_id, statement_id, as_of_date, symbol, description,
                quantity_nanos, market_value_cents, cost_basis_cents
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s);
            """,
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


def persist_canonical_statement(
    conn: psycopg.Connection,
    account: Account,
    statement: CanonicalStatement,
    summary: DepositorySummary | CreditCardSummary | BrokerageSummary,
    transactions: Sequence[CanonicalTransaction],
    holdings: Sequence[Holding] = (),
) -> None:
    """Atomically persist statement, domain sidecar, transactions, and holdings."""
    _validate_canonical_persist(
        conn, account, statement, summary, transactions, holdings
    )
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
    update_run_status(conn, statement.run_id, RunStatus.CANONICAL_PERSISTED)
    logger.info(
        "Canonical statement persisted successfully",
        extra={"statement_id": str(statement.statement_id)},
    )
