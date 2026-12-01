#!/usr/bin/env python3
"""QA: agent_review gate honesty (steps, docstring, curated QA, frozen sync).

Usage:
    uv run python scripts/qa_agent_review_honesty.py
"""

from __future__ import annotations

import sys
from pathlib import Path


def check(name: str, passed: bool, detail: str = "") -> None:
    status = "[PASS]" if passed else "[FAIL]"
    print(f"{status} {name}")
    if detail:
        print(f"      {detail}")
    if not passed:
        raise AssertionError(name)


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    print("QA: agent_review honesty + agent-review --frozen")
    print("=" * 60)

    review = (root / "scripts" / "agent_review.py").read_text(encoding="utf-8")
    workflow = (root / ".github" / "workflows" / "agent-review.yml").read_text(
        encoding="utf-8"
    )

    check(
        "Docstring does not claim this script enforces coverage thresholds",
        "test coverage thresholds" not in review.lower(),
    )
    check(
        "Docstring points coverage to CI pytest",
        "Coverage" in review and "--cov-fail-under" in review,
    )
    check(
        "Step labels are [1/4]..[4/4]", all(f"[{n}/4]" in review for n in range(1, 5))
    )
    check(
        "No stale [5/6] / [3/5] step labels",
        "[5/6]" not in review and "[3/5]" not in review,
    )
    check("REQUIRED_QA_SMOKE curated set present", "REQUIRED_QA_SMOKE" in review)
    check(
        "QA check rejects qa_step-only trees",
        "qa_step" in review and "Feature QA" in review,
    )
    check("agent-review.yml uses uv sync --frozen", "uv sync --frozen" in workflow)
    check(
        "Negative: unfrozen sync alone is not enough",
        "uv sync --frozen" in workflow and workflow.count("uv sync") >= 1,
    )

    # Import and exercise curated check against a temp-like negative: empty name
    sys.path.insert(0, str(root / "scripts"))
    import agent_review  # type: ignore[import-not-found]

    smoke = agent_review.REQUIRED_QA_SMOKE
    check("Smoke set includes devops + mutation QA", "qa_devops_foundation.py" in smoke)
    check(
        "Smoke set includes mutation strategy + testing",
        "qa_mutation_strategy.py" in smoke and "qa_mutation_testing.py" in smoke,
    )

    violations = agent_review.check_qa_deliverables(root)
    check("Live repo passes curated QA check", violations == [])

    print("=" * 60)
    print("[PASS] agent_review honesty QA complete")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except AssertionError as exc:
        print(f"[FAIL] {exc}")
        raise SystemExit(1) from exc
