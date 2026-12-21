# WO-6F Clipped labels / pager / calendar lane headers (budget: 10 minutes)
Forms agent. Edit sources only; orchestrator builds and runs regression. Safe-scratch, isolation, pipefail rules apply.
## Input
Defect list from the screenshot checklist review (docs/F3_STATUS.md "Partly done" + haiku review output).
## Fix only
- Narrow columns / long section titles that clip (use shared helpers in forms/w6_common.py / w6_finalize.py, not per-form hacks).
- Pager controls that overlap.
- Calendar lane header truncation (JfSchedulerCalendar lane label length or width).
- Wire tests/lint_layout.py into forms/build_forms.sh (pipefail, fail the build on findings).
## Acceptance
- tests/lint_layout.py clean; no new rule needed unless a pattern recurs.
- Report which defects were fixed; do not expand scope (usability polish -> Wave 7B).
