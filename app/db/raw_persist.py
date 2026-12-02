"""Raw persist helpers extracted from repository (Bet 8).

Keep explicit ``Connection`` args. Callers may import from here or via
temporary re-exports on ``app.db.repository``.
"""

from __future__ import annotations

import logging
from uuid import UUID

import psycopg

from app.models.enums import RunStatus
from app.models.exceptions import PersistenceError
from app.models.raw import ExtractionRun, RawPayload

logger = logging.getLogger(__name__)


def persist_raw_payload(conn: psycopg.Connection, payload: RawPayload) -> UUID:
    """Insert raw payload or return existing raw_payload_id if sha256 exists (idempotent blob)."""
    logger.info(
        "Persisting raw payload blob",
        extra={"sha256": payload.content_sha256, "byte_length": payload.byte_length},
    )

    query = """
    INSERT INTO raw_payloads (raw_payload_id, content_sha256, byte_length, original_basename, ingested_at)
    VALUES (%s, %s, %s, %s, %s)
    ON CONFLICT (content_sha256) DO NOTHING
    RETURNING raw_payload_id;
    """
    with conn.cursor() as cur:
        cur.execute(
            query,
            (
                str(payload.raw_payload_id),
                payload.content_sha256,
                payload.byte_length,
                payload.original_basename,
                payload.ingested_at,
            ),
        )
        row = cur.fetchone()
        if row:
            return UUID(str(row[0]))

        # Blob exists; retrieve existing raw_payload_id
        cur.execute(
            "SELECT raw_payload_id FROM raw_payloads WHERE content_sha256 = %s;",
            (payload.content_sha256,),
        )
        existing_row = cur.fetchone()
        if not existing_row:
            raise PersistenceError(
                f"Failed to resolve raw_payload_id for sha256 {payload.content_sha256}"
            )
        return UUID(str(existing_row[0]))


def persist_extraction_run(conn: psycopg.Connection, run: ExtractionRun) -> UUID:
    """Insert a new extraction run record for an execution lifecycle."""
    logger.info(
        "Persisting extraction run",
        extra={
            "run_id": str(run.run_id),
            "adapter_id": run.adapter_id,
            "status": run.status.value,
        },
    )
    query = """
    INSERT INTO extraction_runs (
        run_id, raw_payload_id, adapter_id, adapter_version, started_at, status, error_code, error_message
    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s);
    """
    with conn.cursor() as cur:
        cur.execute(
            query,
            (
                str(run.run_id),
                str(run.raw_payload_id),
                run.adapter_id,
                run.adapter_version,
                run.started_at,
                run.status.value,
                run.error_code,
                run.error_message,
            ),
        )
    return run.run_id


def update_run_status(
    conn: psycopg.Connection,
    run_id: UUID,
    status: RunStatus,
    error_code: str | None = None,
    error_message: str | None = None,
) -> None:
    """Update lifecycle status and error fields of an extraction run."""
    is_failed = status == RunStatus.FAILED
    has_error = error_code is not None
    if is_failed != has_error:
        raise PersistenceError(
            f"status='failed' must correlate exactly with error_code presence. "
            f"status={status.value!r}, error_code={error_code!r}"
        )

    logger.info(
        "Updating extraction run status",
        extra={"run_id": str(run_id), "status": status.value},
    )
    query = """
    UPDATE extraction_runs
    SET status = %s, error_code = %s, error_message = %s
    WHERE run_id = %s;
    """
    with conn.cursor() as cur:
        cur.execute(query, (status.value, error_code, error_message, str(run_id)))
