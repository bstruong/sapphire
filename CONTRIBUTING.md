# Contributing

Thanks for contributing to SAPPHIRE. Keep changes small, testable, and free of real financial data or PII.

## Setup

```bash
uv sync
```

Use `.env.example` for local defaults. Dogfood / dashboard uses DB name `sapphire`. Pytest uses a DB name ending in `_test` / `_pytest` via `TEST_DATABASE_URL` (never point uvicorn at the test DB).

## Checks before you open a PR

```bash
uv run ruff check .
uv run ruff format --check .
uv run pytest --cov=app --cov-fail-under=90 -v
uv run python scripts/agent_review.py
```

- **PR required checks:** lint, format, and coverage >=90% when app paths change.
- **Mutation testing** runs on Watchtower `main` only. It is **not** a PR blocker.
- Agent and package conventions: [AGENTS.md](AGENTS.md).

## Diff size

`scripts/check-diff-size.sh` gates PRs at **150 LOC** (insertions + deletions vs the base branch). Prefer small PRs. Oversized changes need the `large-change-approved` label to pass agent-review CI.

## Commit style

- Imperative subject line (for example: `Add Schwab checking fixture README`).
- One logical change per commit when practical.
- Do not commit real statements, account numbers, SSNs, or unmasked amounts. Use synthetic fixtures only.

## Security

Report vulnerabilities privately. See [SECURITY.md](SECURITY.md).
