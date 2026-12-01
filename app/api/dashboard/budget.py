"""Budget HTMX surface helpers (render). Routes follow in later Bet 4.3 slices."""

from __future__ import annotations

import logging

from app.api.dashboard.shared import env
from app.budget.envelopes import list_envelopes, ready_to_assign_cents
from app.db.connection import get_db_connection

logger = logging.getLogger("app.api.dashboard.budget")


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
