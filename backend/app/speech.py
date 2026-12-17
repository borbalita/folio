"""Speech in the chats: dictation (one clip in, its text out) and conversation mode.

Nothing is stored.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from openai import AsyncOpenAI

from app.config import settings
from app.phone.session import SECRET_TTL_SECONDS, CallSecret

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


VOICE_INSTRUCTIONS = (
    "You are the voice of a chat assistant. You never answer, comment or add anything "
    "yourself. Each time you are asked, read the given text aloud exactly as written, "
    "in the language it is written in, at a natural pace."
)


def voice_session_config() -> dict[str, Any]:
    return {
        "type": "realtime",
        "model": settings.openai_voice_model,
        "instructions": VOICE_INSTRUCTIONS,
        "output_modalities": ["audio"],
        "audio": {
            "input": {
                "transcription": {"model": settings.openai_transcribe_model},
                # The browser sends each finished turn to the chat agent instead.
                "turn_detection": {
                    "type": "server_vad",
                    "create_response": False,
                    "interrupt_response": True,
                },
            },
            "output": {"voice": "marin"},
        },
    }


async def create_voice_secret() -> CallSecret:
    response = await speech_client().realtime.client_secrets.create(
        expires_after={"anchor": "created_at", "seconds": SECRET_TTL_SECONDS},
        session=voice_session_config(),  # type: ignore[arg-type]
    )
    return CallSecret(secret=response.value, expires_at=response.expires_at)
