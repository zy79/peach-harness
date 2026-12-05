# Example plan

Rows in the following table are the execution steps.

| Execution step | Depends on | Checks | Acceptance criteria | Gates |
| --- | --- | --- | --- | --- |
| PLAN-1 | None | `tests/test_plan.py` | Preserve source links. | V-03 |
| PLAN-2 | PLAN-1 | `tests/test_plan.py` | Reordering is permitted. | Owner approval before execution. |
