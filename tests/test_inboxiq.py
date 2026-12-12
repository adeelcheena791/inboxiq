"""The LLM is faked: these tests need no API key or network."""
import types

import pandas as pd
import pytest

import app
import email_agent
from email_agent import Triage, TriageError, analyze_email, parse_triage

GOOD = '{"category": "urgent", "summary": "Server down.", "suggested_reply": "On it."}'


@pytest.mark.parametrize("raw", [GOOD, f"```json\n{GOOD}\n```", f"Sure!\n{GOOD}"])
def test_parse_accepts_common_formats(raw):
    assert parse_triage(raw) == Triage("Urgent", "Server down.", "On it.")


@pytest.mark.parametrize("raw", ["", "Category: Urgent", '{"category": "VIP", "summary": "x"}', '{"category": "Spam"}'])
def test_parse_rejects_unusable_output(raw):
    with pytest.raises(ValueError):
        parse_triage(raw)


def fake_api(monkeypatch, replies):
    calls = []

    def post(url, headers, json, timeout):
        calls.append(json["model"])
        status, content = replies.pop(0)

        def raise_for_status():
            if status >= 400:
                raise email_agent.requests.HTTPError(f"status {status}")
        return types.SimpleNamespace(status_code=status, raise_for_status=raise_for_status,
                                     json=lambda: {"choices": [{"message": {"content": content}}]})

    monkeypatch.setenv("OPENROUTER_API_KEY", "test")
    monkeypatch.setattr(email_agent.requests, "post", post)
    # Replace only this module's clock: the interface tester needs the real time.sleep.
    monkeypatch.setattr(email_agent, "time", types.SimpleNamespace(sleep=lambda s: None))
    return calls


def test_retries_then_falls_back_to_second_model(monkeypatch):
    calls = fake_api(monkeypatch, [(429, ""), (200, "not json"), (200, GOOD)])
    assert analyze_email("hi").category == "Urgent"
    assert calls == [email_agent.MODELS[0]] * 2 + [email_agent.MODELS[1]]


def test_bad_key_fails_at_once(monkeypatch):
    calls = fake_api(monkeypatch, [(401, "")])
    with pytest.raises(TriageError, match="API key"):
        analyze_email("hi")
    assert len(calls) == 1


def test_missing_key_is_explained(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    with pytest.raises(TriageError, match="not set"):
        analyze_email("hi")


def test_one_failed_email_does_not_stop_the_inbox(monkeypatch):
    def fake(email):
        if "boom" in email:
            raise TriageError("failed")
        return Triage("Urgent" if "down" in email else "Spam", "s", "r")

    monkeypatch.setattr(app, "analyze_email", fake)
    inbox = pd.DataFrame({"sender": list("abc"), "subject": ["win", "boom", "down"], "body": ["x", None, "z"]})
    result = app.triage_inbox(inbox)
    assert list(result["category"]) == ["", "Urgent", "Spam"]
    assert list(result["sender"]) == ["b", "c", "a"] and result["error"][0] == "failed"


def test_app_shows_single_result(monkeypatch):
    from streamlit.testing.v1 import AppTest

    fake_api(monkeypatch, [(200, GOOD)])
    page = AppTest.from_file("../app.py", default_timeout=30).run()
    page.text_area[0].set_value("Server is down").run()
    page.button[0].click().run()
    assert not page.exception and "Urgent" in page.subheader[0].value
