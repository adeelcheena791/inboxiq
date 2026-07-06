import os
from dotenv import load_dotenv
import requests

load_dotenv()
api_key = os.getenv("OPENROUTER_API_KEY")

chosen_model = "openai/gpt-oss-20b:free"
print(f"Using free model: {chosen_model}")

response = requests.post(
    url="https://openrouter.ai/api/v1/chat/completions",
    headers={
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    },
    json={
        "model": chosen_model,
        "messages": [
            {"role": "user", "content": "Say hello in 5 words."}
        ]
    }
)

print(response.status_code)
print(response.json())