# Plan 25: CSC reports, secured like the app

**Status: backlog (2026-12-14).** Owner request 2026-12-14: update the CSC app with reports suited to it, with
security aligned to the app, using the full set of reporting capabilities.

## Already done

Toolchain proven (macOS): XML to `.rdf` to `.rep` to PDF, `rwservlet` with per-user database sign-in, skill references.
CSC has one Case register report. Report rules CSC-BR-025..027 are drafted.

## Tasks

| # | Task | Status |
|---|---|---|
| 25.1 | Owner signs off CSC-BR-025..027 (check who gets Office workload) | open |
| 25.2 | Role-filtered report views; Case register, Case summary, Office workload | open |
| 25.3 | Reports menu in the forms using `RUN_REPORT_OBJECT` as the signed-in user (not yet tried) | open |
| 25.4 | Tests tagged to the rules: two offices, allowed and refused roles, menu | open |
| 25.5 | Remove the testbed `cscofficer` key (stored login) | open |
| 25.6 | App kit: interview question and report generation in `new_app.py` | open |
| 25.7 | Owner UAT | open |

Also open: Reports security sign-in (`REP-50171`), a clean-domain run of `enable_reports_servlet.sh`, Windows/WSL.

## Acceptance

`manage_rules.py check` passes with 25..027 proven, and the owner's UAT sign-off.
