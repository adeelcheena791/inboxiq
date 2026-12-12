# InboxIQ: AI Email Triage

[![tests](https://github.com/adeelcheena791/inboxiq/actions/workflows/tests.yml/badge.svg)](https://github.com/adeelcheena791/inboxiq/actions/workflows/tests.yml)

Sorts emails into **Urgent**, **Normal** or **Spam**, summarizes each in one sentence and drafts a reply. Works on one pasted email or a whole CSV inbox.

**Live demo:** https://huggingface.co/spaces/comrade9351/inboxiq

## How it works

```
email -> LLM (JSON output) -> validate category and fields -> result
              ^                        |
              '-- retry, then try the second model if the call fails or the output is unusable
```

## Design decisions

- **Validated output:** the model must return JSON with a known category, so results can be sorted, counted and exported.
- **One failure does not stop the batch:** a failed email gets an error message and is listed first.
- **Emails are untrusted:** the prompt tells the model to ignore instructions inside an email. This lowers the risk of prompt injection but does not remove it, so review drafts before sending.

## Run it

```bash
git clone https://github.com/adeelcheena791/inboxiq.git
cd inboxiq
pip install -r requirements.txt
cp .env.example .env    # then add your OpenRouter key
streamlit run app.py
```

Needs Python 3.11 or newer.

## Tests

```bash
pip install pytest
python -m pytest -q
```

The LLM is faked, so tests need no key or network.

## Limitations

- Classification accuracy has not been measured on a labelled dataset yet
- Emails are processed one at a time, so large inboxes are slow on free models
- It reads pasted text or CSV files and does not connect to a mailbox
