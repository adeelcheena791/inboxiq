import streamlit as st
import pandas as pd
from email_agent import analyze_email

st.set_page_config(page_title="InboxIQ", page_icon="📧")

st.title("📧 InboxIQ — AI Email Triage Agent")

tab1, tab2 = st.tabs(["Single Email", "Batch Inbox (CSV)"])

with tab1:
    st.write("Paste an email below and let AI classify, summarize, and draft a reply.")
    email_input = st.text_area("Paste email content here:", height=200)

    if st.button("Analyze Email"):
        if email_input.strip() == "":
            st.warning("Please paste an email first.")
        else:
            with st.spinner("Analyzing..."):
                result = analyze_email(email_input)
            st.subheader("Result")
            st.write(result)

with tab2:
    st.write("Upload a CSV inbox (columns: sender, subject, body) or use the sample file.")
    uploaded_file = st.file_uploader("Upload CSV", type="csv")

    use_sample = st.checkbox("Use sample_inbox.csv instead")

    if uploaded_file is not None or use_sample:
        df = pd.read_csv("sample_inbox.csv") if use_sample else pd.read_csv(uploaded_file)

        if st.button("Process Inbox"):
            results = []
            progress = st.progress(0)
            for i, row in df.iterrows():
                full_email = f"From: {row['sender']}\nSubject: {row['subject']}\n\n{row['body']}"
                analysis = analyze_email(full_email)
                results.append(analysis)
                progress.progress((i + 1) / len(df))

            df["ai_analysis"] = results
            st.subheader("Processed Inbox")
            st.dataframe(df)