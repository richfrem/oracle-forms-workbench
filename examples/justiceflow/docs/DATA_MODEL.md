# JusticeFlow — Data Model & Smoke Seed Summary

> **Status:** `VERIFIED (Wave 3 DB Foundation)`
> **Installer:** `bash examples/justiceflow/install.sh` (idempotent 2nd run: exit `0`, `0 error line(s)`, **0 invalid objects** across `JF_DATA`, `JF_SEC`, `JF_API`)
> **Test suite:** `python3 examples/justiceflow/tests/test_wave3_foundation.py` (**18/18 checks PASSED**)
> **SQL range:** `examples/justiceflow/sql/00_uninstall.sql` through `06_enable_vpd.sql`

## 1. Schema Ownership

| Schema | Role | Runtime Access |
|---|---|---|
| `JF_DATA` | Owns all base business, document, handoff, report, and append-only audit tables | Zero direct grants to runtime accounts (`7/7 ORA-00942`) |
| `JF_SEC` | Owns 11 identity/scope/policy tables, SoD triggers, `DBMS_RLS` predicates, and `jf_rpt_ctx` | Zero direct grants to runtime accounts |
| `JF_API` | Owns `AUTHID DEFINER` public API packages and `JF_TYPES` | Minimal per-role `EXECUTE` grants only |

## 2. `JF_SEC` Security Schema (11 Tables + Triggers)

- Manages authenticated principals (`JF_APP_PRINCIPAL`), role definitions, scoped memberships (region/unit/venue), explicit time-limited `JF_CASE_ACCESS_GRANT`, and separation-of-duties rules.
- **Compound SoD trigger `trg_mem_sod_check`:** enforces mutual exclusivity:
  - `JFR_RECORDS` vs `JFR_RECORDS_APPROVER`
  - `JFR_COUNSEL` vs `JFR_CROWN_SUP`
  - `JFR_ACCESS_ADMIN` isolation (cannot hold business-content roles)
- **Trusted report context:** `CREATE OR REPLACE CONTEXT jf_rpt_ctx USING jf_sec.jf_sec_pkg` forward-referencing `ACCESSIBLE BY (PACKAGE jf_api.jf_report_api)` compiled cleanly on 26ai Free.

## 3. `JF_DATA` Domain Areas

| Domain Area | Representative Entities | Key Protections |
|---|---|---|
| Org & Reference | Regions (`3`), police units (`4`), court locations (`5`), courtrooms (`10`), scheduling resources (`12`) | Fictional synthetic defaults |
| Parties | Parties, restricted party contacts | VPD policy on `JF_PARTY_CONTACTS_RESTRICTED` |
| Police | Investigations, RCC reports, versions | VPD on `JF_POLICE_INVESTIGATION`, `JF_POLICE_REPORT` |
| Crown | Prosecution cases, allegations (`44`), decisions, reviews | VPD on `JF_PROSECUTION_CASE` |
| Registry & Court | Court files, charges, outcomes | VPD on `JF_COURT_FILE` |
| Scheduling | Resource bookings, closures, availability | Half-open conflict-free intervals (Wave 4-DB) |
| Documents | Document metadata & immutable versions (`32`) | VPD on `JF_DOCUMENT`; sensitivity tiers P1–P4 |
| Collaboration | 13-field handoff envelope, outbox/inbox, info requests | Versioned cross-context messaging |
| Records / Ops / Audit | Legal holds, idempotency, report jobs, append-only audit | **8/8 append-only audit triggers** block UPDATE/DELETE |

## 4. Active VPD Policies (`6/6` Verified)

1. `JF_POLICE_INVESTIGATION`
2. `JF_POLICE_REPORT`
3. `JF_PROSECUTION_CASE`
4. `JF_COURT_FILE`
5. `JF_DOCUMENT`
6. `JF_PARTY_CONTACTS_RESTRICTED`

Fail-closed check: `FORMS_USER` sees `visible_rows=0` under VPD.

## 5. Verified Smoke Seed Counts (`test_wave3_foundation.py`)

| Metric | Count | Verification |
|---|---:|---|
| Regions | 3 | `NORTH`, `CENTRAL`, `COAST` |
| Police units | 4 | Verified |
| Court locations | 5 | Verified |
| Courtrooms | 10 | Verified |
| Scheduling resources | 12 | Verified |
| Runtime principals | 22 (+ `JF_BUILD`, `JF_REPORT_SVC`) | Verified; `JF_N_CROWN_SUP` region = `NORTH` |
| Curated fixtures | 20 (`JF-DEMO-001`..`020`) | Verified |
| Allegations | 44 | Verified |
| Document versions | 32 | Verified |
| Em-dashes in seed data | 0 | Verified (`WE8ISO8859P1` clean) |
| Base-table / `PUBLIC` / dangerous sys grants | 0 / 0 / 0 | Verified |

## 6. Related Documents

- [ERD.mmd](ERD.mmd) — Entity-relationship diagram
- [LIFECYCLES.md](LIFECYCLES.md) — Independent aggregate lifecycles
- [SECURITY_MATRIX.md](SECURITY_MATRIX.md) — Role and sensitivity tier permissions
- [API_CONTRACTS.md](API_CONTRACTS.md) — PL/SQL package surfaces
