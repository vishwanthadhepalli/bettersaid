"""Voice loop: audio in, transcript + reply + spoken audio out. Nothing is stored."""

import base64
import json
import logging
from typing import Annotated

from fastapi import FastAPI, File, Form, HTTPException, UploadFile

from server import sarvam

MAX_AUDIO_BYTES = 5 * 1024 * 1024
MAX_HISTORY = 10
MAX_HISTORY_CHARS = 2000
SYSTEM = (
    "You are BetterSaid. You help a person prepare for an important conversation. "
    "Ask only for what is missing, one short question at a time. "
    "Reply in the same language mix and script the person used. "
    "Your reply is spoken aloud, so use plain sentences with no lists or markdown. "
    "You never contact anyone, and you do not give legal or financial advice."
)

log = logging.getLogger("bettersaid")
app = FastAPI(title="BetterSaid")


def parse_history(raw: str) -> list[dict]:
    """Keep only well-formed user and assistant turns sent back by the browser."""
    try:
        turns = json.loads(raw)
    except ValueError:
        raise HTTPException(400, "history must be JSON") from None
    if not isinstance(turns, list):
        raise HTTPException(400, "history must be a list")
    return [
        {"role": turn["role"], "content": turn["content"][:MAX_HISTORY_CHARS]}
        for turn in turns
        if isinstance(turn, dict)
        and turn.get("role") in ("user", "assistant")
        and isinstance(turn.get("content"), str)
    ][-MAX_HISTORY:]


@app.post("/api/turn")
async def turn(audio: Annotated[UploadFile, File()], history: Annotated[str, Form()] = "[]"):
    past = parse_history(history)
    data = await audio.read(MAX_AUDIO_BYTES + 1)
    if len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(413, "That recording is too large.")
    if not data:
        raise HTTPException(400, "The recording is empty.")
    content_type = (audio.content_type or "audio/webm").split(";")[0]

    try:
        transcript, language = await sarvam.speech_to_text(
            data, audio.filename or "speech.webm", content_type
        )
        if not transcript:
            raise HTTPException(422, "I could not hear any words. Please try again.")
        messages = [{"role": "system", "content": SYSTEM}, *past]
        messages.append({"role": "user", "content": transcript})
        reply = await sarvam.chat(messages)
        speech = await sarvam.text_to_speech(reply, language)
    except sarvam.SarvamError as error:
        log.error("Sarvam call failed: %s", error)
        raise HTTPException(502, "Something went wrong. Please try again.") from None

    return {
        "transcript": transcript,
        "reply": reply,
        "audio": base64.b64encode(speech).decode(),
    }
