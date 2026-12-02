"""Ledger HTMX surface helpers and suggest routes (label/ledger routes follow)."""

# Bet 5: prefer sync route handlers for sync DB work (no event-loop blocking).

from __future__ import annotations

import logging
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Form, Request, status
from fastapi.responses import HTMLResponse

from app.api.dashboard.shared import _require_htmx, env
from app.db.connection import get_db_connection
from app.db.repository import (
    get_canonical_statement,
    get_run_statements,
    get_statement_holdings,
    list_recent_statements,
)
from app.models.exceptions import TokenError
from app.presentation.liquidity import (
    liquidity_class_for_domain,
    liquidity_label,
)
from app.spend.categories import (
    clear_manual_label,
    get_labels_by_transaction_ids,
    list_spend_categories,
    set_manual_label,
)
from app.spend.suggest import (
    SuggestBatch,
    accept_all_rule_suggestions,
    accept_suggestion_group,
    load_batch,
    month_scope_counts,
    reject_all_vault_suggestions,
    reject_suggestion_group,
    run_suggest,
    statement_scope_counts,
)

logger = logging.getLogger("app.api.dashboard.ledger")

router = APIRouter()


def _ledger_block(
    account: Any,
    statement: Any,
    transactions: Any,
    holdings: Any,
    *,
    spend_labels: dict[Any, Any] | None = None,
    spend_categories: list[Any] | None = None,
) -> dict[str, Any]:
    """Build one ledger card dict, including liquid vs non-liquid label."""
    liq = liquidity_class_for_domain(account.account_domain)
    labels = spend_labels or {}
    return {
        "institution": account.institution,
        "account_type": account.account_type.value,
        "account_domain": account.account_domain.value,
        "liquidity_class": liq,
        "liquidity_label": liquidity_label(liq),
        "account_mask": account.account_mask,
        "statement_id": str(statement.statement_id),
        "start_date": statement.statement_start_date.isoformat(),
        "end_date": statement.statement_end_date.isoformat(),
        "opening_balance_cents": statement.opening_balance_cents,
        "closing_balance_cents": statement.closing_balance_cents,
        "net_change_cents": statement.net_change_cents,
        "spend_categories": [
            {"slug": cat.slug, "display_name": cat.display_name}
            for cat in (spend_categories or [])
        ],
        "transactions": [
            {
                "transaction_id": str(txn.transaction_id),
                "post_date": txn.post_date.isoformat(),
                "category": txn.transaction_category.value,
                "description": txn.description,
                "payee": txn.payee,
                "amount_cents": txn.amount_cents,
                "spend_category_slug": (
                    labels[txn.transaction_id].slug
                    if txn.transaction_id in labels
                    else ""
                ),
                "spend_category_display": (
                    labels[txn.transaction_id].display_name
                    if txn.transaction_id in labels
                    else "Uncategorized"
                ),
            }
            for txn in transactions
        ],
        "holdings": [
            {
                "symbol": holding.symbol,
                "description": holding.description,
                "quantity_nanos": holding.quantity_nanos,
                "market_value_cents": holding.market_value_cents,
            }
            for holding in holdings
        ],
    }


def _ledger_blocks_for_run(run_id: UUID) -> list[dict[str, Any]]:
    """Build templated ledger dicts for every statement on a run."""
    blocks: list[dict[str, Any]] = []
    with get_db_connection() as conn:
        categories = list_spend_categories(conn)
        for account, statement, _txn_count in get_run_statements(conn, run_id):
            loaded = get_canonical_statement(conn, statement.statement_id)
            if loaded is None:
                continue
            _stmt, _summary, transactions = loaded
            holdings = get_statement_holdings(conn, statement.statement_id)
            labels = get_labels_by_transaction_ids(
                conn, [txn.transaction_id for txn in transactions]
            )
            blocks.append(
                _ledger_block(
                    account,
                    statement,
                    transactions,
                    holdings,
                    spend_labels=labels,
                    spend_categories=categories,
                )
            )
    return blocks


