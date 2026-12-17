"""Debits as expenses: classifying them, the month view, the owner's corrections, labels and trips."""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import date
from decimal import Decimal
from typing import Any, Literal

from fastapi import HTTPException, status
from sqlalchemy import ColumnElement, Select, and_, delete, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.database.engine import get_session
from app.database.models.finance.bank_account import BankAccount
from app.database.models.finance.bank_connection import BankConnection
from app.database.models.finance.label import Label, TransactionLabel
from app.database.models.finance.transaction import Transaction
from app.database.models.finance.trip import Trip
from app.finance import classifier
from app.finance.categories import DEFAULT_LABELS
from app.finance.classifier import (
    UNCATEGORIZED,
    Context,
    Correction,
    Debit,
    Proposal,
    TripRange,
    build_memory,
    normalize_iban,
    propose_all,
)

Tab = Literal["personal", "work", "not_counted"]

OWNER = "owner"


def _users_debits(user_id: uuid.UUID) -> Select:
    return (
        select(Transaction, BankConnection.bank, BankAccount.name)
        .join(BankAccount, Transaction.account_id == BankAccount.id)
        .join(BankConnection, BankAccount.connection_id == BankConnection.id)
        .where(BankConnection.user_id == user_id, Transaction.amount < 0)
    )


# --- classifying -------------------------------------------------------------------


def debits_to_classify(user_id: uuid.UUID, *scope: ColumnElement[bool]) -> Select:
    """The user's debits the classifier may change, within any of `scope` when given."""
    stmt = _users_debits(user_id).where(Transaction.category_source.is_distinct_from(OWNER))
    if scope:
        stmt = stmt.where(or_(*scope))
    return stmt


def _labels_by_transaction(
    session: Session, transaction_ids: list[uuid.UUID]
) -> dict[uuid.UUID, list[tuple[uuid.UUID, str]]]:
    found: dict[uuid.UUID, list[tuple[uuid.UUID, str]]] = defaultdict(list)
    if not transaction_ids:
        return found
    rows = session.execute(
        select(TransactionLabel.transaction_id, Label.id, Label.name)
        .join(Label, Label.id == TransactionLabel.label_id)
        .where(TransactionLabel.transaction_id.in_(transaction_ids))
        .order_by(Label.name)
    ).all()
    for transaction_id, label_id, name in rows:
        found[transaction_id].append((label_id, name))
    return found


def _context(session: Session, user_id: uuid.UUID) -> Context:
    ibans = session.scalars(
        select(BankAccount.iban)
        .join(BankConnection, BankAccount.connection_id == BankConnection.id)
        .where(BankConnection.user_id == user_id, BankAccount.iban.is_not(None))
    ).all()
    trips = session.scalars(
        select(Trip).where(Trip.user_id == user_id).order_by(Trip.start_date)
    ).all()
    # "Latest" is by booking date: the newest expense the owner sorted for that shop.
    owner_rows = session.execute(
        _users_debits(user_id)
        .where(Transaction.category_source == OWNER, Transaction.category.is_not(None))
        .order_by(Transaction.booking_date.desc(), Transaction.created_at.desc())
    ).all()
    labels = _labels_by_transaction(session, [tx.id for tx, _, _ in owner_rows])
    corrections = tuple(
        Correction(tx.counterparty_name, tx.category, tuple(name for _, name in labels[tx.id]))
        for tx, _, _ in owner_rows
    )
    return Context(
        own_ibans=frozenset(normalize_iban(iban) for iban in ibans),
        trips=tuple(TripRange(t.id, t.start_date, t.end_date) for t in trips),
        memory=build_memory(corrections),
        labels=tuple(label.name for label in _seeded_labels(session, user_id)),
        corrections=corrections,
    )


def _debit(tx: Transaction, bank: str, account_name: str | None) -> Debit:
    return Debit(
        id=tx.id,
        booking_date=tx.booking_date,
        amount=tx.amount,
        counterparty_name=tx.counterparty_name,
        counterparty_iban=tx.counterparty_iban,
        bank=bank,
        source=tx.category_source,
        remittance=tx.remittance,
        currency=tx.currency,
        account=" ".join(part for part in (bank, account_name) if part),
    )


