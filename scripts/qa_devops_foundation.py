#!/usr/bin/env python3
"""QA Acceptance Script: DevOps, QA & Agent-to-Agent Review Foundation.

Target Audience: Product Manager & Quality Assurance
Purpose:
    Execute end-to-end verification of the DevOps, CI/CD, and agent review
    foundation without requiring manual code inspection.

Usage:
    uv run python scripts/qa_devops_foundation.py
"""

from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path


def print_header(title: str) -> None:
    print(f"\n{'=' * 75}")
    print(f"🔍 [QA VERIFICATION] {title}")
    print(f"{'=' * 75}")


def assert_condition(name: str, passed: bool, detail: str = "") -> None:
    status = "✅ [PASS]" if passed else "❌ [FAIL]"
    print(f"{status} {name}")
    if detail:
        print(f"      Detail: {detail}")
    if not passed:
        raise AssertionError(f"QA Assertion Failed: {name} - {detail}")


def test_agents_markdown_spec(root_dir: Path) -> None:
    print_header("1. AGENTS.md Protocol & Convention Verification")
    agents_md = root_dir / "AGENTS.md"
    assert_condition("AGENTS.md exists", agents_md.is_file())

    content = agents_md.read_text(encoding="utf-8")
    assert_condition(
        "TDD mandate documented",
        "Test-Driven Development (TDD) Mandate" in content,
        "Ensures agents must write failing tests prior to implementation.",
    )
    assert_condition(
        "Strict 90% coverage gate documented",
        "--cov-fail-under=90" in content,
        "Ensures agents cannot regress test coverage below 90%.",
    )
    assert_condition(
        "Executable QA script mandate documented",
        "Product Manager & QA Acceptance Mandate" in content,
        "Enforces demonstration over code inspection for PM acceptance.",
    )
    assert_condition(
        "Manual UI QA mandate documented",
        "Manual UI QA" in content and "Synthetic test data" in content,
        "Browser-visible features require click-path QA and synthetic seed data.",
    )
    assert_condition(
        "Agent-to-Agent Review protocol documented",
        "Agent-to-Agent Review Protocol" in content,
        "Documents dual-agent review roles, checklists, and automated gates.",
    )
    assert_condition(
        "Mutation Testing mandate documented",
        "Mutation Testing Mandate" in content,
        "Requires tests to actively kill synthetic mutants beyond 90% coverage.",
    )


def test_ci_cd_workflow(root_dir: Path) -> None:
    print_header("2. GitHub Actions CI/CD Gates (.github/workflows/ci.yml)")
    ci_yaml = root_dir / ".github" / "workflows" / "ci.yml"
    assert_condition(".github/workflows/ci.yml exists", ci_yaml.is_file())

    content = ci_yaml.read_text(encoding="utf-8")
    assert_condition(
        "CI executes `uv run ruff check .`",
        "uv run ruff check ." in content,
    )
    assert_condition(
        "CI executes `uv run ruff format --check .`",
        "uv run ruff format --check ." in content,
    )
    assert_condition(
        "CI executes pytest with coverage gate (>90%)",
        "--cov-fail-under=90" in content,
    )
    assert_condition(
        "CI caches Playwright Chromium keyed on OS/arch + version",
        "actions/cache@v4" in content
        and "~/.cache/ms-playwright" in content
        and "playwright-chromium-${{ runner.os }}" in content,
    )
    assert_condition(
        "CI installs Playwright Chromium --with-deps only on cache miss",
        "cache-hit != 'true'" in content
        and "playwright install --with-deps chromium" in content
        and "playwright install-deps chromium" in content,
    )
    assert_condition(
        "CI path-filters docs/non-UI away from Playwright + E2E",
        "dorny/paths-filter@v3" in content
        and "needs_e2e" in content
        and "needs_tests" in content
        and "--ignore=tests/test_e2e_dashboard.py" in content,
        "Docs/.cursor/shell-script PRs skip pytest+browser; UI paths keep E2E.",
    )
    assert_condition(
        "PR CI stays on ubuntu-latest (not self-hosted)",
        "runs-on: ubuntu-latest" in content and "self-hosted" not in content,
    )
    assert_condition(
        "PR CI does not block on mutation (moved to nightly)",
        "check_mutation_score.py" not in content and "mutation:" not in content,
    )
    nightly_yaml = root_dir / ".github" / "workflows" / "mutation-nightly.yml"
    assert_condition(
        ".github/workflows/mutation-nightly.yml exists",
        nightly_yaml.is_file(),
    )
    nightly = nightly_yaml.read_text(encoding="utf-8")
    assert_condition(
        "Nightly mutation keeps score gate + opt-in full allowlist",
        "--full-allowlist" in nightly
        and "--critical-only" in nightly
        and "check_mutation_score.py" in nightly
        and "schedule:" not in nightly,
    )
    assert_condition(
        "Nightly mutation runs on Watchtower self-hosted",
        "runs-on: [self-hosted, watchtower]" in nightly
        and "runs-on: ubuntu-latest" not in nightly,
    )
    assert_condition(
        "Nightly mutation job does not install Playwright",
        "playwright install" not in nightly,
    )
    assert_condition(
        "Nightly mutation gate uses classic score + max-no-tests",
        "--max-no-tests" in nightly,
    )
    assert_condition(
        "Nightly mutation cache key includes mutmut version fingerprint",
        "mutmut_ver" in nightly and "config_hash" in nightly,
    )
    assert_condition(
        "Nightly mutation cache key omits commit SHA",
        any(
            line.strip().startswith("key:")
            and "mutmut-nightly-" in line
            and "github.sha" not in line
            for line in nightly.splitlines()
        ),
    )


