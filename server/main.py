"""One endpoint: audio in, transcript + what to say + spoken audio out. Nothing is stored."""

import base64
import logging
from typing import Annotated

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from pydantic import ValidationError

from server import agent, sarvam

MAX_AUDIO_BYTES = 5 * 1024 * 1024

log = logging.getLogger("bettersaid")
app = FastAPI(title="BetterSaid")


@app.post("/api/turn")
async def turn(audio: Annotated[UploadFile, File()], session: Annotated[str, Form()] = "{}"):
    try:
        state = agent.Session.model_validate_json(session)
    except ValidationError:
        raise HTTPException(400, "That session is not valid. Please start over.") from None
    if state.phase == "done":
        raise HTTPException(400, "You have finished three rounds. Please start over.")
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
        messages = await agent.take_turn(state, transcript, language)
        speech = await sarvam.text_to_speech(
            "\n\n".join(message["text"] for message in messages), language
        )
    except sarvam.SarvamError as error:
        log.error("Sarvam call failed: %s", error)
        raise HTTPException(502, "Something went wrong. Please try again.") from None

    return {
        "transcript": transcript,
        "messages": messages,
        "audio": base64.b64encode(speech).decode(),
        "session": state.model_dump(),
    }
