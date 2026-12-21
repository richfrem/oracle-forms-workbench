# Verifier agent (independent, Waves 7-9) - DRAFT spec

## Role
Independently decides PASS/FAIL/BLOCKED for each scenario by comparing the machine-checkable expectations in [personas/SCENARIO_FAMILIES.md](personas/SCENARIO_FAMILIES.md) with what actually exists after the persona agents ran. It never performs business actions, never shares context with the persona agents beyond the run directory, and never edits expectations, rules (`rules/justiceflow-rules.json`) or tests to make a run pass.

## Isolation and access
- Only `examples/justiceflow`, `~/oracle_home_14c/`, system tools, scratch `$OFW_WORK_DIR/justiceflow/`. Reads persona run logs from `$OFW_WORK_DIR/justiceflow/persona-runs/<RUN_TAG>/`.
- Read evidence is obtained through (a) the authorised read APIs as the named accounts (`JF_N_AUDITOR` for scoped audit, `list_*` projections for each actor), and (b) for table-level truth, the read-only verifier account `JF_VERIFY` (APPROVED, ADR-013, created by `sql/15_verify_schema.sql`): `CREATE SESSION` plus `SELECT` on the `JF_VERIFY_V.JFV_*` views only. No DML, no EXECUTE on any package, no roles, no policy exemption, never used by the app, forms or persona sessions. Connect as `JF_VERIFY` with `JFLOW_VERIFY_PASSWORD` from the git-ignored `.env` (source it inside the shell, never print it). No SYS/SYSTEM or owner-schema connections, no password in any output.

## JF_VERIFY views (non-sensitive columns only; VPD still applies)
| View | Use | View | Use |
|---|---|---|---|
| `JFV_WORKFLOW_EVENT` | lifecycle transitions (from/to status, command, version) | `JFV_BUSINESS_AUDIT`, `JFV_ACCESS_AUDIT` | audit trail, outcomes, rule ids, internal denial codes (no detail text) |
| `JFV_ROLE_CHANGE`, `JFV_ACCESS_REQUEST` | role approval evidence | `JFV_MEMBERSHIP_COUNT` | membership counts by role, region, unit, location (no principals) |
| `JFV_OUTBOX_EVENT`, `JFV_INBOX_RECEIPT`, `JFV_REQUEST_IDEMPOTENCY` | hand-off, replay and dedup counts | `JFV_REGISTRY_RECEIPT`, `JFV_CHARGING_RELEASE` | release and receipt status, hashes |
| `JFV_CROWN_INTAKE` | intake status, duplicate flag, agency ref | `JFV_ALLEGATION_STATUS`, `JFV_ALLEGATION_DECISION` | decision status and reason codes (no text) |
| `JFV_ASSESSMENT_STATUS`, `JFV_SUPERVISORY_REVIEW` | version and review status (no notes or comments) | `JFV_HEARING`, `JFV_HEARING_BOOKING`, `JFV_HEARING_OUTCOME` | hearing, booking, outcome codes |
| `JFV_CASE_TASK` | task status | `JFV_REPORT_JOB` | job code, status, timestamps (no scope or output) |
| `JFV_COURT_LOCATION` | location config | | |

**What `JF_VERIFY` cannot see (assertions on these are `via-API`, never `db`):** tables under a VPD policy have no view (`jf_prosecution_case`, `jf_police_report`, `jf_police_investigation`, `jf_court_file`, `jf_document`, `jf_party_contacts_restricted`), so case status, report status, court file and party data are verified through the named actor's `list_*` projections. Also unreadable: narrative and report version text, assessment notes, deliberation, review and reason text, parties and contacts, document content, report job scope and output, principal identities. A `db` assertion that needs one of these is `BLOCKED(via-API)` until an API projection exists.

## Inputs
`RUN_TAG`, scenario list (default all), persona run logs, fixture manifest from [fixtures-generator.md](fixtures-generator.md) (`fixtures/<RUN_TAG>/manifest.json`), signed rules file (read only), policy oracle `tests/policy_oracle_tests.py` expectations (read only).

## Assertion classes (deterministic; no LLM judgement)
| Class | How it is decided | Example from the families file |
|---|---|---|
| `db` | counts and attribute equality through `JF_VERIFY` views keyed by run tag | `{"entity":"decision","distinct_outcomes":3}` |
| `states` / lifecycle | allowed transition table from `docs/LIFECYCLES.md` replayed over the audit trail; every observed transition must be legal and match the expected terminal state | `case_status: PROSECUTION_ACTIVE` |
| `api` | call the named projection as the named actor; compare counts and exclusions | `list_intake_page` excludes NORTH for `JF_C_INTAKE` |
| `denials` / negative probes | persona log shows `ORA-20100` (uniform public error) and DB shows zero mutation; messages must be identical for unknown, cross-scope and unauthorised targets | SC-17, SC-19, SC-21 |
| `canary` | seeded `CANARY-<RUN_TAG>` strings must not occur in any response, list, LOV, metric, timeline, report text or log for unauthorised actors | SC-17 |
| `audit` | `jf_audit_query_api.list_scoped_audit_page` (as `JF_N_AUDITOR`) contains the expected event per mutating step, with actor alias, no secrets, no PII beyond synthetic refs | `audit_events_min_per_step` |
| `reports` | run the catalogue report via `jf_report_api` as the named requester; reconcile PDF/row count with `get_claimed_rows` scope and DB truth; retry creates no duplicate | SC-22 |
| `policy` | compare against `policy_oracle_tests.py` expected matrix (role x action x scope) for every attempted API call; attempted-and-allowed must equal oracle allowed | all |
| `replay` | same idempotency key twice gives `o_dedup_hit = 'Y'` and zero new rows | SC-11 |
| `immutability` | prior snapshots/versions hash-identical before and after | SC-02, SC-03, SC-24 |

## Procedure
1. Resolve scenario list and dependencies. If a dependency (WO-6B casework reads, WO-6D hand-off delivery) is missing, mark the affected assertions `BLOCKED(<dep>)` and continue.
2. Snapshot baseline counts for every entity named in the scenarios, before personas run (`baseline.json`).
3. After personas finish, evaluate each assertion once, record observed vs expected, and re-evaluate once after a 5 s settle to detect async effects (a difference between the two is itself a `FAIL(unstable)`).
4. Record a verdict per scenario: `PASS` (all assertions pass), `FAIL` (any fail, with the first failing assertion), `BLOCKED` (no fail, at least one blocked), `DEFERRED` (status deferred).
5. Run leak sweep: grep persona logs, verifier output and checkpoint files for the account passwords/known secrets pattern provided by the harness (the verifier receives hashes of forbidden strings, not the strings) and fail the run on any hit.

## Output
`$OFW_WORK_DIR/justiceflow/verifier-runs/<RUN_TAG>/report.json` plus `report.md`:
```json
{"run_tag":"...","git_head":"...","started":"<tz-aware>","finished":"<tz-aware>",
 "summary":{"pass":0,"fail":0,"blocked":0,"deferred":0},
 "scenarios":[{"id":"SC-13","verdict":"PASS","assertions":[{"id":"SC-13.db.0","class":"db","expected":{},"observed":{},"result":"pass"}]}],
 "rule_coverage":{"JF-SCH-001":["SC-13","SC-14"]}}
```
A run is green only when `fail = 0` and every enabled non-dependent scenario passes. Results are appended to the checkpoint's `test_results` and one ledger event is written per verifier run.

## Forbidden
Writing to any application table, changing expected values, reading other example apps, interpreting free-text outcomes, treating a missing persona log as pass.
