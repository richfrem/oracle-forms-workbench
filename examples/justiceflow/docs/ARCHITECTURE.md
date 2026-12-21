# JusticeFlow — System Architecture

> **Status:** Wave 1 Design Baseline (pending owner sign-off; not yet implemented or verified on the Oracle 14c/26ai runtime).
> **Domain note:** Fictional Canadian provincial justice administration analogue using synthetic data only. No real personal/legal data, no automated judicial decisions, and no production deployment claim.

## 1. System Context & 3-Tier Deployment

JusticeFlow preserves the native three-tier Oracle Forms 14c programming model:
- **Client Tier:** Forms Standalone Launcher (FSAL) running with the workstation JDK, rendering native `.fmx` forms, `.mmx` menus, `.plx` libraries, and display-only JavaBeans/PJCs (`ProcessBar`, `ActivityTimeline`, `SchedulerCalendar`).
- **Application Tier:** Oracle WebLogic Server + Forms Services 14c (`14.1.2`) serving compiled forms and PJC JARs via `/forms/java/`.
- **Database Tier:** Oracle AI Database Free (`26ai`/current testbed edition) hosting isolated `JF_*` schemas with package-only data access, row-level security, `DBMS_RLS` VPD defense-in-depth, and transactional outbox/inbox handoffs.

```mermaid
flowchart LR
  subgraph Client["Tier 1: Client (FSAL / Workstation JVM)"]
    U["Named Human Persona (JF_*)"] --> FSAL["FSAL Desktop Window"]
    FSAL --> UI["Forms Native Items & Menus"]
    FSAL --> PJC["Display-Only PJCs (ProcessBar, ActivityTimeline, SchedulerCalendar)"]
    UI <-->|"Allowlisted Typed Events Only"| PJC
  end

  subgraph App["Tier 2: WebLogic + Forms Services 14c"]
    WLS["Forms Runtime Engine (FMX / MMX / PLX)"]
    JAR["/forms/java/ PJC JARs"]
  end

  subgraph DB["Tier 3: Oracle Database"]
    direction TB
    API["JF_API Schema (AUTHID DEFINER Public Packages)"]
    SEC["JF_SEC Schema (Identity, Policy, Grants, RLS/VPD Predicates)"]
    DATA[("JF_DATA Schema (Locked Base Tables, Constraints, Triggers, Audit)")]
    RPT_SVC["JF_REPORT_SVC Schema (Job-Scoped Dataset API)"]
    BUILD["JF_BUILD Operator (Migrations Only — Never Runtime)"]
    API --> SEC
    SEC --> DATA
    API --> DATA
    RPT_SVC --> SEC
    RPT_SVC --> DATA
    BUILD -.->|"DDL / Seed / Deploy"| DATA
    BUILD -.->|"DDL / Grants"| API
    BUILD -.->|"DDL / Policies"| SEC
  end

  subgraph Reports["Optional Reporting Consumer"]
    REP["Oracle Reports Runtime (if installed)"]
    OUT["Scoped Watermarked PDF/Output"]
  end

  FSAL -->|"HTTPS / Forms Protocol"| WLS
  WLS -->|"Serves JAR"| JAR
  WLS -->|"Named DB Session (SESSION_USER)"| API
  RPT_SVC -->|"Exact Job Snapshot"| REP
  REP --> OUT
```

## 2. Trust Boundaries

