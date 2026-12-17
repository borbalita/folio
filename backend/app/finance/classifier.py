"""Propose a category for each debit: rules, trips, the owner's past corrections, then a model.

The database module loads the facts and writes the proposals.
"""

from __future__ import annotations

import re
import uuid
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from functools import lru_cache
from typing import Literal, NamedTuple

import structlog
from openai import OpenAIError
from pydantic import BaseModel, Field
from pydantic_ai import Agent
from pydantic_ai.exceptions import AgentRunError, ModelAPIError
from pydantic_ai.models.openai import OpenAIResponsesModel
from pydantic_ai.providers.openai import OpenAIProvider

from app.config import settings
from app.finance.categories import CATEGORIES, WALLET_BANKS, merchant_key

log = structlog.get_logger(__name__)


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
    remittance: str = ""
    currency: str = "EUR"
    # Bank and account name, e.g. "ING Geschäftskonto".
    account: str = ""


@dataclass(frozen=True, slots=True)
class TripRange:
    id: uuid.UUID
    start: date
    end: date


class Correction(NamedTuple):
    counterparty: str | None
    category: str
    labels: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Context:
    own_ibans: frozenset[str]
    trips: tuple[TripRange, ...]
    # Merchant key → the owner's latest category and labels for it.
    memory: dict[str, tuple[str, tuple[str, ...]]]
    # The user's label names: the model picks only from these.
    labels: tuple[str, ...] = ()
    # The owner's corrections, newest first: examples for the model.
    corrections: tuple[Correction, ...] = ()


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
    corrections: Iterable[Correction | tuple[str | None, str, tuple[str, ...]]],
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


# --- layer 4: the model ------------------------------------------------------------

MAX_EXAMPLES = 5
# An IBAN as banks print it in payment text, with or without spaces.
_IBAN_IN_TEXT = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]){11,30}\b")
# Words too common in shop names to make two shops similar.
_FILLER_WORDS = frozenset({"gmbh", "ag", "se", "sa", "kg", "co", "ltd", "und", "the", "de"})

INSTRUCTIONS = (
    "Sort one bank or PayPal debit into exactly one category and pick fitting labels. "
    "Categories: "
    + "; ".join(f"{key} ({name})" for key, name in CATEGORIES.items())
    + ". The owner's habits: accommodation platforms and festival tickets are vacation; "
    "debits from an ING account are mostly work; Amazon and large purchases are shopping; "
    "purchases in a shop are regular, labelled by the type of shop. "
    "Use only labels from the given list, or none. "
    "Follow the owner's earlier choices for similar shops when they fit. "
    "Say low confidence when the debit could reasonably belong to another category."
)


class ExpenseGuess(BaseModel):
    category: Literal[
        "vacation", "work", "sports", "concerts", "presents", "shopping", "regular",
        "not_spending",
    ]
    labels: list[str] = Field(description="Only labels from the given list.")
    confidence: Literal["high", "low"]


Asker = Callable[[str], ExpenseGuess]


def _words(name: str | None) -> set[str]:
    return {word for word in merchant_key(name).split() if word not in _FILLER_WORDS}


def similar_examples(debit: Debit, corrections: Iterable[Correction]) -> list[Correction]:
    """The owner's corrections for shops sharing a word with this one: best overlap first."""
    words = _words(debit.counterparty_name)
    scored: dict[str, tuple[int, Correction]] = {}
    for found in corrections:
        key = merchant_key(found.counterparty)
        overlap = len(words & _words(found.counterparty))
        if overlap and key not in scored:
            scored[key] = (overlap, found)
    ranked = sorted(scored.values(), key=lambda pair: pair[0], reverse=True)
    return [found for _, found in ranked[:MAX_EXAMPLES]]


def llm_prompt(debit: Debit, labels: Iterable[str], examples: Iterable[Correction]) -> str:
    """What the model sees: no IBAN and no raw bank data."""
    lines = [
        f"Counterparty: {debit.counterparty_name or 'unknown'}",
        f"Text: {_IBAN_IN_TEXT.sub('[IBAN]', debit.remittance)}",
        f"Amount: {-debit.amount} {debit.currency}",
        f"Date: {debit.booking_date.isoformat()}",
        f"Account: {debit.account}",
        f"Labels to choose from: {', '.join(labels) or 'none'}",
    ]
    shown = [
        f"- {found.counterparty} → {found.category}"
        + (f"; labels: {', '.join(found.labels)}" if found.labels else "")
        for found in examples
    ]
    if shown:
        lines += ["The owner's choices for similar shops:", *shown]
    return "\n".join(lines)


def from_guess(guess: ExpenseGuess, labels: tuple[str, ...]) -> Proposal:
    return Proposal(
        guess.category,
        "ai",
        needs_review=guess.confidence == "low",
        labels=tuple(name for name in guess.labels if name in labels),
    )


@lru_cache(maxsize=1)
def _agent() -> Agent[None, ExpenseGuess]:
    return Agent(
        OpenAIResponsesModel(
            settings.expense_classifier_model,
            provider=OpenAIProvider(api_key=settings.openai_api_key),
        ),
        name="expense_classifier",
        instructions=INSTRUCTIONS,
        output_type=ExpenseGuess,
    )


def ask_model(prompt: str) -> ExpenseGuess:
    return _agent().run_sync(prompt).output


def propose_with_model(
    debits: Iterable[Debit], ctx: Context, ask: Asker | None = None
) -> dict[uuid.UUID, Proposal]:
    """One call per debit; a failed call leaves the debit for review and the next sync."""
    ask = ask or ask_model
    proposals: dict[uuid.UUID, Proposal] = {}
    for debit in debits:
        prompt = llm_prompt(debit, ctx.labels, similar_examples(debit, ctx.corrections))
        try:
            proposals[debit.id] = from_guess(ask(prompt), ctx.labels)
        except (AgentRunError, ModelAPIError, OpenAIError) as exc:
            log.warning("expense_classifier_failed", error=type(exc).__name__)
            proposals[debit.id] = UNCATEGORIZED
    return proposals
