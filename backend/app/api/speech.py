"""Speech input for the chats: the browser records a clip and posts the raw audio here."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

from app import speech
from app.auth.dependencies import CurrentUser, get_current_user
from app.auth.phone_access import require_phone_user
from app.config import settings
from app.phone.session import CallLimiter

router = APIRouter(prefix="/speech", tags=["speech"])


class TranscriptOut(BaseModel):
    text: str


class VoiceSessionOut(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    secret: str
    expires_at: int
    max_seconds: int


def get_voice_limiter(request: Request) -> CallLimiter:
    return request.app.state.voice_session_limiter


@router.post("/transcribe")
async def transcribe(
    request: Request,
    _user: Annotated[CurrentUser, Depends(get_current_user)],
) -> TranscriptOut:
    # Browsers add codec parameters, e.g. "audio/webm;codecs=opus".
    content_type = request.headers.get("content-type", "").split(";")[0].strip()
    if content_type not in speech.EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail="Not audio"
        )
    audio = await request.body()
    if not audio:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Empty clip"
        )
    if len(audio) > speech.MAX_CLIP_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="Clip too long"
        )
    return TranscriptOut(text=await speech.transcribe(audio, content_type))


@router.post("/voice-session", response_model_by_alias=True)
async def create_voice_session(
    user: Annotated[CurrentUser, Depends(get_current_user)],
    limiter: Annotated[CallLimiter, Depends(get_voice_limiter)],
) -> VoiceSessionOut:
    # Realtime audio is billed per minute, so this follows the Phone rule.
    require_phone_user(user)
    if not limiter.allow(user.id):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="That's a lot of voice conversations for one hour. Try again later.",
        )
    secret = await speech.create_voice_secret()
    return VoiceSessionOut(
        secret=secret.secret,
        expires_at=secret.expires_at,
        max_seconds=settings.voice_session_max_seconds,
    )
