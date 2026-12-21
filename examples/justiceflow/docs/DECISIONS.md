# JusticeFlow — Architecture Decision Records (ADRs)

## ADR-001: Bounded Contexts & Independent Aggregate Lifecycles (No Global `CASE.status`)
- **Status:** Proposed (Wave 1 owner review)
- **Context:** Justice processes involve Police, Crown, and Courts operating concurrently with independent authority, return loops, reassessment during prosecution, and separate charge/hearing dispositions. A single linear `CASE.status` forces false transitions and leaks authority across contexts.
- **Decision:** Model **10 independent aggregates** and **4 auxiliary lifecycles** communicating exclusively via **9 versioned, authorized handoff contracts** (13-field envelope + transactional outbox/inbox). A shared `correlation_id` groups records for display only and never confers access.
- **Consequences:** Slightly more schema and API surface than a single-table app; eliminates cross-context state coupling, enables accurate parallel workspace rendering, and satisfies `JF-XCTX-001`..`009`.

## ADR-002: Multi-Schema Separation + Package RLS + `DBMS_RLS` VPD Defense-in-Depth
- **Status:** Proposed (Wave 1 owner review)
- **Context:** Forms users authenticate with their own database accounts, so UI hiding is presentation only. Runtime accounts must never read/write base tables directly or bypass row/field security via SQL tools.
- **Decision:** Separate database ownership across `JF_DATA` (locked base tables/audit), `JF_SEC` (identity/policy/VPD predicates), `JF_API` (`AUTHID DEFINER` packages), `JF_REPORT_SVC` (job-scoped report dataset reader), and `JF_BUILD` (migrations operator, never runtime). Enforce trusted `SESSION_USER` identity and per-call package RLS as the mandatory baseline, plus `DBMS_RLS` VPD policies where supported by the installed database edition/version.
- **Consequences:** Requires disciplined direct object grants between schemas and thorough grant-audit tests (`AO-001`..`AO-035`). Provides verifiable least privilege and defense-in-depth.

## ADR-003: Categorized Rule ID Scanning in `manage_rules.py`
- **Status:** Accepted (Wave 0 workbench improvement)
- **Context:** Existing example apps used flat IDs (`CSC-BR-001`). JusticeFlow requires categorized IDs (`JF-SEC-001`, `JF-XCTX-001`, etc.) from `MASTER_PROMPT.md` and `specs/02-workflow-contracts.json`.
- **Decision:** Update `manage_rules.py` SQL/test ID scanning regex to support optional category segments (`(?:[A-Z]+-)?\d{3}`) without breaking existing `CSC-BR-NNN` or `FEL-BR-NNN` catalogues.
- **Consequences:** Full compatibility with JusticeFlow's 54 categorized rule IDs and existing example apps.

## ADR-004: Generic `process-bar` `waiting` and `unknown` States with Dashed Non-Color Border
- **Status:** Accepted (Wave 0 workbench improvement)
- **Context:** In parallel bounded-context apps, a user may encounter a domain waiting on external input or a domain they are not authorized to view. Rendering either as `pending`/`not started` misleads users and leaks status semantics (`JF-XCTX-008`).
- **Decision:** Extend the reusable generic `process-bar` Java component with `waiting` and `unknown` states rendered using a **dashed non-color border** plus distinct text labels/tooltips (no color-only meaning).
- **Consequences:** Preserves accessibility, avoids forking the chevron control, and supports non-linear workflows cleanly across all Forms apps.

