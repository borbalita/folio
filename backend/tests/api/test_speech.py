from __future__ import annotations

import uuid
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app import speech
from app.api.speech import get_voice_limiter
from app.config import settings
from app.main import app
from app.phone.session import CallLimiter
from tests.conftest import TEST_USER_ID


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


class FakeClientSecrets:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    async def create(self, **kwargs: Any) -> SimpleNamespace:
        self.calls.append(kwargs)
        return SimpleNamespace(value="ek_voice", expires_at=1_900_000_000)


@pytest.fixture
def secrets(monkeypatch: pytest.MonkeyPatch) -> FakeClientSecrets:
    fake = FakeClientSecrets()
    client = SimpleNamespace(realtime=SimpleNamespace(client_secrets=fake))
    monkeypatch.setattr(speech, "speech_client", lambda: client)
    return fake


@pytest.fixture
def voice_user(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "finance_owner_user_id", uuid.uuid4())
    monkeypatch.setattr(settings, "demo_user_id", TEST_USER_ID)
    limiter = CallLimiter(per_hour=10)
    app.dependency_overrides[get_voice_limiter] = lambda: limiter


def test_voice_session_returns_a_secret_for_a_voice_that_only_reads_aloud(
    authed_client: TestClient, voice_user: None, secrets: FakeClientSecrets
) -> None:
    response = authed_client.post("/speech/voice-session")

    assert response.status_code == 200
    assert response.json() == {
        "secret": "ek_voice",
        "expiresAt": 1_900_000_000,
        "maxSeconds": settings.voice_session_max_seconds,
    }
    [call] = secrets.calls
    session = call["session"]
    assert session["model"] == settings.openai_voice_model
    audio_in = session["audio"]["input"]
    assert audio_in["transcription"]["model"] == settings.openai_transcribe_model
    # The chat agent answers; the voice model must never reply on its own.
    assert audio_in["turn_detection"]["create_response"] is False


def test_voice_session_is_owner_and_demo_only(
    authed_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    secrets: FakeClientSecrets,
) -> None:
    monkeypatch.setattr(settings, "finance_owner_user_id", uuid.uuid4())
    monkeypatch.setattr(settings, "demo_user_id", uuid.uuid4())

    assert authed_client.post("/speech/voice-session").status_code == 403
    assert secrets.calls == []


def test_voice_session_is_rate_limited(
    authed_client: TestClient, voice_user: None, secrets: FakeClientSecrets
) -> None:
    limiter = CallLimiter(per_hour=1)
    app.dependency_overrides[get_voice_limiter] = lambda: limiter

    assert authed_client.post("/speech/voice-session").status_code == 200
    assert authed_client.post("/speech/voice-session").status_code == 429
    assert len(secrets.calls) == 1
