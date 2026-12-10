from __future__ import annotations

import uuid

import pytest
from pydantic import ValidationError

from app.config import Settings, settings


def test_the_suite_ignores_local_langfuse_keys() -> None:
    assert not settings.langfuse_public_key
    assert not settings.langfuse_secret_key


def test_blank_demo_user_id_is_none() -> None:
    assert Settings(demo_user_id="").demo_user_id is None  # type: ignore[arg-type]


def test_demo_user_must_differ_from_the_owner() -> None:
    same = uuid.uuid4()

    with pytest.raises(ValidationError, match="must not be the finance owner"):
        Settings(finance_owner_user_id=same, demo_user_id=same)


def test_demo_user_must_differ_from_the_email_agent_owner() -> None:
    same = uuid.uuid4()

    with pytest.raises(ValidationError, match="must not be the email agent owner"):
        Settings(email_agent_owner_user_id=same, demo_user_id=same)


def test_chat_history_turns_defaults_to_ten() -> None:
    assert Settings().chat_history_turns == 10


def test_chat_history_turns_can_be_off() -> None:
    assert Settings(chat_history_turns=0).chat_history_turns == 0


def test_negative_chat_history_turns_fails_at_startup() -> None:
    with pytest.raises(ValidationError, match="chat_history_turns"):
        Settings(chat_history_turns=-1)


def test_memory_caps_default_to_fifty_items_of_three_hundred_chars() -> None:
    assert Settings().memory_max_items == 50
    assert Settings().memory_max_chars == 300


@pytest.mark.parametrize("field", ["memory_max_items", "memory_max_chars"])
def test_zero_memory_cap_fails_at_startup(field: str) -> None:
    with pytest.raises(ValidationError, match=field):
        Settings(**{field: 0})
