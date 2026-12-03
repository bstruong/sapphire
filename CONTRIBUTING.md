# Contributing to Sapphire

Thanks for taking an interest in Sapphire. This project is a fail-loud Vault for turning bank and card PDF statements into integer-cent ledger records.

## Development setup

1. Install dependencies: `uv sync`
2. Copy defaults from `.env.example`. Dogfood uses `DATABASE_URL=…/sapphire`. Pytest uses `TEST_DATABASE_URL=…/sapphire_test` only.
3. Lint: `uv run ruff check .` and `uv run ruff format --check .`
4. Tests: `uv run pytest --cov=app --cov-fail-under=90 -v`
5. Agent invariant scan: `uv run python scripts/agent_review.py`

## Pull requests

- Prefer small, reviewable changes with failing-then-passing tests (TDD).
- Keep money as integer cents. Raise explicit exceptions from `app.models.exceptions` on invalid input.
- Do not log PII or unmasked financial amounts.
- If the change is user-visible, include Manual UI QA steps in the PR description (or state that UI QA is not applicable).
- Include an executable QA script under `scripts/qa_*.py` when adding a feature surface.

## Scope notes

Put new work in the existing domain packages (`app/models/`, `app/db/`, `app/pipeline/`, `app/spend/`, `app/budget/`, `app/api/`, `app/routers/`). See `AGENTS.md` for package map and invariants.