1. **Client / JVM Boundary:** Zero JDBC drivers, zero database credentials, zero direct SQL, zero arbitrary URL/filesystem/shell access inside FSAL or any PJC. Java events are strictly UI intents translated and revalidated by Forms and `JF_API`.
2. **Forms Presentation Boundary:** Menu visibility, button enablement, `:GLOBAL` values, form parameters, and `ProcessBar` chevron states are **presentation only**. Every authorization and workflow invariant is enforced inside `JF_API` / `JF_SEC` / `JF_DATA`.
3. **Database Identity Boundary:** Trusted identity derives exclusively from `SYS_CONTEXT('USERENV', 'SESSION_USER')` mapped to an active `JF_APP_PRINCIPAL` row. `CLIENT_IDENTIFIER`, Forms parameters, correlation IDs, and acting-user parameters are never accepted as authority.
4. **Schema Ownership Boundary:**
   - `JF_DATA`: owns core tables, indexes, constraints, mechanical triggers, and append-only audit/history tables. Locked for interactive login; **zero** direct `SELECT`/`INSERT`/`UPDATE`/`DELETE` grants to runtime accounts or roles.
   - `JF_SEC`: owns principal/membership/grant tables (or tightly controlled views over `JF_DATA`), trusted `LOAD_CALLER`, `REQUIRE_SCOPE`, `DBMS_RLS` policy predicates, and separation-of-duties checks. No direct runtime login.
   - `JF_API`: owns public and internal `AUTHID DEFINER` PL/SQL packages with minimal direct object grants to `JF_DATA` / `JF_SEC`. Runtime roles receive `EXECUTE` only on packages appropriate to their role. Internal cross-context handoff writes reside in `JF_HANDOFF_INTERNAL`, protected by Oracle `ACCESSIBLE BY` whitelist (`JF_CROWN_API`, `JF_REVIEW_API`, `JF_REGISTRY_API`, `JF_HEARING_API`, `JF_RECORDS_API`) and **never** granted to any human runtime role or user (`JFR_*`/`JF_*`).
   - `JF_REPORT_SVC`: least-privilege reporting consumer identity bound to validated, non-expired report jobs (`JF_REPORT_JOB`). Cannot mint jobs, list arbitrary datasets, or impersonate users.
   - `JF_BUILD`: privileged deployment/migration operator account used strictly for versioned DDL, migrations, and smoke/demo fixture seeding; **never** used by Forms, Reports, or normal runtime tests.
   - Named runtime accounts (`JF_N_POL_A`, `JF_N_CROWN_A`, `JF_N_REGISTRY`, `JF_N_RECORDS`, `JF_N_RECORDS_SUP`, etc.): `CREATE SESSION` plus specific `JFR_*` database roles only. `JFR_RECORDS_APPROVER` (`JF_N_RECORDS_SUP`) is mutually exclusive with `JFR_RECORDS` (`JF_N_RECORDS`).

## 3. Package-Only Forms Data Access Pattern

Forms screens never issue base-table DML (`INSERT`/`UPDATE`/`DELETE`) or direct table `SELECT`s:
- **List/Queue Queries:** Non-database multi-record control blocks (or procedure-backed blocks verified in the Wave 2 spike) populated via bounded, paged, server-filtered `JF_QUEUE_API` calls with explicit sort allowlists.
- **Detail Reads:** Single round-trip package procedures returning authorized field projections only. Unauthorized or out-of-scope IDs return a generic not-found/not-authorized response (no existence oracle).
- **State Mutations:** Every command takes `(entity_id, expected_version, payload_fields, request_key, out_result_code, out_new_version, out_correlation_id)`.
- **Transaction Ownership:** Reusable PL/SQL packages contain **no** `COMMIT`, `ROLLBACK`, or autonomous business DML. Each command uses a `SAVEPOINT` for internal atomicity; Forms owns `COMMIT`/`ROLLBACK` and confirms success only after database commit succeeds.

## 4. Transactional Outbox / Inbox Handoff Flow

Police, Crown, and Court Administration operate as independent bounded contexts within a single Oracle PDB, communicating solely through versioned, authorized, immutable handoff snapshots:

```mermaid
sequenceDiagram
  autonumber
  participant P as Police (JF_POLICE_API)
  participant OB as JF_OUTBOX_EVENT
  participant IB as JF_INBOX_RECEIPT
  participant C as Crown Intake (JF_CROWN_API)
  participant D as JF_BUSINESS_AUDIT_EVENT

  P->>P: Validate scope, version, required fields
  P->>OB: Insert RCC_SUBMITTED (13-field envelope + SHA-256 payload_hash)
  P->>D: Append audit event (same transaction)
  Note over P,D: Atomic commit — failure rolls back state, outbox, and audit together

  IB->>OB: Deliver pending event (at-least-once)
  IB->>IB: Check idempotency_key + predecessor_version ordering
  alt Duplicate with matching hash
    IB-->>IB: No-op (return existing receipt)
  else Out-of-order amendment (missing predecessor)
    IB-->>IB: Hold pending predecessor (do not overwrite)
  else Valid new event
    IB->>C: Create independent JF_CROWN_INTAKE record (RECEIVED)
    C->>D: Append intake receipt audit event
  end
```

