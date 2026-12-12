"""Statement list/read helpers extracted from repository (Bet 8).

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
from app.models.enums import (
    AccountDomain,
    AccountType,
    CurrencyCode,
    TransactionCategory,
)
from app.models.exceptions import PersistenceError


def _row_to_statement_tuple(
    row: Sequence[object],
) -> tuple[Account, CanonicalStatement, int]:
    """Map a joined account/statement/count SQL row to domain objects."""
    acc = Account(
        account_id=UUID(str(row[0])),
        institution=str(row[1]),
        account_mask=str(row[2]),
        account_domain=AccountDomain(str(row[3])),
        account_type=AccountType(str(row[4])),
        currency=CurrencyCode(str(row[5])),
    )
    stmt = CanonicalStatement(
        statement_id=UUID(str(row[6])),
        account_id=UUID(str(row[0])),
        run_id=UUID(str(row[7])),
        raw_payload_id=UUID(str(row[8])),
        statement_start_date=row[9],  # type: ignore[arg-type]
        statement_end_date=row[10],  # type: ignore[arg-type]
        opening_balance_cents=int(row[11]),  # type: ignore[arg-type]
        closing_balance_cents=int(row[12]),  # type: ignore[arg-type]
        net_change_cents=int(row[13]),  # type: ignore[arg-type]
    )
    return acc, stmt, int(row[14])  # type: ignore[arg-type]


def list_recent_statements(
    conn: psycopg.Connection, *, limit: int = 5
) -> list[tuple[Account, CanonicalStatement, int]]:
    """Return newest statements with account headers and transaction counts."""
    if limit < 1:
        raise PersistenceError("list_recent_statements limit must be >= 1")
    query = """
    SELECT a.account_id, a.institution, a.account_mask, a.account_domain, a.account_type, a.currency,
           s.statement_id, s.run_id, s.raw_payload_id, s.statement_start_date, s.statement_end_date,
           s.opening_balance_cents, s.closing_balance_cents, s.net_change_cents,
           (SELECT COUNT(*) FROM transactions t WHERE t.statement_id = s.statement_id) AS txn_count
    FROM statements s
    JOIN accounts a ON s.account_id = a.account_id
    ORDER BY s.statement_end_date DESC, s.statement_id DESC
    LIMIT %s;
    """
    results: list[tuple[Account, CanonicalStatement, int]] = []
    with conn.cursor() as cur:
        cur.execute(query, (limit,))
        for r in cur.fetchall():
            results.append(_row_to_statement_tuple(r))
    return results


def list_statement_history(
    conn: psycopg.Connection,
    *,
    account_id: UUID | None = None,
    year: int | None = None,
) -> list[tuple[Account, CanonicalStatement, int]]:
    """Return all statements (newest first), optionally filtered by account/year.

    Year is taken from ``statement_end_date``. Invalid years fail loudly.
    """
    if year is not None and (year < 1900 or year > 2100):
        raise PersistenceError(f"list_statement_history year out of range: {year}")

    query = """
    SELECT a.account_id, a.institution, a.account_mask, a.account_domain, a.account_type, a.currency,
           s.statement_id, s.run_id, s.raw_payload_id, s.statement_start_date, s.statement_end_date,
           s.opening_balance_cents, s.closing_balance_cents, s.net_change_cents,
           (SELECT COUNT(*) FROM transactions t WHERE t.statement_id = s.statement_id) AS txn_count
    FROM statements s
    JOIN accounts a ON s.account_id = a.account_id
    WHERE (%s::uuid IS NULL OR s.account_id = %s::uuid)
      AND (%s::int IS NULL OR EXTRACT(YEAR FROM s.statement_end_date)::int = %s)
    ORDER BY s.statement_end_date DESC, s.statement_id DESC;
    """
    account_param = str(account_id) if account_id is not None else None
    results: list[tuple[Account, CanonicalStatement, int]] = []
    with conn.cursor() as cur:
        cur.execute(query, (account_param, account_param, year, year))
        for r in cur.fetchall():
            results.append(_row_to_statement_tuple(r))
    return results


def list_accounts_with_statements(conn: psycopg.Connection) -> list[Account]:
    """Accounts that have at least one statement, ordered for filter dropdowns."""
    query = """
    SELECT DISTINCT a.account_id, a.institution, a.account_mask, a.account_domain,
           a.account_type, a.currency
    FROM accounts a
    JOIN statements s ON s.account_id = a.account_id
    ORDER BY a.institution ASC, a.account_mask ASC, a.account_id ASC;
    """
    with conn.cursor() as cur:
        cur.execute(query)
        rows = cur.fetchall()
    return [
        Account(
            account_id=UUID(str(r[0])),
            institution=str(r[1]),
            account_mask=str(r[2]),
            account_domain=AccountDomain(str(r[3])),
            account_type=AccountType(str(r[4])),
            currency=CurrencyCode(str(r[5])),
        )
        for r in rows
    ]


def list_statement_years(conn: psycopg.Connection) -> list[int]:
    """Distinct statement end-date years, newest first."""
    query = """
    SELECT DISTINCT EXTRACT(YEAR FROM statement_end_date)::int AS yr
    FROM statements
    ORDER BY yr DESC;
    """
    with conn.cursor() as cur:
        cur.execute(query)
        return [int(r[0]) for r in cur.fetchall()]


def get_run_statements(
    conn: psycopg.Connection, run_id: UUID
) -> list[tuple[Account, CanonicalStatement, int]]:
    """Retrieve accounts, statements, and transaction counts for an extraction run."""
    query = """
    SELECT a.account_id, a.institution, a.account_mask, a.account_domain, a.account_type, a.currency,
           s.statement_id, s.raw_payload_id, s.statement_start_date, s.statement_end_date,
           s.opening_balance_cents, s.closing_balance_cents, s.net_change_cents,
           (SELECT COUNT(*) FROM transactions t WHERE t.statement_id = s.statement_id) AS txn_count
    FROM statements s
    JOIN accounts a ON s.account_id = a.account_id
    WHERE s.run_id = %s
    ORDER BY s.statement_start_date ASC;
    """
    results: list[tuple[Account, CanonicalStatement, int]] = []
    with conn.cursor() as cur:
        cur.execute(query, (str(run_id),))
        rows = cur.fetchall()
        for r in rows:
            acc = Account(
                account_id=UUID(str(r[0])),
                institution=str(r[1]),
                account_mask=str(r[2]),
                account_domain=AccountDomain(str(r[3])),
                account_type=AccountType(str(r[4])),
                currency=CurrencyCode(str(r[5])),
            )
            stmt = CanonicalStatement(
                statement_id=UUID(str(r[6])),
                account_id=UUID(str(r[0])),
                run_id=run_id,
                raw_payload_id=UUID(str(r[7])),
                statement_start_date=r[8],
                statement_end_date=r[9],
                opening_balance_cents=int(r[10]),
                closing_balance_cents=int(r[11]),
                net_change_cents=int(r[12]),
            )
            txn_count = int(r[13])
            results.append((acc, stmt, txn_count))
    return results


def get_statement_holdings(
    conn: psycopg.Connection, statement_id: UUID
) -> list[Holding]:
    """Return persisted positions for a statement, ordered by symbol."""
    query = """
    SELECT holding_id, statement_id, as_of_date, symbol, description,
           quantity_nanos, market_value_cents, cost_basis_cents
    FROM holdings
    WHERE statement_id = %s
    ORDER BY symbol ASC;
    """
    with conn.cursor() as cur:
        cur.execute(query, (str(statement_id),))
        rows = cur.fetchall()
    return [
        Holding(
            holding_id=UUID(str(row[0])),
            statement_id=UUID(str(row[1])),
            as_of_date=row[2],
            symbol=str(row[3]),
            description=str(row[4]),
            quantity_nanos=int(row[5]),
            market_value_cents=int(row[6]),
            cost_basis_cents=int(row[7]) if row[7] is not None else None,
        )
        for row in rows
    ]


def _load_statement_summary(
    cur: object,
    statement_id: UUID,
) -> DepositorySummary | CreditCardSummary | BrokerageSummary:
    """Load statement sidecar summary; fail loud if none."""
    # Check depository sidecar
    cur.execute(
        "SELECT statement_id, deposits_cents, withdrawals_cents, interest_paid_cents, fees_cents FROM statement_depository_summaries WHERE statement_id = %s;",
        (str(statement_id),),
    )
    dep_row = cur.fetchone()
    summary: DepositorySummary | CreditCardSummary | BrokerageSummary
    if dep_row:
        summary = DepositorySummary(
            statement_id=UUID(str(dep_row[0])),
            deposits_cents=int(dep_row[1]),
            withdrawals_cents=int(dep_row[2]),
            interest_paid_cents=int(dep_row[3]),
            fees_cents=int(dep_row[4]),
        )
    else:
        cur.execute(
            """
            SELECT statement_id, previous_balance_cents, payments_credits_cents,
                   purchases_cents, cash_advances_cents, balance_transfers_cents,
                   fees_charged_cents, interest_charged_cents, new_balance_cents,
                   minimum_payment_due_cents, payment_due_date
            FROM statement_credit_summaries WHERE statement_id = %s;
            """,
            (str(statement_id),),
        )
        card_row = cur.fetchone()
        if card_row:
            summary = CreditCardSummary(
                statement_id=UUID(str(card_row[0])),
                previous_balance_cents=int(card_row[1]),
                payments_credits_cents=int(card_row[2]),
                purchases_cents=int(card_row[3]),
                cash_advances_cents=int(card_row[4]),
                balance_transfers_cents=int(card_row[5]),
                fees_charged_cents=int(card_row[6]),
                interest_charged_cents=int(card_row[7]),
                new_balance_cents=int(card_row[8]),
                minimum_payment_due_cents=int(card_row[9]),
                payment_due_date=card_row[10],
            )
        else:
            cur.execute(
                """
                SELECT statement_id, opening_cash_cents, closing_cash_cents,
                       opening_portfolio_cents, closing_portfolio_cents,
                       realized_gains_cents, unrealized_gains_cents,
                       income_dividends_cents, transfers_in_cents, transfers_out_cents
                FROM statement_brokerage_summaries WHERE statement_id = %s;
                """,
                (str(statement_id),),
            )
            brok_row = cur.fetchone()
            if not brok_row:
                raise PersistenceError(f"No sidecar found for statement {statement_id}")
            summary = BrokerageSummary(
                statement_id=UUID(str(brok_row[0])),
                opening_cash_cents=int(brok_row[1]),
                closing_cash_cents=int(brok_row[2]),
                opening_portfolio_cents=int(brok_row[3])
                if brok_row[3] is not None
                else None,
                closing_portfolio_cents=int(brok_row[4])
                if brok_row[4] is not None
                else None,
                realized_gains_cents=int(brok_row[5])
                if brok_row[5] is not None
                else None,
                unrealized_gains_cents=int(brok_row[6])
                if brok_row[6] is not None
                else None,
                income_dividends_cents=int(brok_row[7])
                if brok_row[7] is not None
                else None,
                transfers_in_cents=int(brok_row[8])
                if brok_row[8] is not None
                else None,
                transfers_out_cents=int(brok_row[9])
                if brok_row[9] is not None
                else None,
            )

    return summary


def get_canonical_statement(
    conn: psycopg.Connection, statement_id: UUID
) -> (
    tuple[
        CanonicalStatement,
        DepositorySummary | CreditCardSummary | BrokerageSummary,
        list[CanonicalTransaction],
    ]
    | None
):
    """Retrieve statement, matching sidecar, and transactions."""
    statement_query = """
    SELECT statement_id, account_id, run_id, raw_payload_id,
           statement_start_date, statement_end_date,
           opening_balance_cents, closing_balance_cents, net_change_cents
    FROM statements
    WHERE statement_id = %s;
    """
    with conn.cursor() as cur:
        cur.execute(statement_query, (str(statement_id),))
        s_row = cur.fetchone()
        if not s_row:
            return None
        statement = CanonicalStatement(
            statement_id=UUID(str(s_row[0])),
            account_id=UUID(str(s_row[1])),
            run_id=UUID(str(s_row[2])),
            raw_payload_id=UUID(str(s_row[3])),
            statement_start_date=s_row[4],
            statement_end_date=s_row[5],
            opening_balance_cents=int(s_row[6]),
            closing_balance_cents=int(s_row[7]),
            net_change_cents=int(s_row[8]),
        )

        summary = _load_statement_summary(cur, statement_id)

        # Retrieve transactions
        cur.execute(
            """
            SELECT transaction_id, statement_id, post_date, transaction_date,
                   amount_cents, description, transaction_category, balance_after_cents,
                   payee
            FROM transactions
            WHERE statement_id = %s
            ORDER BY post_date ASC;
            """,
            (str(statement_id),),
        )
        txn_rows = cur.fetchall()
        txns = [
            CanonicalTransaction(
                transaction_id=UUID(str(t[0])),
                statement_id=UUID(str(t[1])),
                post_date=t[2],
                transaction_date=t[3],
                amount_cents=int(t[4]),
                description=str(t[5]),
                transaction_category=TransactionCategory(str(t[6])),
                balance_after_cents=int(t[7]) if t[7] is not None else None,
                payee=str(t[8]) if t[8] is not None else None,
            )
            for t in txn_rows
        ]
        return statement, summary, txns