## ADR-005: Fictional Canadian Provincial Justice Policy Defaults & Synthetic-Only Data
- **Status:** Proposed (Wave 1 owner review)
- **Context:** Official BC public sources inform institutional roles (police RCC, Crown assessment, formal Information, court proceedings), but must not be represented as authoritative legal policy or real case data.
- **Decision:** Adopt explicit fictional demo defaults:
  - **3 synthetic regions:** `NORTH`, `CENTRAL`, `COAST` (4 police units, 5 court locations, 8+ rooms).
  - **Service target (SLA):** 5 business days (informational overdue indicator only; weekends/holidays excluded via `JF_HOLIDAY_CALENDAR`).
  - **Retention policy:** 365 days post-closure, **dry-run eligibility report only** (no destructive purge).
  - **First referral policy:** All allegations resolved before first referral release (no partial-release override unless owner approves).
  - **Scheduling conflict override:** No conflict override in v1.
  - **Data:** 100% synthetic with `example.invalid` domains and `SYNTHETIC DEMO` labels/watermarks.
- **Consequences:** Clear separation between fictional test rules and real law; zero personal/legal data risk.

## ADR-006: Lock-Then-Authorize Linearization Point
- **Status:** Proposed (Wave 1 owner review)
- **Context:** Checking caller authorization before acquiring row locks permits a race window in which a concurrent revocation or case reassignment commits after the auth check passes and before the mutation updates the row. Similarly, inconsistent lock ordering between mutations and revocation/reassignment risks deadlocks.
- **Decision:** Every mutating, revocation, and reassignment command acquires locks in one deterministic order — `(1) JF_APP_PRINCIPAL` (caller/target) -> `(2) target aggregate row` (`FOR UPDATE WAIT 5`) — and re-evaluates active principal status, membership, assignment/grant validity, sensitivity clearance, and `expected_version` **after lock acquisition**.
  - If revocation/reassignment commits first, the waiting mutation unblocks, re-evaluates, and fails closed with uniform `ORA-20100` (logging internal `JF-SEC-006` audit).
  - If the mutation commits first, the waiting revocation commits next and immediately blocks all subsequent calls in the old session.
- **Consequences:** Eliminates check-then-act authorization races across concurrent sessions (`JF-SEC-006`, `JF-TXN-001`, `JF-TXN-002`, `JF-TXN-004`, `SC-024`) and keeps lock acquisition deadlock-free under bounded wait timeouts.

## ADR-007: Uniform Public Access-Denial Boundary vs Internal Audit Provenance
- **Status:** Proposed (Wave 1 owner review)
- **Context:** Returning distinct rule-specific error codes (`ORA-20103`, `ORA-20104`, `ORA-20105`, etc.) directly to callers creates an existence oracle that distinguishes "record does not exist" from "record exists in another region" or "sealed P4 record exists." Yet internal security auditing and rule-traceability checks (`manage_rules.py check`) require exact rule attribution.
- **Decision:** Separate the public error surface from internal audit provenance:
  - **Public API boundary:** Raise byte-for-byte identical `ORA-20100` (`"JF-ACCESS-DENIED: Resource not found or access not authorized"`) for ALL inaccessible, cross-region, unassigned, sealed/P4, unauthorized-child/job/correlation, and nonexistent resource probes, with zero rows/counts returned on lists.
  - **Internal audit (`JF_ACCESS_AUDIT_EVENT`):** Record the exact internal rule ID (`JF-SEC-003`/`004`/`005`/`006`/`008`/`011`/`JF-XCTX-005`) and internal code (`ORA-20103`..`ORA-20150`) via a minimal failure-audit helper carrying zero sensitive payload. Retain `-- <RULE_ID>` comments in SQL for `manage_rules.py check`.
  - **Domain/validation errors (`ORA-20117`+):** Raise detailed workflow and field validation errors **only after** resource-scope authorization succeeds.
- **Consequences:** Eliminates existence oracles across detail, list, count, child, report-job, and correlation probes (`AO-043`, `SC-027`) while preserving exact rule-level auditability and static traceability.

