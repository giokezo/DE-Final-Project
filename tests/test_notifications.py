from types import SimpleNamespace

from chembl import notifications
from chembl.notifications import _failure_card


class _TI:
    dag_id = "chembl_bootstrap"
    task_id = "ingest_chembl_dump"


def _facts(message):
    card = message["attachments"][0]["content"]
    factset = next(block for block in card["body"] if block["type"] == "FactSet")
    return {fact["title"]: fact["value"] for fact in factset["facts"]}


def test_failure_card_includes_dag_and_task():
    message = _failure_card({"task_instance": _TI(), "logical_date": "2026-07-30"})
    facts = _facts(message)

    assert message["type"] == "message"
    assert message["attachments"][0]["content"]["type"] == "AdaptiveCard"
    assert facts["DAG"] == "chembl_bootstrap"
    assert facts["Task"] == "ingest_chembl_dump"
    assert facts["When"] == "2026-07-30"


def test_failure_card_tolerates_missing_context():
    facts = _facts(_failure_card({}))

    assert facts["DAG"] == "unknown_dag"
    assert facts["Task"] == "unknown_task"


def test_notify_failure_posts_to_webhook(monkeypatch):
    monkeypatch.setattr(
        notifications,
        "settings",
        SimpleNamespace(teams_webhook_url="https://outlook.office.com/webhook/abc"),
    )
    captured = {}

    def _fake_urlopen(request, timeout=10):
        captured["url"] = request.full_url
        captured["data"] = request.data
        return None

    monkeypatch.setattr("urllib.request.urlopen", _fake_urlopen)

    notifications.notify_failure({"task_instance": _TI(), "logical_date": "2026-01-01"})

    assert captured["url"].startswith("https://outlook.office.com")
    assert b"AdaptiveCard" in captured["data"]
    assert b"chembl_bootstrap" in captured["data"]


def test_notify_failure_is_noop_without_webhook(monkeypatch):
    monkeypatch.setattr(notifications, "settings", SimpleNamespace(teams_webhook_url=""))
    calls = []
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: calls.append(1))

    notifications.notify_failure({"task_instance": _TI()})

    assert calls == []
