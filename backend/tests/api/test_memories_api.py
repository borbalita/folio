from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient

from app.api import memories as memories_api
from app.config import settings
from app.memory import store
from tests.conftest import TEST_USER_ID
from tests.memory.fakes import FakeMemories

OTHER_USER = uuid.UUID("00000000-0000-0000-0000-000000000099")


@pytest.fixture
def table(monkeypatch: pytest.MonkeyPatch) -> FakeMemories:
    fake = FakeMemories()
    monkeypatch.setattr(store, "memories", fake)
    monkeypatch.setattr(memories_api, "memories", fake)
    return fake


def test_list_returns_only_the_callers_memories_newest_first(
    authed_client: TestClient, table: FakeMemories
) -> None:
    older = table.add(TEST_USER_ID, "Answer in English")
    table.add(OTHER_USER, "Someone else's secret")
    newer = table.add(TEST_USER_ID, "My accountant is Anna", "finance")

    response = authed_client.get("/memories")

    assert response.status_code == 200
    assert response.json() == [
        {
            "id": str(newer.id),
            "content": "My accountant is Anna",
            "agent": "finance",
            "createdAt": newer.created_at.isoformat().replace("+00:00", "Z"),
            "updatedAt": newer.updated_at.isoformat().replace("+00:00", "Z"),
        },
        {
            "id": str(older.id),
            "content": "Answer in English",
            "agent": None,
            "createdAt": older.created_at.isoformat().replace("+00:00", "Z"),
            "updatedAt": older.updated_at.isoformat().replace("+00:00", "Z"),
        },
    ]


def test_create_saves_a_memory(authed_client: TestClient, table: FakeMemories) -> None:
    response = authed_client.post(
        "/memories", json={"content": "  Prefer short answers ", "agent": "news"}
    )

    assert response.status_code == 201
    body = response.json()
    assert body["content"] == "Prefer short answers"
    assert body["agent"] == "news"
    assert table.contents(TEST_USER_ID) == ["Prefer short answers"]


def test_create_without_agent_is_shared(
    authed_client: TestClient, table: FakeMemories
) -> None:
    response = authed_client.post("/memories", json={"content": "Hi", "agent": None})

    assert response.status_code == 201
    assert response.json()["agent"] is None


@pytest.mark.parametrize(
    "payload",
    [
        {"content": "   ", "agent": None},
        {"content": "x" * 301, "agent": None},
        {"content": "Fine", "agent": "weather"},
    ],
    ids=["empty", "too-long", "unknown-agent"],
)
def test_create_rejects_invalid_input(
    authed_client: TestClient,
    table: FakeMemories,
    monkeypatch: pytest.MonkeyPatch,
    payload: dict,
) -> None:
    monkeypatch.setattr(settings, "memory_max_chars", 300)

    response = authed_client.post("/memories", json=payload)

    assert response.status_code == 422
    assert table.contents(TEST_USER_ID) == []


def test_create_at_the_cap_is_rejected(
    authed_client: TestClient, table: FakeMemories, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "memory_max_items", 2)
    table.add(TEST_USER_ID, "One")
    table.add(TEST_USER_ID, "Two")

    response = authed_client.post("/memories", json={"content": "Three", "agent": None})

    assert response.status_code == 422
    assert "2" in response.json()["detail"]
    assert table.contents(TEST_USER_ID) == ["Two", "One"]


def test_patch_changes_text_and_tag_and_moves_updated_at(
    authed_client: TestClient, table: FakeMemories
) -> None:
    memory = table.add(TEST_USER_ID, "Answer in English", "news")

    response = authed_client.patch(
        f"/memories/{memory.id}", json={"content": "Answer in German", "agent": None}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["content"] == "Answer in German"
    assert body["agent"] is None
    assert body["updatedAt"] > memory.updated_at.isoformat().replace("+00:00", "Z")
    assert table.list_memories(TEST_USER_ID)[0].agent is None


def test_patch_leaves_unsent_fields_alone(
    authed_client: TestClient, table: FakeMemories
) -> None:
    memory = table.add(TEST_USER_ID, "Answer in English", "news")

    response = authed_client.patch(f"/memories/{memory.id}", json={"content": "Hi"})

    assert response.status_code == 200
    assert response.json()["agent"] == "news"


def test_patch_rejects_empty_text(authed_client: TestClient, table: FakeMemories) -> None:
    memory = table.add(TEST_USER_ID, "Answer in English")

    response = authed_client.patch(f"/memories/{memory.id}", json={"content": " "})

    assert response.status_code == 422
    assert table.contents(TEST_USER_ID) == ["Answer in English"]


def test_patch_on_another_users_memory_is_404(
    authed_client: TestClient, table: FakeMemories
) -> None:
    theirs = table.add(OTHER_USER, "Their memory")

    response = authed_client.patch(f"/memories/{theirs.id}", json={"content": "Mine now"})

    assert response.status_code == 404
    assert table.contents(OTHER_USER) == ["Their memory"]


def test_delete_removes_the_callers_memory(
    authed_client: TestClient, table: FakeMemories
) -> None:
    memory = table.add(TEST_USER_ID, "Answer in English")

    response = authed_client.delete(f"/memories/{memory.id}")

    assert response.status_code == 204
    assert table.contents(TEST_USER_ID) == []


def test_delete_on_another_users_memory_is_404_and_keeps_it(
    authed_client: TestClient, table: FakeMemories
) -> None:
    theirs = table.add(OTHER_USER, "Their memory")

    response = authed_client.delete(f"/memories/{theirs.id}")

    assert response.status_code == 404
    assert table.contents(OTHER_USER) == ["Their memory"]


def test_memories_need_a_signed_in_user(client: TestClient) -> None:
    assert client.get("/memories").status_code == 401