## ADR-008: Package-Only Forms Binding via `INDEX BY PLS_INTEGER` OUT Tables + `FORMS_DDL`
- **Status:** Verified (Wave 2 Spike)
- **Context:** Runtime accounts have zero base-table privileges (`JF-SEC-001`), so Forms blocks cannot bind directly to database tables (`DatabaseBlock="false"`). Plain `ROLLBACK` in Forms PL/SQL clears the form instead of rolling back only the database transaction.
- **Decision:** Bind Forms screens strictly through `AUTHID DEFINER` PL/SQL API packages returning `JF_API.JF_TYPES.t_num_tab` / `t_vc2_tab` (`INDEX BY PLS_INTEGER`) OUT parameters, and execute explicit transaction boundaries with `FORMS_DDL('COMMIT')` and `FORMS_DDL('ROLLBACK')`.
- **Evidence:** Confirmed live via `frmcmp_batch` (`examples/justiceflow/spike/forms/build_spike_forms.sh`: 2 compiled, 0 skipped, 0 failed as `jf_build` with `ROLES=0`; `jf_spike.fmx` 67K, `jf_spike_common.plx` 28K) and headless FSAL (`examples/justiceflow/spike/test_spike_fsal.py`: Pass 1 & Pass 2 exit 0).

## ADR-009: Trusted Job-Claim Report Isolation
- **Status:** Verified (Wave 2 Spike)
- **Context:** Report jobs run under a shared service account (`JF_REPORT_SVC`) without `EXEMPT ACCESS POLICY` or broad base-table privileges. Job IDs must never confer access, and report execution must not leak credentials on disk or via process listings.
- **Decision:** Enforce a single-use, hashed claim-token flow: `CREATE_JOB -> CLAIM_JOB -> GET_CLAIMED_ROWS -> COMPLETE_JOB -> GET_OUTPUT_META`.
  - Claim tokens are minted via `SYS_GUID()` and stored hashed with `STANDARD_HASH(..., 'SHA256')` (no `DBMS_CRYPTO` grant needed).
  - Scoped execution uses a trusted `CREATE OR REPLACE CONTEXT jf_rpt_ctx USING jf_sec.jf_sec_pkg` protected by `ACCESSIBLE BY (PACKAGE jf_api.jf_report_api)` and cleared on both normal and exception paths.
  - Native Oracle Reports (`rwconverter` + `rwrun`) execute with `umask 077` (`0600`) cmdfiles deleted via `rm -f` + `trap EXIT`.
- **Evidence:** `test_spike_db.py` S7: 13/13 passed; `run_spike_report.py`: `jf_spike_report.pdf` (1542 B, `sha256=d00f6191c9761a2d...`) contains `JF-SPIKE-N1` and omits `JF-SPIKE-C1`; token reuse returns 0 rows; `JF_C_CROWN_A` denied `ORA-20100`.

## ADR-010: Reusable PJC Event Allowlist Contract
- **Status:** Verified (Wave 2 Spike)
- **Context:** Oracle Forms Bean Areas (`VBean`) communicate with PL/SQL via `WHEN-CUSTOM-ITEM-EVENT`. Forged or unexpected event names/parameters must fail closed server-side (`JF-SEC-013`).
- **Decision:** All `JfProcessBar` (`STAGE_CLICKED`) and `JfActivityTimeline` (`TIMELINE_SELECTED`) events are strictly display/navigation signals allowlisted in PL/SQL and validated server-side via `JF_SPIKE_API` / `JF_QUEUE_API`. Forged commands return uniform `ORA-20100`.
- **Evidence:** Live FSAL Pass 1 & Pass 2 (`test_spike_fsal.py`): `STAGE_CLICKED stage=2 msg=OK:OPEN_STAGE`, `TIMELINE_SELECTED evt=103 msg=OK:SELECT_EVENT`, `FORGED_CMD_DENIED ORA-20100: JF-ACCESS-DENIED: Resource not found or access not authorized`.


