#!/usr/bin/env python3
"""QA Acceptance Script: Track 1 PR CI slim (Playwright cache + path-aware E2E).

Target Audience: Product Manager & Quality Assurance
Purpose:
    Verify PR CI policy without reading the workflow diff: Playwright browsers
    are cached (Chromium only), docs/.cursor/non-Python-script changes skip
    pytest + Playwright entirely, non-UI app changes keep coverage without E2E,
    UI-touching paths keep the coverage gate with E2E, and PR CI stays on
    ubuntu-latest.

Usage:
    uv run python scripts/qa_ci_pr_slim.py

Manual UI QA: not applicable (no user-visible UI).
"""

from __future__ import annotations

import sys
from pathlib import Path


def print_header(title: str) -> None:
    print(f"\n{'=' * 75}")
    print(f"[QA VERIFICATION] {title}")
    print(f"{'=' * 75}")


def assert_condition(name: str, passed: bool, detail: str = "") -> None:
    status = "[PASS]" if passed else "[FAIL]"
    print(f"{status} {name}")
    if detail:
        print(f"      Detail: {detail}")
    if not passed:
        raise AssertionError(f"QA Assertion Failed: {name} - {detail}")


def test_playwright_cache_policy(ci: str) -> None:
    print_header("1. Playwright browser cache (Chromium; avoid cold --with-deps)")
    assert_condition(
        "actions/cache@v4 restores ~/.cache/ms-playwright",
        "actions/cache@v4" in ci and "~/.cache/ms-playwright" in ci,
    )
    assert_condition(
        "Cache key includes chromium, runner OS, arch, and Playwright version",
        "playwright-chromium-${{ runner.os }}" in ci
        and "runner.arch" in ci
        and "steps.playwright.outputs.version" in ci,
    )
    assert_condition(
        "Cold install uses playwright install --with-deps chromium on cache miss",
        "cache-hit != 'true'" in ci and "playwright install --with-deps chromium" in ci,
    )
    assert_condition(
        "Cache hit installs Chromium OS deps only (playwright install-deps chromium)",
        "cache-hit == 'true'" in ci and "playwright install-deps chromium" in ci,
    )


def test_path_aware_e2e_skip(ci: str) -> None:
    print_header("2. Path-aware test + E2E skip (docs / non-Python scripts / non-UI)")
    assert_condition(
        "dorny/paths-filter@v3 drives needs_tests and needs_e2e",
        "dorny/paths-filter@v3" in ci and "needs_tests:" in ci and "needs_e2e:" in ci,
    )
    for path in (
        "app/**",
        "tests/**",
        "scripts/**/*.py",
        "pyproject.toml",
        "uv.lock",
        ".github/workflows/**",
    ):
        assert_condition(
            f"needs_tests includes {path}",
            path in ci,
            "App/tests/python-script/lockfile/workflow paths keep the coverage gate.",
        )
    for path in (
        "app/api/**",
        "app/templates/**",
        "app/static/**",
        "tests/test_e2e_dashboard.py",
    ):
        assert_condition(
            f"needs_e2e includes UI path {path}",
            path in ci,
            "UI surface paths keep Playwright + E2E.",
        )
    assert_condition(
        "Broad scripts/** and **/*.py are not used as E2E triggers",
        "scripts/**/*.py" in ci and "'**/*.py'" not in ci and '"**/*.py"' not in ci,
        "Shell-only script PRs (e.g. check-diff-size.sh) must not install Playwright.",
    )
    assert_condition(
        "Non-UI test path can run pytest without E2E",
        "--ignore=tests/test_e2e_dashboard.py" in ci and "needs_e2e != 'true'" in ci,
    )
    assert_condition(
        "Docs/non-code path waives required gate without Postgres",
        "name: Test Coverage Gate" in ci
        and "needs.changes.outputs.needs_tests" in ci
        and ("coverage gate waived" in ci or "Skipping pytest + Postgres" in ci),
    )
    assert_condition(
        "UI-touching path keeps coverage gate including E2E",
        "needs_e2e == 'true'" in ci
        and "needs_tests == 'true'" in ci
        and "--cov-fail-under=90" in ci,
    )
    assert_condition(
        "Pytest uses xdist without dropping ≥90% coverage",
        "-n 2" in ci
        and "--dist loadgroup" in ci
        and ci.count("--cov-fail-under=90") >= 2
        and "--cov=app" in ci,
        "Parallel workers + per-worker DBs; coverage gate unchanged.",
    )
    assert_condition(
        "Real pytest job is named Pytest + Coverage (Postgres lives there)",
        "name: Pytest + Coverage" in ci
        and "image: postgres:16" in ci
        and "image: postgres:15" not in ci,
    )


def test_hosting_and_scope(ci: str, nightly: str) -> None:
    print_header("3. Scope guards (Track 1 only)")
    assert_condition(
        "PR CI remains on ubuntu-latest (not self-hosted)",
        "runs-on: ubuntu-latest" in ci and "self-hosted" not in ci,
    )
    assert_condition(
        "PR CI does not run mutation",
        "check_mutation_score.py" not in ci and "mutation:" not in ci,
    )
    assert_condition(
        "mutation-nightly.yml left untouched by Track 1 policy checks",
        "check_mutation_score.py" in nightly
        and "--full-allowlist" in nightly
        and "--critical-only" in nightly,
        "Track 2 owns mutation redraw; this script only confirms nightly still exists.",
    )


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    print("=" * 75)
    print("SAPPHIRE Product Manager & QA Acceptance Test")
    print("   Feature: Track 1 PR CI slim (Playwright cache + path-aware E2E)")
    print("=" * 75)

    ci_path = root / ".github" / "workflows" / "ci.yml"
    nightly_path = root / ".github" / "workflows" / "mutation-nightly.yml"
    try:
        assert_condition("ci.yml exists", ci_path.is_file())
        assert_condition("mutation-nightly.yml exists", nightly_path.is_file())
        ci = ci_path.read_text(encoding="utf-8")
        nightly = nightly_path.read_text(encoding="utf-8")
        test_playwright_cache_policy(ci)
        test_path_aware_e2e_skip(ci)
        test_hosting_and_scope(ci, nightly)
        print("\n" + "=" * 75)
        print("QA RESULT: ALL ACCEPTANCE GATES PASSED")
        print("=" * 75)
        return 0
    except AssertionError as err:
        print("\n" + "=" * 75)
        print(f"QA RESULT: FAILED - {err}")
        print("=" * 75)
        return 1


if __name__ == "__main__":
    sys.exit(main())
