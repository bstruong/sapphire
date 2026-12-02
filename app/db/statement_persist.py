"""Canonical statement persist helpers extracted from repository (Bet 8).

Keep explicit ``Connection`` args. Callers may import from here or via
temporary re-exports on ``app.db.repository``.
"""

from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID

import psycopg

from app.models.canonical import (
    Account,
    BrokerageSummary,
    CanonicalStatement,
    CanonicalTransaction,
    CreditCardSummary,
    DepositorySummary,
    Holding,
)
from app.models.enums import AccountDomain
from app.models.exceptions import PersistenceError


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