## 5. Reports Job-Scoped Identity Handoff

Oracle Reports (where installed; deprecated status noted per Oracle 14.1.2 docs) is treated strictly as an untrusted output consumer. Report/job IDs never confer access:
1. **Create (`JF_REPORT_API.CREATE_JOB`):** The requesting named user's Forms session validates scope, role, and parameters, then writes an immutable, minimal, watermarked job specification in `JF_REPORT_JOB` binding `requester_principal_id` (from `SESSION_USER`), `assigned_worker_id = 'JF_REPORT_SVC'`, `expires_at` (e.g., 15-minute TTL), and status `PENDING`.
2. **Execute (`JF_REPORT_API.FETCH_JOB_DATASET`):** Verifies `SESSION_USER = 'JF_REPORT_SVC'`, `job.status = 'PENDING'`, `expires_at > SYSTIMESTAMP`, AND revalidates `requester_principal_id` active memberships/case scopes via `JF_SEC.REVALIDATE_PRINCIPAL_SCOPE` (if revoked, marks job `REVOKED` and returns zero rows). The worker cannot mint or list arbitrary jobs.
3. **Retrieve (`JF_REPORT_API.GET_OUTPUT`):** Verifies `SESSION_USER` equals the bound requester (or explicitly named authorized recipient), `expires_at > SYSTIMESTAMP`, AND revalidates current active scope (`JF-SEC-011`). Expired or revoked jobs return uniform public denial (`ORA-20100`) and invalidate the temporary snapshot.
4. No reusable bearer tokens or credentials ever appear in report URLs or logs (`JF-SEC-015`).

## 6. Package Surface

| Package | Primary Responsibility |
|---|---|
| `JF_SESSION_API` | Initialize/validate `SESSION_USER`, capabilities, module access check, logout reset |
| `JF_QUEUE_API` | Paged queues, scoped counts, LOVs, search, Shared Case Journey projection |
| `JF_POLICE_API` | Investigations, RCC drafts/versions/submission, info-request responses, receipts |
| `JF_CROWN_API` | Intake triage, routing, assessments, per-allegation decisions, info requests, prosecution |
| `JF_REVIEW_API` | Distinct supervisor approval/return, charging instrument confirmation, referral release, amendments |
| `JF_REGISTRY_API` | Released referral receipt, clarification requests, idempotent court file registration |
| `JF_SCHEDULE_API` | Availability, closure/DST checks, sorted resource locking, reserve/reschedule/cancel |
| `JF_HEARING_API` | Source-backed outcomes, dispositions, adjournments, court file closure |
| `JF_DOCUMENT_API` | Bounded immutable BLOB/metadata versions, SHA-256 verification, scoped releases/downloads |
| `JF_TASK_API` | Case tasks, assignments, overdue SLA calculations (5 business days), notifications |
| `JF_HANDOFF_INTERNAL` | Internal-only (`ACCESSIBLE BY` whitelist: `JF_CROWN_API`, `JF_REVIEW_API`, `JF_REGISTRY_API`, `JF_HEARING_API`, `JF_RECORDS_API`); validated 13-field envelope delivery; never granted to human roles/users |
| `JF_RECORDS_API` | Active holds, two-person hold release (`JFR_RECORDS` vs `JFR_RECORDS_APPROVER`), 365-day dry-run retention eligibility |
| `JF_ACCESS_ADMIN_API` | Access requests, memberships, case access grants (SoD; no content access) |
| `JF_AUDIT_QUERY_API` | Read-only scoped redacted business/access/workflow event queries |
| `JF_REPORT_API` | Job creation, scoped dataset materialization (6 reports), output retrieval & expiry |
