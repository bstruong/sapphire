import json
import logging
import os
from datetime import date
from html import escape

import psycopg
from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import HTMLResponse

from app.api.dashboard.shared import _require_htmx
from app.core.inference import VaultInferenceClient
from app.db.connection import get_connection
from app.mcp.cloud_tools import CloudToolError, get_financial_summary
from app.models.exceptions import InferenceConnectionError, InferenceError

logger = logging.getLogger(__name__)
router = APIRouter()
_TOTALS_SQL = (
    "SELECT COUNT(*), "
    "COALESCE(SUM(CASE WHEN transaction_category = 'deposit' "
    "THEN amount_cents ELSE 0 END), 0), "
    "COALESCE(SUM(CASE WHEN transaction_category = 'purchase' "
    "THEN amount_cents ELSE 0 END), 0), "
    "COALESCE(SUM(CASE WHEN transaction_category = 'withdrawal' "
    "THEN amount_cents ELSE 0 END), 0) FROM transactions "
    "WHERE (%s::date IS NULL OR post_date >= %s) "
    "AND (%s::date IS NULL OR post_date <= %s)"
)
_SPEND_SQL = (
    "SELECT COALESCE(c.slug, 'uncategorized'), SUM(ABS(t.amount_cents))::bigint "
    "FROM transactions t LEFT JOIN transaction_spend_labels l "
    "ON l.transaction_id = t.transaction_id LEFT JOIN spend_categories c "
    "ON c.spend_category_id = l.spend_category_id WHERE t.amount_cents < 0 "
    "AND (%s::date IS NULL OR t.post_date >= %s) "
    "AND (%s::date IS NULL OR t.post_date <= %s) GROUP BY 1 ORDER BY 2 DESC, 1"
)

SYSTEM_PROMPT = (
    "You are FRIDAY, Sapphire's read-only assistant. Answer only from the supplied "
    "aggregates; fields ending in _cents are integer US cents. Optional start_date "
    "and end_date bound post_date inclusively. Say when the data cannot answer the "
    "question. Never claim to modify data."
)


def _error(status: int, detail: str) -> HTTPException:
    logger.warning("FRIDAY chat rejected", extra={"status_code": status})
    return HTTPException(status_code=status, detail=detail)


def _parse_iso_date(raw: str) -> date | None:
    value = raw.strip()
    if not value:
        return None
    try:
        parsed = date.fromisoformat(value)
    except ValueError as exc:
        raise _error(400, "Dates must use YYYY-MM-DD.") from exc
    if parsed.isoformat() != value:
        raise _error(400, "Dates must use YYYY-MM-DD.")
    return parsed


def _query(sql: str, start: date | None, end: date | None) -> list[tuple]:
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, (start, start, end, end))
            return list(cur.fetchall())
    finally:
        conn.close()


def _load_context(
    start: date | None, end: date | None, group_by: str
) -> dict[str, object]:
    if start is None and end is None:
        totals = get_financial_summary("transaction_category")["totals"]
    else:
        row = _query(_TOTALS_SQL, start, end)[0]
        totals = {
            "total_transactions": int(row[0]),
            "total_deposits_cents": int(row[1]),
            "total_purchases_cents": int(row[2]),
            "total_withdrawals_cents": int(row[3]),
        }
    payload: dict[str, object] = {"aggregates": totals}
    if start is not None:
        payload["start_date"] = start.isoformat()
    if end is not None:
        payload["end_date"] = end.isoformat()
    if group_by:
        payload["group_by"] = group_by
        payload["spend_categories"] = [
            {"slug": str(slug), "spend_cents": int(cents)}
            for slug, cents in _query(_SPEND_SQL, start, end)
        ]
    return payload


@router.post("/friday", response_class=HTMLResponse)
def ask_friday(
    request: Request,
    question: str = Form(""),
    start_date: str = Form(""),
    end_date: str = Form(""),
    group_by: str = Form(""),
) -> HTMLResponse:
    _require_htmx(request)
    question = question.strip()
    if not question or len(question) > 2000:
        raise _error(400, "Question must contain 1 to 2000 characters.")
    start, end = _parse_iso_date(start_date), _parse_iso_date(end_date)
    group_by = group_by.strip()
    if group_by not in ("", "spend_category"):
        raise _error(400, "group_by must be spend_category when set.")
    if start is not None and end is not None and start > end:
        raise _error(400, "start_date must be on or before end_date.")
    url = os.environ.get("VAULT_INFERENCE_URL", "").strip()
    if not url.startswith(("http://", "https://")):
        raise _error(503, "FRIDAY requires a configured VAULT_INFERENCE_URL.")
    try:
        client = VaultInferenceClient(base_url=url)
    except ValueError as exc:
        raise _error(503, "FRIDAY inference configuration is invalid.") from exc
    try:
        payload = _load_context(start, end, group_by)
        payload["question"] = question
    except (psycopg.Error, CloudToolError) as exc:
        raise _error(503, "Could not load the Vault summary.") from exc
    try:
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        messages.append({"role": "user", "content": json.dumps(payload)})
        response = client.chat_completion(messages)
        answer = response["choices"][0]["message"]["content"]
        if not isinstance(answer, str) or not answer.strip():
            raise InferenceError("Invalid FRIDAY response.")
    except (InferenceError, KeyError, IndexError, TypeError, AttributeError) as exc:
        status = 503 if isinstance(exc, InferenceConnectionError) else 502
        raise _error(status, "FRIDAY could not get an inference response.") from exc
    logger.info("FRIDAY chat completed", extra={"question_length": len(question)})
    html = f'<div id="friday-response" role="status"><p>{escape(answer)}</p></div>'
    return HTMLResponse(html)
