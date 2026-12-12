import pandas as pd
import streamlit as st

from email_agent import CATEGORIES, TriageError, analyze_email

REQUIRED_COLUMNS = ["sender", "subject", "body"]
BADGES = {"Urgent": "🔴", "Normal": "🟢", "Spam": "⚫"}


def triage_inbox(inbox: pd.DataFrame, on_progress=lambda fraction: None) -> pd.DataFrame:
    """Analyze each row. One failed email is recorded in `error` and does not stop the rest."""
    rows = []
    for done, row in enumerate(inbox.fillna("").to_dict("records"), start=1):
        email = f"From: {row['sender']}\nSubject: {row['subject']}\n\n{row['body']}"
        try:
            result = analyze_email(email)
            rows.append({"category": result.category, "summary": result.summary,
                         "suggested_reply": result.suggested_reply, "error": ""})
        except TriageError as e:
            rows.append({"category": "", "summary": "", "suggested_reply": "", "error": str(e)})
        on_progress(done / len(inbox))
    output = pd.concat([inbox.reset_index(drop=True), pd.DataFrame(rows)], axis=1)
    # Failed rows first so they are noticed, then most urgent first.
    order = {"": 0, **{name: i for i, name in enumerate(CATEGORIES, start=1)}}
    return output.sort_values("category", key=lambda c: c.map(order), kind="stable", ignore_index=True)


def single_email_tab() -> None:
    email = st.text_area("Paste an email", height=200)
    if not st.button("Analyze email", type="primary"):
        return
    if not email.strip():
        st.warning("Paste an email first.")
        return
    try:
        with st.spinner("Analyzing..."):
            result = analyze_email(email)
    except TriageError as e:
        st.error(str(e))
        return
    st.subheader(f"{BADGES[result.category]} {result.category}")
    st.write(result.summary)
    if result.suggested_reply:
        st.text_area("Suggested reply", result.suggested_reply, height=140)


def inbox_tab() -> None:
    st.write("Upload a CSV with the columns: sender, subject, body.")
    use_sample = st.checkbox("Use the sample inbox")
    uploaded = st.file_uploader("CSV file", type="csv", disabled=use_sample)
    if not (use_sample or uploaded):
        return
    try:
        inbox = pd.read_csv("sample_inbox.csv" if use_sample else uploaded)
    except (ValueError, UnicodeDecodeError) as e:
        st.error(f"Could not read this CSV: {e}")
        return
    missing = [c for c in REQUIRED_COLUMNS if c not in inbox.columns]
    if missing or inbox.empty:
        st.error(f"Missing columns: {', '.join(missing)}" if missing else "This CSV has no emails.")
        return
    if st.button(f"Process {len(inbox)} emails", type="primary"):
        bar = st.progress(0.0)
        result = triage_inbox(inbox[REQUIRED_COLUMNS], bar.progress)
        for column, name in zip(st.columns(len(CATEGORIES)), CATEGORIES):
            column.metric(f"{BADGES[name]} {name}", int((result["category"] == name).sum()))
        st.dataframe(result)
        st.download_button("Download results", result.to_csv(index=False), "triaged_inbox.csv", "text/csv")


def main() -> None:
    st.set_page_config(page_title="InboxIQ", page_icon="📧")
    st.title("📧 InboxIQ: AI Email Triage")
    single, batch = st.tabs(["Single email", "Inbox (CSV)"])
    with single:
        single_email_tab()
    with batch:
        inbox_tab()


if __name__ == "__main__":
    main()
