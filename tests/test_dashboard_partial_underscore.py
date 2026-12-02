"""Bet 7: include-only Jinja fragments use _ prefix."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TPL = ROOT / "app" / "templates"


def test_include_partials_use_underscore_prefix() -> None:
    assert (TPL / "_overview_history.html").is_file()
    assert (TPL / "_ledger_suggest_panel.html").is_file()
    assert not (TPL / "overview_history.html").exists()
    assert not (TPL / "ledger_suggest_panel.html").exists()


def test_shells_include_underscore_partials() -> None:
    overview = (TPL / "account_overview.html").read_text(encoding="utf-8")
    ledger = (TPL / "ledger_result.html").read_text(encoding="utf-8")
    assert "_overview_history.html" in overview
    assert "_ledger_suggest_panel.html" in ledger
