# JusticeFlow report dataset contracts (WO-7G)

Source: `sql/20_report_datasets.sql` (PACKAGE BODY `jf_api.jf_report_api`). Consumers read rows only through
`jf_api.jf_report_api.get_claimed_rows(job_id, claim_token)` as `JF_REPORT_SVC`. All text is ASCII (WE8ISO8859P1).

## 1. Row envelope

`jf_data.jf_report_job_row.safe_summary` is one row, columns delimited by `~` (never present inside values; `~` and `|`
in source text become a space, non-ASCII becomes `?`). Empty or not-applicable values are the literal `-`. Every
report code has a FIXED column count (10) so a layout can split every row the same way.

Common leading columns (all six codes):

| # | Name | Meaning |
|---|------|---------|
| 1 | ROW_TYPE | DETAIL, or an aggregate type (BAND, STAGE, DAY, ROOM, OUTCOME, HOLD, REVIEW, TOTAL) |
| 2 | REF_ID | numeric key (case id, booking id, audit id, hold id, ...) or an ordinal for aggregate rows (0 for TOTAL) |
| 3 | REF_CODE | business reference (case ref, court file ref, room code, operation code, entity ref) |
| 4 | STATUS | status or state code (ALL for aggregates) |
| 5 | METRIC | numeric value (days, count, minutes, percent) |
| 6-10 | report specific | see per-code tables |

`get_claimed_rows` returns `jf_api.jf_rpt_row_obj` with: `ref_id` = col 2, `ref_code` = col 3,
`summary_text` = the WHOLE delimited row (all 10 columns, ROW_TYPE first; split it on `~`), `scope_code` = job scope
(requester region, e.g. `NORTH`), `status_code` = col 4, `metric_num` = col 5, `seq_no` = row order.
Rows are emitted in the order a layout needs: DETAIL rows first (sorted), then aggregate rows, then TOTAL (CROWN_PIPELINE
emits STAGE rows first). `correlation_id` is the case/file correlation id for case rows, else `RPT-JOB-<job id>`.

Row cap: summary_text is 400 characters; names are cut to 60 characters.

## 2. Entitlement and scope (all codes)

* `create_job`, token, single use, expiry and `JF_REPORT_SVC` as the only claimer are unchanged.
* A requester without the entitlement role for the code gets a job with ZERO rows (no TOTAL row either). A persona with no
  EXECUTE grant on `jf_report_api` at all (for example an access admin) is refused by the database (ORA-06550/PLS-00201).
* Scope is resolved with `jf_sec_pkg.get_principal_region` / `get_principal_location` / `has_role` before the claim context is
  set. The claim-context VPD is not changed.

## 3. Per report

### QUEUE_AGING (Crown assessment queue ageing)

Entitlement: JFR_COUNSEL, JFR_CROWN_SUP or JFR_INTAKE. Scope: VPD claim context (only cases the requester is actively assigned to,
non-P4) AND explicit region = requester region. FINALIZED assessments excluded. Days waiting = whole days since the case was created.

| # | Column | DETAIL | BAND | TOTAL |
|---|--------|--------|------|-------|
| 1 | ROW_TYPE | DETAIL | BAND | TOTAL |
| 2 | REF_ID | case id | band order 1-4 | 0 |
| 3 | CASE_REF | case correlation ref | band label | ALL |
| 4 | ASSESSMENT_STATUS | ASSIGNED, ASSESSING, WAITING_INFORMATION, REVIEW_REQUIRED, REVISION_REQUIRED | ALL | ALL |
| 5 | DAYS_WAITING | days | cases in band | total cases |
| 6 | AGE_BAND | 0-7, 8-14, 15-30, 31+ | band | ALL |
| 7 | AGENCY_REF | police report agency ref or `-` | `-` | `-` |
| 8 | COUNSEL_NAME | primary counsel display name or `-` | `-` | `-` |
| 9 | PROSECUTION_STATUS | status | `-` | `-` |
| 10 | RECEIVED_DATE / OLDEST | YYYY-MM-DD | oldest days in band | oldest days overall |

Layout: title "Crown Queue Ageing"; parameters shown: requester region (scope_code), run date; group header by AGE_BAND
(0-7 first); detail columns CASE_REF, AGENCY_REF, ASSESSMENT_STATUS, COUNSEL_NAME, DAYS_WAITING, RECEIVED_DATE; group footer
= BAND row count; report footer = TOTAL (cases, oldest days). Optional bar chart from the four BAND rows.

### CROWN_PIPELINE (cases per prosecution stage)