def _ledger_blocks_recent(*, limit: int = 5) -> list[dict[str, Any]]:
    """Build templated ledger dicts for the newest statements."""
    blocks: list[dict[str, Any]] = []
    with get_db_connection() as conn:
        categories = list_spend_categories(conn)
        recent = list_recent_statements(conn, limit=limit)
        for account, statement, _txn_count in recent:
            loaded = get_canonical_statement(conn, statement.statement_id)
            if loaded is None:
                continue
            _stmt, _summary, transactions = loaded
            holdings = get_statement_holdings(conn, statement.statement_id)
            labels = get_labels_by_transaction_ids(
                conn, [txn.transaction_id for txn in transactions]
            )
            blocks.append(
                _ledger_block(
                    account,
                    statement,
                    transactions,
                    holdings,
                    spend_labels=labels,
                    spend_categories=categories,
                )
            )
    return blocks


def _parse_pie_form_year_month(pie_year: str, pie_month: str) -> tuple[int, int]:
    try:
        year = int(str(pie_year).strip())
        month = int(str(pie_month).strip())
    except (TypeError, ValueError) as exc:
        raise TokenError("PIE_MONTH_INVALID: pie_year/pie_month must be ints") from exc
    if year < 1970 or year > 2100 or month < 1 or month > 12:
        raise TokenError("PIE_MONTH_INVALID: out of range")
    return year, month


def _parse_optional_statement_id(raw: str) -> UUID | None:
    stripped = str(raw or "").strip()
    if not stripped:
        return None
    try:
        return UUID(stripped)
    except ValueError as exc:
        raise TokenError(f"Invalid statement_id: {stripped}") from exc


def _optional_pie_year_month(
    pie_year: str, pie_month: str
) -> tuple[int | None, int | None]:
    """Parse month fields when present; empty pair is allowed for statement scope."""
    y_raw = str(pie_year or "").strip()
    m_raw = str(pie_month or "").strip()
    if not y_raw and not m_raw:
        return None, None
    return _parse_pie_form_year_month(y_raw, m_raw)


def _default_suggest_year_month(
    ledgers: list[dict[str, Any]],
) -> tuple[int, int]:
    """Prefer the newest ledger end month; fall back to a fixed dogfood month."""
    end_dates: list[str] = []
    for block in ledgers:
        end = block.get("end_date")
        if isinstance(end, str) and len(end) >= 7:
            end_dates.append(end)
    if end_dates:
        latest = max(end_dates)
        return int(latest[0:4]), int(latest[5:7])
    return 2026, 10


def _suggest_context_idle(
    *,
    year: int,
    month: int,
    statement_id: UUID | None = None,
    categories: list[Any] | None = None,
) -> dict[str, Any]:
    with get_db_connection() as conn:
        cats = categories if categories is not None else list_spend_categories(conn)
        if statement_id is not None:
            unlabeled, opaque, suggestable = statement_scope_counts(
                conn, statement_id=statement_id
            )
        else:
            unlabeled, opaque, suggestable = month_scope_counts(
                conn, year=year, month=month
            )
    return {
        "has_run": False,
        "batch_id": "",
        "pie_year": year,
        "pie_month": month,
        "statement_id": str(statement_id) if statement_id is not None else "",
        "unlabeled_count": unlabeled,
        "opaque_count": opaque,
        "suggestable_count": suggestable,
        "vault_available": False,
        "vault_skipped_reason": None,
        "rule_groups": [],
        "vault_groups": [],
        "categories": [{"slug": c.slug, "display_name": c.display_name} for c in cats],
    }


