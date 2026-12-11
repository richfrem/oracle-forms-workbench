# 24: FEL test rerun and testing-skill review fixes

**Status: backlog, not started (2026-12-11).** Remainder of [plan 19](../done/19-FEL-TESTING-RULES-AND-PROCESS-BAR.md)
that is test hardening and independent of the orchestrator ([plan 21](../in-progress/21-STANDARD-APP-BUILD-GRAPH-PROCESS.md)).
Checked against the code on 2026-12-11: each item below was still open.

| # | Item | Done when |
|---|---|---|
| C4 | Rerun every FEL test on the current layout with `[fel]`: host scenarios, host Robot (add `config=fel`), container (`FORMS_CONFIG=fel XVFB_SCREEN=1440x1024x24`); recapture moved anchors; add a `STAGES ... = ...` trace check per status; rebuild the dashboard | All green, dashboard rebuilt, results recorded. Tell the owner before host runs (FSAL takes the screen). |
| A2 | Host screenshots: window only (no whole-desktop fallback; `FsalHostLibrary.py` still calls `screencapture -x`); default root under `OFW_WORK_DIR` | Screenshots show the window only |
| A3 | Report: run id, sources table with timestamps, screenshots embedded | Report shows them |
| A4 | Scenario steps without `expect` labelled "no error observed (not verified)"; expects required at checkpoints; unique scenario data | Label present; check fails without expects |
| A5 | Stale status text: AGENTS, SKILL constraint 7, `test-frameworks.md`, `test-architecture.mmd`, container-runner anchor text (1440), generator docstring | Grep finds none (not yet grepped) |
| A6 | `run_scenario.py` closes only the FSAL it started (`--replace-running`; the option is not in the script) | A scenario run leaves other FSAL windows open |
| A7 | Expected-error contract for the host Robot library; `security-hardening.md` secure-role wording; unattended compile path | Contract documented and tested |
| C6 | Flag, owner to confirm: fold the header and process-bar patterns into the `bc-gov-design-system` skill (its release flow) | Owner's call |

Run the audits (`authoring-skills`, `authoring-plugins`) when the skills change. Anything not run is labelled
"not verified".