Entitlement and scope as QUEUE_AGING; all prosecution stages are included (CLOSED too).

| # | Column | STAGE | DETAIL | TOTAL |
|---|--------|-------|--------|-------|
| 1 | ROW_TYPE | STAGE | DETAIL | TOTAL |
| 2 | REF_ID | stage order 1-7 | case id | 0 |
| 3 | REF_CODE | stage code | case ref | ALL |
| 4 | STATUS | stage code | PROSECUTION_STATUS (stage) | ALL |
| 5 | METRIC | cases in stage | days open | total cases |
| 6 | col 6 | oldest days in stage | ASSESSMENT_STATUS | oldest days overall |
| 7 | AGENCY_REF | `-` | agency ref | `-` |
| 8 | COUNSEL_NAME | `-` | counsel display name | `-` |
| 9 | SENSITIVITY_TIER | `-` | P2/P3 (P4 never appears) | `-` |
| 10 | RECEIVED_DATE | `-` | YYYY-MM-DD | `-` |

Stage order: OPEN, PREPARATION, ACTIVE_PROSECUTION, REVIEW_PENDING, CONCLUDING, CLOSED, other.
Layout: title "Crown Pipeline"; summary block first from STAGE rows (stage, count, oldest days; horizontal bar chart), then detail
grouped by stage (col 4) with DETAIL columns; report footer = TOTAL.

### DAILY_DOCKET (hearings for one location)

Entitlement: JFR_REGISTRY, JFR_SCHED or JFR_COURT_CLERK. Scope: requester location only (explicit `location_id` predicate on
bookings, hearings and files, plus VPD non-P4 court files). Window: 14 local days starting today (America/Vancouver); ACTIVE bookings of
non-cancelled hearings.

| # | Column | DETAIL | DAY | TOTAL |
|---|--------|--------|-----|-------|
| 1 | ROW_TYPE | DETAIL | DAY | TOTAL |
| 2 | REF_ID | booking id | 0 | 0 |
| 3 | COURT_FILE_REF | court file ref | local date | ALL |
| 4 | HEARING_STATUS | REQUESTED, SCHEDULED, ADJOURNED, COMPLETED | ALL | ALL |
| 5 | DURATION_MINUTES | minutes | hearings that day | total hearings |
| 6 | LOCAL_DATE | YYYY-MM-DD (booking display tz) | date | ALL |
| 7 | START_LOCAL | HH24:MI local | `-` | `-` |
| 8 | START_UTC | YYYY-MM-DD HH24:MI UTC | `-` | `-` |
| 9 | ROOM_CODE | courtroom code or `-` | `-` | `-` |
| 10 | HEARING_TYPE | e.g. FIRST_APP, ARRAIGN | `-` | `-` |

Layout: title "Daily Court Docket"; parameter: location (requester), local timezone note; page group by LOCAL_DATE; sort
START_LOCAL then ROOM_CODE; columns START_LOCAL (show UTC in a smaller second column), ROOM_CODE, COURT_FILE_REF, HEARING_TYPE, HEARING_STATUS,
DURATION_MINUTES; group footer = DAY count; report footer = TOTAL.

### ROOM_UTILIZATION (room by day)

