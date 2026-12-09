"""Speech input for the chats: the browser records a clip and posts the raw audio here."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel

from app import speech
from app.auth.dependencies import CurrentUser, get_current_user

router = APIRouter(prefix="/speech", tags=["speech"])


class TranscriptOut(BaseModel):
    text: str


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
