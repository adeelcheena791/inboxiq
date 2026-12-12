# InboxIQ: AI Email Triage

[![tests](https://github.com/adeelcheena791/inboxiq/actions/workflows/tests.yml/badge.svg)](https://github.com/adeelcheena791/inboxiq/actions/workflows/tests.yml)

Sorts emails into **Urgent**, **Normal** or **Spam**, says why, and drafts a reply you can edit. Paste an email, or add a CSV or `.eml` files.

**[Open the live app](https://inboxiq-4dw0.onrender.com)**. It runs on a free plan, so the first visit can take about a minute.

## What it does

1. **Sorts** up to 40 emails at a time, with a one-sentence summary and a reason for each
2. **Drafts replies** that leave decisions to you as placeholders such as `[time]`
3. **Rewrites** a draft to be shorter, warmer or a polite no
4. **Lets you correct it** by moving an email to another tray, then download everything as CSV

## How it works

```
paste / CSV / .eml -> batches of 5 emails -> LLM (JSON) -> validate each entry -> shown as each batch finishes
                                               ^                  |
                                               '--- skipped emails are sent once more
```

## Design decisions

| Problem | Approach |
|---|---|
| One request per email is slow and uses up free quotas | Five emails share a request, and up to three requests run together |
| A model can skip an email or invent a category | Every entry is validated, and missing ones are sent again |
| One bad batch should not lose the rest | Failed emails are marked and can be sorted again |
| Free models are slow, busy or return broken JSON | Try the next model on failure, or start it alongside after 15 seconds and use the first good reply |
| A draft may promise something you never agreed to | The prompt asks for choices in brackets, and the page warns when a draft still says something like "I will" |
| Emails are untrusted | The prompt says to ignore instructions inside them, and email text is never shown as HTML |

## Run it

```bash
git clone https://github.com/adeelcheena791/inboxiq.git
cd inboxiq
pip install -r requirements.txt
uvicorn main:app --reload
```

Open http://localhost:8000. It needs Python 3.11 or newer and works without an API key by using free models through [Kilo](https://kilo.ai).

For another AI service, set these environment variables or put them in a `.env` file. The free Kilo models stay as a backup.

| Variable | Use |
|---|---|
| `GEMINI_API_KEY` | Use Google Gemini first. Create a key at [aistudio.google.com](https://aistudio.google.com/apikey) |
| `LLM_BASE_URL`, `LLM_MODELS`, `LLM_API_KEY` | Use any OpenAI-compatible service first. `LLM_MODELS` is a comma-separated list |
| `REQUESTS_PER_MINUTE` | Limit per visitor, 15 by default |

**Privacy:** InboxIQ does not store emails, but their text is sent to the AI service, which may keep a copy. Do not use it for confidential email.

## Deploy

`render.yaml` describes a free [Render](https://render.com) web service. The free plan sleeps when idle, so the first visit can take about a minute.

## Tests

```bash
pip install pytest httpx
python -m pytest -q
```

The LLM is faked, so tests need no key or network.

## Project structure

```
main.py               FastAPI server: import, triage stream, reply rewriting
inboxiq/importer.py   reads CSV and .eml files
inboxiq/triage.py     prompts, batching and validation
inboxiq/llm.py        AI client with fallback between models
web/                  interface in plain HTML, CSS and JavaScript
tests/                automated tests
```

## Limitations

- Accuracy has not been measured on a labelled dataset yet
- Emails in one batch share a prompt, so a malicious email could try to influence its neighbours
- Only the first 4,000 characters of each email are read by the AI
- It does not connect to a mailbox