## ADR-011 Synchronous in-transaction cross-context delivery (Wave 6, WO-6D)
Status: ACCEPTED by lead (not an owner-signed rule). Single database instance, so cross-context delivery is synchronous and in-transaction. The producer calls a consumer in `jf_handoff_internal` right after `emit_outbox_event`, inside its own savepoint; outbox row, inbox receipt and consumer rows commit or roll back together. Replay (`o_dedup_hit='Y'`) delivers nothing again. No scheduler job. Any consumer failure fails the producer call with the uniform ORA-20100 and audits the internal code. Delivered: RELEASE -> registry receipt (status PENDING), `approve_role_change` writes effective membership. NOT wired: RCC_SUBMITTED -> Crown intake (blocked by ISS-038, owner decision on VPD insert path).


## ADR-012 Trusted cross-context handoff security (Wave 6, ISS-038/039)
Status: ACCEPTED (owner approved ISS-038 and ISS-039 with security requirements).

**Owner target model.** Police security context (certify and submit RCC) -> Trusted handoff package (validate authority, source version, destination and permitted payload) -> Crown security context (create an independent intake record) -> Authorized release contract (approved charges and minimum required information only) -> Court security context (registry receipt and an independent court file). Principle: "The ability to deliver information never implies permission to read or modify the receiving agency's records."

**Problem.** VPD follows `SESSION_USER` inside definer-rights code, and `JF_VPD_PROS_CASE` returned `1=0` for INSERT, so police `certify_submit` could not create the Crown case. Registry sessions could not join `jf_prosecution_case`, so `register_court_file` denied every receipt.

**Decision.**
- Application context `jf_handoff_ctx` (`CREATE CONTEXT ... USING jf_sec.jf_handoff_pkg`). Only that package can call `DBMS_SESSION.SET_CONTEXT` (a direct call gives ORA-01031). The package is `ACCESSIBLE BY (PACKAGE jf_api.jf_handoff_internal)` and EXECUTE goes to `JF_API` only; no grant to app users or PUBLIC, no generic setter, no free-form values.
- `begin_insert_case(p_event_id)` derives every value from the validated RCC_SUBMITTED event and the server-side principal: caller must hold JFR_POLICE_SUP, event actor equals the caller, report and version are SUBMITTED, unit matches. It sets OP, USER, EVENT_ID, REPORT_ID, REPORT_VERSION_ID, REGION_ID, CORRELATION_ID, TIER, TXN (`DBMS_TRANSACTION.LOCAL_TRANSACTION_ID`) and SET_AT. It clears the context first and on denial.
- Separate INSERT policy `JF_VPD_PROS_CASE_INS` (INSERT only, DYNAMIC, update_check) calls `jf_sec.jf_vpd_handoff.case_insert_predicate`. The original policy `JF_VPD_PROS_CASE` now covers SELECT, UPDATE and DELETE only. Oracle ANDs policies per statement type, so no statement type is widened. The predicate pins the NEW row: correlation_id, origin_report_id, region_id, tier, assessment_status ASSIGNED, prosecution_status OPEN, no current version, target location in the region. It also requires matching OP, session user, current transaction id and an age under 60 seconds. Any invalid input yields `1=0`. The builder is pure and unit-tested.
- Caching: both policies are DYNAMIC, so the predicate is re-evaluated at every execution and the context change is seen. No static or shared-static policy is used.
- Clearing: `end_operation` runs after the INSERT, in the nested exception handler and in the outer exception handler. Bound to transaction id, user and 60 seconds, so rollback or pooled-session reuse cannot leave a usable context. No EXEMPT ACCESS POLICY, no disabled policy.
- Police gets no SELECT, INSERT, UPDATE or DELETE on Crown records; after delivery the sender cannot read the case, cannot call Crown APIs and cannot call the setter.
- ISS-039: the registry receipt stores `case_correlation_id` and `sensitivity_tier` at delivery; `register_court_file` uses only the receipt. The release payload contains the minimum columns only and no restricted text.
- ISS-041 (assumed semantics, owner message truncated): same key and identical payload returns the original result with no second emit or delivery; a different payload under the same key gets the uniform ORA-20100 denial audited as IDEMPOTENCY_PAYLOAD_MISMATCH.
- Crown intake gets `agency_ref` for cross-unit duplicate detection. PENDING supervisory review rows are not created (JF-CWN-003 does not mandate them; ISS-030 stays open).