Entitlement and scope as DAILY_DOCKET (own location's active courtrooms only). Window: 7 local days back to 6 days ahead
(14 days). Available minutes = 360 per weekday (09:00-15:00), 0 on Saturday/Sunday (state CLOSED). Booked minutes = sum of ACTIVE or
COMPLETED booking lengths whose local start date is that day. Resource blackouts are NOT subtracted (documented limitation).

| # | Column | DETAIL (room x day) | ROOM (per room total) |
|---|--------|---------------------|-----------------------|
| 1 | ROW_TYPE | DETAIL | ROOM |
| 2 | REF_ID | courtroom id | room order |
| 3 | ROOM_CODE | room code | room code |
| 4 | UTIL_STATE | IDLE (0), LOW (<40), NORMAL (<=85), HIGH (>85), CLOSED | ALL |
| 5 | UTIL_PERCENT | rounded percent | rounded percent over the window |
| 6 | DAY | YYYY-MM-DD | ALL |
| 7 | BOOKED_MINUTES | minutes | minutes |
| 8 | AVAILABLE_MINUTES | 360 or 0 | minutes |
| 9 | HEARING_COUNT | bookings | `-` |
| 10 | ROOM_NAME | room name | `-` |

Layout: title "Courtroom Utilization"; parameters: location, window; group by ROOM_CODE; columns DAY, BOOKED_MINUTES, AVAILABLE_MINUTES,
UTIL_PERCENT with UTIL_STATE colour (HIGH amber, IDLE grey; colour must not be the only cue, print the state text); group footer = ROOM row
(booked, available, percent). A heat grid (rooms x days) is the intended chart.

### CASE_AUDIT_HISTORY (business audit events, scoped)

Entitlement: JFR_AUDIT only. Scope (ISS-034): events whose ACTOR principal's region equals the requester's region (events with
no mapped actor, e.g. SYSTEM, are excluded); newest 200 events of the last 90 days. No requester outside the audit role gets rows.

| # | Column | DETAIL | OUTCOME | TOTAL |
|---|--------|--------|---------|-------|
| 1 | ROW_TYPE | DETAIL | OUTCOME | TOTAL |
| 2 | REF_ID | audit id | order 1-4 | 0 |
| 3 | OPERATION_CODE | operation | outcome | ALL |
| 4 | OUTCOME | ALLOW, DENY, ERROR, INFO | same | ALL |
| 5 | EVENT_COUNT | 1 | events with that outcome | total events |
| 6 | EVENT_TIME | YYYY-MM-DD HH24:MI:SS (database time) | `-` | `-` |
| 7 | ACTOR_DISPLAY | principal display name | `-` | `-` |
| 8 | CORRELATION_ID | case/event correlation id or SYSTEM | `-` | `-` |
| 9 | RULE_ID | rule id or `-` | `-` | `-` |
| 10 | SCOPE_FLAG | S (in scope) | `-` | `-` |

Layout: title "Audit History (Regional)"; parameters: region (scope_code), window (90 days, max 200); detail newest first: EVENT_TIME,
ACTOR_DISPLAY, OPERATION_CODE, OUTCOME, CORRELATION_ID, RULE_ID; summary box from OUTCOME rows; footer TOTAL. Do not print raw db usernames.

### RECORDS_RETENTION (holds and retention dry run)

Entitlement: JFR_RECORDS or JFR_RECORDS_APPROVER. Scope (ISS-034): holds and retention reviews whose REQUESTING principal's region equals
the requester's region; reviews with no requester are excluded. Reviews are dry run only (no destruction is ever implied).

| # | Column | HOLD | REVIEW | TOTAL |
|---|--------|------|--------|-------|
| 1 | ROW_TYPE | HOLD | REVIEW | TOTAL |
| 2 | REF_ID | hold id | review id | 0 |
| 3 | ENTITY_REF | domain entity ref | correlation id | ALL |
| 4 | STATUS | HOLD_ACTIVE, HOLD_RELEASE_PENDING, HOLD_RELEASED | NOT_ELIGIBLE, ELIGIBILITY_REVIEW, DRY_RUN_APPROVED | ALL |
| 5 | DAYS | days held | days until eligible (negative = past due) | rows total |
| 6 | ELIGIBLE_DATE | eligible date from a matching review or `-` | YYYY-MM-DD | `-` |
| 7 | HOLD_BLOCKS | Y if this hold is active or release pending | Y if an active hold exists for the same correlation id | number of active holds |
| 8 | POLICY_CODE | `-` | retention policy code | `-` |
| 9 | REQUESTED_BY | requester display name | requester display name | `-` |
| 10 | CREATED_DATE | YYYY-MM-DD | `-` | `-` |

Layout: title "Records Holds and Retention Dry Run"; parameters: region, run date; section 1 holds (ENTITY_REF, STATUS, DAYS, ELIGIBLE_DATE,
HOLD_BLOCKS, REQUESTED_BY); section 2 reviews (ENTITY_REF, STATUS, ELIGIBLE_DATE, DAYS, POLICY_CODE, HOLD_BLOCKS); footer = TOTAL (rows, active holds).
A visible note "dry run - nothing is destroyed" belongs in the title block.

## 4. Verification

`tests/wave7_report_dataset_tests.py` (run after deployment; `--list` prints names without a database).

## 5. Layouts and live proof (Wave 7B)
`reports/gen_reports.py` writes six flat-table XML layouts (`reports/xml/`); `reports/run_reports.py` creates a job as a named persona, claims it as JF_REPORT_SVC, renders via rwconverter/rwrun, and checks the PDF text: every claimed row printed, every DETAIL reference present, no reference that exists only in the other region, hash stored by `complete_job` equals the PDF sha256, `get_output_meta` denied to another persona, token reuse returns zero rows. Result: 6/6 (`$OFW_WORK_DIR/justiceflow/test-results/wave7/reports-result.json`). Not done: grouping, charts, colour states, page headers per group; the dataset counts depend on the live demo data.
