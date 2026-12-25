"""One endpoint: audio in, transcript + what to say + spoken audio out. Nothing is stored."""

import asyncio
import base64
import logging
import os
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from pydantic import ValidationError

from server import agent, memory, sarvam
from server.auth import current_user

MAX_AUDIO_BYTES = 5 * 1024 * 1024

log = logging.getLogger("bettersaid")
app = FastAPI(title="BetterSaid")

User = Annotated[str, Depends(current_user)]


@lru_cache
def get_store():
    project = os.environ.get("FIREBASE_PROJECT_ID")
    if project:
        return memory.FirestoreStore(project)
    return memory.LocalStore(Path(__file__).resolve().parent.parent / ".data" / "memory.json")


Store = Annotated[memory.LocalStore | memory.FirestoreStore, Depends(get_store)]


@app.get("/api/memory")
def read_memory(uid: User, store: Store):
    return memory.describe(store.load(uid))


@app.delete("/api/memory", status_code=204)
def delete_memory(uid: User, store: Store):
    store.delete(uid)


@app.post("/api/turn")
async def turn(
    audio: Annotated[UploadFile, File()],
    uid: User,
    store: Store,
    session: Annotated[str, Form()] = "{}",
):
    try:
        state = agent.Session.model_validate_json(session)
    except ValidationError:
        raise HTTPException(400, "That session is not valid. Please start over.") from None
    if state.phase == "done":
        raise HTTPException(400, "You have finished three rounds. Please start over.")
    if state.phase == "plan":
        raise HTTPException(400, "Tap Start practice first.")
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
        before = state.round
        messages = await agent.take_turn(state, transcript, language)
        clips = await asyncio.gather(
            *(
                sarvam.text_to_speech(message["text"], language, message["role"] == "other")
                for message in messages
            )
        )
    except sarvam.SarvamError as error:
        log.error("Sarvam call failed: %s", error)
        raise HTTPException(502, "Something went wrong. Please try again.") from None

    if state.round > before:
        habit = messages[-1].pop("habit")
        record = memory.situation_record(state.other_kind, state.topic, language, state.round)
        try:
            await run_in_threadpool(store.save_round, uid, state.id, record, habit)
        except Exception:  # losing memory must not lose the person's turn
            log.exception("Could not save memory")

    return {
        "transcript": transcript,
        "messages": messages,
        "audio": [
            {"role": message["role"], "data": base64.b64encode(clip).decode()}
            for message, clip in zip(messages, clips, strict=True)
        ],
        "session": state.model_dump(),
    }
