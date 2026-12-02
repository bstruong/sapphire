"""Bet 5: ledger suggest/label handlers must be sync (no event-loop DB)."""

from __future__ import annotations

import inspect

from app.api.dashboard import ledger as ledger_mod


def test_ledger_suggest_and_label_handlers_are_sync() -> None:
    for name in (
        "post_ledger_suggest_run",
        "post_ledger_suggest_accept",
        "post_ledger_suggest_reject",
        "post_ledger_suggest_accept_all_rules",
        "post_ledger_suggest_reject_all_vault",
        "post_ledger_spend_label",
    ):
        fn = getattr(ledger_mod, name)
        assert not inspect.iscoroutinefunction(fn), f"{name} must be sync"