**Evidence.** `wave6_handoff_tests.py` 11/11: dba_policies (JF_VPD_PROS_CASE SEL/UPD/DEL, JF_VPD_PROS_CASE_INS INS, both DYNAMIC, update_check YES, enabled), dba_context JF_HANDOFF_CTX = JF_SEC.JF_HANDOFF_PKG, no EXEMPT ACCESS POLICY grants, direct INSERT ORA-28115, SET_CONTEXT outside the package ORA-01031, wrong-region/user/transaction/expired/future/bad-tier predicates give 1=0, context CLEAR after success, forced failure, second success and rollback, police submit creates one event, one inbox row, one intake and its allegations, replay returns the same event, mismatch denied and audited, sender cannot read, registry registers its own receipt only.

**Residual risks.** Certified report versions and Crown case rows from committed test runs cannot be deleted (trigger and VPD) and are listed in ISS-040. The context is session-scoped but transaction, user and time bound. A JFR_POLICE_SUP can obtain the context only through `jf_handoff_internal`.

## ADR-013 JF_VERIFY read-only verification account (Wave 6, owner decision 1 of OWNER-DECISIONS-W6)
Status: ACCEPTED (owner approved). `sql/15_verify_schema.sql`, tests `tests/wave6_verify_schema_tests.py`.

**Context.** The independent verifier needs table-level truth (counts, statuses, audit, outbox/inbox, hearing/booking, membership counts, report job metadata) without using persona accounts, owner schemas or admin credentials.

**Decision.**
- Two accounts. `JF_VERIFY_V` is a NO AUTHENTICATION view owner that holds the 22 `JFV_*` views and `SELECT ... WITH GRANT OPTION` on the base tables they read (Oracle has no column-level SELECT, and the grant option is needed to grant a view onward; nobody can connect as it). `JF_VERIFY` is the login account: `CREATE SESSION` plus `SELECT` on the `JF_VERIFY_V` views and nothing else. No DML, no EXECUTE, no roles, no system or ANY privileges, no EXEMPT ACCESS POLICY, no grants to PUBLIC, any `JFR_` role or persona, no use in forms or API sources.
- Views carry non-sensitive columns only. Excluded: narrative, restricted assessment notes, deliberation/review/reason/comment/detail text, party names and contacts, document content, report job scope and output, principal identity mapping.
- VPD is not bypassed. The six VPD-protected tables have no view; their assertions are `via-API` (see `sub-agents/verifier.md`).
- The password is generated into the git-ignored `.env` as `JFLOW_VERIFY_PASSWORD` with the `create_env.py` password generator (append-only, backup first), passed with `--secret-from-env verify_pwd=JFLOW_VERIFY_PASSWORD`, never printed. `install.sh` and `00_uninstall.sql` were extended; the file is idempotent (drops and recreates both accounts).

**Evidence.** `wave6_verify_schema_tests.py` 8/8: 22 views selectable; INSERT/UPDATE/DELETE on views (ORA-41900) and base tables (ORA-00942), TRUNCATE, CREATE TABLE and EXECUTE of API and security packages all denied; 22 restricted base tables unreadable; 14 restricted columns absent (ORA-00904); `dba_sys_privs` for `JF_VERIFY` is exactly CREATE SESSION; no roles, no column grants, no EXEMPT ACCESS POLICY; `JF_N_POL_A` cannot read the views; 7 of 7 VPD policies still enabled; no view depends on a VPD table.

**Residual.** Views over unprotected tables (workflow, audit, outbox) show all rows to the verifier, which is intended for verification. The view owner holds table-level SELECT on the base tables it reads, including columns the views omit, but it cannot log in.

