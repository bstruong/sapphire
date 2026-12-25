#!/usr/bin/env python3
"""QA: readiness fails closed when Postgres is unreachable.

Happy path: /api/v1/health and /api/v1/live return HTTP 200.
Negative path: /api/v1/health returns HTTP 503 while /api/v1/live stays 200.

Usage:
    uv run python scripts/qa_health_readiness.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import patch

import psycopg
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.api.app import create_app
from app.db.connection import init_db


def _pass(name: str, detail: str = "") -> None:
    print(f"  [PASS] {name}" + (f": {detail}" if detail else ""))


def _fail(name: str, detail: str = "") -> None:
    print(f"  [FAIL] {name}" + (f": {detail}" if detail else ""))
    raise AssertionError(f"{name}: {detail}")


def _db_down() -> None:
    raise psycopg.OperationalError("connection refused")


def main() -> int:
    print("QA: health readiness fail-closed")
    print("-" * 65)
    init_db()
    client = TestClient(create_app())

    health = client.get("/api/v1/health")
    if health.status_code != 200 or health.json().get("database") != "connected":
        _fail("healthy readiness", f"status={health.status_code} body={health.text}")
    _pass("healthy readiness", "GET /api/v1/health -> 200 connected")

    live = client.get("/api/v1/live")
    if live.status_code != 200 or live.json().get("status") != "ok":
        _fail("liveness", f"status={live.status_code} body={live.text}")
    _pass("liveness", "GET /api/v1/live -> 200")

    with patch("app.api.routes.get_db_connection", _db_down):
        degraded = client.get("/api/v1/health")
        if degraded.status_code != 503:
            _fail(
                "readiness fail-closed",
                f"expected 503, got {degraded.status_code}",
            )
        body = degraded.json()
        if body.get("status") != "degraded" or body.get("database") != "error":
            _fail("readiness fail-closed body", str(body))
        _pass("readiness fail-closed", "GET /api/v1/health -> 503 degraded")

        live_down = client.get("/api/v1/live")
        if live_down.status_code != 200:
            _fail("liveness with db down", f"status={live_down.status_code}")
        _pass("liveness with db down", "GET /api/v1/live -> 200")

    print("-" * 65)
    print("[PASS] health readiness fail-closed")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except AssertionError:
        print("[FAIL] health readiness fail-closed")
        raise SystemExit(1) from None