def write_proposals(
    session: Session, user_id: uuid.UUID, proposals: dict[uuid.UUID, Proposal]
) -> None:
    """Set each row's category and replace its labels; the caller commits."""
    if not proposals:
        return
    label_ids = {label.name: label.id for label in _seeded_labels(session, user_id)}
    written: list[uuid.UUID] = []
    for transaction_id, proposal in proposals.items():
        # The owner may have corrected the row while the model was answering.
        found = session.execute(
            update(Transaction)
            .where(
                Transaction.id == transaction_id,
                Transaction.category_source.is_distinct_from(OWNER),
            )
            .values(
                category=proposal.category,
                category_source=proposal.source,
                needs_review=proposal.needs_review,
                trip_id=proposal.trip_id,
            )
            .returning(Transaction.id)
        ).scalar()
        if found is not None:
            written.append(transaction_id)
    if not written:
        return
    session.execute(delete(TransactionLabel).where(TransactionLabel.transaction_id.in_(written)))
    links = [
        {"transaction_id": transaction_id, "label_id": label_ids[name]}
        for transaction_id in written
        for name in proposals[transaction_id].labels
        if name in label_ids
    ]
    if links:
        session.execute(insert(TransactionLabel).values(links).on_conflict_do_nothing())


def _reclassify(session: Session, user_id: uuid.UUID, *scope: ColumnElement[bool]) -> int:
    return _classify_rows(session, user_id, session.execute(debits_to_classify(user_id, *scope)).all())


def _classify_rows(session: Session, user_id: uuid.UUID, rows: list) -> int:
    debits = [_debit(tx, bank, account_name) for tx, bank, account_name in rows]
    ctx = _context(session, user_id)
    proposals = propose_all(debits, ctx)
    unmatched = [debit for debit in debits if proposals.get(debit.id) == UNCATEGORIZED]
    proposals.update(classifier.propose_with_model(unmatched, ctx, classifier.ask_model))
    # Rows already waiting for review stay as they are, so each sync doesn't rewrite them.
    waiting = {tx.id for tx, _, _ in rows if tx.category_source is None and tx.needs_review}
    proposals = {
        tx_id: p for tx_id, p in proposals.items() if not (tx_id in waiting and p == UNCATEGORIZED)
    }
    write_proposals(session, user_id, proposals)
    return len(proposals)


def classify_new(user_id: uuid.UUID) -> int:
    """Classify debits no layer has sorted yet: new from sync, or left for review."""
    with get_session() as session:
        count = _reclassify(session, user_id, Transaction.category_source.is_(None))
        session.commit()
    return count


def backfill_query(user_id: uuid.UUID, after: uuid.UUID | None, size: int) -> Select:
    stmt = debits_to_classify(user_id, Transaction.category_source.is_(None))
    if after is not None:
        stmt = stmt.where(Transaction.id > after)
    return stmt.order_by(Transaction.id).limit(size)


def classify_batch(
    user_id: uuid.UUID, after: uuid.UUID | None, size: int
) -> tuple[int, uuid.UUID | None]:
    """Classify one page of unsorted debits; returns the count and the page's last id."""
    with get_session() as session:
        rows = session.execute(backfill_query(user_id, after, size)).all()
        if not rows:
            return 0, None
        count = _classify_rows(session, user_id, rows)
        session.commit()
    return count, rows[-1][0].id


def backfill(user_id: uuid.UUID, size: int = 50) -> int:
    """Every unsorted debit once, paged by id so rows the model failed on are not retried."""
    total, after = 0, None
    while True:
        count, after = classify_batch(user_id, after, size)
        if after is None:
            return total
        total += count


# --- the month view ----------------------------------------------------------------


def _tab_filter(tab: Tab) -> ColumnElement[bool]:
    if tab == "work":
        return Transaction.category == "work"
    if tab == "not_counted":
        return Transaction.category == "not_spending"
    # Uncategorized rows show here, flagged for review.
    return or_(
        Transaction.category.is_(None),
        Transaction.category.not_in(("work", "not_spending")),
    )


