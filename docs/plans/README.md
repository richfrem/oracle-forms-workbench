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

Rules: new plans get the next number (22, 23, ...); a plan's status line at the top says its lane and date;
when most of a plan is done but items remain, move the done items to a `done/` summary and keep the plan in
progress (as with FEL and CSC).

## In progress

| Plan | Open items |
|---|---|
| [19: FEL testing, rules and process bar](in-progress/19-FEL-TESTING-RULES-AND-PROCESS-BAR.md) | C4 rerun FEL tests (new layout, `[fel]`, new typing in the driver); FEL rules catalogue (B1 for FEL); review fixes A1-A7; C6 design-system update (flagged); close-out D |
| [20: CSC example app](in-progress/20-CSC-WORKFLOW-NAVIGATION-EXAMPLE-APP.md) | Rules and UAT signed off; open: `CSC_CASE_TABS` comparison screen; Robot tests; screenshots; variant 2 decision |

## Backlog

| Plan | Summary |
|---|---|
| [21: Standard app build and modernize process](backlog/21-STANDARD-APP-BUILD-GRAPH-PROCESS.md) | Graph planner and executor first (`orchestrating-agent-work`), with owner gates, security-review nodes (`forensic-code-auditor`) and a retrospective node; app spec, interactive interview (six cases, rule review), `building-oracle-forms-apps` skill and app kit; continuous improvement loop |
| [22: App security review and baseline controls](backlog/22-APP-SECURITY-REVIEW-AND-CONTROLS.md) | `forensic-code-auditor` review of CSC (then FEL): account lockout, password rules, least privilege, audit, VPD bypass; findings become rules with acceptance criteria and tests; a baseline security rule set for every new app |
| [15: JNLP and legacy launch security](backlog/15-JNLP-AND-LEGACY-LAUNCH-SECURITY-RISK-ANALYSIS.md) | S15.2-S15.4: threat audit and hardening checklist for 14c launch paths (S15.1 done) |

## Done and cancelled

See [done/](done/README.md) (FEL, CSC core, form previewer, Rust phases A-G) and
[cancelled/](cancelled/README.md) (the native Rust workbench track, cancelled 2026-12-03; plan 10 superseded).
