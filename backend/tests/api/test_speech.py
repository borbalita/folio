from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app import speech
from app.config import settings


class FakeTranscriptions:
    def __init__(self, text: str = " Book a dentist for Friday. ") -> None:
        self.text = text
        self.calls: list[dict[str, Any]] = []

    async def create(self, **kwargs: Any) -> SimpleNamespace:
        self.calls.append(kwargs)
        return SimpleNamespace(text=self.text)


@pytest.fixture
def transcriptions(monkeypatch: pytest.MonkeyPatch) -> FakeTranscriptions:
    fake = FakeTranscriptions()
    client = SimpleNamespace(audio=SimpleNamespace(transcriptions=fake))
    monkeypatch.setattr(speech, "speech_client", lambda: client)
    return fake


def test_clip_comes_back_as_trimmed_text(
    authed_client: TestClient, transcriptions: FakeTranscriptions
) -> None:
    response = authed_client.post(
        "/speech/transcribe",
        content=b"webm-bytes",
        headers={"Content-Type": "audio/webm;codecs=opus"},
    )

    assert response.status_code == 200
    assert response.json() == {"text": "Book a dentist for Friday."}
    [call] = transcriptions.calls
    assert call["model"] == settings.openai_transcribe_model
    assert call["file"] == ("speech.webm", b"webm-bytes", "audio/webm")


def test_needs_sign_in(client: TestClient, transcriptions: FakeTranscriptions) -> None:
    response = client.post(
        "/speech/transcribe", content=b"x", headers={"Content-Type": "audio/webm"}
    )

    assert response.status_code == 401
    assert transcriptions.calls == []


def test_rejects_non_audio_and_empty_clips(
    authed_client: TestClient, transcriptions: FakeTranscriptions
) -> None:
    not_audio = authed_client.post(
        "/speech/transcribe", content=b"x", headers={"Content-Type": "text/plain"}
    )
    empty = authed_client.post(
        "/speech/transcribe", content=b"", headers={"Content-Type": "audio/webm"}
    )

    assert not_audio.status_code == 415
    assert empty.status_code == 400
    assert transcriptions.calls == []


def test_rejects_clips_over_the_size_cap(
    authed_client: TestClient,
    transcriptions: FakeTranscriptions,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(speech, "MAX_CLIP_BYTES", 4)

    response = authed_client.post(
        "/speech/transcribe", content=b"12345", headers={"Content-Type": "audio/mp4"}
    )

    assert response.status_code == 413
    assert transcriptions.calls == []
