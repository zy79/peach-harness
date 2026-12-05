# Table-driven plan

| Execution step | Depends on | Checks | Acceptance criteria | Human gates |
| --- | --- | --- | --- | --- |
| PLAN-1 | None | `tests/test_plan.py` | Preserve source links. | Owner approval before execution. |
| PLAN-2 | PLAN-1 | `tests/test_plan.py` | Keep the declared order. | Human review after the check. |
