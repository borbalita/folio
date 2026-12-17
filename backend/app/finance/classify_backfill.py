"""Classify the finance owner's past debits once: `python -m app.finance.classify_backfill`."""

from __future__ import annotations

import sys

from app.config import settings
from app.database import expenses
from app.logging import configure_logging


def main() -> int:
    configure_logging()
    user_id = settings.finance_owner_user_id
    if user_id is None:
        print("Set FINANCE_OWNER_USER_ID first.", file=sys.stderr)
        return 1
    print(f"classified: {expenses.backfill(user_id)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
