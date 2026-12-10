"""Categories, labels and a trip for the demo user's debits, set without a model call.

The real classifier layers run over the base state; the rows they leave get a fixed
proposal from `AI_PROPOSALS`, standing in for the model.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from app.database.bank_connections import DEMO_BANKS
from app.database.models.finance.label import Label, TransactionLabel
from app.database.models.finance.transaction import Transaction
from app.database.models.finance.trip import Trip
from app.demo.accounts import DEMO_IBANS, DemoAccounts
from app.finance.categories import DEFAULT_LABELS
from app.finance.classifier import (
    Context,
    Debit,
    Proposal,
    TripRange,
    build_memory,
    normalize_iban,
    propose_all,
)

TRIP_NAME = "Lisbon"
# Two weeks ending 10 days ago, so the current or last month shows vacation.
TRIP_START_DAYS_AGO = 24
TRIP_END_DAYS_AGO = 10

# The owner sorted the first expense at these shops; later ones follow by merchant memory.
OWNER_CORRECTIONS: dict[str, tuple[str, tuple[str, ...]]] = {
    "Frischmarkt Lindenstraße": ("regular", ("grocery store",)),
    "Café Nordlicht": ("regular", ("café",)),
    "Hausverwaltung Kranich": ("regular", ()),
    "Nordhafen Hosting UG (haftungsbeschränkt)": ("work", ("software",)),
}

# Counterparty → (category, labels, needs review), as the model would propose them.
AI_PROPOSALS: dict[str, tuple[str, tuple[str, ...], bool]] = {
    "Biomarkt am Ufer": ("regular", ("grocery store",), False),
    "Apotheke am Mehringdamm": ("regular", ("pharmacy",), False),
    "Drogerie Weiss": ("regular", ("drugstore",), False),
    "Buchhandlung Seitenwind": ("shopping", (), True),
    "Kiezkiste Versand": ("shopping", (), False),
    "Seitenwind Online": ("shopping", (), False),
    "Ufer Outdoor Shop": ("shopping", ("clothes",), False),
    "Havelwatt Energie GmbH": ("regular", (), False),
    "Wellenfunk Mobil GmbH": ("regular", (), False),
    "Zahnarztpraxis Dr. Rothenbach": ("regular", (), False),
    "Eisenhalle Fitness": ("sports", (), False),
    "KAYA BRANDT MALERFACHBETR.": ("regular", (), True),
    "Malerfachbetrieb Kaya & Brandt": ("regular", (), False),
}


@dataclass(frozen=True, slots=True)
class ExpenseRows:
    labels: list[Label]
    trips: list[Trip]
    transaction_labels: list[TransactionLabel]


def demo_trip(user_id: uuid.UUID, today: date) -> Trip:
    return Trip(
        id=uuid.uuid4(),
        user_id=user_id,
        name=TRIP_NAME,
        start_date=today - timedelta(days=TRIP_START_DAYS_AGO),
        end_date=today - timedelta(days=TRIP_END_DAYS_AGO),
        # Below the trip's spend, so the trips dialog shows the over-budget color.
        budget=Decimal("500.00"),
    )


def _debit(tx: Transaction, banks: dict[uuid.UUID, str]) -> Debit:
    return Debit(
        id=tx.id,
        booking_date=tx.booking_date,
        amount=tx.amount,
        counterparty_name=tx.counterparty_name,
        counterparty_iban=tx.counterparty_iban,
        bank=banks[tx.account_id],
        source=tx.category_source,
    )


def categorize(
    transactions: list[Transaction], accounts: DemoAccounts, user_id: uuid.UUID, today: date
) -> ExpenseRows:
    """Sets each debit's category in place and returns the rows that go with them."""
    labels = [Label(id=uuid.uuid4(), user_id=user_id, name=name) for name in DEFAULT_LABELS]
    label_ids = {label.name: label.id for label in labels}
    trip = demo_trip(user_id, today)
    proposals: dict[uuid.UUID, Proposal] = {}

    corrected: set[str] = set()
    for tx in sorted(transactions, key=lambda t: t.booking_date):
        name = tx.counterparty_name or ""
        if tx.amount < 0 and name in OWNER_CORRECTIONS and name not in corrected:
            corrected.add(name)
            category, names = OWNER_CORRECTIONS[name]
            tx.category_source = "owner"
            proposals[tx.id] = Proposal(category, "owner", labels=names)

    banks = dict(zip(accounts.account_ids, DEMO_BANKS, strict=True))
    owner_newest_first = sorted(
        (tx for tx in transactions if tx.id in proposals),
        key=lambda t: t.booking_date,
        reverse=True,
    )
    context = Context(
        own_ibans=frozenset(normalize_iban(iban) for iban in DEMO_IBANS),
        trips=(TripRange(trip.id, trip.start_date, trip.end_date),),
        memory=build_memory(
            (tx.counterparty_name, *OWNER_CORRECTIONS[tx.counterparty_name or ""])
            for tx in owner_newest_first
        ),
    )
    for transaction_id, proposal in propose_all(
        (_debit(tx, banks) for tx in transactions), context
    ).items():
        if proposal.category is None:
            tx = next(t for t in transactions if t.id == transaction_id)
            category, names, review = AI_PROPOSALS[tx.counterparty_name or ""]
            proposal = Proposal(category, "ai", needs_review=review, labels=names)
        proposals[transaction_id] = proposal

    links: list[TransactionLabel] = []
    for tx in transactions:
        if (proposal := proposals.get(tx.id)) is None:
            continue
        tx.category = proposal.category
        tx.category_source = proposal.source
        tx.needs_review = proposal.needs_review
        tx.trip_id = proposal.trip_id
        links += [TransactionLabel(transaction_id=tx.id, label_id=label_ids[n]) for n in proposal.labels]
    return ExpenseRows(labels, [trip], links)
