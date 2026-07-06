 📧 InboxIQ — AI Email Triage Agent

InboxIQ is an AI-powered automation tool that reads an email, figures out how important it is, summarizes it in one line, and writes a suggested reply — automatically. It works on a single pasted email or a whole inbox at once (via CSV upload).

 Live Demo:** https://huggingface.co/spaces/comrade9351/inboxiq

---

What This Project Does

Imagine you get 50 emails a day. Instead of reading every single one, InboxIQ does this for you:

1. Classifies the email → `Urgent`, `Normal`, or `Spam`
2. Summarizes it in one sentence
3. Drafts a reply you can copy, edit, and send

You can do this for:
- One email at a time (paste and analyze)
- A whole inbox at once (upload a CSV of emails, get a table of results)

---

 How It Was Built

| Part | Tool Used | Why |
|---|---|---|
| AI Brain | OpenRouter API (free LLMs like `gpt-oss-20b`) | Sends the email text to an AI model and gets back a classification, summary, and reply |
| Backend Logic | Python (`email_agent.py`) | Builds the prompt, calls the API, returns clean text |
| Frontend | Streamlit (`app.py`) | Turns the Python logic into a clickable web app (text box, button, results, table) |
| Automation | Pandas + CSV | Reads a batch of emails and processes them one-by-one automatically |
| Secrets | `.env` + Hugging Face Secrets | Keeps the API key private, never hardcoded or pushed to GitHub |
| Deployment | Docker + Hugging Face Spaces | Packages the whole app so it runs the same way anywhere, and hosts it live for free |

---

 Run It Yourself

```bash
git clone https://github.com/adeelcheena791/inboxiq.git
cd inboxiq
python -m venv venv
venv\Scripts\Activate.ps1         Windows
pip install -r requirements.txt
```

Create a `.env` file in the project root:
```
OPENROUTER_API_KEY=your_key_here
```

Run the app:
```bash
python -m streamlit run app.py
```

---

Project Structure

```
inboxiq/
├── app.py              # Streamlit frontend (UI)
├── email_agent.py       # Backend logic (calls the AI)
├── requirements.txt      # Python dependencies
├── sample_inbox.csv      # Sample inbox for batch testing
├── test_api.py           # Script used to test API connection during setup
├── .gitignore            # Keeps .env and venv out of GitHub
└── README.md
```

---

Concepts Used

LLM API integration, prompt engineering, environment variables/secrets management, batch automation, Streamlit UI, Docker containerization, cloud deployment.

(Full breakdown in `STUDY_NOTES.md` in this repo.)

---

 Status

✅ Fully functional and deployed
