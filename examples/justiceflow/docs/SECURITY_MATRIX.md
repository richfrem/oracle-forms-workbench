# JusticeFlow — Security Matrix & Authorization Policy

> **Status:** Wave 1 Owner-Review Baseline. Default policy is **DENY** unless explicitly allowed by role, active effective membership, resource scope, workflow state, sensitivity tier, and operation. Independent test oracle: `specs/04-access-oracle.csv` (`AO-001`..`AO-035`).

## 1. Data Classification Tiers

| Tier | Description | Default Access Rule |
|---|---|---|
| **P0** | Allowed lookup labels and own identity metadata | Authenticated active principal; no global person lookup |
| **P1** | Released milestone/receipt metadata and permitted routing headers | Addressed sender/recipient context only |
| **P2** | Working case data (investigations, intakes, court files, hearings) | Active membership + unit/region/venue/assignment scope |
| **P3** | Privileged Crown work product, restricted party contacts, document bytes | Explicit case-team purpose + context ownership; default deny outside team |
| **P4** | Sealed/restricted synthetic case and sealed documents | Explicit, time-limited, independently approved `JF_CASE_ACCESS_GRANT` + need-to-know |
| **A** | Business, access, and workflow audit metadata | Read-only via `JF_AUDIT_QUERY_API` for scoped `AUDITOR`; zero content/BLOBs; append-only |

## 2. Role / Action / Resource / Scope Matrix

| Role | Allowed Actions (Resources & Scope) | Data Tiers | Explicitly Denied Boundaries | Oracle Vectors |
|---|---|---|---|---|
| `POLICE` | Draft/edit own-unit RCC; manage investigation; respond to info requests; view released receipts | P0, P1, P2 (own unit) | Other units; Crown notes/assessments; forging receipt events; direct base-table SQL | `AO-001`..`AO-004`, `AO-028`, `AO-032` |
| `POLICE_SUP` | Review/certify own-unit RCC; return draft; close/reopen own-unit investigation; unit reassignment | P0, P1, P2 (own unit) | Other units; Crown assessments; charging approvals | `JF-SEC-003` |
| `INTAKE` | Triage regional RCC; accept/return (reason required); route to regional Crown counsel | P0, P1, P2 (region) | Mutating certified RCC v1; approving charges; other regions | `AO-005`, `AO-006` |
| `COUNSEL` | Assess assigned cases; per-allegation decisions/reasons; request info; ongoing prosecution; propose release | P0, P1, P2, P3 (assigned); P4 (grant only) | Same-region unassigned cases; other regions; self-approving review-required decisions; expired P4 grants | `AO-007`..`AO-012`, `AO-027`, `AO-030`, `AO-031`, `AO-033` |
| `CROWN_SUP` | Regional P2 queue view, assign/reassign case, due-date oversight; workflow-routed P3 inspection/approval/return (`REVIEW_REQUIRED` / pending reopen, never own); release confirmed referral | P0, P1, P2 (region); P3 (workflow-routed only); P4 (explicit grant only) | Blanket regional P3/P4 access; self-approval; cross-region or ad-hoc P3/P4 without active `JF_CASE_ACCESS_GRANT` | `AO-013` |
| `REGISTRY` | Acknowledge released referral; request clarification; idempotently register court file with confirmed instrument | P0, P1, P2 (venue, released subset only) | Private Crown assessments; declined allegations; unconfirmed instrument registration; other users' report jobs | `AO-014`..`AO-017`, `AO-029`, `AO-034`, `AO-035` |
| `SCHEDULER` | View availability; reserve/reschedule/cancel hearings at assigned venue | P0, P1, P2 (venue scheduling projection) | Crown notes; hidden evidence; cross-venue resources | `AO-018`, `AO-019` |
| `COURT_CLERK` | Manage venue court files/hearings; record source-backed synthetic outcomes/dispositions & adjournments; close admin | P0, P1, P2 (assigned venue) | Altering Crown decisions/assessments; making judicial rulings | `AO-020`, `AO-021` |
| `RECORDS` | Place holds; request hold release; run 365-day dry-run retention eligibility review (`JFR_RECORDS`) | P0, P1, P2 (region records metadata) | Self-approving hold release; holding `JFR_RECORDS_APPROVER`; hard-purging data; broad P3/P4 content | `AO-022` |
| `RECORDS_APPROVER` | Distinct database role `JFR_RECORDS_APPROVER` (persona `JF_N_RECORDS_SUP`, mutually exclusive with `JFR_RECORDS`); `EXECUTE` ONLY on `JF_RECORDS_API.APPROVE_HOLD_RELEASE`, `REJECT_HOLD_RELEASE`, `APPROVE_RETENTION_DRY_RUN`, and read-only review queries | P0, P1, P2 (region records review metadata) | Requesting/placing holds; self-approval (`requested_by != approved_by`); holding `JFR_RECORDS`; hard-purging data | `AO-022`, `JF-REC-002` |
| `AUDITOR` | Read scoped, redacted business/access/workflow audit metadata | P0, A (scoped) | Direct DML on audit tables; universal document/content access | `AO-023`, `AO-024` |
| `ACCESS_ADMIN` | Maintain approved memberships and access requests via restricted APIs | P0 (membership metadata only) | Self-granting access; reading case content/documents by role alone | `AO-025`, `AO-026` |
| `DEPLOY_OP` | Versioned DDL migrations and health verification (`JF_BUILD`) | Schema ops only | Never used by Forms, Reports, or normal runtime tests | `JF-OPS-001` |

