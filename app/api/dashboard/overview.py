"""Overview HTMX helpers (accounts + liquidity sums). History/route follow later."""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Request, status
from fastapi.responses import HTMLResponse

from app.api.dashboard.shared import _require_htmx, env
from app.budget.envelopes import ready_to_assign_cents
from app.db.connection import get_db_connection
from app.db.history import (
    list_account_balance_series,
    list_available_spend_months,
    list_category_month_totals,
    list_liquid_closing_by_period,
    list_spend_category_month_totals,
)
from app.db.repository import list_recent_statements
from app.models.exceptions import TokenError
from app.presentation.history_charts import (
    render_balance_history_svg,
    render_category_history_svg,
    render_spend_category_pie_svg,
)
from app.presentation.liquidity import (
    LIQUIDITY_BROKERAGE,
    LIQUIDITY_LIQUID,
    liquidity_class_for_domain,
    liquidity_label,
)
from app.presentation.money_format import format_usd_cents

router = APIRouter()


def _overview_accounts(*, limit: int = 50) -> list[dict[str, Any]]:
    """Latest statement per account for the overview table (no txn rows)."""
    rows: list[dict[str, Any]] = []
    seen_accounts: set[UUID] = set()
    with get_db_connection() as conn:
        recent = list_recent_statements(conn, limit=limit)
        for account, statement, _txn_count in recent:
            if account.account_id in seen_accounts:
                continue
            seen_accounts.add(account.account_id)
            liq = liquidity_class_for_domain(account.account_domain)
            rows.append(
                {
                    "statement_id": str(statement.statement_id),
                    "institution": account.institution,
                    "account_type": account.account_type.value,
                    "account_domain": account.account_domain.value,
                    "liquidity_class": liq,
                    "liquidity_label": liquidity_label(liq),
                    "account_mask": account.account_mask,
                    "start_date": statement.statement_start_date.isoformat(),
                    "end_date": statement.statement_end_date.isoformat(),
                    "opening_balance_cents": statement.opening_balance_cents,
                    "closing_balance_cents": statement.closing_balance_cents,
                    "net_change_cents": statement.net_change_cents,
                }
            )
    return rows


def _sum_closing_for_liquidity(
    accounts: list[dict[str, Any]], liquidity_class: str
) -> int:
    """Sum closing balances for one liquidity bucket (integer cents only)."""
    total = 0
    for row in accounts:
        if row["liquidity_class"] != liquidity_class:
            continue
        closing = row["closing_balance_cents"]
        if not isinstance(closing, int):
            raise TokenError(
                f"closing_balance_cents must be int, got {type(closing).__name__}"
            )
        total += closing
    return total


def _parse_pie_year_month(
    *,
    year: int | None,
    month: int | None,
    available: list[str],
) -> tuple[int, int] | None:
    """Resolve pie calendar month; default to latest available spend month."""
    if year is not None or month is not None:
        if year is None or month is None:
            raise TokenError("PIE_MONTH_INCOMPLETE: year and month are both required")
        if type(year) is not int or type(month) is not int:
            raise TokenError("PIE_MONTH_INVALID: year and month must be int")
        if month < 1 or month > 12:
            raise TokenError("PIE_MONTH_INVALID: month must be 1..12")
        return year, month
    if not available:
        return None
    latest = available[-1]
    y_str, m_str = latest.split("-", 1)
    return int(y_str), int(m_str)