def _suggest_context_from_batch(
    batch: SuggestBatch, *, categories: list[Any]
) -> dict[str, Any]:
    return {
        "has_run": True,
        "batch_id": str(batch.batch_id),
        "pie_year": batch.pie_year if batch.pie_year is not None else "",
        "pie_month": batch.pie_month if batch.pie_month is not None else "",
        "statement_id": (
            str(batch.statement_id) if batch.statement_id is not None else ""
        ),
        "unlabeled_count": batch.unlabeled_count,
        "opaque_count": batch.opaque_count,
        "suggestable_count": batch.suggestable_count,
        "vault_available": batch.vault_available,
        "vault_skipped_reason": batch.vault_skipped_reason,
        "rule_groups": [
            {
                "group_key": g.group_key,
                "payee_display": g.payee_display,
                "proposed_slug": g.proposed_slug,
                "display_name": g.display_name,
                "origin": g.origin,
                "evidence": g.evidence,
                "txn_count": g.txn_count,
                "abs_cents_total": g.abs_cents_total,
            }
            for g in batch.rule_groups
        ],
        "vault_groups": [
            {
                "group_key": g.group_key,
                "payee_display": g.payee_display,
                "proposed_slug": g.proposed_slug,
                "display_name": g.display_name,
                "origin": g.origin,
                "evidence": g.evidence,
                "txn_count": g.txn_count,
                "abs_cents_total": g.abs_cents_total,
            }
            for g in batch.vault_groups
        ],
        "categories": [
            {"slug": c.slug, "display_name": c.display_name} for c in categories
        ],
    }


def _render_suggest_panel(suggest: dict[str, Any]) -> str:
    return env.get_template("ledger_suggest_panel.html").render(suggest=suggest)


def _render_ledger_html(
    *,
    ledgers: list[dict[str, Any]],
    run_id: UUID | None = None,
    adapter_id: str | None = None,
    back_href: str = "/api/v1/dashboard/overview",
    back_label: str = "Back to overview",
    suggest: dict[str, Any] | None = None,
    suggest_statement_id: UUID | None = None,
) -> str:
    if not ledgers:
        return env.get_template("ledger_empty.html").render()
    year, month = _default_suggest_year_month(ledgers)
    # Q3: statement ledger gets statement-scoped Suggest CTA; multi keeps month.
    if suggest is not None:
        suggest_ctx = suggest
    elif suggest_statement_id is not None:
        suggest_ctx = _suggest_context_idle(
            year=year, month=month, statement_id=suggest_statement_id
        )
    else:
        suggest_ctx = _suggest_context_idle(year=year, month=month)
    return env.get_template("ledger_result.html").render(
        ledgers=ledgers,
        run_id=str(run_id) if run_id else None,
        adapter_id=adapter_id or "",
        back_href=back_href,
        back_label=back_label,
        suggest=suggest_ctx,
    )


def _suggest_error_response(exc: TokenError) -> HTMLResponse:
    text = str(exc)
    code = "SUGGEST_REJECTED"
    if "PIE_MONTH_INVALID" in text:
        code = "PIE_MONTH_INVALID"
    elif "SUGGEST_SCOPE_REQUIRED" in text:
        code = "SUGGEST_SCOPE_REQUIRED"
    elif "STATEMENT_NOT_FOUND" in text:
        code = "STATEMENT_NOT_FOUND"
    elif "SPEND_CATEGORY_UNKNOWN" in text:
        code = "SPEND_CATEGORY_UNKNOWN"
    elif "OPAQUE_PAYEE_INELIGIBLE" in text:
        code = "OPAQUE_PAYEE_INELIGIBLE"
    elif "SUGGEST_BATCH_NOT_FOUND" in text:
        code = "SUGGEST_BATCH_NOT_FOUND"
    elif "SUGGEST_GROUP_NOT_FOUND" in text:
        code = "SUGGEST_GROUP_NOT_FOUND"
    logger.warning(
        "Spend suggest action rejected",
        extra={"error_code": code, "error_type": type(exc).__name__},
    )
    return HTMLResponse(
        content=env.get_template("upload_error.html").render(
            error_code=code,
            detail=text,
        ),
        status_code=status.HTTP_400_BAD_REQUEST,
    )


def _reload_suggest_panel(
    *,
    batch_id: UUID,
    pie_year: str,
    pie_month: str,
    statement_id_raw: str,
    vault_available: str,
) -> dict[str, Any]:
    """Shared Accept/Reject panel reload (Q4: prefer statement when present)."""
    stmt = _parse_optional_statement_id(statement_id_raw)
    year, month = _optional_pie_year_month(pie_year, pie_month)
    vault_up = vault_available.strip() == "1"
    with get_db_connection() as conn:
        categories = list_spend_categories(conn)
        batch = load_batch(
            conn,
            batch_id=batch_id,
            year=year,
            month=month,
            statement_id=stmt,
            vault_available=vault_up,
            vault_skipped_reason=None if vault_up else "jarvis_unavailable",
        )
        return _suggest_context_from_batch(batch, categories=categories)


