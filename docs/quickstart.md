# SAPPHIRE quickstart

A short walkthrough for contributors and users. Product behavior to verify: **fail-loud** contracts, **integer cents**, and **zero-PII egress**. Entry point: [README.md](../README.md).

## What you get

SAPPHIRE turns PDF statements into balanced ledger rows inside one **Vault** (Postgres + FastAPI + HTMX). Money is always `BIGINT` cents. Invalid input raises explicit exceptions (no silent coercion). Raw statements and amounts never leave the Vault trust boundary.

## Setup

```bash
uv sync
export DATABASE_URL=postgresql://postgres:sapphire@localhost:54329/sapphire   # from .env.example
uv run python scripts/seed_dashboard.py
uv run uvicorn app.api.app:app --host 127.0.0.1 --port 8000
```

Docker alternative: `docker compose up --build` (see README).

## Walkthrough

### 1. Health (happy path)

```bash
curl -sS http://127.0.0.1:8000/api/v1/health
```

Expect `"status":"ok"` and `"database":"connected"`. Open `http://127.0.0.1:8000/dashboard`. Seed data is synthetic only (`SYNTHETIC …`, masks like `*0000`).

### 2. Integer cents

Amounts on the dashboard and in seed output are stored and computed as **integer cents** (`int` / `BIGINT`). There are no `float` money paths.

### 3. Fail-loud (negative)

Upload a non-PDF (or empty) statement via the Statements UI, or hit an ingest path with a malformed payload. Expect a loud rejection (4xx / explicit error), not a partial write. The Statements dropzone also accepts multiple PDFs in one submit; each file is ingested independently (partial success). See `scripts/qa_bulk_upload.py`.

### 4. Zero-PII egress (contract)

```bash
uv run python scripts/qa_watchtower_inference.py
```

- If the local inference endpoint is **down**: script **fail-softs** (exit 0). Live calls are skipped; offline taxonomy is still asserted.
- If the endpoint is **up**: live completion/extraction must pass; contract violations exit **non-zero**. Logs must not contain prompts, account tokens, or amounts.

Client: [`app/core/inference.py`](../app/core/inference.py) (`VaultInferenceClient`). Env: `VAULT_INFERENCE_URL`, `VAULT_INFERENCE_MODEL`, `VAULT_INFERENCE_TIMEOUT` (aliases in README / `.env.example`).

## Notes

One Vault deployable. Runtime PII models stay on-Vault. An optional frontier sees sanitized aggregates only, never raw statements.

Out of scope here: API-key middleware, wiring local inference into ingest, k3s Watchtower ops, and OTel dashboards.
