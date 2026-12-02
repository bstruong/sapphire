"""Upload HTMX helpers (batch/progress). Routes follow later."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any
from uuid import UUID

from fastapi import APIRouter, UploadFile, status
from fastapi.responses import HTMLResponse

from app.api.dashboard.overview import (
    _overview_accounts,
    _overview_history_context,
)
from app.api.dashboard.shared import env
from app.pipeline.ingest_service import BatchItemResult

logger = logging.getLogger("app.api.dashboard.upload")

router = APIRouter()


def _upload_error_html(error_code: str, detail: str) -> HTMLResponse:
    return HTMLResponse(
        content=env.get_template("upload_error.html").render(
            error_code=error_code,
            detail=detail,
        ),
        status_code=status.HTTP_400_BAD_REQUEST,
    )


def _render_batch_result_html(results: list[BatchItemResult]) -> str:
    succeeded = sum(1 for item in results if item.ok)
    failed = len(results) - succeeded
    rows = [
        {
            "filename": item.filename,
            "ok": item.ok,
            "statement_id": str(item.statement_id) if item.statement_id else None,
            "run_id": str(item.run_id) if item.run_id else None,
            "adapter_id": item.adapter_id or "",
            "error_code": item.error_code or "",
            "detail": item.detail or "",
        }
        for item in results
    ]
    history: dict[str, Any] | None = None
    history_error_code: str | None = None
    history_error_detail: str | None = None
    if succeeded > 0:
        try:
            if _overview_accounts():
                history = _overview_history_context()
        except Exception as exc:  # noqa: BLE001
            logger.error(
                "Dashboard bulk upload history refresh failed",
                extra={"error_type": type(exc).__name__},
            )
            history_error_code = "HISTORY_REFRESH_FAILED"
            history_error_detail = (
                "Could not load Overview History after upload. Open Overview to retry."
            )
    return env.get_template("upload_batch_result.html").render(
        succeeded=succeeded,
        failed=failed,
        total=len(results),
        results=rows,
        history=history,
        history_error_code=history_error_code,
        history_error_detail=history_error_detail,
    )


async def _collect_upload_files(
    files: list[UploadFile] | None,
    file: UploadFile | None,
) -> list[UploadFile]:
    """Merge multi `files` parts with legacy single `file` into one list."""
    collected: list[UploadFile] = []
    if files:
        for upload in files:
            if upload is not None and upload.filename:
                collected.append(upload)
    if file is not None and file.filename and not any(u is file for u in collected):
        collected.append(file)
    return collected


def _batch_item_to_dict(item: BatchItemResult) -> dict[str, Any]:
    """Serialize a batch item for progress JSON (no monetary fields)."""
    return {
        "filename": item.filename,
        "ok": item.ok,
        "statement_id": str(item.statement_id) if item.statement_id else None,
        "run_id": str(item.run_id) if item.run_id else None,
        "error_code": item.error_code,
        "detail": item.detail,
        "adapter_id": item.adapter_id,
    }


def _parse_batch_item_dict(raw: Any) -> BatchItemResult:
    """Fail loudly when a progress-summary row is missing required keys."""
    if not isinstance(raw, dict):
        raise TypeError("Each result must be an object")
    required = (
        "filename",
        "ok",
        "statement_id",
        "run_id",
        "error_code",
        "detail",
        "adapter_id",
    )
    missing = [key for key in required if key not in raw]
    if missing:
        raise ValueError(f"Missing keys: {', '.join(missing)}")
    if not isinstance(raw["filename"], str) or not raw["filename"]:
        raise ValueError("filename must be a non-empty string")
    if not isinstance(raw["ok"], bool):
        raise TypeError("ok must be a boolean")

    statement_id: UUID | None = None
    run_id: UUID | None = None
    if raw["statement_id"] is not None:
        statement_id = UUID(str(raw["statement_id"]))
    if raw["run_id"] is not None:
        run_id = UUID(str(raw["run_id"]))

    error_code = raw["error_code"]
    detail = raw["detail"]
    adapter_id = raw["adapter_id"]
    if error_code is not None and not isinstance(error_code, str):
        raise ValueError("error_code must be a string or null")
    if detail is not None and not isinstance(detail, str):
        raise ValueError("detail must be a string or null")
    if adapter_id is not None and not isinstance(adapter_id, str):
        raise ValueError("adapter_id must be a string or null")

    return BatchItemResult(
        filename=Path(raw["filename"]).name,
        ok=raw["ok"],
        statement_id=statement_id,
        run_id=run_id,
        error_code=error_code,
        detail=detail,
        adapter_id=adapter_id,
    )
