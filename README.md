# SAPPHIRE

![CI](https://github.com/bstruong/sapphire/actions/workflows/ci.yml/badge.svg)

SAPPHIRE turns bank and card PDF statements into balanced integer-cent ledger records inside a fail-loud Vault (Postgres + FastAPI + HTMX), with zero raw-statement egress to cloud models.

## Features and status

| Works today | In progress |
|-------------|-------------|
| Chase card + Schwab checking adapters, ingest API, HTMX dashboard, Tier-2 MCP aggregates, Docker Compose health | Shape Up bets under `docs/specs/` (category spend pie, bulk label suggest, dashboard refactors) |

**Stack:** Python 3.12, FastAPI, Postgres (psycopg), HTMX/Jinja, pdfplumber, pytest (coverage >=90% PR gate), optional local OpenAI-compatible inference for Vault-side PII strip.

**CI:** Required PR checks are lint, format, and coverage >=90% when app paths change. Mutation testing runs on Watchtower `main` only and is **not** a PR blocker.

## Install and run

```bash
uv sync
```

Copy env defaults from [`.env.example`](.env.example) (dogfood DB is `…/sapphire`, never `sapphire_test`):

```bash
export DATABASE_URL=postgresql://postgres:sapphire@localhost:54329/sapphire
uv run python scripts/seed_dashboard.py
uv run uvicorn app.api.app:app --host 127.0.0.1 --port 8000
```

Or with Docker Compose (Postgres + Vault, healthcheck on `/api/v1/health`):

```bash
docker compose up --build
curl -sS http://127.0.0.1:8000/api/v1/health
```

See [`Dockerfile`](Dockerfile) and [`compose.yaml`](compose.yaml). Compose sets `DATABASE_URL` to the `db` service; host-mapped Postgres is `localhost:54329` to match `.env.example`.

## Usage

```bash
curl -sS http://127.0.0.1:8000/api/v1/health
```

Open `http://127.0.0.1:8000/dashboard`. Seed data is synthetic only (`SYNTHETIC …`, masks like `*0000`).

Step-by-step contributor walkthrough (fail-loud ingest, integer cents, zero-PII egress): [docs/quickstart.md](docs/quickstart.md).

Baseline wireframe: `docs/specs/visuals/dashboard_baseline_wireframe.html`.

## Architecture

```mermaid
flowchart TD
  user[User] --> vault[Vault_app_Postgres]
  localModel[Local_model_on_Vault] -->|PII_touching_parse_strip| vault
  vault -->|sanitized_aggregates_only| frontier[Optional_Frontier_Model]
  frontier -->|insights_HTMX| vault
```

| Lane | Local models? | Why |
|------|---------------|-----|
| **Development** | Optional. Cloud agents can shape and build without a local coding LLM. | Delivery process only. |
| **Runtime (Vault / PII pipeline)** | **Yes**: models that see raw statements run **on the Vault** (or same trust boundary). | PII stripping / extraction must not send raw docs to cloud. |

- **Vault:** Owns PDFs, PII, ledgers, dashboard, MCP, and any local inference used for parse/strip.
- **Frontier (optional):** Sees anonymous aggregates only; never raw statements or amounts in logs.
- Deeper contracts: [`docs/architecture/system_design.md`](docs/architecture/system_design.md). Planning: [`ARCH_PLAN.md`](ARCH_PLAN.md).

### Product invariants

- **Financial precision (`BIGINT`):** All money is integer cents. No floats for currency.
- **Fail-loud contracts:** Schema drift, missing markers, and recon breaks raise explicit exceptions.
- **Zero PII / amount logging:** Structured logs never include raw account tokens or unmasked amounts.

### Local inference contract (Vault)

PII-touching parse/strip stays inside the Vault trust boundary via [`VaultInferenceClient`](app/core/inference.py):

```bash
uv run python scripts/qa_watchtower_inference.py
```

| Behavior | Exit |
|----------|------|
| Endpoint **down** | **fail-soft**: skips live checks, still asserts offline contract taxonomy → exit **0** |
| Endpoint **up** + contract violation | Exit **non-zero** |
| Endpoint **up** + all checks pass | Exit **0** |

Environment (see [`.env.example`](.env.example)):

| Variable | Role | Default |
|----------|------|---------|
| `VAULT_INFERENCE_URL` | OpenAI-compatible base URL (`…/v1`) | `http://ai.watchtower.local/v1` |
| `OPENAI_BASE_URL` / `LOCAL_LLM_URL` | Accepted aliases for the URL | - |
| `VAULT_INFERENCE_MODEL` | Default completion model | `qwen36-coder-hybrid` |
| `LOCAL_LLM_MODEL` | Alias for the model | - |
| `VAULT_INFERENCE_TIMEOUT` | Seconds | `30.0` |

## Testing

```bash
uv run ruff check .
uv run ruff format --check .
uv run pytest --cov=app --cov-fail-under=90 -v
```

- **PR gate:** lint, format, coverage >=90% on touched app paths.
- **Mutation (Watchtower on main):** path-filtered diff / critical-only via `.github/workflows/mutation-nightly.yml`; **not** a PR blocker. Full allowlist is rare/opt-in.
- Agent conventions and runbooks: [`AGENTS.md`](AGENTS.md).

## Contributing

Use the Testing commands above before opening a PR. Prefer small diffs; `scripts/check-diff-size.sh` gates at 150 LOC (override with the `large-change-approved` label). Agent conventions: [AGENTS.md](AGENTS.md).

Report vulnerabilities privately via [GitHub security advisories](https://github.com/bstruong/sapphire/security/advisories/new). Do not post raw statements or PII in issues.

## License

MIT. See [LICENSE](LICENSE).

## Related

FRIDAY hosts chat-eval analogs of Sapphire invariants (integer cents, recon, PII scrub) in [`bstruong/friday`](https://github.com/bstruong/friday) (`scenarios/sapphire/vault-*`). Evidence: [`friday-labs`](https://github.com/bstruong/friday-labs). This repo remains the Python product.
