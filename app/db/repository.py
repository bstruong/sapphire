"""Repository compatibility facade (Bet 8 re-exports).

Persist/read helpers live in focused ``app.db`` modules; this module keeps
temporary re-exports so existing call sites and tests keep importing from
``app.db.repository``.
"""

from __future__ import annotations

from app.db.account_writes import (  # noqa: F401 — Bet 8 re-exports
    get_or_create_account,
)
from app.db.raw_persist import (  # noqa: F401 — Bet 8 re-exports
    persist_extraction_run,
    persist_raw_extraction,
    persist_raw_pages,
    persist_raw_payload,
    update_run_status,
)
from app.db.raw_reads import (  # noqa: F401 — Bet 8 re-exports
    get_canonical_ingest_by_sha256,
    get_extraction_run,
    get_raw_pages,
    get_raw_payload_by_sha256,
)
from app.db.statement_persist import (  # noqa: F401 — Bet 8 re-exports
    persist_canonical_statement,
)
from app.db.statement_reads import (  # noqa: F401 — Bet 8 re-exports
    _load_statement_summary,
    _row_to_statement_tuple,
    get_canonical_statement,
    get_run_statements,
    get_statement_holdings,
    list_accounts_with_statements,
    list_recent_statements,
    list_statement_history,
    list_statement_years,
)
