"""Status + frontier audit HTMX surface."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Form, HTTPException, Request, status
from fastapi.responses import HTMLResponse

from app.api.dashboard.ledger import (
    _ledger_blocks_recent,
    _render_ledger_html,
)
from app.api.dashboard.shared import _require_htmx, env
from app.mcp.cloud_tools import CloudToolError, get_financial_summary

logger = logging.getLogger("app.api.dashboard.audit")

router = APIRouter()


@router.get(
    "/status",
    response_class=HTMLResponse,
    responses={400: {"description": "Requires HTMX request"}},
)
async def get_status(request: Request) -> HTMLResponse:
    _require_htmx(request)
    return HTMLResponse(content=env.get_template("status.html").render())


def _frontier_audit_error(
    detail: str, *, error_code: str = "INVALID_GROUP_BY"
) -> HTMLResponse:
    return HTMLResponse(
        content=env.get_template("frontier_audit_error.html").render(
            detail=detail,
            error_code=error_code,
        ),
        status_code=status.HTTP_400_BAD_REQUEST,
    )


@router.post(
    "/frontier-audit",
    response_class=HTMLResponse,
    responses={400: {"description": "Missing HTMX header or invalid group_by"}},
)
async def frontier_audit(
    request: Request,
    group_by: str = Form(""),
) -> HTMLResponse:
    _require_htmx(request)
    stripped = group_by.strip() if group_by else ""
    if not stripped:
        return _frontier_audit_error("group_by must not be empty or whitespace.")
    logger.info("Dashboard frontier audit requested", extra={"group_by": stripped})
    try:
        summary = get_financial_summary(group_by=stripped)
    except CloudToolError as exc:
        logger.warning(
            "Dashboard frontier audit rejected",
            extra={"group_by": stripped, "error_type": type(exc).__name__},
        )
        return _frontier_audit_error(str(exc), error_code="CLOUD_TOOL_ERROR")
    totals = summary["totals"]
    return HTMLResponse(
        content=env.get_template("frontier_audit_result.html").render(
            group_by=summary["group_by_column"], totals=totals
        )
    )


@router.post(
    "/analyze",
    response_class=HTMLResponse,
    responses={
        400: {"description": "Invalid or missing question"},
    },
)
async def analyze_question(
    request: Request,
    question: str = Form(""),
) -> HTMLResponse:
    _require_htmx(request)

    stripped = question.strip() if question else ""
    if not stripped:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Question must not be empty or whitespace.",
        )

    logger.info(
        "Dashboard ledger request",
        extra={"question_length": len(stripped)},
    )

    try:
        ledgers = _ledger_blocks_recent(limit=5)
    except Exception as exc:  # noqa: BLE001
        logger.error(
            "Dashboard ledger query failed",
            extra={"error_type": type(exc).__name__},
        )
        return HTMLResponse(
            content=env.get_template("upload_error.html").render(
                error_code="LEDGER_QUERY_FAILED",
                detail="Could not load statements from the Vault database.",
            ),
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    return HTMLResponse(content=_render_ledger_html(ledgers=ledgers))
