#!/usr/bin/env python3
"""QA: Bet 4.1 dashboard package skeleton. Run: uv run python scripts/qa_dashboard_package_skeleton.py"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def check(label: str, ok: bool) -> None:
    print(("[PASS]" if ok else "[FAIL]") + f" {label}")
    if not ok:
        raise SystemExit(1)


def main() -> None:
    print("QA: dashboard package skeleton (Bet 4.1)\n" + "-" * 60)
    pkg = ROOT / "app" / "api" / "dashboard"
    shared = (pkg / "shared.py").read_text(encoding="utf-8")
    init = (pkg / "__init__.py").read_text(encoding="utf-8")
    check(
        "1. package dir; no legacy dashboard.py",
        pkg.is_dir() and not (ROOT / "app/api/dashboard.py").exists(),
    )
    check(
        "2. shared.py owns HX gate + _require_htmx",
        "def _require_htmx" in shared and "HX-Request" in shared,
    )
    check(
        "3. serve_dashboard + shared import + prefix",
        "def serve_dashboard" in init
        and "from app.api.dashboard.shared import" in init
        and 'prefix="/api/v1/dashboard"' in init,
    )

    from app.api.app import create_app
    from app.api.dashboard import dashboard_api, router
    from app.api.dashboard.shared import _require_htmx, env

    app = create_app()
    check(
        "4. /dashboard + /overview URLs unchanged",
        app.url_path_for("serve_dashboard") == "/dashboard"
        and app.url_path_for("get_account_overview") == "/api/v1/dashboard/overview",
    )
    check(
        "5. router exports + shared helpers",
        router is not None
        and dashboard_api is not None
        and env is not None
        and callable(_require_htmx),
    )
    print("-" * 60 + "\n[PASS] dashboard package skeleton OK")
    sys.exit(0)


if __name__ == "__main__":
    main()
