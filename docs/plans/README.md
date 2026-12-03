# Plans and status

This directory separates active tracking from completed design specifications. None of the active
documents below are 100% complete yet, so none were moved to `completed/`.

## Active tracking

- [Vision: Modern Agentic Oracle Forms 14c Workbench](vision.md) — dual-engine, two-loop model (Rust inner loop + Oracle 14c outer loop) and current capability boundaries.
- [14: Modern IDE dual-engine & skill integration plan](14-MODERN-IDE-DUAL-ENGINE-PLAN.md) — mostly delivered across `oracle-forms-binary`, `oracle-forms-xml`, `oracle-forms-server`, `ui/`, and skills; Form Diff parity shortcut, `preview.js` list items, and XML attribute alignment remain open.
- [13: Save safety and macOS regression follow-up](13-SAVE-SAFETY-AND-MACOS-REGRESSION-FOLLOWUP.md) — M2 resolved (`36/36` Python tests); S1–S3, M1, D2–D4, and R1/R4/R5 remain open.
- [Implementation roadmap and milestones](06-IMPLEMENTATION-ROADMAP-AND-MILESTONES.md) — Phases A–G and Track T done; ROS.60050/XML/dual-engine parity updates, Track K, and Phase H active/proposed.
- [Conformance testing](09-CONFORMANCE-TESTING.md) — Track K golden-trace design (open) plus current regression & `ROS.60050` round-trip test status.
- [Next-phase session prompt](10-NEXT-PHASE-SESSION-PROMPT.md) — current session continuation status and prompt.
- [16: Runtime gap closure](16-RUNTIME-GAP-CLOSURE.md) — execution budgets/runaway protection (done), parameter lists, timers, LOV dialogs, record groups, multi-form design note.
- [17: Unsupported built-ins and form launch paths](17-UNSUPPORTED-BUILTINS-AND-FORM-LAUNCH-ANALYSIS.md) — per-built-in analysis (POST, HOST, RUN_PRODUCT, RUN_REPORT_OBJECT, WEB.SHOW_DOCUMENT, EXEC_SQL, FORMS_DDL, TEXT_IO, WebUtil, OLE) and multi-form launch architecture options.
- [18: Round 2 review and round 3 plan](18-ROUND2-REVIEW-AND-ROUND3-PLAN.md) — independent reviewer findings and the prioritised round-3 task list with status.
- [Work status and next steps](WORK-STATUS-AND-NEXT.md) — **start here**: where the FEL app, skills, tests and Java components stand, and the flagged next task (rerun every test against the new layout with `[fel]`).
- [19: FEL testing, business-rule traceability and a process bar](19-FEL-TESTING-RULES-AND-PROCESS-BAR.md) — done items 1-16 incl. the Java process bar, the BC header bean and the building-forms-java-components skill; next: rerun tests with `[fel]` (C4); open: review fixes (A), rule catalogue and rule-to-test report (B), design-system update flagged (C6).
- [UI review backlog](UI-REVIEW-BACKLOG.md) — source-inspected UI gaps and parity follow-ups.

## Proposed post-G design

- [11: Dual-runtime legacy application parity and session harness](11-DUAL-RUNTIME-DEV-PARITY-AND-SESSION-HARNESS.md)
- [12: Form previewer](12-ROLE-IMPERSONATION-AND-FORM-LAUNCHER-SPEC.md) — launch any compiled form as the signed-in user from a menu item (14c first; no impersonation).
- [15: JNLP and legacy Oracle Forms launch security risk analysis](15-JNLP-AND-LEGACY-LAUNCH-SECURITY-RISK-ANALYSIS.md) — threat inventory (`JNLP-R1`–`R5`), repo check confirming no `.jnlp` template exists yet, and JNLP vs. FSAL vs. Rust Web UI hardening plan (`S15.1`–`S15.4`).

## Completed specifications

The completed phase and architecture documents are archived in [completed/](completed/README.md).
They record the original design and are not the current source of implementation status. Use
[architecture.md](../../architecture.md), the active roadmap, and the Oracle skill references for
current behavior and verified setup procedures.
