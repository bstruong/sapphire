"""Shared HTMX dashboard helpers: Jinja env and HTMX request gate.

Surface routers (overview, budget, …) import from here once extracted.
Mutation scope: intentionally out of mutmut (``app/api/*``).
"""

from __future__ import annotations

from pathlib import Path

from fastapi import HTTPException, Request, status
from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.presentation.label_format import format_snake_label
from app.presentation.money_format import format_usd_cents

TEMPLATES_DIR = Path(__file__).resolve().parents[2] / "templates"

env = Environment(
    loader=FileSystemLoader(str(TEMPLATES_DIR)),
    autoescape=select_autoescape(enabled_extensions=["html"]),
)
env.filters["usd_cents"] = format_usd_cents
env.filters["human_label"] = format_snake_label


def _require_htmx(request: Request) -> None:
    hx_request = request.headers.get("HX-Request", "").lower()
    if hx_request != "true":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This endpoint requires an HTMX request (HX-Request: true).",
        )
