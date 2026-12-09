"""Chat dictation: one recorded clip in, its text out. Nothing is stored."""

from __future__ import annotations

from functools import lru_cache

from openai import AsyncOpenAI

from app.config import settings

# About two minutes of browser Opus; the frontend stops recording well before this.
MAX_CLIP_BYTES = 2_000_000

EXTENSIONS = {
    "audio/webm": "webm",
    "audio/ogg": "ogg",
    "audio/mp4": "mp4",
    "audio/mpeg": "mp3",
    "audio/wav": "wav",
}


@lru_cache(maxsize=1)
def speech_client() -> AsyncOpenAI:
    return AsyncOpenAI(api_key=settings.openai_api_key)


async def transcribe(audio: bytes, content_type: str) -> str:
    name = f"speech.{EXTENSIONS[content_type]}"
    result = await speech_client().audio.transcriptions.create(
        model=settings.openai_transcribe_model,
        file=(name, audio, content_type),
    )
    return result.text.strip()
