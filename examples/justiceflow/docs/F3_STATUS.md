# F3 status (forms builder, Wave 6 layout and casework rework)

## Files changed
New: forms/w6_finalize.py (shared finalizer, both waves), forms/w6_cw.py, forms/w6_police.py, forms/w6_intake.py,
forms/w6_assessment.py, forms/w6_review.py (Task B master-detail), tests/lint_layout.py.
Edited: forms/jf_common.pld (set_heading, paint_canvas, has_role, enable_item), forms/generate_wave5_forms.py
(write_xml calls finalize), forms/generate_wave6_forms.py (MODULES + 4 casework modules), forms/w6_common.py,
forms/w6_registry.py (fill_block empty_msg optional), w6_calendar.py (bean fix), subtitle text in w6_hearing,
w6_audit, w6_access_admin, w6_documents, w6_records, w6_reports.
Not touched: sql/*, rules/justiceflow-rules.json, the 5 dirty skill files, forms/build_forms.sh.

## Build (scratch: ~/oracle_home_14c/ofw-work/justiceflow/scratch.njEvO1/, run dir run.CtfOCH, log build10.log)
generate W5+W6 exit 0; repo lint OK (16 files); layout lint OK (15); XSD 16 passed 0 failed;
compile as jf_build: 17 compiled, 0 skipped, 0 failed. No errors. Published to forms_apps/justiceflow.
No pre-existing scratch content deleted (scratch-f1/f2 untouched; I created scratch.njEvO1 and an empty scratch-f3).

## Regression (headless Xvfb :99, no owner frmsal running)
Wave 5: 7/7 PASS. Wave 6: 9/9 PASS (exit 0, no FRM- errors). New casework forms: Wave 5 FSAL only checks form start
(police, intake, review); jf_assessment has no FSAL case and the new screens' data paths are NOT yet exercised.
New casework screenshots not yet reviewed.

## Owner's 11 points
1 black rects/buttons/dividers: done (named grays, run-time colours). 2 calendar bean empty: done; root cause Oracle
'' = NULL made lane index 0 NULL so the booking string lost its lane; fixed with NVL. 3 1280 clipping: done for the
9 W6 + W5 case forms (lint enforces <=1272). 4 headings: done (run-time set_heading). 5 truncated labels/pager: mostly
done; remaining clips: calendar bean lane headers, a few narrow columns (docs VERS, hearing Room, access admin
Person), some long G_ section titles. 6 timestamps: partial (API zones shown; no common formatter). 7 enablement:
partial (role + selection via REFRESH_ACTIONS; no workflow-state API; disabled primary buttons keep teal). 8 flat
tables: done. 9 business labels: done on W6 forms and the 4 new forms. 10 empty states: done (lint-enforced).
11 shared helpers + lint: done, but tests/lint_layout.py is NOT yet wired into forms/build_forms.sh.

## Task B
Four forms rewritten as tabbed master-detail over JF_CASEWORK_API: compile OK, start OK, untested against data.
DB gaps (report only): no counsel case-list in casework (assessment uses jf_queue_api.list_my_cases_page);
report_version_id not exposed so "Request information" is omitted; no pending-release id so release confirm only works
in the session that approved; no Wave 6 allowed-actions API.

## Idempotence
examples/justiceflow is entirely untracked, so git diff shows nothing. Checked via sha256 and marker counts
(assert_state.py). Generators are deterministic and finalizer guards its own insertions; earlier apply_edits*.py chain
is not strictly idempotent (disclosed; sources are consistent now).
