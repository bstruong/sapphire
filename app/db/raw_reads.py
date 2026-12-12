"""Raw extraction read helpers extracted from repository (Bet 8).

Keep explicit ``Connection`` args. Callers may import from here or via
temporary re-exports on ``app.db.repository``.
"""

from __future__ import annotations

from uuid import UUID

import psycopg

from app.models.enums import RunStatus
from app.models.raw import ExtractionRun, RawPage, RawPayload, RawToken


def get_raw_payload_by_sha256(
    conn: psycopg.Connection, content_sha256: str
) -> RawPayload | None:
    """Retrieve raw payload by sha256."""
    query = """
    SELECT raw_payload_id, content_sha256, byte_length, original_basename, ingested_at
    FROM raw_payloads
    WHERE content_sha256 = %s;
    """
    with conn.cursor() as cur:
        cur.execute(query, (content_sha256,))
        row = cur.fetchone()
        if not row:
            return None
        return RawPayload(
            raw_payload_id=UUID(str(row[0])),
            content_sha256=str(row[1]),
            byte_length=int(row[2]),
            original_basename=str(row[3]),
            ingested_at=row[4],
        )


def get_extraction_run(conn: psycopg.Connection, run_id: UUID) -> ExtractionRun | None:
    """Retrieve extraction run by run_id."""
    query = """
    SELECT run_id, raw_payload_id, adapter_id, adapter_version, started_at, status, error_code, error_message
    FROM extraction_runs
    WHERE run_id = %s;
    """
    with conn.cursor() as cur:
        cur.execute(query, (str(run_id),))
        row = cur.fetchone()
        if not row:
            return None
        return ExtractionRun(
            run_id=UUID(str(row[0])),
            raw_payload_id=UUID(str(row[1])),
            adapter_id=str(row[2]),
            adapter_version=str(row[3]),
            started_at=row[4],
            status=RunStatus(str(row[5])),
            error_code=str(row[6]) if row[6] is not None else None,
            error_message=str(row[7]) if row[7] is not None else None,
        )


def get_raw_pages(conn: psycopg.Connection, run_id: UUID) -> list[RawPage]:
    """Retrieve raw pages and tokens for a given run_id."""
    page_query = """
    SELECT raw_page_id, run_id, page_number, page_text
    FROM raw_pages
    WHERE run_id = %s
    ORDER BY page_number ASC;
    """
    token_query = """
    SELECT raw_token_id, raw_page_id, token_kind, token_text,
           x0_mp, y0_mp, x1_mp, y1_mp, table_index, row_index, col_index
    FROM raw_tokens
    WHERE raw_page_id = %s;
    """
    pages: list[RawPage] = []
    with conn.cursor() as cur:
        cur.execute(page_query, (str(run_id),))
        page_rows = cur.fetchall()
        for p_row in page_rows:
            page_id = UUID(str(p_row[0]))
            cur.execute(token_query, (str(page_id),))
            token_rows = cur.fetchall()
            tokens = [
                RawToken(
                    raw_token_id=UUID(str(t[0])),
                    raw_page_id=UUID(str(t[1])),
                    token_kind=t[2],
                    token_text=str(t[3]),
                    x0_mp=int(t[4]),
                    y0_mp=int(t[5]),
                    x1_mp=int(t[6]),
                    y1_mp=int(t[7]),
                    table_index=t[8],
                    row_index=t[9],
                    col_index=t[10],
                )
                for t in token_rows
            ]
            pages.append(
                RawPage(
                    raw_page_id=page_id,
                    run_id=UUID(str(p_row[1])),
                    page_number=int(p_row[2]),
                    page_text=str(p_row[3]),
                    tokens=tokens,
                )
            )
    return pages


def get_canonical_ingest_by_sha256(
    conn: psycopg.Connection, content_sha256: str
) -> dict[str, object] | None:
    """Return the latest successful ingest for a payload hash, if any.

    Used to short-circuit re-uploads of the same PDF bytes so we do not create
    duplicate statements for the same content.
    """
    query = """
    SELECT
        er.run_id,
        er.raw_payload_id,
        er.adapter_id,
        er.adapter_version,
        COUNT(DISTINCT s.statement_id) AS statements_count,
        (
            SELECT COUNT(*)
            FROM transactions t
            JOIN statements s2 ON s2.statement_id = t.statement_id
            WHERE s2.run_id = er.run_id
        ) AS transactions_count
    FROM raw_payloads rp
    JOIN extraction_runs er ON er.raw_payload_id = rp.raw_payload_id
    LEFT JOIN statements s ON s.run_id = er.run_id
    WHERE rp.content_sha256 = %s
      AND er.status = %s
    GROUP BY er.run_id, er.raw_payload_id, er.adapter_id, er.adapter_version, er.started_at
    HAVING COUNT(DISTINCT s.statement_id) >= 1
    ORDER BY er.started_at DESC
    LIMIT 1;
    """
    accounts_query = """
    SELECT DISTINCT
        a.account_id, a.institution, a.account_mask,
        a.account_domain, a.account_type, a.currency
    FROM statements s
    JOIN accounts a ON a.account_id = s.account_id
    WHERE s.run_id = %s
    ORDER BY a.institution, a.account_mask;
    """
    with conn.cursor() as cur:
        cur.execute(query, (content_sha256, RunStatus.CANONICAL_PERSISTED.value))
        row = cur.fetchone()
        if not row:
            return None
        run_id = UUID(str(row[0]))
        cur.execute(accounts_query, (str(run_id),))
        accounts = [
            (
                UUID(str(a[0])),
                str(a[1]),
                str(a[2]),
                str(a[3]),
                str(a[4]),
                str(a[5]),
            )
            for a in cur.fetchall()
        ]
        return {
            "run_id": run_id,
            "raw_payload_id": UUID(str(row[1])),
            "adapter_id": str(row[2]),
            "adapter_version": str(row[3]),
            "statements_count": int(row[4]),
            "transactions_count": int(row[5]),
            "accounts": accounts,
        }