def _overview_history_context(
    *,
    pie_year: int | None = None,
    pie_month: int | None = None,
) -> dict[str, Any]:
    """Build History section context (SVGs or loud empty codes)."""
    with get_db_connection() as conn:
        liquid_series = list_liquid_closing_by_period(conn)
        account_series = list_account_balance_series(conn)
        category_months = list_category_month_totals(conn)
        available_months = list_available_spend_months(conn)
        selected = _parse_pie_year_month(
            year=pie_year, month=pie_month, available=available_months
        )
        pie_slices = (
            list_spend_category_month_totals(conn, year=selected[0], month=selected[1])
            if selected is not None
            else []
        )

    balance_svg: str | None = None
    balance_empty_code: str | None = None
    if len(liquid_series) >= 2:
        balance_svg = render_balance_history_svg(
            liquid_series, account_series=account_series
        )
    else:
        balance_empty_code = "HISTORY_BALANCE_INSUFFICIENT"

    category_svg: str | None = None
    category_empty_code: str | None = None
    if category_months:
        category_svg = render_category_history_svg(category_months)
    else:
        category_empty_code = "HISTORY_CATEGORY_EMPTY"

    pie_svg: str | None = None
    pie_empty_code: str | None = None
    pie_legend: list[dict[str, Any]] = []
    pie_total_cents = 0
    pie_label = ""
    pie_year_out: int | None = None
    pie_month_out: int | None = None
    if selected is None:
        pie_empty_code = "HISTORY_SPEND_CATEGORY_EMPTY"
    elif not pie_slices:
        pie_year_out, pie_month_out = selected
        pie_empty_code = "HISTORY_SPEND_CATEGORY_EMPTY"
        pie_label = f"{pie_year_out:04d}-{pie_month_out:02d}"
    else:
        pie_year_out, pie_month_out = selected
        pie_svg = render_spend_category_pie_svg(
            pie_slices, year=pie_year_out, month=pie_month_out
        )
        pie_total_cents = sum(s.spend_cents for s in pie_slices)
        month_names = (
            "January",
            "February",
            "March",
            "April",
            "May",
            "June",
            "July",
            "August",
            "September",
            "October",
            "November",
            "December",
        )
        pie_label = f"{month_names[pie_month_out - 1]} {pie_year_out}"
        for slice_ in pie_slices:
            pct = slice_.spend_cents * 100 // pie_total_cents if pie_total_cents else 0
            pie_legend.append(
                {
                    "slug": slice_.slug,
                    "name": slice_.display_name,
                    "cents": slice_.spend_cents,
                    "usd": format_usd_cents(slice_.spend_cents),
                    "pct": pct,
                    "color": slice_.color,
                    "uncategorized": slice_.slug == "uncategorized",
                }
            )

    # Prev/next month keys among available spend months.
    pie_prev: str | None = None
    pie_next: str | None = None
    if selected is not None and available_months:
        key = f"{selected[0]:04d}-{selected[1]:02d}"
        if key in available_months:
            idx = available_months.index(key)
            if idx > 0:
                pie_prev = available_months[idx - 1]
            if idx < len(available_months) - 1:
                pie_next = available_months[idx + 1]

    available_set = set(available_months)
    year_min = int(available_months[0][:4]) if available_months else None
    year_max = int(available_months[-1][:4]) if available_months else None

    logging.getLogger("app.api.dashboard.overview").info(
        "Dashboard overview history prepared",
        extra={
            "liquid_periods": len(liquid_series),
            "category_months": len(category_months),
            "balance_ready": balance_svg is not None,
            "category_ready": category_svg is not None,
            "pie_ready": pie_svg is not None,
            "pie_months": len(available_months),
        },
    )
    return {
        "balance_svg": balance_svg,
        "balance_empty_code": balance_empty_code,
        "category_svg": category_svg,
        "category_empty_code": category_empty_code,
        "account_series_labels": [
            f"{s.institution} {s.account_mask}" for s in account_series
        ],
        "pie_svg": pie_svg,
        "pie_empty_code": pie_empty_code,
        "pie_legend": pie_legend,
        "pie_total_cents": pie_total_cents,
        "pie_total_usd": format_usd_cents(pie_total_cents) if pie_total_cents else "",
        "pie_label": pie_label,
        "pie_year": pie_year_out,
        "pie_month": pie_month_out,
        "pie_prev": pie_prev,
        "pie_next": pie_next,
        "pie_available_months": available_months,
        "pie_available_set": available_set,
        "pie_year_min": year_min,
        "pie_year_max": year_max,
    }


def _render_overview_html(
    *,
    pie_year: int | None = None,
    pie_month: int | None = None,
) -> str:
    """Templated account overview or empty state (never fake zero portfolio)."""
    try:
        accounts = _overview_accounts()
        with get_db_connection() as conn:
            available = ready_to_assign_cents(conn)
        history = (
            _overview_history_context(pie_year=pie_year, pie_month=pie_month)
            if accounts
            else None
        )
    except TokenError as exc:
        logging.getLogger("app.api.dashboard.overview").warning(
            "Dashboard overview rejected pie month",
            extra={"error_type": type(exc).__name__},
        )
        return env.get_template("upload_error.html").render(
            error_code="PIE_MONTH_INVALID",
            detail=str(exc),
        )
    except Exception as exc:  # noqa: BLE001
        logging.getLogger("app.api.dashboard.overview").error(
            "Dashboard overview query failed",
            extra={"error_type": type(exc).__name__},
        )
        return env.get_template("upload_error.html").render(
            error_code="OVERVIEW_QUERY_FAILED",
            detail="Could not load account overview from the Vault database.",
        )
    if not accounts:
        return env.get_template("account_overview_empty.html").render()
    liquid_closing = _sum_closing_for_liquidity(accounts, LIQUIDITY_LIQUID)
    brokerage_closing = _sum_closing_for_liquidity(accounts, LIQUIDITY_BROKERAGE)
    liquid_net = sum(
        int(row["net_change_cents"])
        for row in accounts
        if row["liquidity_class"] == LIQUIDITY_LIQUID
    )
    last_row = max(accounts, key=lambda row: row["end_date"])
    return env.get_template("account_overview.html").render(
        accounts=accounts,
        account_count=len(accounts),
        liquid_closing_cents=liquid_closing,
        liquid_net_change_cents=liquid_net,
        brokerage_closing_cents=brokerage_closing,
        ready_to_assign_cents=available,
        last_statement={
            "end_date": last_row["end_date"],
            "institution": last_row["institution"],
            "account_mask": last_row["account_mask"],
        },
        history=history,
    )


@router.get(
    "/overview",
    response_class=HTMLResponse,
    responses={400: {"description": "Requires HTMX or overview query failed"}},
)
async def get_account_overview(
    request: Request,
    pie_year: int | None = None,
    pie_month: int | None = None,
) -> HTMLResponse:
    """Return the account overview HTML fragment for Pane 2."""
    _require_htmx(request)
    html = _render_overview_html(pie_year=pie_year, pie_month=pie_month)
    status_code = (
        status.HTTP_400_BAD_REQUEST
        if ("OVERVIEW_QUERY_FAILED" in html or "PIE_MONTH_INVALID" in html)
        else status.HTTP_200_OK
    )
    return HTMLResponse(content=html, status_code=status_code)
