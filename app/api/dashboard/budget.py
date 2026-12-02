"""Budget HTMX surface (Bet 5: sync handlers for sync DB work)."""

from __future__ import annotations

import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Form, Request, status
from fastapi.responses import HTMLResponse

from app.api.dashboard.forms import BudgetAssignForm, BudgetEnvelopeForm
from app.api.dashboard.shared import _require_htmx, env
from app.budget.envelopes import (
    assign_to_envelope,
    create_envelope,
    list_envelopes,
    ready_to_assign_cents,
)
from app.db.connection import get_db_connection
from app.models.exceptions import AssignExceedsAvailableError, TokenError
from app.presentation.usd_parse import parse_usd_form_to_cents

logger = logging.getLogger("app.api.dashboard.budget")

router = APIRouter()


def _render_budget_html(
    *, error_code: str | None = None, error_detail: str | None = None
) -> str:
    """Templated Budget view: Ready to Assign, assign form, envelopes.

    Integer cents are rendered as USD. When ``error_code`` is given the view is
    rendered with an inline alert so the forms stay available for a retry.
    """
    try:
        with get_db_connection() as conn:
            available = ready_to_assign_cents(conn)
            envelopes = list_envelopes(conn)
    except Exception as exc:  # noqa: BLE001
        logger.error(
            "Dashboard budget query failed",
            extra={"error_type": type(exc).__name__},
        )
        return env.get_template("upload_error.html").render(
            error_code="BUDGET_QUERY_FAILED",
            detail="Could not load budget envelopes from the Vault database.",
        )
    return env.get_template("budget_result.html").render(
        ready_to_assign_cents=available,
        envelopes=[
            {
                "envelope_id": str(item.envelope_id),
                "name": item.name,
                "balance_cents": item.balance_cents,
            }
            for item in envelopes
        ],
        error_code=error_code,
        error_detail=error_detail,
    )


@router.get(
    "/budget",
    response_class=HTMLResponse,
    responses={400: {"description": "Requires HTMX or budget query failed"}},
)
def get_budget(request: Request) -> HTMLResponse:
    """Return the Budget / envelopes HTML fragment for Pane 2."""
    _require_htmx(request)
    logger.info("Dashboard budget pane requested", extra={"surface": "budget"})
    html = _render_budget_html()
    status_code = (
        status.HTTP_400_BAD_REQUEST
        if "BUDGET_QUERY_FAILED" in html
        else status.HTTP_200_OK
    )
    return HTMLResponse(content=html, status_code=status_code)


@router.post(
    "/budget/envelopes",
    response_class=HTMLResponse,
    responses={400: {"description": "Blank name or missing HTMX"}},
)
def post_budget_envelope(
    request: Request,
    form: Annotated[BudgetEnvelopeForm, Form()],
) -> HTMLResponse:
    """Create a named envelope (thin prerequisite for assign)."""
    _require_htmx(request)
    try:
        with get_db_connection() as conn:
            create_envelope(conn, name=form.name)
    except TokenError as exc:
        return HTMLResponse(
            content=_render_budget_html(
                error_code="INVALID_ENVELOPE_NAME",
                error_detail=str(exc),
            ),
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    return HTMLResponse(content=_render_budget_html())


@router.post(
    "/budget/assign",
    response_class=HTMLResponse,
    responses={400: {"description": "Over-assign, invalid amount, or missing HTMX"}},
)
def post_budget_assign(
    request: Request,
    form: Annotated[BudgetAssignForm, Form()],
) -> HTMLResponse:
    """Assign USD form amount into an envelope; return Budget fragment."""
    _require_htmx(request)

    try:
        parsed_id = UUID(form.envelope_id.strip())
        amount_cents = parse_usd_form_to_cents(form.amount_usd)
    except (TokenError, ValueError) as exc:
        logger.warning(
            "Budget assign rejected invalid input",
            extra={"error_type": type(exc).__name__},
        )
        return HTMLResponse(
            content=_render_budget_html(
                error_code="INVALID_AMOUNT",
                error_detail="Amount must be positive USD (e.g. 50 or 50.00).",
            ),
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    try:
        with get_db_connection() as conn:
            assign_to_envelope(
                conn,
                envelope_id=parsed_id,
                amount_cents=amount_cents,
            )
    except AssignExceedsAvailableError:
        logger.warning(
            "Budget assign exceeded Ready to Assign",
            extra={"envelope_id": str(parsed_id)},
        )
        return HTMLResponse(
            content=_render_budget_html(
                error_code="ASSIGN_EXCEEDS_AVAILABLE",
                error_detail="Assign amount exceeds Ready to Assign. No silent clamp.",
            ),
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    except TokenError as exc:
        code = (
            "ENVELOPE_NOT_FOUND"
            if "ENVELOPE_NOT_FOUND" in str(exc)
            else "INVALID_AMOUNT"
        )
        return HTMLResponse(
            content=_render_budget_html(error_code=code, error_detail=str(exc)),
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    return HTMLResponse(content=_render_budget_html())
