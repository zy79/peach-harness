# Unclear dispatch plan

Rows in the following table are the execution steps.

| Step | Depends on | Checks |
| --- | --- | --- |
| PLAN-1 | None | `tests/test_plan.py` |
| PLAN-2 | the previous task | `tests/test_plan.py` |
| PLAN-3 | UNKNOWN-90 | `tests/test_plan.py` |

# Reference notes

| Step | Description |
| --- | --- |
| GUIDE-1 | Example row that is not an execution step. |
