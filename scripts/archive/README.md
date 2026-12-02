# Archived QA scripts

Historical `qa_step*` / early-step smoke scripts live here so
`scripts/qa_*.py` stays focused on **current** feature QA.

Do **not** treat files in this directory as the active PM QA set.
Agent review curated smoke scripts remain under `scripts/`
(`qa_devops_foundation.py`, `qa_mutation_strategy.py`,
`qa_mutation_testing.py`).

To run an archived script intentionally:

```bash
uv run python scripts/archive/qa_step_1_contracts.py
```
