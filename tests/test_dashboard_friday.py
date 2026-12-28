import datetime
import json
import logging
from unittest.mock import patch

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.api.app import create_app
from app.core.inference import VaultInferenceClient
from app.models.exceptions import InferenceConnectionError
from tests.test_spend_category_pie import _seed_month

URL = "/api/v1/dashboard/friday"


@pytest.fixture()
def model(monkeypatch):
    monkeypatch.setenv("VAULT_INFERENCE_URL", "http://192.0.2.10/v1")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://example.com/v1")
    with patch.object(VaultInferenceClient, "chat_completion", autospec=True) as m:
        m.return_value = {"choices": [{"message": {"content": "<b>SYNTHETIC</b>"}}]}
        yield m


def ask(data=None, htmx=True):
    data = {"question": "SYNTHETIC question"} if data is None else data
    headers = {"HX-Request": "true"} if htmx else {}
    return TestClient(create_app()).post(URL, data=data, headers=headers)


def test_answer_uses_local_inference_and_escapes_html(model, caplog):
    caplog.set_level(logging.INFO)
    res = ask({"question": "  SYNTHETIC question  "})
    assert res.status_code == 200
    assert "&lt;b&gt;SYNTHETIC&lt;/b&gt;" in res.text and "<b>" not in res.text
    client, messages = model.call_args.args
    assert client.base_url == "http://192.0.2.10/v1"
    assert messages[0]["role"] == "system" and "read-only" in messages[0]["content"]
    assert messages[1]["role"] == "user"
    assert json.loads(messages[1]["content"])["question"] == "SYNTHETIC question"
    logs = str([r.__dict__ for r in caplog.records if r.name.endswith(".friday")])
    assert "FRIDAY chat completed" in logs and "SYNTHETIC" not in logs
    assert ask({"question": "x" * 2000}).status_code == 200


def test_invalid_requests_rejected(model):
    for data in ({}, {"question": "  "}, {"question": "x" * 2001}):
        assert ask(data).status_code == 400
    assert ask(htmx=False).status_code == 400
    model.assert_not_called()


def test_unconfigured_inference_fails_without_fallback(model, monkeypatch):
    for url in ("", "file:///tmp/model"):
        monkeypatch.setenv("VAULT_INFERENCE_URL", url)
        assert ask().status_code == 503
    monkeypatch.setenv("VAULT_INFERENCE_URL", "http://192.0.2.10/v1")
    monkeypatch.setenv("VAULT_INFERENCE_TIMEOUT", "invalid")
    assert ask().status_code == 503
    model.assert_not_called()


def test_inference_failures_are_explicit(model):
    model.side_effect = InferenceConnectionError("private detail")
    res = ask()
    assert res.status_code == 503 and "private detail" not in res.text
    model.side_effect = None
    msg = {"content": " ", "reasoning_content": "hidden"}
    bad = [{}, [], {"choices": []}, {"choices": [{"message": msg}]}]
    bad.append({"choices": [{"message": {"content": 5}}]})
    for model.return_value in bad:
        res = ask()
        assert res.status_code == 502 and "hidden" not in res.text


def test_answer_includes_aggregate_ledger_data(model, monkeypatch):
    totals = {
        "total_transactions": 2,
        "total_deposits_cents": 150000,
        "total_purchases_cents": -1234,
        "total_withdrawals_cents": 0,
    }
    summary = {
        "totals": totals,
        "per_group": [{"description": "SYNTHETIC private row"}],
    }
    monkeypatch.setattr(
        "app.api.dashboard.friday.get_financial_summary",
        lambda group: summary if group == "transaction_category" else None,
    )
    assert ask().status_code == 200
    sent = json.loads(model.call_args.args[1][1]["content"])
    assert sent == {"aggregates": totals, "question": "SYNTHETIC question"}
    assert all(type(v) is int for v in sent["aggregates"].values())


def test_database_failure_is_explicit(model, monkeypatch):
    def fail(group):
        raise psycopg.OperationalError("private detail")

    monkeypatch.setattr("app.api.dashboard.friday.get_financial_summary", fail)
    res = ask()
    assert res.status_code == 503 and "private detail" not in res.text
    model.assert_not_called()


def test_empty_database_supplies_zero_totals(model, db_conn):
    assert ask().status_code == 200
    sent = json.loads(model.call_args.args[1][1]["content"])
    assert sent["aggregates"] == {
        "total_transactions": 0,
        "total_deposits_cents": 0,
        "total_purchases_cents": 0,
        "total_withdrawals_cents": 0,
    }


def test_query_filters_and_spend_breakdown(model, db_conn, monkeypatch, caplog):
    caplog.set_level(logging.INFO)
    for value in ("2026/01/01", "2026-02-30", "20260131"):
        assert ask({"question": "q", "start_date": value}).status_code == 400
    inverted = {"question": "q", "start_date": "2026-01-31", "end_date": "2026-01-01"}
    assert ask(inverted).status_code == 400
    assert ask({"question": "q", "group_by": "account_id"}).status_code == 400
    model.assert_not_called()
    _seed_month(
        db_conn,
        sha="c1" * 32,
        post_date=datetime.date(2026, 1, 15),
        rows=[(5000, None), (-1200, "groceries"), (-300, None)],
    )
    day = {"question": "q", "start_date": "2026-01-15", "end_date": "2026-01-15"}
    assert ask(day).status_code == 200
    sent = json.loads(model.call_args.args[1][1]["content"])
    assert sent["start_date"] == "2026-01-15" and sent["end_date"] == "2026-01-15"
    assert sent["aggregates"] == {
        "total_transactions": 3,
        "total_deposits_cents": 5000,
        "total_purchases_cents": 0,
        "total_withdrawals_cents": -1500,
    }
    nxt = {**day, "start_date": "2026-01-16", "end_date": "2026-01-16"}
    assert ask(nxt).status_code == 200
    sent = json.loads(model.call_args.args[1][1]["content"])
    assert sent["aggregates"]["total_transactions"] == 0
    assert ask({"question": "q", "start_date": "2026-01-15"}).status_code == 200
    sent = json.loads(model.call_args.args[1][1]["content"])
    assert sent["aggregates"]["total_transactions"] == 3 and "end_date" not in sent
    grouped = {**day, "group_by": "spend_category"}
    assert ask(grouped).status_code == 200
    sent = json.loads(model.call_args.args[1][1]["content"])
    by_slug = {row["slug"]: row["spend_cents"] for row in sent["spend_categories"]}
    assert by_slug == {"groceries": 1200, "uncategorized": 300}
    assert all(type(v) is int for v in by_slug.values())
    logs = str([r.__dict__ for r in caplog.records if r.name.endswith(".friday")])
    assert "1200" not in logs and "SYNTHETIC" not in logs
    monkeypatch.setattr(
        "app.api.dashboard.friday.get_connection",
        lambda *_a, **_k: (_ for _ in ()).throw(psycopg.OperationalError("x")),
    )
    assert ask({"question": "q", "start_date": "2026-01-01"}).status_code == 503
