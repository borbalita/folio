"""Expense categories and labels, fixed in code; the owner adds labels, never categories."""

from __future__ import annotations

import re

CATEGORIES: dict[str, str] = {
    "vacation": "Vacation",
    "work": "Work",
    "sports": "Sports",
    "concerts": "Concerts",
    "presents": "Presents",
    "shopping": "Shopping",
    "regular": "Regular expenses",
    "not_spending": "Not spending",
}

# Seeded for each user on first use; the classifier only picks from the user's list.
DEFAULT_LABELS: tuple[str, ...] = (
    "grocery store",
    "drugstore",
    "restaurant",
    "café",
    "transport",
    "pharmacy",
    "clothes",
    "software",
    "travel",
    "hardware",
)

# Wallet accounts whose top-ups show on the bank side; TalerPay is the demo's PayPal.
WALLET_BANKS: tuple[str, ...] = ("PayPal", "TalerPay")

_NOT_LETTERS = re.compile(r"[^\w\s]|\d|_")


def merchant_key(name: str | None) -> str:
    """One key per shop, so its branches ("REWE Markt 123", "REWE Markt 456") share a correction."""
    return " ".join(_NOT_LETTERS.sub(" ", (name or "").lower()).split())
