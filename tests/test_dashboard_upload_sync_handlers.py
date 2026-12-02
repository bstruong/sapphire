"""Bet 5: hot upload ingest handlers must be sync (no event-loop PDF/DB)."""

from __future__ import annotations

import inspect

from app.api.dashboard import upload as upload_mod


def test_upload_ingest_handlers_are_sync() -> None:
    for name in (
        "_collect_upload_files",
        "_ingest_upload_to_batch_item",
        "_upload_single_statement_html",
        "upload_statement_html",
        "upload_statement_item_json",
    ):
        fn = getattr(upload_mod, name)
        assert not inspect.iscoroutinefunction(fn), f"{name} must be sync"


def test_upload_summary_may_remain_async_for_json_body() -> None:
    """Summary only awaits request.json(); no PDF/DB on the event loop."""
    assert inspect.iscoroutinefunction(upload_mod.upload_summary_html)
