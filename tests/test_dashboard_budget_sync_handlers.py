"""Bet 5: budget handlers must be sync (no event-loop DB)."""

from __future__ import annotations

import inspect

from app.api.dashboard import budget as budget_mod


def test_budget_handlers_are_sync() -> None:
    for name in ("get_budget", "post_budget_envelope", "post_budget_assign"):
        fn = getattr(budget_mod, name)
        assert not inspect.iscoroutinefunction(fn), f"{name} must be sync"
