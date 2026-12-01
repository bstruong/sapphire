#!/usr/bin/env python3
"""QA: shared ``calendar_month_bounds`` used by history + suggest wrappers."""

from __future__ import annotations

import sys
from datetime import date


def main() -> int:
    print("QA: shared calendar_month_bounds")
    failures = 0
    from app.db.dates import calendar_month_bounds
    from app.db.history import _month_bounds as history_bounds
    from app.models.exceptions import TokenError
    from app.spend.suggest import _month_bounds as suggest_bounds

    expected = (date(2026, 12, 1), date(2027, 1, 1))
    if calendar_month_bounds(2026, 12) == expected:
        print("[PASS] December rolls into next year")
    else:
        failures += 1
        print("[FAIL] December bounds incorrect")

    if (
        history_bounds(2026, 3)
        == suggest_bounds(2026, 3)
        == calendar_month_bounds(2026, 3)
    ):
        print("[PASS] history + suggest share calendar math")
    else:
        failures += 1
        print("[FAIL] wrappers disagree with shared helper")

    try:
        history_bounds(2026, 0)
        failures += 1
        print("[FAIL] history should raise on month=0")
    except ValueError:
        print("[PASS] history invalid month → ValueError")

    try:
        suggest_bounds(2026, 0)
        failures += 1
        print("[FAIL] suggest should raise on month=0")
    except TokenError:
        print("[PASS] suggest invalid month → TokenError")

    print("Result:", "[PASS]" if failures == 0 else "[FAIL]")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
