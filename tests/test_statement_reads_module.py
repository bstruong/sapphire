"""Bet 8: statement list reads live in statement_reads with repository re-exports."""

from __future__ import annotations

import app.db.repository as repo_mod
import app.db.statement_reads as reads_mod


def test_list_recent_statements_reexported_from_repository() -> None:
    assert repo_mod.list_recent_statements is reads_mod.list_recent_statements


def test_row_helper_shared_for_history_in_repository() -> None:
    assert repo_mod._row_to_statement_tuple is reads_mod._row_to_statement_tuple
