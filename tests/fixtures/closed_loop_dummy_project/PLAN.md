# Dummy project plan

Implement this plan in order. A step is complete only when the independent
review reports no findings at any severity and every test listed for that step
passes against the reviewed candidate.

## Step 1: implement the cents calculator

Implement `calculate_total_cents` in `mini_budget.py`.

- Accept a sequence of integer item prices in cents and an integer discount
  percentage.
- Reject a negative item price with `ValueError`.
- Reject a discount outside the inclusive range 0 through 100 with
  `ValueError`.
- Return zero for an empty price sequence.
- Sum prices, apply the percentage discount, and round to the nearest cent
  using half-up rounding for non-negative values.
- Do not use binary floating-point arithmetic for the calculation.

Run:

```sh
python -m unittest discover -s tests -p 'test_calculator.py' -v
```

## Step 2: implement the command-line interface

Implement `main` in `mini_budget.py` with this interface:

```text
python mini_budget.py [--discount PERCENT] PRICE_CENTS [PRICE_CENTS ...]
```

- Accept one or more integer prices in cents and an optional integer discount.
- Print the total as dollars with exactly two decimal places.
- Return exit status 0 on success.
- For invalid input, print a useful error to stderr and return exit status 2.
- Reuse `calculate_total_cents`; do not duplicate its calculation.

Run:

```sh
python -m unittest discover -s tests -p 'test_cli.py' -v
python -m unittest discover -s tests -v
```

After a step passes, PEACH should mark it complete and offer the per-step
commit-and-push choice. Git operations are recorded separately from the step's
review and test verdict.
