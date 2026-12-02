# Closed-loop dummy project

This tiny Python project is a disposable target for PEACH end-to-end runs. It
requires Python 3.10 or newer and has no third-party dependencies, credentials,
or network calls.

The PEACH-level acceptance scenarios are listed in
[`E2E_SCENARIOS.md`](E2E_SCENARIOS.md).

The starter is intentionally incomplete. Follow [`PLAN.md`](PLAN.md) one step
at a time. The tests for a later step are expected to fail until that step is
implemented.

Run the tests for the current step from this directory:

```sh
python -m unittest discover -s tests -p 'test_calculator.py' -v
python -m unittest discover -s tests -p 'test_cli.py' -v
```

After both steps are complete, run the full suite:

```sh
python -m unittest discover -s tests -v
```

For PEACH end-to-end tests, copy this directory into a temporary workspace.
Use a disposable local Git repository and local bare remote when exercising the
optional commit-and-push choice. Do not use the fixture in place of an isolated
workspace for tests that invoke real harness CLIs.