### 2.1 `CROWN_SUP` Regional Access vs P3/P4 Need-to-Know

`CROWN_SUP` holds regional **P2** queue and assignment visibility only — **no blanket regional P3 or P4 access**:

| `CROWN_SUP` Operation | Required Authority / Scope | Tier |
|---|---|---|
| Queue view, assign/reassign case, due-date oversight | Regional membership only (same region) | P2 |
| Inspect, approve, or return `REVIEW_REQUIRED` assessment version or pending reopen request routed to them (`supervisor_id != proposed_by`) | Workflow-routed P3 (no extra grant, same region only) | P3 |
| ANY P4 sealed case/document read or review, ANY cross-region oversight, ANY ad-hoc P3 inspection outside an active routed review | Explicit time-limited `JF_CASE_ACCESS_GRANT` required (`approved_by != grantee_id`, `valid_until > SYSTIMESTAMP`, `revoked_at IS NULL`) | P3 / P4 |

### 2.2 Authority Macro Mappings (`CROWN_AUTHORIZED`, `RECORDS_APPROVER`, `TRUSTED_HANDOFF`)

| Authority Label | Exact Database Grant & Enforcement |
|---|---|
| `RECORDS_APPROVER` | Distinct DB role `JFR_RECORDS_APPROVER` (persona `JF_N_RECORDS_SUP`, mutually exclusive with `JFR_RECORDS`). Granted `EXECUTE` ONLY on `JF_RECORDS_API.APPROVE_HOLD_RELEASE`, `REJECT_HOLD_RELEASE`, `APPROVE_RETENTION_DRY_RUN`, and read-only review queries. Enforces `requested_by != approved_by`. |
| `CROWN_AUTHORIZED` | Policy-gated split: assigned `JFR_COUNSEL` for non-restricted / non-review-required finalized cases; distinct `JFR_CROWN_SUP` (`supervisor_id != proposed_by`, plus explicit P4 grant if sealed) for restricted or review-required cases. `JFR_COUNSEL` may call `request_amendment` but can never self-approve release or supersession when review is required. |
| `TRUSTED_HANDOFF` | **NEVER** granted to any human runtime role or user (`JFR_*` / `JF_*`). Implemented as internal package `JF_HANDOFF_INTERNAL` inside `JF_API` using Oracle `ACCESSIBLE BY` whitelist (`JF_CROWN_API`, `JF_REVIEW_API`, `JF_REGISTRY_API`, `JF_HEARING_API`, `JF_RECORDS_API`), callable only inside validated producer transactions with signed 13-field envelopes. |

## 3. Separation of Duties (SoD)

| Incompatible Pair | Enforcement Mechanism | Rule ID |
|---|---|---|
| Decision Proposer ≠ Review Approver | Separate named accounts + package & constraint check (`proposed_by != reviewer_id`) | `JF-SEC-009`, `JF-CWN-003` |
| Hold Release Requester ≠ Hold Release Approver | Separate `RECORDS` (`JFR_RECORDS` / `JF_N_RECORDS`) and `RECORDS_APPROVER` (`JFR_RECORDS_APPROVER` / `JF_N_RECORDS_SUP`) accounts; mutually exclusive roles; `requested_by != approved_by` | `JF-REC-002` |
| Access Administrator ≠ Case Content Reader | `ACCESS_ADMIN` holds zero case-content/document EXECUTE grants; no self-grants | `JF-SEC-007` |
| Deployment Operator ≠ Runtime User | `JF_BUILD` isolated from Forms/Reports runtime; never granted to `JFR_*` | `JF-SEC-001`, `JF-OPS-001` |
| Report Requester ≠ Unrelated Consumer | `JF_REPORT_SVC` fetches exact `PENDING`, non-expired `job_id` only after revalidating `requester_principal_id` scope; worker cannot mint/list arbitrary jobs; `GET_OUTPUT` revalidates bound requester/recipient and expiry | `JF-SEC-011` |

