"""Web API and static site. Run with: uvicorn main:app --reload"""
import json
import logging
import os
import queue
import threading
import time
from collections import defaultdict, deque
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from inboxiq.importer import ImportProblem, read_file
from inboxiq.llm import LLMError
from inboxiq.triage import rewrite_reply, triage

MAX_FILE_BYTES = 2 * 1024 * 1024
MAX_EMAILS = 40
REQUESTS_PER_MINUTE = int(os.environ.get("REQUESTS_PER_MINUTE", "15"))
HEARTBEAT_SECONDS = 10
BUSY = "The free AI models are busy. Try again in a minute."

log = logging.getLogger("inboxiq")
app = FastAPI(title="InboxIQ", docs_url="/api/docs", openapi_url="/api/openapi.json")
hits: dict[str, deque] = defaultdict(deque)
lock = threading.Lock()


class Email(BaseModel):
    sender: str = Field(default="", max_length=1000)
    subject: str = Field(default="", max_length=2000)
    body: str = Field(default="", max_length=100_000)


class TriageRequest(BaseModel):
    emails: list[Email] = Field(min_length=1, max_length=MAX_EMAILS)


class ReplyRequest(BaseModel):
    email: Email
    draft: str = Field(default="", max_length=8000)
    instruction: str = Field(min_length=1, max_length=500)


def limit_rate(request: Request) -> None:
    """Protect the shared free AI quota from one busy visitor."""
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip() or request.client.host
    now = time.monotonic()
    with lock:
        if len(hits) > 5000:
            hits.clear()
        recent = hits[visitor]
        while recent and now - recent[0] > 60:
            recent.popleft()
        if len(recent) >= REQUESTS_PER_MINUTE:
            raise HTTPException(429, "Too many requests. Wait a minute and try again.")
        recent.append(now)


@app.middleware("http")
async def check_for_updates(request: Request, call_next):
    """Make browsers revalidate files, so visitors never run an old script after a deploy."""
    response = await call_next(request)
    response.headers.setdefault("Cache-Control", "no-cache")
    return response


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.post("/api/import")
async def import_file(request: Request, name: str):
    body = bytearray()
    async for part in request.stream():
        body += part
        if len(body) > MAX_FILE_BYTES:
            raise HTTPException(413, "This file is larger than 2 MB.")
    try:
        emails = read_file(name, bytes(body))
    except ImportProblem as e:
        raise HTTPException(422, str(e)) from e
    for email in emails:
        email["sender"], email["subject"] = email["sender"][:1000], email["subject"][:2000]
        email["body"] = email["body"][:20_000]
    return {"emails": emails[:MAX_EMAILS], "found": len(emails)}


@app.post("/api/triage")
def triage_emails(body: TriageRequest, request: Request):
    """Stream one JSON object per line: a result per email, then done.

    "working" lines in between only keep the connection open.
    """
    limit_rate(request)
    emails = [e.model_dump() for e in body.emails]
    events: queue.Queue[dict] = queue.Queue()

    def work():
        try:
            for result in triage(emails):
                events.put(result)
            events.put({"step": "done"})
        except Exception:
            log.exception("triage crashed")
            events.put({"step": "error", "message": "Sorting stopped unexpectedly. Try again."})

    def stream():
        threading.Thread(target=work, daemon=True).start()
        while True:
            try:
                event = events.get(timeout=HEARTBEAT_SECONDS)
            except queue.Empty:
                # Some networks close a connection that stays silent for a minute.
                event = {"step": "working"}
            yield json.dumps(event) + "\n"
            if event.get("step") in ("done", "error"):
                return

    return StreamingResponse(stream(), media_type="application/x-ndjson", headers={"X-Accel-Buffering": "no"})


@app.post("/api/reply")
def reply(body: ReplyRequest, request: Request):
    limit_rate(request)
    try:
        return {"reply": rewrite_reply(body.email.model_dump(), body.draft, body.instruction)}
    except LLMError as e:
        log.warning("reply failed: %s", e)
        raise HTTPException(503, BUSY) from e


app.mount("/", StaticFiles(directory=Path(__file__).parent / "web", html=True), name="web")