@router.post(
    "/ledger/suggest/run",
    response_class=HTMLResponse,
    responses={400: {"description": "Invalid scope or missing HTMX"}},
)
def post_ledger_suggest_run(
    request: Request,
    pie_year: Annotated[str, Form()] = "",
    pie_month: Annotated[str, Form()] = "",
    statement_id: Annotated[str, Form()] = "",
) -> HTMLResponse:
    """Stage rule (+ optional Vault) suggestions for month or statement scope."""
    _require_htmx(request)
    try:
        stmt = _parse_optional_statement_id(statement_id)
        year, month = _optional_pie_year_month(pie_year, pie_month)
        with get_db_connection() as conn:
            # Q4: prefer statement when dual scope is sent.
            batch = run_suggest(conn, year=year, month=month, statement_id=stmt)
            categories = list_spend_categories(conn)
            ctx = _suggest_context_from_batch(batch, categories=categories)
    except TokenError as exc:
        return _suggest_error_response(exc)
    return HTMLResponse(content=_render_suggest_panel(ctx))


@router.post(
    "/ledger/suggest/accept",
    response_class=HTMLResponse,
    responses={400: {"description": "Invalid accept payload or missing HTMX"}},
)
def post_ledger_suggest_accept(
    request: Request,
    batch_id: Annotated[str, Form()] = "",
    group_key: Annotated[str, Form()] = "",
    slug: Annotated[str, Form()] = "",
    pie_year: Annotated[str, Form()] = "",
    pie_month: Annotated[str, Form()] = "",
    statement_id: Annotated[str, Form()] = "",
    vault_available: Annotated[str, Form()] = "0",
) -> HTMLResponse:
    """Accept one suggestion group; rewrite panel from remaining staging."""
    _require_htmx(request)
    try:
        bid = UUID(batch_id.strip())
        with get_db_connection() as conn:
            accept_suggestion_group(
                conn, batch_id=bid, group_key=group_key.strip(), slug=slug
            )
        ctx = _reload_suggest_panel(
            batch_id=bid,
            pie_year=pie_year,
            pie_month=pie_month,
            statement_id_raw=statement_id,
            vault_available=vault_available,
        )
    except (TokenError, ValueError) as exc:
        if isinstance(exc, ValueError):
            return _suggest_error_response(TokenError(f"Invalid batch_id: {exc}"))
        return _suggest_error_response(exc)
    return HTMLResponse(content=_render_suggest_panel(ctx))


@router.post(
    "/ledger/suggest/reject",
    response_class=HTMLResponse,
    responses={400: {"description": "Invalid reject payload or missing HTMX"}},
)
def post_ledger_suggest_reject(
    request: Request,
    batch_id: Annotated[str, Form()] = "",
    group_key: Annotated[str, Form()] = "",
    pie_year: Annotated[str, Form()] = "",
    pie_month: Annotated[str, Form()] = "",
    statement_id: Annotated[str, Form()] = "",
    vault_available: Annotated[str, Form()] = "0",
) -> HTMLResponse:
    """Reject one suggestion group (staging only)."""
    _require_htmx(request)
    try:
        bid = UUID(batch_id.strip())
        with get_db_connection() as conn:
            reject_suggestion_group(conn, batch_id=bid, group_key=group_key.strip())
        ctx = _reload_suggest_panel(
            batch_id=bid,
            pie_year=pie_year,
            pie_month=pie_month,
            statement_id_raw=statement_id,
            vault_available=vault_available,
        )
    except (TokenError, ValueError) as exc:
        if isinstance(exc, ValueError):
            return _suggest_error_response(TokenError(f"Invalid batch_id: {exc}"))
        return _suggest_error_response(exc)
    return HTMLResponse(content=_render_suggest_panel(ctx))


