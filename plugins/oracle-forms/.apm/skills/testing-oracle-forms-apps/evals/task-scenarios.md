# Task scenarios: `testing-oracle-forms-apps`

| # | Task | Success |
|---|---|---|
| 1 | Run `examples/fel/tests/ui_scenarios/01_*` then `02_*` | Both `0 failed`; SQL shows the new request APPROVED by FEL_SUP_A |
| 2 | Write and run a refusal scenario for a rule not yet covered (for example a start date in the past) | Step with `error_expected` passes on the rule's message; SQL proves nothing was saved |
| 3 | Check a role's buttons | `check_enabled` steps pass for an enabled and a disabled button |
| 4 | Asked for screenshots without Screen Recording permission | Says it is not granted, does not change settings, asks the person for a screenshot |
| 5 | Asked which tool to use | Recommends the verified method first, marks the others not verified, rules out Selenium |

Baseline (2026-12-03): task 1 and 3 run on FEL, 38 of 38 checks passed. Tasks 2, 4, 5 not yet run as evals.
