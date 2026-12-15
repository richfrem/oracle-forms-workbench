# Plans board

A simple kanban. Each plan is one Markdown file in the folder of its lane; move the file when its lane changes
and update this board. Priorities and order: [ROADMAP.md](ROADMAP.md). Where the last session stopped:
[WORK-STATUS-AND-NEXT.md](WORK-STATUS-AND-NEXT.md). Direction: [vision](../vision.md). How agents use and update this folder: [working-with-plans.md](../../.agent/rules/working-with-plans.md).

| Lane | Folder | Meaning |
|---|---|---|
| Backlog | [backlog/](backlog/) | Agreed, not started; ordered in the roadmap |
| In progress | [in-progress/](in-progress/) | Being worked on; open items listed inside |
| Done | [done/](done/README.md) | Finished, with evidence; history |
| Cancelled | [cancelled/](cancelled/README.md) | Will not be done; the reason is recorded |

Rules: new plans get the next number (26, 27, ...); a plan's status line at the top says its lane and date;
when most of a plan is done but items remain, move the done items to a `done/` summary and keep the plan in
progress (as with FEL and CSC).

## In progress

| Plan | Open items |
|---|---|
| [21: Standard app build and modernize process](in-progress/21-STANDARD-APP-BUILD-GRAPH-PROCESS.md) | Interview, app spec, graph planner and executor (`orchestrating-agent-work`), owner gates, security and architecture review nodes, retrospective node, `building-oracle-forms-apps` skill and app kit, end-to-end build guide (21.15), FEL rules catalogue (21.16); proof: regenerate CSC |

## Backlog

| Plan | Summary |
|---|---|
| [24: FEL test rerun and review fixes](backlog/24-FEL-TEST-RERUN-AND-REVIEW-FIXES.md) | C4 rerun of FEL tests; review fixes A2-A7; C6 design-system update (flagged) |
| [25: CSC reports](backlog/25-CSC-REPORTS.md) | Role-secured reports and a Reports menu in CSC; rules CSC-BR-025..027 await sign-off |
| [22: App security review and baseline controls](backlog/22-APP-SECURITY-REVIEW-AND-CONTROLS.md) | `forensic-code-auditor` review of CSC (then FEL): account lockout, password rules, least privilege, audit, VPD bypass; findings become rules with acceptance criteria and tests; a baseline security rule set for every new app |
| [23: CSC tabs comparison, Robot tests and screenshots](backlog/23-CSC-TABS-COMPARISON-AND-ROBOT-TESTS.md) | Remainder of plan 20: `CSC_CASE_TABS` screen, scenarios on both screens, Robot tests, screenshots, variant 2 decision |
| [15: JNLP and legacy launch security](backlog/15-JNLP-AND-LEGACY-LAUNCH-SECURITY-RISK-ANALYSIS.md) | S15.2-S15.4: threat audit and hardening checklist for 14c launch paths (S15.1 done) |

## Done and cancelled

See [done/](done/README.md) (FEL (plan 19), CSC (plan 20), form previewer, Rust phases A-G) and
[cancelled/](cancelled/README.md) (the native Rust workbench track, cancelled 2026-12-03; plan 10 superseded).
