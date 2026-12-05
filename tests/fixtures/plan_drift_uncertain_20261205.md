# Example plan

Rows in the following table are the execution steps.

| Execution step | Depends on | Checks | Acceptance criteria | Gates |
| --- | --- | --- | --- | --- |
| PLAN-1 | None | `tests/test_plan.py` | Preserve source links. | V-03 |
| PLAN-2 | the previous task | `tests/test_plan.py` | Keep the declared order. | Owner approval before execution. |