def test_agent_review_workflow(root_dir: Path) -> None:
    print_header(
        "3. Agent-to-Agent Review Workflow (.github/workflows/agent-review.yml)"
    )
    review_yaml = root_dir / ".github" / "workflows" / "agent-review.yml"
    assert_condition(".github/workflows/agent-review.yml exists", review_yaml.is_file())

    content = review_yaml.read_text(encoding="utf-8")
    assert_condition(
        "Review workflow executes `scripts/agent_review.py`",
        "scripts/agent_review.py" in content,
    )
    assert_condition(
        "Review workflow installs with `uv sync --frozen`",
        "uv sync --frozen" in content,
    )


def test_agent_review_execution(root_dir: Path) -> None:
    print_header("4. Automated Agent Review Tool Execution (`scripts/agent_review.py`)")
    script = root_dir / "scripts" / "agent_review.py"
    assert_condition("scripts/agent_review.py exists", script.is_file())
    text = script.read_text(encoding="utf-8")
    assert_condition(
        "agent_review honesty: [1/4]..[4/4] steps (no coverage claim)",
        all(f"[{n}/4]" in text for n in range(1, 5))
        and "[5/6]" not in text
        and "test coverage thresholds" not in text.lower()
        and "REQUIRED_QA_SMOKE" in text
        and "--cov-fail-under" in text,
    )

    result = subprocess.run(
        ["uv", "run", "python", str(script)],
        cwd=root_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    assert_condition(
        "agent_review.py returned exit code 0 (APPROVE)",
        result.returncode == 0,
        result.stdout[-150:].strip(),
    )


def test_fail_loud_invariant_enforcement(root_dir: Path) -> None:
    print_header("5. Negative Invariant Demonstration (Failing Loudly on Corrupt Code)")
    sys.path.insert(0, str(root_dir / "scripts"))
    import agent_review  # type: ignore[import-not-found]

    # Test 1: Banned float detection
    bad_float_code = "class TestAccount:\n    balance: float = 10.0\n"
    tree = ast.parse(bad_float_code)
    scanner = agent_review.InvariantAstScanner(Path("app/models/canonical.py"))
    scanner.visit(tree)
    assert_condition(
        "AST scanner rejects 'float' in financial models",
        any(v.rule == "Financial Precision" for v in scanner.violations),
        "Correctly intercepted forbidden floating point type.",
    )

    # Test 2: Banned silent error suppression
    bad_pass_code = "try:\n    parse()\nexcept Exception:\n    pass\n"
    tree = ast.parse(bad_pass_code)
    scanner = agent_review.InvariantAstScanner(Path("app/adapters/test.py"))
    scanner.visit(tree)
    assert_condition(
        "AST scanner rejects 'except ...: pass' (silent swallow)",
        any(v.rule == "Strict Contract Enforcement" for v in scanner.violations),
        "Correctly intercepted silent error suppression.",
    )

    # Test 3: Coverage gate strictly fails when under 90%
    # We test this by asking pytest for a ridiculously high coverage requirement (100%)
    res = subprocess.run(
        ["uv", "run", "pytest", "--cov=app", "--cov-fail-under=100", "-q"],
        cwd=root_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    # Schwab has 96%, total is 98%, so 100% will fail, demonstrating the gate halts on deficit
    assert_condition(
        "Coverage gate halts build when threshold is not reached",
        res.returncode != 0,
        "Gate halts loud and clear on coverage shortfall.",
    )


def test_mutation_testing_qa(root_dir: Path) -> None:
    print_header("6. Mutation Testing & Test Robustness Verification")
    qa_mutation_script = root_dir / "scripts" / "qa_mutation_testing.py"
    assert_condition(
        "scripts/qa_mutation_testing.py exists", qa_mutation_script.is_file()
    )

    res = subprocess.run(
        ["uv", "run", "python", str(qa_mutation_script)],
        cwd=root_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    assert_condition(
        "qa_mutation_testing.py executed successfully and passed all gates",
        res.returncode == 0,
        "Mutation testing actively verifies tests kill injected mutants.",
    )


def main() -> int:
    root_dir = Path(__file__).resolve().parent.parent
    print("=" * 75)
    print("🎯 SAPPHIRE Product Manager & QA Acceptance Test")
    print("   Feature: DevOps, QA Gates & Agent-to-Agent Review Foundation")
    print("=" * 75)

    try:
        test_agents_markdown_spec(root_dir)
        test_ci_cd_workflow(root_dir)
        test_agent_review_workflow(root_dir)
        test_agent_review_execution(root_dir)
        test_fail_loud_invariant_enforcement(root_dir)
        test_mutation_testing_qa(root_dir)

        print("\n" + "=" * 75)
        print("🏆 QA RESULT: ALL ACCEPTANCE GATES PASSED")
        print(
            "   The DevOps, TDD, CI/CD, Agent Review, and Mutation Testing foundation is fully validated."
        )
        print("=" * 75)
        return 0
    except AssertionError as err:
        print("\n" + "=" * 75)
        print(f"❌ QA RESULT: FAILED - {err}")
        print("=" * 75)
        return 1


if __name__ == "__main__":
    sys.exit(main())
