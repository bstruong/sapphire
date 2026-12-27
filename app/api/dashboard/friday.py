import logging
import os
from html import escape

from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import HTMLResponse

from app.api.dashboard.shared import _require_htmx
from app.core.inference import VaultInferenceClient
from app.models.exceptions import InferenceConnectionError, InferenceError

logger = logging.getLogger(__name__)
router = APIRouter()

SYSTEM_PROMPT = (
    "You are FRIDAY, Sapphire's read-only assistant. Help users understand Sapphire. "
    "You have no access to their financial data. Never claim to modify data."
)


def _error(status: int, detail: str) -> HTTPException:
    logger.warning("FRIDAY chat rejected", extra={"status_code": status})
    return HTTPException(status_code=status, detail=detail)


@router.post("/friday", response_class=HTMLResponse)
def ask_friday(request: Request, question: str = Form("")) -> HTMLResponse:
    _require_htmx(request)
    question = question.strip()
    if not question or len(question) > 2000:
        raise _error(400, "Question must contain 1 to 2000 characters.")
    url = os.environ.get("VAULT_INFERENCE_URL", "").strip()
    if not url.startswith(("http://", "https://")):
        raise _error(503, "FRIDAY requires a configured VAULT_INFERENCE_URL.")
    try:
        client = VaultInferenceClient(base_url=url)
    except ValueError as exc:
        raise _error(503, "FRIDAY inference configuration is invalid.") from exc

    try:
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        messages.append({"role": "user", "content": question})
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
