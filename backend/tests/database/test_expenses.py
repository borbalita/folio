import uuid
from contextlib import contextmanager
from datetime import date
from decimal import Decimal
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException
from pydantic_ai.exceptions import UnexpectedModelBehavior
from sqlalchemy.dialects import postgresql

from app.database import expenses
from app.database.models.finance.transaction import Transaction
from app.database.models.finance.trip import Trip
from app.finance import classifier
from app.finance.classifier import UNCATEGORIZED, Context, ExpenseGuess, Proposal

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


def new_debit(name: str = "Bäckerei Hansen") -> Transaction:
    return Transaction(
        id=uuid.uuid4(),
        booking_date=date(2026, 8, 20),
        amount=Decimal("-4.20"),
        currency="EUR",
        counterparty_name=name,
        counterparty_iban="DE89370400440532013000",
        remittance="Brötchen",
        category_source=None,
        needs_review=False,
    )


@pytest.fixture
def written(monkeypatch: pytest.MonkeyPatch) -> dict:
    found: dict = {}
    monkeypatch.setattr(
        expenses, "_context", lambda session, user_id: Context(frozenset(), (), {}, ("café",))
    )
    monkeypatch.setattr(
        expenses, "write_proposals", lambda session, user_id, proposals: found.update(proposals)
    )
    return found


def test_model_proposal_is_stored_as_ai(monkeypatch: pytest.MonkeyPatch, written: dict) -> None:
    tx = new_debit()
    session = fake_session(monkeypatch)
    session.execute.return_value.all.return_value = [(tx, "N26", "Hauptkonto")]
    prompts: list[str] = []

    def ask(prompt: str) -> ExpenseGuess:
        prompts.append(prompt)
        return ExpenseGuess(category="regular", labels=["café", "bakery"], confidence="high")

    monkeypatch.setattr(classifier, "ask_model", ask)

    assert expenses.classify_new(USER) == 1

    assert written == {tx.id: Proposal("regular", "ai", labels=("café",))}
    assert "N26 Hauptkonto" in prompts[0]
    session.commit.assert_called_once()


def test_classify_new_survives_model_error(monkeypatch: pytest.MonkeyPatch, written: dict) -> None:
    tx = new_debit()
    session = fake_session(monkeypatch)
    session.execute.return_value.all.return_value = [(tx, "N26", "Hauptkonto")]

    def ask(prompt: str) -> ExpenseGuess:
        raise UnexpectedModelBehavior("timeout")

    monkeypatch.setattr(classifier, "ask_model", ask)

    expenses.classify_new(USER)

    assert written == {tx.id: UNCATEGORIZED}
    session.commit.assert_called_once()


def test_backfill_query_skips_owner_and_sorted_rows() -> None:
    after = uuid.UUID("00000000-0000-0000-0000-0000000000aa")

    text = sql(expenses.backfill_query(USER, after, 50))

    assert "transactions.category_source IS DISTINCT FROM 'owner'" in text
    assert "transactions.category_source IS NULL" in text
    assert f"transactions.id > '{after}'" in text
    assert "ORDER BY transactions.id" in text
    assert "LIMIT 50" in text


def test_backfill_pages_until_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    first, second = uuid.uuid4(), uuid.uuid4()
    pages = iter([(2, first), (1, second), (0, None)])
    afters: list = []

    def classify_batch(user_id, after, size):
        afters.append(after)
        return next(pages)

    monkeypatch.setattr(expenses, "classify_batch", classify_batch)

    assert expenses.backfill(USER) == 3
    assert afters == [None, first, second]


def test_trip_spend_query_excludes_not_spending() -> None:
    text = sql(expenses.trip_spend_query(USER))

    assert "transactions.trip_id IS NOT NULL" in text
    assert "transactions.category IS DISTINCT FROM 'not_spending'" in text
    assert "transactions.amount < 0" in text
    assert f"bank_connections.user_id = '{USER}'" in text
    assert "GROUP BY transactions.trip_id" in text


def trip_row(budget: str | None) -> Trip:
    return Trip(
        id=uuid.uuid4(),
        user_id=USER,
        name="Lisbon",
        start_date=date(2026, 8, 3),
        end_date=date(2026, 8, 10),
        budget=None if budget is None else Decimal(budget),
    )


def test_with_spend_adds_totals() -> None:
    trip = trip_row("1200.00")

    [listed] = expenses.with_spend([trip], {trip.id: Decimal("840.50")})

    assert listed["spent"] == "840.50"
    assert listed["budget"] == "1200.00"


def test_trip_without_budget_has_spend_and_no_budget() -> None:
    trip = trip_row(None)

    [listed] = expenses.with_spend([trip], {})

    assert listed["spent"] == "0.00"
    assert listed["budget"] is None


def test_proposals_never_overwrite_a_correction_saved_meanwhile(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    kept, corrected = uuid.uuid4(), uuid.uuid4()
    session = MagicMock()
    monkeypatch.setattr(expenses, "_seeded_labels", lambda session, user_id: [])
    # The owner corrected the second row while the model was answering.
    session.execute.return_value.scalar.side_effect = [kept, None]
    proposal = Proposal("regular", "ai")

    expenses.write_proposals(session, USER, {kept: proposal, corrected: proposal})

    updates = [sql(call.args[0]) for call in session.execute.call_args_list[:2]]
    assert all("transactions.category_source IS DISTINCT FROM 'owner'" in u for u in updates)
    removed = sql(session.execute.call_args_list[2].args[0])
    assert str(kept) in removed
    assert str(corrected) not in removed
