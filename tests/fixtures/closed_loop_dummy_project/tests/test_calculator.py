"""Tests for step 1 of the dummy project plan."""

import unittest

from mini_budget import calculate_total_cents


class CalculateTotalCentsTests(unittest.TestCase):
    def test_sums_prices_without_a_discount(self) -> None:
        self.assertEqual(calculate_total_cents([399, 601]), 1000)

    def test_applies_discount_to_the_sum(self) -> None:
        self.assertEqual(calculate_total_cents([399, 601], 10), 900)

    def test_rounds_half_up_to_a_cent(self) -> None:
        self.assertEqual(calculate_total_cents([1], 50), 1)

    def test_empty_prices_return_zero(self) -> None:
        self.assertEqual(calculate_total_cents([]), 0)

    def test_rejects_negative_prices(self) -> None:
        with self.assertRaises(ValueError):
            calculate_total_cents([100, -1])

    def test_rejects_discounts_outside_zero_to_one_hundred(self) -> None:
        for discount_percent in (-1, 101):
            with self.subTest(discount_percent=discount_percent):
                with self.assertRaises(ValueError):
                    calculate_total_cents([100], discount_percent)


if __name__ == "__main__":
    unittest.main()
