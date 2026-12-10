import uuid
from contextlib import contextmanager
from datetime import date
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException
from sqlalchemy.dialects import postgresql

from app.database import expenses
from app.database.models.finance.transaction import Transaction

USER = uuid.UUID("00000000-0000-0000-0000-000000000010")


def sql(stmt) -> str:
    return str(stmt.compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}))


def fake_session(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    session = MagicMock()

    @contextmanager
    def get_session():
        yield session

    monkeypatch.setattr(expenses, "get_session", get_session)
    return session


def row(amount: str, category: str | None, *labels: str) -> dict:
    return {
        "amount": amount,
        "category": category,
        "labels": [{"id": str(uuid.uuid4()), "name": name} for name in labels],
    }


@pytest.mark.parametrize(
    "scope",
    [
        # Sync: rows no layer has sorted yet.
        (Transaction.category_source.is_(None),),
        # A new or changed trip: its dates.
        (Transaction.booking_date.between(date(2026, 8, 3), date(2026, 8, 10)),),
        # Backfill: everything.
        (),
    ],
)
def test_classify_query_skips_owner_rows_and_credits(scope) -> None:
    text = sql(expenses.debits_to_classify(USER, *scope))

    assert "transactions.category_source IS DISTINCT FROM 'owner'" in text
    assert "transactions.amount < 0" in text
    assert f"bank_connections.user_id = '{USER}'" in text


def test_month_query_filters_month_tab_and_debits() -> None:
    text = sql(expenses.month_query(USER, date(2026, 12, 1), "work", None))

    assert "transactions.booking_date >= '2026-12-01'" in text
    assert "transactions.booking_date < '2027-01-01'" in text
    assert "transactions.amount < 0" in text
    assert "transactions.category = 'work'" in text
    assert f"bank_connections.user_id = '{USER}'" in text


def test_personal_tab_keeps_uncategorized_and_drops_work_and_not_spending() -> None:
    text = sql(expenses.month_query(USER, date(2026, 8, 1), "personal", True))

    assert "transactions.category IS NULL" in text
    assert "transactions.category NOT IN ('work', 'not_spending')" in text
    assert "transactions.needs_review IS true" in text


def test_not_counted_tab_is_not_spending() -> None:
    text = sql(expenses.month_query(USER, date(2026, 8, 1), "not_counted", None))

    assert "transactions.category = 'not_spending'" in text


def test_month_totals_match_rows() -> None:
    rows = [
        row("-10.50", "regular", "grocery store"),
        row("-4.50", "regular", "grocery store", "café"),
        row("-100.00", "shopping"),
        row("-3.00", None),
    ]

    summary = expenses.summarize(rows)

    assert summary["total"] == "118.00"
    assert summary["categories"] == [
        {"category": "shopping", "total": "100.00"},
        {"category": "regular", "total": "15.00"},
        {"category": None, "total": "3.00"},
    ]
    assert summary["labels"] == [
        {"name": "grocery store", "total": "15.00"},
        {"name": "café", "total": "4.50"},
    ]


def test_correct_sets_owner_and_clears_review(monkeypatch: pytest.MonkeyPatch) -> None:
    ids = [uuid.uuid4() for _ in range(3)]
    session = fake_session(monkeypatch)
    session.scalars.return_value.all.side_effect = [ids, []]
    session.execute.return_value.all.return_value = []

    expenses.correct(USER, ids, category="regular", add_labels=[], remove_labels=[])

    update = sql(session.execute.call_args_list[0].args[0])
    assert "SET category='regular', category_source='owner', needs_review=false" in update
    assert "trip_id=NULL" in update
    for transaction_id in ids:
        assert str(transaction_id) in update
    session.commit.assert_called_once()


def test_correct_refuses_rows_that_are_not_the_users_debits(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ids = [uuid.uuid4(), uuid.uuid4()]
    session = fake_session(monkeypatch)
    session.scalars.return_value.all.side_effect = [ids[:1], []]

    with pytest.raises(HTTPException) as raised:
        expenses.correct(USER, ids, category="regular", add_labels=[], remove_labels=[])

    assert raised.value.status_code == 404
    session.commit.assert_not_called()


def test_correct_refuses_another_users_label(monkeypatch: pytest.MonkeyPatch) -> None:
    ids = [uuid.uuid4()]
    session = fake_session(monkeypatch)
    session.scalars.return_value.all.side_effect = [ids, []]

    with pytest.raises(HTTPException) as raised:
        expenses.correct(USER, ids, category=None, add_labels=[uuid.uuid4()], remove_labels=[])

    assert raised.value.status_code == 404


def test_month_bounds_roll_over_the_year() -> None:
    assert expenses.month_bounds(date(2026, 12, 17)) == (date(2026, 12, 1), date(2027, 1, 1))