def month_bounds(month: date) -> tuple[date, date]:
    start = month.replace(day=1)
    following = date(start.year + start.month // 12, start.month % 12 + 1, 1)
    return start, following


def month_query(
    user_id: uuid.UUID, month: date, tab: Tab, needs_review: bool | None
) -> Select:
    start, following = month_bounds(month)
    stmt = _users_debits(user_id).where(
        Transaction.booking_date >= start,
        Transaction.booking_date < following,
        _tab_filter(tab),
    )
    if needs_review is not None:
        stmt = stmt.where(Transaction.needs_review.is_(needs_review))
    return stmt.order_by(Transaction.booking_date.desc(), Transaction.created_at.desc())


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Spending per category and per label, as positive amounts; a row counts under each label."""
    by_category: dict[str | None, Decimal] = defaultdict(Decimal)
    by_label: dict[str, Decimal] = defaultdict(Decimal)
    total = Decimal(0)
    for row in rows:
        spent = -Decimal(row["amount"])
        total += spent
        by_category[row["category"]] += spent
        for label in row["labels"]:
            by_label[label["name"]] += spent

    def ranked(totals: dict) -> list[tuple[Any, Decimal]]:
        return sorted(totals.items(), key=lambda item: item[1], reverse=True)

    return {
        "total": str(total),
        "categories": [
            {"category": category, "total": str(amount)}
            for category, amount in ranked(by_category)
        ],
        "labels": [{"name": name, "total": str(amount)} for name, amount in ranked(by_label)],
    }


def _row(
    tx: Transaction, bank: str, account_name: str | None, labels: list[tuple[uuid.UUID, str]]
) -> dict[str, Any]:
    return {
        "id": str(tx.id),
        "date": tx.booking_date.isoformat(),
        "bank": bank,
        "accountName": account_name,
        "counterparty": tx.counterparty_name,
        "remittance": tx.remittance,
        "amount": str(tx.amount),
        "currency": tx.currency,
        "category": tx.category,
        "categorySource": tx.category_source,
        "needsReview": tx.needs_review,
        "tripId": str(tx.trip_id) if tx.trip_id else None,
        "labels": [{"id": str(label_id), "name": name} for label_id, name in labels],
    }


def _rows(session: Session, stmt: Select) -> list[dict[str, Any]]:
    found = session.execute(stmt).all()
    labels = _labels_by_transaction(session, [tx.id for tx, _, _ in found])
    return [_row(tx, bank, name, labels[tx.id]) for tx, bank, name in found]


def list_month(
    user_id: uuid.UUID, month: date, tab: Tab, needs_review: bool | None = None
) -> dict[str, Any]:
    with get_session() as session:
        rows = _rows(session, month_query(user_id, month, tab, needs_review))
    return {"month": month.strftime("%Y-%m"), "tab": tab, "rows": rows, **summarize(rows)}


# --- corrections -------------------------------------------------------------------


def correct(
    user_id: uuid.UUID,
    ids: list[uuid.UUID],
    *,
    category: str | None,
    add_labels: list[uuid.UUID],
    remove_labels: list[uuid.UUID],
) -> list[dict[str, Any]]:
    """The owner's choice for these debits; it is never reclassified afterwards."""
    ids = list(dict.fromkeys(ids))
    with get_session() as session:
        owned = set(
            session.scalars(
                _users_debits(user_id)
                .with_only_columns(Transaction.id)
                .where(Transaction.id.in_(ids))
            ).all()
        )
        if owned != set(ids):
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Expense not found")
        wanted = set(add_labels) | set(remove_labels)
        known = set(
            session.scalars(
                select(Label.id).where(Label.user_id == user_id, Label.id.in_(wanted))
            ).all()
        )
        if known != wanted:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Label not found")
        values: dict[str, Any] = {"category_source": OWNER, "needs_review": False}
        if category is not None:
            values["category"] = category
            if category != "vacation":
                values["trip_id"] = None
        session.execute(update(Transaction).where(Transaction.id.in_(ids)).values(values))
        if remove_labels:
            session.execute(
                delete(TransactionLabel).where(
                    TransactionLabel.transaction_id.in_(ids),
                    TransactionLabel.label_id.in_(remove_labels),
                )
            )
        if add_labels:
            session.execute(
                insert(TransactionLabel)
                .values([{"transaction_id": t, "label_id": lb} for t in ids for lb in add_labels])
                .on_conflict_do_nothing()
            )
        session.commit()
        return _rows(
            session,
            _users_debits(user_id)
            .where(Transaction.id.in_(ids))
            .order_by(Transaction.booking_date.desc()),
        )


# --- labels ------------------------------------------------------------------------


def _seeded_labels(session: Session, user_id: uuid.UUID) -> list[Label]:
    """The user's labels, the default list added the first time."""
    labels = session.scalars(
        select(Label).where(Label.user_id == user_id).order_by(Label.name)
    ).all()
    if labels:
        return list(labels)
    session.execute(
        insert(Label)
        .values([{"id": uuid.uuid4(), "user_id": user_id, "name": n} for n in DEFAULT_LABELS])
        .on_conflict_do_nothing()
    )
    return list(
        session.scalars(select(Label).where(Label.user_id == user_id).order_by(Label.name))
    )


def _label(label: Label) -> dict[str, str]:
    return {"id": str(label.id), "name": label.name}


def list_labels(user_id: uuid.UUID) -> list[dict[str, str]]:
    with get_session() as session:
        labels = _seeded_labels(session, user_id)
        session.commit()
    return [_label(label) for label in labels]


def create_label(user_id: uuid.UUID, name: str) -> dict[str, str]:
    """Adds the label; a name the user already has returns that label."""
    with get_session() as session:
        _seeded_labels(session, user_id)
        session.execute(
            insert(Label)
            .values(id=uuid.uuid4(), user_id=user_id, name=name)
            .on_conflict_do_nothing()
        )
        label = session.scalars(
            select(Label).where(Label.user_id == user_id, Label.name == name)
        ).one()
        session.commit()
    return _label(label)


# --- trips -------------------------------------------------------------------------


def _trip(trip: Trip) -> dict[str, Any]:
    return {
        "id": str(trip.id),
        "name": trip.name,
        "startDate": trip.start_date.isoformat(),
        "endDate": trip.end_date.isoformat(),
        "budget": None if trip.budget is None else str(trip.budget),
    }


def _in_range(start: date, end: date) -> ColumnElement[bool]:
    return and_(Transaction.booking_date >= start, Transaction.booking_date <= end)


def _owned_trip(session: Session, user_id: uuid.UUID, trip_id: uuid.UUID) -> Trip:
    trip = session.get(Trip, trip_id)
    if trip is None or trip.user_id != user_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Trip not found")
    return trip


def trip_spend_query(user_id: uuid.UUID) -> Select:
    """Spend per trip: its linked debits as positive totals, money moves left out."""
    return (
        select(Transaction.trip_id, -func.sum(Transaction.amount))
        .join(BankAccount, Transaction.account_id == BankAccount.id)
        .join(BankConnection, BankAccount.connection_id == BankConnection.id)
        .where(
            BankConnection.user_id == user_id,
            Transaction.amount < 0,
            Transaction.trip_id.is_not(None),
            Transaction.category.is_distinct_from("not_spending"),
        )
        .group_by(Transaction.trip_id)
    )


def with_spend(trips: list[Trip], spend: dict[uuid.UUID, Decimal]) -> list[dict[str, Any]]:
    return [
        {**_trip(trip), "spent": str(spend.get(trip.id, Decimal("0.00")))} for trip in trips
    ]


def list_trips(user_id: uuid.UUID) -> list[dict[str, Any]]:
    with get_session() as session:
        trips = session.scalars(
            select(Trip).where(Trip.user_id == user_id).order_by(Trip.start_date.desc())
        ).all()
        spend = dict(session.execute(trip_spend_query(user_id)).tuples().all())
    return with_spend(list(trips), spend)


def trip_expenses(user_id: uuid.UUID, trip_id: uuid.UUID) -> list[dict[str, Any]]:
    with get_session() as session:
        _owned_trip(session, user_id, trip_id)
        return _rows(
            session,
            _users_debits(user_id)
            .where(Transaction.trip_id == trip_id)
            .order_by(Transaction.booking_date.desc()),
        )


def create_trip(user_id: uuid.UUID, fields: dict[str, Any]) -> dict[str, Any]:
    """Adds the trip and turns the non-corrected debits in its dates into vacation."""
    with get_session() as session:
        trip = Trip(id=uuid.uuid4(), user_id=user_id, **fields)
        session.add(trip)
        session.flush()
        _reclassify(session, user_id, _in_range(trip.start_date, trip.end_date))
        session.commit()
        return _trip(trip)


def update_trip(
    user_id: uuid.UUID, trip_id: uuid.UUID, changes: dict[str, Any]
) -> dict[str, Any]:
    """Changes the trip; debits in its old and new dates are classified again."""
    with get_session() as session:
        trip = _owned_trip(session, user_id, trip_id)
        old = _in_range(trip.start_date, trip.end_date)
        for field, value in changes.items():
            setattr(trip, field, value)
        if trip.end_date < trip.start_date:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "The trip ends before it starts.")
        session.flush()
        _reclassify(session, user_id, old, _in_range(trip.start_date, trip.end_date))
        session.commit()
        return _trip(trip)


def delete_trip(user_id: uuid.UUID, trip_id: uuid.UUID) -> None:
    """Removes the trip; its debits are classified again without it."""
    with get_session() as session:
        trip = _owned_trip(session, user_id, trip_id)
        dates = _in_range(trip.start_date, trip.end_date)
        session.delete(trip)
        session.flush()
        _reclassify(session, user_id, dates)
        session.commit()
