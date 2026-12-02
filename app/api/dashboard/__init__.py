"""HTMX Dashboard router for the SAPPHIRE Local Ingest API.

Guarantees:
- Zero PII egress across all routes and responses.
- Strict contract enforcement: fails loudly on invalid payloads.
- Financial precision: no floating-point monetary values.
- HTMX-first: returns HTML fragments for hx-swap updates.

Mutation scope: this module is intentionally **out of mutmut scope**
(``do_not_mutate`` / diff allowlist). Cover behavior with unit tests and
Playwright E2E; do not gate PRs on dashboard mutation kill rates.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Form, HTTPException, Request, status
from fastapi.responses import HTMLResponse

from app.api.dashboard.audit import (
    router as audit_router,
)
from app.api.dashboard.budget import router as budget_router
from app.api.dashboard.ledger import (
    _ledger_blocks_recent,
    _render_ledger_html,
)
from app.api.dashboard.ledger import (
    router as ledger_router,
)
from app.api.dashboard.overview import (
    _render_overview_html,
)
from app.api.dashboard.overview import (
    router as overview_router,
)
from app.api.dashboard.shared import _require_htmx, env
from app.api.dashboard.statements import (
    router as statements_router,
)
from app.api.dashboard.upload import (
    router as upload_router,
)

logger = logging.getLogger("app.api.dashboard")

router = APIRouter()
dashboard_api = APIRouter(prefix="/api/v1/dashboard")

dashboard_api.include_router(overview_router)
dashboard_api.include_router(budget_router)
dashboard_api.include_router(statements_router)
dashboard_api.include_router(ledger_router)
dashboard_api.include_router(upload_router)
dashboard_api.include_router(audit_router)


def _render_dashboard() -> str:
    """Render the dashboard shell with the main pane prepopulated from Vault."""
    return env.get_template("dashboard.html").render(
        vault_pane_html=_render_overview_html(),
    )


@router.get("/dashboard", response_class=HTMLResponse)
def serve_dashboard() -> HTMLResponse:
    """Serve the main HTMX dashboard with account overview prepopulated."""
    logger.info("Dashboard page requested", extra={"surface": "account_overview"})
    return HTMLResponse(content=_render_dashboard())


@dashboard_api.post(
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
    """Return templated latest Vault ledger (question kept for HTMX form compat).

    Validates HTMX and non-empty question, then renders DB-backed ledger rows —
    never hardcoded fake metrics.
    """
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
