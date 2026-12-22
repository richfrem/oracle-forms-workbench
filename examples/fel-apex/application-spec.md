# Field Equipment Loans (`FEL`) — APEX Application Specification

- **Mode:** `Live DB` (`APEXPDB1` on `127.0.0.1:1522`, workspace `APEX_DEV`, parsing schema `APEX_DEV_OWNER`)
- **APEXlang version:** `26.2.0+3479` (delegated to `oracle/skills` commit `c49153f27308b7cfafa2eb8c583bf22b18d20b88`, UPL 1.0)
- **Completion status:** `IMPORTED-BUT-NOT-RUNTIME-VERIFIED` (Page 1 live verified; Page 2 runtime button mutations and Playwright suite pending)

## Required Page Ledger (Scope Gate)

| Page | Alias | Requirement / Workflow | Purpose | Forms Source |
|---|---|---|---|---|
| `0` | Global | Framework | Shared global page | N/A |
| `1` | `HOME` | `FEL-BR-001`, `FEL-BR-002` | Search/filter loan requests + `New request` + link to detail + active equipment catalog | `fel_search.fmx` |
| `2` | `REQUEST-DETAIL` | `FEL-BR-002`–`FEL-BR-006`, `FEL-UI-001` | Workflow chevrons (`Draft → Submitted → Approved/Rejected`), request detail, equipment lines, `FEL_API` actions | `fel_request.fmx` + `process_bar` |
| `9999` | `LOGIN` | Auth | Workspace authentication (`APEX_DEV` end-user accounts) | Forms Logon |

No extra pages authorized (`UNAUTHORIZED_PAGE_SCOPE` guard active).

## 4-Bucket Logic Classification

| Forms Logic / Object | Bucket | Target / Rationale |
|---|---|---|
| `FEL_ACCESS`, `FEL_API`, `FEL_LOAN_DAYS`, constraints, `FEL_REQUEST_AUD_TRG` | **Reuse as-is (adapted identity)** | Kept in `APEXPDB1` (`SYS_CONTEXT('USERENV','SESSION_USER')` → `fel_current_user` using `APEX$SESSION.APP_USER`) |
| `FEL_SEC` + `DBMS_RLS` (`FEL_REQUEST_VPD`, `FEL_LINE_VPD`) | **Refactor into database package** | `examples/fel-apex/db/07_vpd.sql` — fail-closed office isolation verified 4/4 on reused connection |
| `08_audit.sql` Unified Auditing | **Reuse as-is** | `examples/fel-apex/db/08_audit.sql` (`fel_data_aud`, `fel_logon_aud`) |
| Search filters, status pills, `REQUEST_ID` link, workflow chevrons | **Re-implement in APEX** | Native Classic Report + `pageItem`s + `dynamicContent` chevrons (`p00001-home.apx`, `p00002-request-detail.apx`) |
| Forms canvas coordinates, window sizing, F11/Ctrl+F11 key map, `app_header.jar` | **Discard** | Replaced by APEX Universal Theme + BC design tokens applied inline |
