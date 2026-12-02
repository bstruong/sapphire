"""Account write helpers extracted from repository (Bet 8).

Keep explicit ``Connection`` args. Callers may import from here or via
temporary re-exports on ``app.db.repository``.
"""

from __future__ import annotations

from uuid import UUID

import psycopg

from app.models.canonical import Account
from app.models.enums import AccountDomain, AccountType, CurrencyCode


def get_or_create_account(conn: psycopg.Connection, account: Account) -> Account:
    """Find existing account by (institution, account_mask, account_type) or insert new account."""
    select_query = """
    SELECT account_id, institution, account_mask, account_domain, account_type, currency
    FROM accounts
    WHERE institution = %s AND account_mask = %s AND account_type = %s;
    """
    with conn.cursor() as cur:
        cur.execute(
            select_query,
            (account.institution, account.account_mask, account.account_type.value),
        )
        row = cur.fetchone()
        if row:
            return Account(
                account_id=UUID(str(row[0])),
                institution=str(row[1]),
                account_mask=str(row[2]),
                account_domain=AccountDomain(str(row[3])),
                account_type=AccountType(str(row[4])),
                currency=CurrencyCode(str(row[5])),
            )

        insert_query = """
        INSERT INTO accounts (account_id, institution, account_mask, account_domain, account_type, currency)
        VALUES (%s, %s, %s, %s, %s, %s);
        """
        cur.execute(
            insert_query,
            (
                str(account.account_id),
                account.institution,
                account.account_mask,
                account.account_domain.value,
                account.account_type.value,
                account.currency.value,
            ),
        )
        return account
