# Roadmap: priorities and order

Last updated: 2026-12-03. Focus: **Oracle Forms 14c**: skills that let an agent build, test, document and
modernize Forms apps with Oracle's own toolchain, proven on example apps. The native Rust workbench is closed
([cancelled/](cancelled/README.md)). Board: [README.md](README.md).

## Now: finish and prove the two example apps

| # | Work | Plan | Done when |
|---|---|---|---|
| 1 | **Done 2026-12-03:** owner reviewed and signed off the CSC rules and UAT (screenshots optional) | [20](done/20-CSC-WORKFLOW-NAVIGATION-EXAMPLE-APP.md) | `manage_rules.py check --require-uat` passes |
| 2 | **Done:** CSC branch merged (PRs #73, #77, #80) | 20 | on `main` |
| 3 | Rerun every FEL test: host scenarios, host Robot, container (new layout, `[fel]`, the driver's new typing) | [24](backlog/24-FEL-TEST-RERUN-AND-REVIEW-FIXES.md) C4 | all green, dashboard rebuilt |
| 4 | FEL rules catalogue: number FEL's rules, tag its tests, rules report; owner sign-off | 21.16 | `manage_rules.py check` passes for FEL |
| 5 | CSC `CSC_CASE_TABS` comparison screen and the same scenarios against both screens; Robot tests; screenshots | [23](backlog/23-CSC-TABS-COMPARISON-AND-ROBOT-TESTS.md) | variant 1 measured against tabs |
| 6 | Review fixes A5, A6, A4, A3, A2, A7, then A1 the end-to-end build guide (with the process bar, C5) | 21.15 | guide written inside plan 21 |

## Next: make it repeatable

| # | Work | Plan |
|---|---|---|
| 7 | Security review of CSC with `forensic-code-auditor`: account lockout, password rules, least privilege, audit, VPD bypass; findings become rules with acceptance criteria and tests; then a baseline security rule set (it shapes the security node in item 8) | [22](backlog/22-APP-SECURITY-REVIEW-AND-CONTROLS.md), 21.12 |
| 8 | Standard process, backbone first: 21.2 app spec -> **21.5 graph planner and executor** (`plan_app.py`, `orchestrating-agent-work`) with owner gates, security nodes (21.12) and the retrospective node (21.13) -> 21.3 references, 21.11 interview and rule review, 21.4 app kit -> 21.6 proof (regenerate CSC) -> 21.7 modernize graph and proof on a legacy tabbed form | [21](in-progress/21-STANDARD-APP-BUILD-GRAPH-PROCESS.md#order-of-work) |
| 8b | CSC variant 2 (`section-nav` bean) only if variant 1 falls short in item 5 | 23 |
| 8c | CSC reports, secured like the app; first step is the owner's sign-off on CSC-BR-025..027 | [25](backlog/25-CSC-REPORTS.md) |
| 9 | Design-system skill update with the header and process-bar patterns (that repository's release flow) | 24 C6 |

## Later

| # | Work | Plan |
|---|---|---|
| 10 | Windows 11 (WSL2) run of the FEL and CSC setups (written, not verified) | `examples/*/SETUP.md` |
| 11 | JNLP and legacy launch hardening S15.2-S15.4 | [15](backlog/15-JNLP-AND-LEGACY-LAUNCH-SECURITY-RISK-ANALYSIS.md) |
| 12 | A third app built with the plan 21 process, timed against FEL (3 h) and CSC (1 h) | 21 proof 3 |

## Every item

Owner sign-off on the rules before building; database and form tests; security review; owner UAT; a
architecture review of the built app by a sub-agent (21.14); a
retrospective whose lessons are routed into the skills, scripts, templates, evals or graph templates (plan 21,
continuous improvement loop); audits (`authoring-skills`, `authoring-plugins`); commit only when the owner says so.
