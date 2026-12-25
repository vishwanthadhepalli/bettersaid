"""The three Sarvam calls. Request fields follow docs.sarvam.ai (read 25 Dec 2026)."""

import base64
import os
from pathlib import Path

import httpx

BASE = "https://api.sarvam.ai"
# Each language is spoken by a female voice made for that language.
TTS_VOICES = {
    "bn-IN": "roopa_bn_conversational",
    "en-IN": "roopa_en_conversational",
    "gu-IN": "pooja_gu_conversational",
    "hi-IN": "kavya_hi_conversational",
    "kn-IN": "chaitra_kn_conversation",
    "ml-IN": "anagha_ml_companion",
    "mr-IN": "ishita_mr_conversational",
    "od-IN": "rashmita_or_companion",
    "pa-IN": "harpreet_pa_narration",
    "ta-IN": "nila_ta_customer",
    "te-IN": "kavitha_te_conversation",
}
TTS_PACE = 0.95
# A different voice for the person being role-played, so they never sound like the coach.
ROLEPLAY_VOICES = {
    "bn-IN": "arnab_bn_conversation",
    "en-IN": "dev_en_conversational",
    "gu-IN": "bhavik_gu_conversation",
    "hi-IN": "rahul_hi_conversational",
    "kn-IN": "chetan_kn_conversation",
    "ml-IN": "midhun_ml_companion",
    "mr-IN": "nilesh_mr_conversation",
    "od-IN": "manas_or_customer",
    "pa-IN": "anand_pa_conversation",
    "ta-IN": "arun_ta_customer",
    "te-IN": "raviteja_te_narration",
}


class SarvamError(Exception):
    pass


def load_key() -> str:
    key = os.environ.get("SARVAM_API_KEY", "")
    env_file = Path(__file__).resolve().parent.parent / ".env"
    if not key and env_file.exists():
        for line in env_file.read_text().splitlines():
            name, _, value = line.partition("=")
            if name.strip() == "SARVAM_API_KEY":
                key = value.strip().strip("\"'")
    if not key:
        raise SarvamError("SARVAM_API_KEY is missing")
    return key


async def _post(path: str, **kwargs) -> dict:
    headers = {"api-subscription-key": load_key()}
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(BASE + path, headers=headers, **kwargs)
    except httpx.HTTPError as error:
        raise SarvamError(f"{path}: {type(error).__name__}") from error
    if response.status_code != 200:
        raise SarvamError(f"{path}: {response.status_code} {response.text[:300]}")
    return response.json()


async def speech_to_text(audio: bytes, filename: str, content_type: str) -> tuple[str, str | None]:
    data = await _post(
        "/speech-to-text",
        files={"file": (filename, audio, content_type)},
        data={"model": "saaras:v4", "mode": "codemix", "language_code": "unknown"},
    )
    return data["transcript"].strip(), data.get("language_code")


async def chat(
    messages: list[dict], reasoning_effort: str = "low", schema: dict | None = None
) -> str:
    extra = {}
    if schema:
        extra["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": "answer", "schema": schema, "strict": True},
        }
    data = await _post(
        "/v2/chat/completions",
        json={
            **extra,
            "model": "sarvam-105b",
            "messages": messages,
            "reasoning_effort": reasoning_effort,
            # Reasoning tokens count toward max_tokens.
            "max_tokens": 2048,
        },
    )
    reply = (data["choices"][0]["message"].get("content") or "").strip()
    if not reply:
        raise SarvamError(f"empty reply: {data['choices'][0].get('finish_reason')}")
    return reply


async def text_to_speech(text: str, language_code: str | None, roleplay: bool = False) -> bytes:
    if language_code not in TTS_VOICES:
        language_code = "en-IN"
    data = await _post(
        "/text-to-speech",
        json={
            "text": text[:2500],
            "language_code": language_code,
            "model": "bulbul:v4-flash",
            "speaker": (ROLEPLAY_VOICES if roleplay else TTS_VOICES)[language_code],
            "pace": TTS_PACE,
            "output_audio_codec": "mp3",
        },
    )
    return base64.b64decode(data["audios"][0])
