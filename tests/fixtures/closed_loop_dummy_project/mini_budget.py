"""Tiny cents-based budget calculator used as a PEACH test target."""

from __future__ import annotations

import argparse
from collections.abc import Sequence


def calculate_total_cents(
    item_prices_cents: Sequence[int],
    discount_percent: int = 0,
) -> int:
    """Return the discounted total in cents.

    See PLAN.md for the input validation and rounding contract.
    """
    raise NotImplementedError("Step 1 is not implemented")


def main(argv: Sequence[str] | None = None) -> int:
    """Run the dummy project's command-line interface."""
    parser = argparse.ArgumentParser(description="Calculate a discounted total.")
    parser.add_argument("prices_cents", type=int, nargs="+")
    parser.add_argument("--discount", type=int, default=0)
    parser.parse_args(argv)
    raise NotImplementedError("Step 2 is not implemented")


if __name__ == "__main__":
    raise SystemExit(main())