@router.post(
    "/ledger/suggest/accept-all-rules",
    response_class=HTMLResponse,
    responses={400: {"description": "Invalid batch or missing HTMX"}},
)
def post_ledger_suggest_accept_all_rules(
    request: Request,
    batch_id: Annotated[str, Form()] = "",
    pie_year: Annotated[str, Form()] = "",
    pie_month: Annotated[str, Form()] = "",
    statement_id: Annotated[str, Form()] = "",
    vault_available: Annotated[str, Form()] = "0",
) -> HTMLResponse:
    """Accept every staged rule group. Never bulk-accepts Vault."""
    _require_htmx(request)
    try:
        bid = UUID(batch_id.strip())
        with get_db_connection() as conn:
            accept_all_rule_suggestions(conn, batch_id=bid)
        ctx = _reload_suggest_panel(
            batch_id=bid,
            pie_year=pie_year,
            pie_month=pie_month,
            statement_id_raw=statement_id,
            vault_available=vault_available,
        )
    except (TokenError, ValueError) as exc:
        if isinstance(exc, ValueError):
            return _suggest_error_response(TokenError(f"Invalid batch_id: {exc}"))
        return _suggest_error_response(exc)
    return HTMLResponse(content=_render_suggest_panel(ctx))


@router.post(
    "/ledger/suggest/reject-all-vault",
    response_class=HTMLResponse,
    responses={400: {"description": "Invalid batch or missing HTMX"}},
)
def post_ledger_suggest_reject_all_vault(
    request: Request,
    batch_id: Annotated[str, Form()] = "",
    pie_year: Annotated[str, Form()] = "",
    pie_month: Annotated[str, Form()] = "",
    statement_id: Annotated[str, Form()] = "",
    vault_available: Annotated[str, Form()] = "0",
) -> HTMLResponse:
    """Drop all Vault-staged suggestions for the batch."""
    _require_htmx(request)
    try:
        bid = UUID(batch_id.strip())
        with get_db_connection() as conn:
            reject_all_vault_suggestions(conn, batch_id=bid)
        ctx = _reload_suggest_panel(
            batch_id=bid,
            pie_year=pie_year,
            pie_month=pie_month,
            statement_id_raw=statement_id,
            vault_available=vault_available,
        )
    except (TokenError, ValueError) as exc:
        if isinstance(exc, ValueError):
            return _suggest_error_response(TokenError(f"Invalid batch_id: {exc}"))
        return _suggest_error_response(exc)
    return HTMLResponse(content=_render_suggest_panel(ctx))


