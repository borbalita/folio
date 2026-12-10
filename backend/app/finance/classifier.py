"""Propose a category for each debit: rules, then trips, then the owner's past corrections.

Pure: the database module loads the facts and writes the proposals.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.finance.categories import WALLET_BANKS, merchant_key


@dataclass(frozen=True, slots=True)
class Debit:
    id: uuid.UUID
    booking_date: date
    amount: Decimal
    counterparty_name: str | None
    counterparty_iban: str | None
    # The connection's bank, e.g. "N26" or "PayPal".
    bank: str
    source: str | None


@dataclass(frozen=True, slots=True)
class TripRange:
    id: uuid.UUID
    start: date
    end: date


@dataclass(frozen=True, slots=True)
class Context:
    own_ibans: frozenset[str]
    trips: tuple[TripRange, ...]
    # Merchant key → the owner's latest category and labels for it.
    memory: dict[str, tuple[str, tuple[str, ...]]]


@dataclass(frozen=True, slots=True)
class Proposal:
    category: str | None
    source: str | None
    needs_review: bool = False
    trip_id: uuid.UUID | None = None
    labels: tuple[str, ...] = ()


UNCATEGORIZED = Proposal(None, None, needs_review=True)


def normalize_iban(iban: str) -> str:
    return iban.replace(" ", "").upper()


def _rule(debit: Debit, ctx: Context) -> Proposal | None:
    name = (debit.counterparty_name or "").lower()
    on_wallet = debit.bank in WALLET_BANKS
    if not on_wallet and any(wallet.lower() in name for wallet in WALLET_BANKS):
        return Proposal("not_spending", "rule")
    if debit.counterparty_iban and normalize_iban(debit.counterparty_iban) in ctx.own_ibans:
        return Proposal("not_spending", "rule")
    if on_wallet and "mary" in merchant_key(name).split():
        # The owner's sports payments to Mary are always whole fives.
        round_five = -debit.amount % 5 == 0
        return Proposal("sports", "rule", needs_review=not round_five)
    return None


def build_memory(
    corrections: Iterable[tuple[str | None, str, tuple[str, ...]]],
) -> dict[str, tuple[str, tuple[str, ...]]]:
    """Merchant key → category and labels, from owner rows ordered newest first."""
    memory: dict[str, tuple[str, tuple[str, ...]]] = {}
    for name, category, labels in corrections:
        key = merchant_key(name)
        if key and key not in memory:
            memory[key] = (category, labels)
    return memory


def classify(debit: Debit, ctx: Context) -> Proposal | None:
    """First match wins; None when no layer knows the debit."""
    if proposal := _rule(debit, ctx):
        return proposal
    for trip in ctx.trips:
        if trip.start <= debit.booking_date <= trip.end:
            return Proposal("vacation", "trip", trip_id=trip.id)
    if remembered := ctx.memory.get(merchant_key(debit.counterparty_name)):
        category, labels = remembered
        return Proposal(category, "merchant", labels=labels)
    return None


def propose_all(debits: Iterable[Debit], ctx: Context) -> dict[uuid.UUID, Proposal]:
    """What each non-owner debit should now carry; credits and owner rows are left alone."""
    return {
        debit.id: classify(debit, ctx) or UNCATEGORIZED
        for debit in debits
        if debit.amount < 0 and debit.source != "owner"
    }
