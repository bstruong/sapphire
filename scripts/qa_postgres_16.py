#!/usr/bin/env python3
"""QA Acceptance Script: Sapphire Postgres 16 bump.

Target Audience: Product Manager & Quality Assurance
Purpose:
    Verify local compose and PR CI use Postgres 16, leftover postgres:15
    image pins are gone from those files, and mutation CI still uses host
    Postgres rather than a DinD service container.

Usage:
    uv run python scripts/qa_postgres_16.py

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


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    compose_path = root / "compose.yaml"
    ci_path = root / ".github" / "workflows" / "ci.yml"
    nightly_path = root / ".github" / "workflows" / "mutation-nightly.yml"
    print("=" * 75)
    print("SAPPHIRE Product Manager & QA Acceptance Test")
    print("   Feature: Postgres 15 to 16 bump (compose + PR CI)")
    print("=" * 75)

    try:
        assert_condition("compose.yaml exists", compose_path.is_file())
        assert_condition("ci.yml exists", ci_path.is_file())
        assert_condition("mutation-nightly.yml exists", nightly_path.is_file())
        compose = compose_path.read_text(encoding="utf-8")
        ci = ci_path.read_text(encoding="utf-8")
        nightly = nightly_path.read_text(encoding="utf-8")

        print_header("1. Happy path: compose and PR CI pin Postgres 16")
        assert_condition(
            "compose.yaml uses image postgres:16",
            "image: postgres:16" in compose,
        )
        assert_condition(
            "PR CI Pytest job uses image postgres:16",
            "image: postgres:16" in ci,
        )

        print_header("2. Negative: leftover Postgres 15 pins fail loud")
        assert_condition(
            "compose.yaml does not pin postgres:15",
            "postgres:15" not in compose,
            "A leftover 15 pin would keep local Vault on the old major.",
        )
        assert_condition(
            "ci.yml does not pin postgres:15",
            "postgres:15" not in ci,
            "A leftover 15 pin would keep PR CI on the old major.",
        )

        print_header("3. Mutation CI still uses host Postgres")
        assert_condition(
            "mutation-nightly.yml does not add a Postgres service image",
            "image: postgres:" not in nightly,
            "Watchtower DinD cannot extract the official Postgres image.",
        )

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
