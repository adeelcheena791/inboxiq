"""Read emails from CSV files and from .eml files saved by mail apps."""
import csv
import io
import re
from email import policy
from email.parser import BytesParser
from html import unescape

COLUMNS = {
    "sender": ("sender", "from", "from_email", "email"),
    "subject": ("subject", "title"),
    "body": ("body", "text", "message", "content"),
}


class ImportProblem(ValueError):
    """The file cannot be used. The message is safe to show to the visitor."""


def _html_to_text(html: str) -> str:
    html = re.sub(r"(?is)<(script|style|head)\b.*?</\1>", " ", html)
    html = re.sub(r"(?i)<br\s*/?>|</(p|div|tr|li|h\d)>", "\n", html)
    return unescape(re.sub(r"(?s)<[^>]+>", " ", html))


def _tidy(text: str) -> str:
    text = re.sub(r"[^\S\n]+", " ", text.replace("\r", "").replace("\x00", ""))
    return re.sub(r"\n\s*\n\s*", "\n\n", text).strip()


def read_eml(raw: bytes) -> list[dict]:
    message = BytesParser(policy=policy.default).parsebytes(raw)
    if not (message["from"] or message["subject"]):
        raise ImportProblem("This .eml file has no sender or subject, so it does not look like an email.")
    part = message.get_body(preferencelist=("plain", "html"))
    body = ""
    if part:
        try:
            body = part.get_content()
        except (LookupError, UnicodeError):  # unknown or broken character set
            body = (part.get_payload(decode=True) or b"").decode("utf-8", "replace")
        if part.get_content_type() == "text/html":
            body = _html_to_text(body)
    return [{"sender": str(message["from"] or ""), "subject": str(message["subject"] or ""), "body": _tidy(body)}]


def read_csv(raw: bytes) -> list[dict]:
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252", "replace")
    try:
        rows = list(csv.DictReader(io.StringIO(text, newline="")))
    except csv.Error as e:
        raise ImportProblem("This CSV file could not be read.") from e
    if not rows:
        raise ImportProblem("This CSV file has no emails in it.")
    found = {str(name).strip().lower(): name for name in rows[0] if name is not None}
    chosen = {field: next((found[n] for n in names if n in found), None) for field, names in COLUMNS.items()}
    if not chosen["body"]:
        raise ImportProblem("This CSV needs a column called body. Columns called sender and subject are used too.")
    emails = [{field: _tidy(row.get(column) or "") if column else "" for field, column in chosen.items()}
              for row in rows]
    return [e for e in emails if e["subject"] or e["body"]]


def read_file(name: str, raw: bytes) -> list[dict]:
    name = name.lower()
    if name.endswith(".eml"):
        return read_eml(raw)
    if name.endswith(".csv"):
        return read_csv(raw)
    raise ImportProblem("Choose a .csv or .eml file.")