## OWNER-DECISIONS-W6 Owner decisions recorded 2026-12-20 (do not re-request)
1. JF_VERIFY schema: APPROVED. Dedicated, test-only, read-only verification schema, explicitly scoped grants; no DML, no admin privileges, no EXEMPT ACCESS POLICY, no unnecessary access to protected information; never used by application runtime or persona sessions.
2. Hearing outcome / disposition codes: REVIEW REQUIRED. Proposal in docs/HEARING_CODES_PROPOSAL.md; do not block unrelated work.
3. P3 case-overview access: BASELINE PRESERVED (signed policy). Any narrowing to counsel/supervisors is a change: provide role-access matrix, rationale and affected workflows BEFORE implementing; never weaken protections.
4. Test credential rotation: APPROVED after current DB operations finish or are safely suspended; coordinate config and test connections; never print credentials or dump env; record incident + preventive improvements.
5. Local checkpoint commit: APPROVED CONDITIONALLY after implementation agents finish and changes are reviewed; verify no credentials, unrelated files or unauthorized changes; distinguish complete vs incomplete functionality; DO NOT PUSH.
6. Wave 6 completion: let agents finish; independently verify; finish nav + interactive tests; regenerate rules report; update docs; launch visible app; finalize checkpoint.
7. Next: bounded Wave 6.5 workbench improvement gate before Wave 7 (owner will send instructions separately).
8. ISS-038/039 approved with security requirements (see ADR-012); ISS-040/041 to be resolved.
Isolation rules remain in force.


## PROCESS-RULES-W6 Orchestration rules from owner (2026-12-20)
- Do not wait idly for agents if independent work remains.
- Work orders give agents focused API contracts, relevant source excerpts and explicit acceptance criteria (no re-discovery of the architecture).
- Compilation, deployment and integrated regression are centralized under the orchestrator: `scripts/orchestrate.sh build|db|ui|all` (deterministic, pipefail, per-step logs, summary.json). Subagents do not run the integrated build/regression.
- Agents persist progress (progress file) about every 5 minutes or at milestones. Over budget -> status report, remaining-work estimate, and a decision to continue, subdivide or defer.
- SCOPE FREEZE: Wave 6 is not expanded. Complete the existing functional baseline; nonessential usability enhancements are deferred to Wave 7B.
- Isolation, checkpoint recovery and security requirements unchanged.
- Note: forms/build_forms.sh falls back to `$OFW_WORK_DIR/csc/theme/...` (another example's generated output) if the theme generator is missing; flag for removal so JusticeFlow never reads another app's artefacts (isolation).

## ADR-014 Stateless session context; END_SESSION is an audited logout (Wave 6, rule JF-UI-004)
Status: PROPOSED (open owner question). `sql/18_end_session.sql`, tests `tests/wave6_session_tests.py`.

**Context.** JF-UI-004 says `JF_SESSION_API.END_SESSION` clears context on logout (ORA-20142). Finding WO-6M: the database keeps no per-session context; `get_session_context` derives everything from `SESSION_USER` on every call, and `end_session` did not exist.

**Decision.** Context stays stateless by design (no cached state, nothing to leak into a later session). `end_session(o_status OUT)` authorizes the caller as an active principal (uniform ORA-20100 otherwise), writes one `SESSION_ENDED` audit event through the autonomous audit helper (no sensitive data, attributed to the caller), returns `ENDED`, and issues no COMMIT/ROLLBACK. EXECUTE goes to the same roles as `get_session_context`; none to PUBLIC. "Clears context" is satisfied by: server holds nothing, the form clears its GLOBALs/blocks on logout, and the logout is audited.

**Open owner question.** The signed rule wording "clears context" implies server state that does not exist. We cannot edit the signed rule text: owner to confirm this reading or amend the rule wording.

**Evidence.** `wave6_session_tests.py` 10/10: three accounts get ENDED and exactly one SESSION_ENDED event each; get_session_context unchanged afterwards and own data only; JF_VERIFY denied (PLS-00201).
