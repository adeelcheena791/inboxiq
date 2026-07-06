import os
from dotenv import load_dotenv
import requests

load_dotenv()
api_key = os.getenv("OPENROUTER_API_KEY")
MODEL = "openai/gpt-oss-20b:free"

def analyze_email(email_text):
    prompt = f"""You are an email triage assistant. Given the email below, respond ONLY in this exact format:

Category: [Urgent / Normal / Spam]
Summary: [one sentence summary]
Suggested Reply: [a short 2-3 sentence draft reply]

Email:
\"\"\"
{email_text}
\"\"\"
"""

    response = requests.post(
        url="https://openrouter.ai/api/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        },
        json={
            "model": MODEL,
            "messages": [
                {"role": "user", "content": prompt}
            ]
        }
    )

    data = response.json()
    return data["choices"][0]["message"]["content"]


if __name__ == "__main__":
    sample_email = "Hi, our server went down in production and clients are affected. Please call me ASAP at 555-1234."
    result = analyze_email(sample_email)
    print(result)