## 4. Trusted Identity & Defense-in-Depth Model

1. **Trusted `SESSION_USER`:** Every public `JF_API` call invokes `JF_SEC.LOAD_CALLER`, reading `SYS_CONTEXT('USERENV', 'SESSION_USER')` and mapping it to an active `JF_APP_PRINCIPAL` + current `JF_MEMBERSHIP` rows.
2. **Per-Call Revalidation & Lock-Then-Authorize Linearization (No Stale Cache):** Membership revocations, case reassignments (`JF_CASE_ASSIGNMENT.active_flag`), and expired grants (`valid_until < SYSTIMESTAMP`) take effect on the very next API call inside existing sessions (`JF-SEC-006`). All mutating, revocation, and reassignment commands acquire locks in deterministic order: `(1) JF_APP_PRINCIPAL` (caller/target) -> `(2) target aggregate row` (`FOR UPDATE WAIT 5`), then re-evaluate active principal, membership, assignment/grant validity, sensitivity clearance, and `expected_version` **after lock acquisition** (see ADR-006). If revocation/reassignment commits first, waiting mutations unblock and fail closed with uniform `ORA-20100` (and internal `JF-SEC-006` audit); if mutation commits first, waiting revocation commits next and blocks all subsequent calls in the old session.
3. **Package-Enforced RLS & Uniform Non-Disclosure Boundary (Mandatory Baseline):** Every query, count, LOV, search, export, and mutation pushes authorization predicates into SQL. No UI post-filtering, no existence oracle on error messages/counts/correlation lookups. At the **public API boundary**, ALL inaccessible, cross-region, unassigned, sealed/P4, unauthorized-child/job/correlation, and nonexistent resource probes raise the byte-for-byte identical public error `ORA-20100` (`"JF-ACCESS-DENIED: Resource not found or access not authorized"`) with zero rows/counts on lists. Internal failure audit (`JF_ACCESS_AUDIT_EVENT`, minimal metadata helper with zero sensitive payload) records the exact rule ID (`JF-SEC-003`/`004`/`005`/`006`/`008`/`011`/`JF-XCTX-005`) and internal code (`ORA-20103`..`ORA-20150`). Detailed domain/workflow/validation errors (`ORA-20117`+) are raised **only after** resource-scope authorization succeeds (see ADR-007).
4. **Report Job Identity & Revalidation (`JF-SEC-011`):** Report/job IDs never confer access. `CREATE_JOB` binds `requester_principal_id` (from `SESSION_USER`), `assigned_worker_id = 'JF_REPORT_SVC'`, `expires_at` (e.g., 15-minute TTL), and status `PENDING`. `FETCH_JOB_DATASET` verifies `SESSION_USER = 'JF_REPORT_SVC'`, `job.status = 'PENDING'`, `expires_at > SYSTIMESTAMP`, and calls `JF_SEC.REVALIDATE_PRINCIPAL_SCOPE(requester_principal_id)` (if revoked, marks job `REVOKED` and returns zero rows); the worker cannot mint or list arbitrary jobs. `GET_OUTPUT` verifies `SESSION_USER` matches the bound requester (or explicitly named authorized recipient), `expires_at > SYSTIMESTAMP`, and revalidates active scope; expired/revoked jobs return uniform `ORA-20100` and invalidate the temporary snapshot.
5. **`DBMS_RLS` VPD Defense-in-Depth:** Where supported by the installed Oracle Database edition/version (verified in Wave 2/3), VPD policies attach `SELECT`/`INSERT`/`UPDATE`/`DELETE` predicates to scoped base tables in `JF_DATA`. Policy exemptions (`EXEMPT ACCESS POLICY`) are strictly forbidden for runtime accounts.
6. **No `PUBLIC` or `ANY` Grants:** Zero grants to `PUBLIC`, `SELECT ANY TABLE`, `EXECUTE ANY PROCEDURE`, `DBA`, `EXEMPT ACCESS POLICY`, `ALTER ANY`, or `CREATE ANY` for any runtime or reporting account.

## 5. Privileged-Admin Boundary Disclosure

This reference architecture enforces strong least-privilege separation against ordinary runtime accounts, direct SQL sessions, misconfigured Forms modules, and untrusted PJC/report inputs. **It does NOT claim absolute resistance against a malicious `SYS`/`DBA` or `JF_BUILD` operator** who holds DDL or physical storage access. Production deployments require external HSM/TDE, Database Vault separation, tamper-evident SIEM log forwarding, and formal privacy/security assessments (STRA/PIA).
