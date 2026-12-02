"""Tests for step 2 of the dummy project plan."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parents[1]
CLI_PATH = PROJECT_DIR / "mini_budget.py"


class CommandLineTests(unittest.TestCase):
    def run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(CLI_PATH), *args],
            capture_output=True,
            check=False,
            cwd=PROJECT_DIR,
            text=True,
        )

    def test_prints_dollars_and_cents(self) -> None:
        result = self.run_cli("399", "601", "--discount", "10")

        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "9.00\n")
        self.assertEqual(result.stderr, "")

    def test_invalid_discount_returns_usage_error(self) -> None:
        result = self.run_cli("100", "--discount", "101")

        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("discount", result.stderr.lower())

    def test_missing_prices_returns_usage_error(self) -> None:
        result = self.run_cli("--discount", "10")

        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertTrue(result.stderr)


if __name__ == "__main__":
    unittest.main()
