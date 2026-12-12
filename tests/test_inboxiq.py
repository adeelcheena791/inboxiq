"""The LLM is faked: these tests need no API key or network."""
import json
import threading
import time

import pytest
from fastapi.testclient import TestClient

import main
from inboxiq import importer, llm, triage

EMAILS = [{"sender": f"p{i}@example.com", "subject": f"Subject {i}", "body": "Server down" if i == 6 else "Hello"}
          for i in range(7)]


def entry(number, category="Normal", **extra):
    return {"id": number, "category": category, "summary": "Wants something.", "reason": "Because.",
            "suggested_reply": "Thanks.", **extra}


def fake_model(target, messages, temperature, timeout):
    if not messages[1]["content"].startswith("EMAILS:"):
        return '"A shorter reply."'
    emails = json.loads(messages[1]["content"].removeprefix("EMAILS:\n"))
    return json.dumps({"results": [entry(e["id"], "urgent" if "down" in e["body"] else "Normal") for e in emails]})


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(llm, "_call_once", fake_model)
    main.hits.clear()
    return TestClient(main.app)


def test_parse_keeps_good_entries_and_drops_bad_ones():
    raw = "```json\n" + json.dumps({"results": [
        entry(0, "spam"), entry(1, "VIP"), entry(9), entry(2, summary=""), "junk", {"id": None}]}) + "\n```"
    results = triage.parse_results(raw, 3)
    assert list(results) == [0] and results[0]["category"] == "Spam"
    assert results[0]["reply"] == ""  # never draft an answer to spam


@pytest.mark.parametrize("raw", ["", "not json", '{"results": []}', '{"results": "x"}', '{"other": 1}'])
def test_parse_rejects_unusable_output(raw):
    with pytest.raises(ValueError):
        triage.parse_results(raw, 2)


def test_skipped_email_is_tried_again(monkeypatch):
    calls = []

    def call(messages, temperature, parse):
        emails = json.loads(messages[1]["content"].removeprefix("EMAILS:\n"))
        calls.append([e["subject"] for e in emails])
        return parse(json.dumps({"results": [entry(0)]})), "model"

    monkeypatch.setattr(triage, "call_llm", call)
    assert [r.get("category") for r in triage.triage(EMAILS[:2])] == ["Normal", "Normal"]
    assert calls == [["Subject 0", "Subject 1"], ["Subject 1"]]


def test_one_failed_batch_does_not_stop_the_others(monkeypatch):
    def call(messages, temperature, parse):
        if "Server down" in messages[1]["content"]:
            raise llm.LLMError("busy")
        return parse(json.dumps({"results": [entry(i) for i in range(5)]})), "model"

    monkeypatch.setattr(triage, "call_llm", call)
    results = {r["index"]: r for r in triage.triage(EMAILS)}
    assert len(results) == 7 and "category" in results[0] and "error" in results[5] and "error" in results[6]


def test_triage_endpoint_sorts_every_email(client):
    lines = [json.loads(x) for x in client.post("/api/triage", json={"emails": EMAILS}).text.splitlines()]
    assert lines.pop() == {"step": "done"}
    assert {x["index"]: x["category"] for x in lines} == {**dict.fromkeys(range(6), "Normal"), 6: "Urgent"}


def test_slow_triage_keeps_the_connection_open(client, monkeypatch):
    def slow(emails):
        time.sleep(0.1)
        yield {"index": 0, "error": "x"}

    monkeypatch.setattr(main, "HEARTBEAT_SECONDS", 0.02)
    monkeypatch.setattr(main, "triage", slow)
    lines = client.post("/api/triage", json={"emails": EMAILS[:1]}).text.splitlines()
    assert json.loads(lines[0]) == {"step": "working"} and json.loads(lines[-1]) == {"step": "done"}


def test_reply_rewrite_and_failure(client, monkeypatch):
    request = {"email": EMAILS[0], "draft": "Long", "instruction": "Make it shorter"}
    assert client.post("/api/reply", json=request).json() == {"reply": "A shorter reply."}

    def fail(*args, **kwargs):
        raise llm.LLMError("secret detail")

    monkeypatch.setattr(triage, "call_llm", fail)
    response = client.post("/api/reply", json=request)
    assert response.status_code == 503 and "secret" not in response.text


def test_csv_import_accepts_common_column_names(client):
    raw = "\ufeffFrom,Subject,Message\na@b.c,Hi,\"Line one\nLine two\"\n,,\n"
    reply = client.post("/api/import?name=mail.CSV", content=raw.encode()).json()
    assert reply == {"emails": [{"sender": "a@b.c", "subject": "Hi", "body": "Line one\nLine two"}], "found": 1}


def test_eml_import_reads_encoded_headers_and_html():
    raw = (b"From: =?utf-8?q?Zo=C3=AB?= <z@example.com>\nSubject: Report\nContent-Type: text/html; charset=utf-8\n\n"
           b"<style>p{color:red}</style><p>Please review &amp; sign</p><script>bad()</script>")
    email, = importer.read_eml(raw)
    assert "Zo\u00eb" in email["sender"] and email["body"] == "Please review & sign"


@pytest.mark.parametrize("name,raw", [
    ("a.pdf", b"x"), ("a.csv", b""), ("a.csv", b"one,two\n1,2\n"), ("a.eml", b"just text"), ("a.csv", b"body\n" + b"x" * 200_000)])
def test_bad_files_are_explained(client, name, raw):
    response = client.post(f"/api/import?name={name}", content=raw)
    assert response.status_code == 422 and isinstance(response.json()["detail"], str)


def test_limits(client, monkeypatch):
    assert client.post("/api/triage", json={"emails": []}).status_code == 422
    assert client.post("/api/triage", json={"emails": EMAILS * 6}).status_code == 422
    monkeypatch.setattr(main, "REQUESTS_PER_MINUTE", 1)
    main.hits.clear()
    assert [client.post("/api/triage", json={"emails": EMAILS[:1]}).status_code for _ in range(2)] == [200, 429]


def test_slow_model_is_overtaken_by_the_next_one(monkeypatch):
    release = threading.Event()

    def call(target, messages, temperature, timeout):
        if target == "slow":
            release.wait(5)
        return f"from {target}"

    monkeypatch.setattr(llm, "_call_once", call)
    assert llm.call_llm([], targets=["slow", "fast"], patience=0.05) == ("from fast", "fast")
    release.set()


def test_gemini_comes_first_when_a_key_is_set_and_never_shares_the_key():
    assert all(not t.api_key for t in llm.configured_targets({}))
    targets = llm.configured_targets({"GEMINI_API_KEY": "secret"})
    assert targets[0].base_url == llm.GEMINI_URL
    assert {t.base_url for t in targets if t.api_key} == {llm.GEMINI_URL}


def test_site_is_served(client):
    page = client.get("/")
    assert "InboxIQ" in page.text and page.headers["cache-control"] == "no-cache"
    assert client.get("/api/health").json() == {"status": "ok"}
