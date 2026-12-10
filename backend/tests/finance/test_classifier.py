import uuid
from datetime import date
from decimal import Decimal

from app.finance.categories import merchant_key
from app.finance.classifier import (
    Context,
    Debit,
    Proposal,
    TripRange,
    build_memory,
    classify,
    propose_all,
)

OWN_IBAN = "DE02120300000000202051"
TRIP = uuid.uuid4()


def debit(
    name: str | None = "REWE Markt 123",
    *,
    amount: str = "-12.00",
    day: date = date(2026, 8, 20),
    iban: str | None = None,
    bank: str = "N26",
    source: str | None = None,
) -> Debit:
    return Debit(
        id=uuid.uuid4(),
        booking_date=day,
        amount=Decimal(amount),
        counterparty_name=name,
        counterparty_iban=iban,
        bank=bank,
        source=source,
    )


def ctx(**overrides: object) -> Context:
    values: dict[str, object] = {"own_ibans": frozenset({OWN_IBAN}), "trips": (), "memory": {}}
    values.update(overrides)
    return Context(**values)  # type: ignore[arg-type]


def test_paypal_funding_is_not_spending() -> None:
    proposal = classify(debit("PayPal Europe S.a.r.l. et Cie S.C.A", amount="-25.00"), ctx())

    assert proposal == Proposal("not_spending", "rule")


def test_transfer_to_own_account_is_not_spending() -> None:
    # Banks print IBANs with spaces or in lower case.
    spaced = "de02 1203 0000 0000 2020 51"

    proposal = classify(debit("Borbala Tasnadi", iban=spaced), ctx())

    assert proposal == Proposal("not_spending", "rule")


def test_mary_round_amount_is_sports() -> None:
    proposal = classify(debit("Mary Smith", amount="-40.00", bank="PayPal"), ctx())

    assert proposal == Proposal("sports", "rule")


def test_mary_odd_amount_needs_review() -> None:
    proposal = classify(debit("Mary Smith", amount="-37.50", bank="PayPal"), ctx())

    assert proposal == Proposal("sports", "rule", needs_review=True)


def test_mary_outside_paypal_is_not_the_sports_rule() -> None:
    assert classify(debit("Mary Smith", amount="-40.00"), ctx()) is None


def test_debit_in_trip_is_vacation() -> None:
    trips = (TripRange(TRIP, date(2026, 8, 3), date(2026, 8, 10)),)

    proposal = classify(debit(day=date(2026, 8, 5)), ctx(trips=trips))

    assert proposal == Proposal("vacation", "trip", trip_id=TRIP)


def test_trip_ends_are_inclusive_and_outside_days_are_not_vacation() -> None:
    trips = (TripRange(TRIP, date(2026, 8, 3), date(2026, 8, 10)),)

    assert classify(debit(day=date(2026, 8, 10)), ctx(trips=trips)) is not None
    assert classify(debit(day=date(2026, 8, 11)), ctx(trips=trips)) is None


def test_rules_win_over_a_trip() -> None:
    trips = (TripRange(TRIP, date(2026, 8, 3), date(2026, 8, 10)),)

    proposal = classify(debit("PayPal Europe", day=date(2026, 8, 5)), ctx(trips=trips))

    assert proposal == Proposal("not_spending", "rule")


def test_merchant_memory_copies_category_and_labels() -> None:
    memory = {merchant_key("REWE Markt 123"): ("regular", ("grocery store",))}

    proposal = classify(debit("REWE Markt 456"), ctx(memory=memory))

    assert proposal == Proposal("regular", "merchant", labels=("grocery store",))


def test_merchant_key_ignores_branch_numbers_case_and_punctuation() -> None:
    assert merchant_key("REWE Markt 123") == merchant_key("rewe  markt, 456") == "rewe markt"


def test_unknown_counterparty_has_no_proposal() -> None:
    assert classify(debit("Somewhere New"), ctx()) is None


def test_owner_rows_are_never_proposed() -> None:
    # Every layer would match this row, yet the owner's choice stands.
    trips = (TripRange(TRIP, date(2026, 8, 3), date(2026, 8, 10)),)
    owner = debit("PayPal Europe", day=date(2026, 8, 5), source="owner")

    assert propose_all([owner], ctx(trips=trips)) == {}


def test_unmatched_rows_are_left_uncategorized_for_review() -> None:
    row = debit("Somewhere New", source="trip")

    assert propose_all([row], ctx()) == {row.id: Proposal(None, None, needs_review=True)}


def test_credits_are_never_classified() -> None:
    refund = debit("PayPal Europe", amount="25.00")

    assert propose_all([refund], ctx()) == {}


def test_memory_takes_latest_owner_row() -> None:
    newest_first = [
        ("REWE Markt 9", "shopping", ()),
        ("REWE Markt 1", "regular", ("grocery store",)),
        ("Café Nordlicht", "regular", ("café",)),
    ]

    memory = build_memory(newest_first)

    assert memory == {"rewe markt": ("shopping", ()), "café nordlicht": ("regular", ("café",))}