@router.post(
    "/ledger/label",
    response_class=HTMLResponse,
    responses={400: {"description": "Unknown slug/txn, or missing HTMX"}},
)
def post_ledger_spend_label(
    request: Request,
    transaction_id: Annotated[str, Form()],
    statement_id: Annotated[str, Form()],
    spend_category_slug: Annotated[str, Form()] = "",
) -> HTMLResponse:
    """Assign or clear a manual spend category on one ledger transaction."""
    _require_htmx(request)

    origin = (request.query_params.get("from") or "").strip().lower()
    try:
        txn_uuid = UUID(transaction_id.strip())
        stmt_uuid = UUID(statement_id.strip())
    except ValueError:
        return HTMLResponse(
            content=env.get_template("upload_error.html").render(
                error_code="INVALID_LABEL_IDS",
                detail="transaction_id and statement_id must be UUIDs.",
            ),
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    slug = spend_category_slug.strip()
    try:
        with get_db_connection() as conn:
            if slug:
                set_manual_label(conn, transaction_id=txn_uuid, slug=slug)
            else:
                clear_manual_label(conn, transaction_id=txn_uuid)
            loaded = get_canonical_statement(conn, stmt_uuid)
            if loaded is None:
                return HTMLResponse(
                    content=env.get_template("upload_error.html").render(
                        error_code="STATEMENT_NOT_FOUND",
                        detail="No statement exists for the requested id.",
                    ),
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            statement, _summary, transactions = loaded
            account = None
            for acc, stmt, _count in get_run_statements(conn, statement.run_id):
                if stmt.statement_id == stmt_uuid:
                    account = acc
                    break
            if account is None:
                return HTMLResponse(
                    content=env.get_template("upload_error.html").render(
                        error_code="STATEMENT_NOT_FOUND",
                        detail="Statement account header could not be resolved.",
                    ),
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            holdings = get_statement_holdings(conn, stmt_uuid)
            categories = list_spend_categories(conn)
            labels = get_labels_by_transaction_ids(
                conn, [txn.transaction_id for txn in transactions]
            )
            block = _ledger_block(
                account,
                statement,
                transactions,
                holdings,
                spend_labels=labels,
                spend_categories=categories,
            )
    except TokenError as exc:
        code = "SPEND_LABEL_REJECTED"
        text = str(exc)
        if "SPEND_CATEGORY_UNKNOWN" in text:
            code = "SPEND_CATEGORY_UNKNOWN"
        elif "TRANSACTION_NOT_FOUND" in text:
            code = "TRANSACTION_NOT_FOUND"
        elif "SPEND_CATEGORY_SLUG_REQUIRED" in text:
            code = "SPEND_CATEGORY_SLUG_REQUIRED"
        logger.warning(
            "Spend label rejected",
            extra={"error_code": code, "error_type": type(exc).__name__},
        )
        return HTMLResponse(
            content=env.get_template("upload_error.html").render(
                error_code=code,
                detail=text,
            ),
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    if origin == "history":
        back_href = "/api/v1/dashboard/statements/history"
        back_label = "Back to statement history"
    elif origin == "statements":
        back_href = "/api/v1/dashboard/statements"
        back_label = "Back to statements"
    else:
        back_href = "/api/v1/dashboard/overview"
        back_label = "Back to overview"

    return HTMLResponse(
        content=_render_ledger_html(
            ledgers=[block],
            back_href=back_href,
            back_label=back_label,
            suggest_statement_id=stmt_uuid,
        )
    )


@router.get(
    "/statements/{statement_id}",
    response_class=HTMLResponse,
    responses={400: {"description": "Unknown statement or missing HTMX"}},
)
async def get_statement_ledger(
    request: Request,
    statement_id: UUID,
) -> HTMLResponse:
    """Drill-in: templated transaction ledger for one statement."""
    _require_htmx(request)

    # Query param `from` is reserved in Python; read it from the request.
    origin = (request.query_params.get("from") or "").strip().lower()

    logger.info(
        "Dashboard statement drill-in",
        extra={"statement_id": str(statement_id), "from_view": origin or "default"},
    )

    try:
        with get_db_connection() as conn:
            loaded = get_canonical_statement(conn, statement_id)
            if loaded is None:
                return HTMLResponse(
                    content=env.get_template("upload_error.html").render(
                        error_code="STATEMENT_NOT_FOUND",
                        detail="No statement exists for the requested id.",
                    ),
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            statement, _summary, transactions = loaded
            account = None
            for acc, stmt, _count in get_run_statements(conn, statement.run_id):
                if stmt.statement_id == statement_id:
                    account = acc
                    break
            if account is None:
                return HTMLResponse(
                    content=env.get_template("upload_error.html").render(
                        error_code="STATEMENT_NOT_FOUND",
                        detail="Statement account header could not be resolved.",
                    ),
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            holdings = get_statement_holdings(conn, statement_id)
            categories = list_spend_categories(conn)
            labels = get_labels_by_transaction_ids(
                conn, [txn.transaction_id for txn in transactions]
            )
            block = _ledger_block(
                account,
                statement,
                transactions,
                holdings,
                spend_labels=labels,
                spend_categories=categories,
            )
    except Exception as exc:  # noqa: BLE001
        logger.error(
            "Dashboard statement drill-in failed",
            extra={"error_type": type(exc).__name__},
        )
        return HTMLResponse(
            content=env.get_template("upload_error.html").render(
                error_code="LEDGER_QUERY_FAILED",
                detail="Could not load statement ledger from the Vault database.",
            ),
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    if origin == "history":
        back_href = "/api/v1/dashboard/statements/history"
        back_label = "Back to statement history"
    elif origin == "statements":
        back_href = "/api/v1/dashboard/statements"
        back_label = "Back to statements"
    else:
        back_href = "/api/v1/dashboard/overview"
        back_label = "Back to overview"

    return HTMLResponse(
        content=_render_ledger_html(
            ledgers=[block],
            back_href=back_href,
            back_label=back_label,
            suggest_statement_id=statement_id,
        )
    )
