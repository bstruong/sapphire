#!/usr/bin/env python3
"""QA: Bet 5 sync handlers on hot upload paths.

Run: uv run python scripts/qa_dashboard_async_sync_handlers.py
"""

from __future__ import annotations

import inspect
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def check(label: str, ok: bool) -> None:
    print(("[PASS]" if ok else "[FAIL]") + f" {label}")
    if not ok:
        raise SystemExit(1)


def main() -> None:
    print("QA: dashboard sync I/O (Bet 5 — upload)\n" + "-" * 60)

    agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    check(
        "1. AGENTS documents Dashboard sync I/O (Bet 5)",
        "Dashboard sync I/O (Bet 5)" in agents and "UploadFile.file.read()" in agents,
    )

    upload_src = (ROOT / "app/api/dashboard/upload.py").read_text(encoding="utf-8")
    check(
        "2. ingest uses upload.file.read() (not await upload.read)",
        "upload.file.read()" in upload_src and "await upload.read()" not in upload_src,
    )

    from app.api.dashboard import upload as upload_mod

    for name in (
        "_collect_upload_files",
        "_ingest_upload_to_batch_item",
        "_upload_single_statement_html",
        "upload_statement_html",
        "upload_statement_item_json",
    ):
        check(
            f"3. {name} is sync",
            not inspect.iscoroutinefunction(getattr(upload_mod, name)),
        )

    check(
        "4. upload_summary_html may stay async (JSON body only)",
        inspect.iscoroutinefunction(upload_mod.upload_summary_html),
    )

    from fastapi.testclient import TestClient

    from app.api.app import create_app

    res = TestClient(create_app()).post("/api/v1/dashboard/upload")
    check("5. /upload without HX-Request fails loud (400)", res.status_code == 400)

    print("-" * 60)
    print("All Bet 5 upload sync checks passed.")
    sys.exit(0)


if __name__ == "__main__":
    main()
