from __future__ import annotations

import uuid
from contextlib import contextmanager
from unittest.mock import MagicMock

import pytest
from sqlalchemy.dialects import postgresql

from app.database import memories

USER = uuid.UUID("00000000-0000-0000-0000-000000000001")


def _sql(statement) -> str:
    return str(
        statement.compile(
            dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}
        )
    )


@pytest.fixture
def session(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    fake = MagicMock()
    fake.scalars.return_value.all.return_value = []
    fake.scalar.return_value = None

    @contextmanager
    def fake_get_session():
        yield fake

    monkeypatch.setattr(memories, "get_session", fake_get_session)
    return fake


def test_list_for_an_agent_is_the_users_shared_and_tagged_newest_first(
    session: MagicMock,
) -> None:
    memories.list_memories(USER, "email")

    sql = _sql(session.scalars.call_args.args[0])
    assert f"user_memories.user_id = '{USER}'" in sql
    assert "user_memories.agent IS NULL OR user_memories.agent = 'email'" in sql
    assert "ORDER BY user_memories.updated_at DESC" in sql


def test_list_without_an_agent_is_every_memory_of_the_user(session: MagicMock) -> None:
    memories.list_memories(USER)

    sql = _sql(session.scalars.call_args.args[0])
    assert f"user_memories.user_id = '{USER}'" in sql
    assert "agent IS NULL" not in sql


@pytest.mark.parametrize(
    "call",
    [
        lambda: memories.update_memory(USER, uuid.uuid4(), {"content": "x"}),
        lambda: memories.delete_memory(USER, uuid.uuid4()),
    ],
    ids=["update", "delete"],
)
def test_writes_are_scoped_to_the_user(session: MagicMock, call) -> None:
    assert call() is None

    sql = _sql(session.scalar.call_args.args[0])
    assert f"user_memories.user_id = '{USER}'" in sql
    session.commit.assert_not_called()
