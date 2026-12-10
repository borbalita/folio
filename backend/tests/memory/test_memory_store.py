from __future__ import annotations

import uuid

import pytest

from app.config import settings
from app.memory import store
from app.memory.store import MemoryLimitReached, MemoryRejected
from tests.conftest import TEST_THREAD_ID, TEST_USER_ID
from tests.memory.fakes import FakeMemories

OTHER_USER = uuid.UUID("00000000-0000-0000-0000-000000000099")


@pytest.fixture
def table(monkeypatch: pytest.MonkeyPatch) -> FakeMemories:
    fake = FakeMemories()
    monkeypatch.setattr(store, "memories", fake)
    return fake


def test_remembering_trims_the_text(table: FakeMemories) -> None:
    memory, created = store.save_memory(
        TEST_USER_ID, "  Answer in English ", None, TEST_THREAD_ID
    )

    assert created
    assert memory.content == "Answer in English"
    assert table.contents(TEST_USER_ID) == ["Answer in English"]


def test_the_same_text_bumps_the_memory_instead_of_inserting(
    table: FakeMemories,
) -> None:
    first, _ = store.save_memory(TEST_USER_ID, "  Answer in English ", None, None)
    table.add(TEST_USER_ID, "My accountant is Anna")

    again, created = store.save_memory(TEST_USER_ID, "answer  in english", None, None)

    assert not created
    assert again.id == first.id
    assert again.updated_at > first.updated_at
    assert table.contents(TEST_USER_ID) == [
        "Answer in English",
        "My accountant is Anna",
    ]


def test_another_users_identical_memory_is_not_a_duplicate(table: FakeMemories) -> None:
    table.add(OTHER_USER, "Answer in English")

    _, created = store.save_memory(TEST_USER_ID, "Answer in English", None, None)

    assert created


@pytest.mark.parametrize("text", ["", "   \n "])
def test_empty_text_is_rejected(table: FakeMemories, text: str) -> None:
    with pytest.raises(MemoryRejected):
        store.save_memory(TEST_USER_ID, text, None, None)
    assert table.rows == []


def test_text_over_the_limit_is_rejected(table: FakeMemories) -> None:
    with pytest.raises(MemoryRejected, match=str(settings.memory_max_chars)):
        store.save_memory(
            TEST_USER_ID, "x" * (settings.memory_max_chars + 1), None, None
        )
    assert table.rows == []


def test_text_at_the_limit_is_saved(table: FakeMemories) -> None:
    store.save_memory(TEST_USER_ID, "x" * settings.memory_max_chars, None, None)

    assert len(table.rows) == 1


def test_at_the_cap_nothing_is_saved(table: FakeMemories) -> None:
    for n in range(settings.memory_max_items):
        table.add(TEST_USER_ID, f"fact {n}")

    with pytest.raises(MemoryLimitReached):
        store.save_memory(TEST_USER_ID, "one more", None, None)
    assert len(table.rows) == settings.memory_max_items


def test_at_the_cap_a_duplicate_is_still_bumped(table: FakeMemories) -> None:
    for n in range(settings.memory_max_items):
        table.add(TEST_USER_ID, f"fact {n}")

    _, created = store.save_memory(TEST_USER_ID, "FACT 0", None, None)

    assert not created
    assert table.contents(TEST_USER_ID)[0] == "fact 0"


def test_change_sets_text_and_keeps_the_tag(table: FakeMemories) -> None:
    memory = table.add(TEST_USER_ID, "Pay rent on the 1st", "finance")

    changed = store.change_memory(
        TEST_USER_ID, memory.id, content="  Pay rent on the 3rd "
    )

    assert changed is not None
    assert changed.content == "Pay rent on the 3rd"
    assert changed.agent == "finance"


def test_change_can_clear_the_tag(table: FakeMemories) -> None:
    memory = table.add(TEST_USER_ID, "Pay rent on the 1st", "finance")

    changed = store.change_memory(TEST_USER_ID, memory.id, agent=None)

    assert changed is not None
    assert changed.agent is None
    assert changed.content == "Pay rent on the 1st"


def test_change_validates_the_text(table: FakeMemories) -> None:
    memory = table.add(TEST_USER_ID, "Answer in English")

    with pytest.raises(MemoryRejected):
        store.change_memory(TEST_USER_ID, memory.id, content=" ")
    assert table.contents(TEST_USER_ID) == ["Answer in English"]


def test_change_of_another_users_memory_is_not_found(table: FakeMemories) -> None:
    theirs = table.add(OTHER_USER, "Their fact")

    assert store.change_memory(TEST_USER_ID, theirs.id, content="Mine now") is None
    assert table.contents(OTHER_USER) == ["Their fact"]
