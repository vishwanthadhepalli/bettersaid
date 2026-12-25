"""One Sarvam chat call. Run: python3 scripts/chat.py "I need to ask for leave" """

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

URL = "https://api.sarvam.ai/v2/chat/completions"
SYSTEM = (
    "You are BetterSaid. You help a person practise an important conversation. "
    "Ask for only the one most important missing detail, in one short question."
)


def load_key() -> str:
    key = os.environ.get("SARVAM_API_KEY", "")
    env_file = Path(__file__).resolve().parent.parent / ".env"
    if not key and env_file.exists():
        for line in env_file.read_text().splitlines():
            name, _, value = line.partition("=")
            if name.strip() == "SARVAM_API_KEY":
                key = value.strip().strip("\"'")
    if not key:
        sys.exit("SARVAM_API_KEY is missing. Copy .env.example to .env and add your key.")
    return key


def chat(user_text: str, key: str) -> str:
    body = {
        "model": "sarvam-105b",
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": user_text},
        ],
        # Reasoning tokens count toward max_tokens, so leave room for the reply.
        "max_tokens": 2048,
    }
    request = urllib.request.Request(
        URL,
        data=json.dumps(body).encode(),
        headers={"api-subscription-key": key, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            data = json.load(response)
    except urllib.error.HTTPError as error:
        sys.exit(f"Sarvam returned {error.code}: {error.read().decode(errors='replace')}")
    except urllib.error.URLError as error:
        sys.exit(f"Could not reach Sarvam: {error.reason}")

    choice = data["choices"][0]
    reply = choice["message"].get("content")
    if not reply:
        sys.exit(f"Empty reply (finish_reason: {choice.get('finish_reason')})")
    return reply


if __name__ == "__main__":
    text = " ".join(sys.argv[1:]) or "I need to ask my manager for five days off."
    print(chat(text, load_key()))
