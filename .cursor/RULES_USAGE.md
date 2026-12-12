# AI Code Review — Developer Workflow

Uses `.cursor/rules/code-review.mdc`. Authoritative conventions stay in `AGENTS.md` (root `.cursorrules` intentionally not restored).

## Steps

1. **Size gate:** `./scripts/check-diff-size.sh` — exit 0 ⇒ ≤150 LOC vs `main`.
2. **Automated invariants:** `uv run python scripts/agent_review.py` (also CI).
3. **In Cursor:** attach `@git diff main..HEAD`, `@code-review.mdc`, and one sentence of PR intent.

Expect findings only, or `APPROVED` + 1–2 bullets when clean and under the LOC gate.

## Optional local LLM

Local Ollama (OpenAI-compatible on localhost) may help apply the rule. **No paid LLM APIs, API keys, or hosted AI review services** in this path — CI uses free `GITHUB_TOKEN` + deterministic `agent_review.py` only.
