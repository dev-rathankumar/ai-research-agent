import json

import pytest
from fastapi.testclient import TestClient

from backend import main
from tests.fake_claude import FakeClaude, fake_client


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    monkeypatch.setattr(main, "AsyncAnthropic", fake_client())
    monkeypatch.setattr(main, "DAILY_LIMIT", 2)
    main.usage.update(day="", count=0)
    return TestClient(main.app)


def ask(client, question="What AI skills are companies hiring for?"):
    return client.post("/api/research", json={"question": question})


def events(response):
    return [json.loads(line) for line in response.text.splitlines()]


def test_full_run(client):
    got = events(ask(client))
    assert [e["step"] for e in got if e["type"] == "status"] == ["plan", "search", "write"]
    assert [e["query"] for e in got if e["type"] == "search"] == [
        "AI engineer skills 2027", "RAG and agents in production"]
    report = "".join(e["text"] for e in got if e["type"] == "text")
    assert "not only call a model. ([example.com](<https://www.example.com/jobs>))" in report
    assert got[-1]["type"] == "done"
    assert [s["url"] for s in got[-1]["sources"]] == [
        "https://www.example.com/jobs", "https://example.org/guide"]


def test_note_before_a_search_is_not_part_of_the_report(client, monkeypatch):
    streams = [FakeClaude(note="Let me look that up.")]
    monkeypatch.setattr(main, "AsyncAnthropic", fake_client(streams))
    got = events(ask(client))
    cleared = max(i for i, e in enumerate(got) if e["type"] == "clear")
    assert "Let me look" not in "".join(e.get("text", "") for e in got[cleared:])
    assert got[-1]["type"] == "done"


def test_paused_search_continues(client, monkeypatch):
    sent = []
    streams = [FakeClaude(stop_reason="pause_turn"), FakeClaude()]
    monkeypatch.setattr(main, "AsyncAnthropic", fake_client(streams, requests=sent))
    assert events(ask(client))[-1]["type"] == "done"
    assert [m["role"] for m in sent[-1]["messages"]] == ["user", "assistant"]


def test_refusal_is_an_error(client, monkeypatch):
    monkeypatch.setattr(main, "AsyncAnthropic", fake_client([FakeClaude(stop_reason="refusal")]))
    assert events(ask(client))[-1]["type"] == "error"


def test_daily_limit(client):
    assert [ask(client).status_code for _ in range(3)] == [200, 200, 429]


def test_missing_key(client, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    assert ask(client).status_code == 503


def test_short_question_is_rejected(client):
    assert ask(client, "hi").status_code == 422


def test_error_details_stay_private(client, monkeypatch):
    def broken():
        raise RuntimeError("secret detail")

    monkeypatch.setattr(main, "AsyncAnthropic", broken)
    response = ask(client)
    assert "secret detail" not in response.text
    assert events(response)[-1]["type"] == "error"
