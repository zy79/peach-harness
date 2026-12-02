# PEACH end-to-end scenarios

Run these scenarios against a disposable copy of this project after the PEACH
runner can execute confirmed plan steps.

## Happy path

1. Confirm `PLAN.md` and select Step 1.
2. Run the calculator tests and require observed success before review can pass.
3. Review the exact candidate, complete Step 1, and exercise the choice to leave
   changes uncommitted.
4. Run Step 2, then run its tests and the full test suite.
5. Review and complete Step 2. Select commit and push to a local bare remote.
6. Confirm that the push contains only the accepted changes from the selected
   step and that the recorded step status is complete.

## Minor finding must be fixed

After the coding agent implements Step 1, insert an unused local assignment
inside `calculate_total_cents`, such as `unused_total = sum(item_prices_cents)`,
without using it or changing the result. The calculator tests should still
pass. The reviewer must report the issue; PEACH must keep the step incomplete
until the coder removes it, a fresh review reports no findings, and the tests
pass again.

## Restart and manual harness switch

- Stop and restart PEACH after tests pass but before the review result is
  accepted. It must restore the same candidate, findings and pending transition.
- Use a controllable test adapter that exits with an error. PEACH must show the
  error and available diagnostics, stop, and wait for a human to select another
  harness or stop. The selected harness must receive the saved step context and
  findings without a hidden retry or a second simultaneous CLI process.

## Git safety

Run commit/push tests in a disposable Git repository with a local bare remote.
Keep unrelated staged, untracked and user changes outside the accepted step
commit. Also reject a push and verify that PEACH reports the Git failure while
keeping the step complete and its workspace changes intact.
