# FEL-APEX Pilot Application (Live in `APEX_DEV` on `APEXPDB1`)

Source application: [`examples/fel/`](../fel/README.md) (read-only; untouched).
Generated using [`modernizing-oracle-forms-to-apex`](../../plugins/oracle-apex/.apm/skills/modernizing-oracle-forms-to-apex/SKILL.md) and **SQLcl `26.3.2.0` + APEXlang `26.2.0+3479`**.

## Live Status (2026-12-21)
- **Database (`APEXPDB1`, `APEX_DEV_OWNER`):** `db/install_fel_apex.sql` deployed cleanly — **8** loan requests, **10** lines, **2** offices, **6** equipment items, `FEL_ACCESS`, `FEL_API`, `fel_request_summary_v`, `fel_active_equipment_v`, and `fel_current_user` (`APEX$SESSION.APP_USER` identity bridge).
- **APEX end-user accounts (`APEX_DEV`):** `FEL_CLERK_A`, `FEL_CLERK_B`, `FEL_SUP_A`, `FEL_REVIEW_A`, `FEL_CLERK_C` (all non-admin, non-developer; password = `FEL_TEST_PASSWORD` from `.env`).
- **DBMS_RLS VPD (`FEL_REQUEST_VPD`, `FEL_LINE_VPD`):** **ENABLED** using `fel_sec` + `fel_current_user` (`APEX$SESSION.APP_USER` first, fallback `USERENV.SESSION_USER`).
- **Pooled-session VPD isolation proof (2026-12-21, single DB connection via `apex_session.create_session` / `delete_session`):** **4/4 PASS**:
  - `unmapped_fail_closed`: `APEX_DEV_OWNER` (no session) → `0` rows
  - `FEL_CLERK_A_alder_only`: `4` rows (`ALDER=4`, `CEDAR=0`)
  - `FEL_CLERK_C_cedar_only`: `4` rows (`ALDER=0`, `CEDAR=4`)
  - `post_cleanup_no_leak`: back to `0` rows
- **DB allow/deny smoke tests:** **PASS** — reversed dates refused (`-20006`), 14-day inclusive boundary accepted, unmapped caller refused (`-20001`).
- **APEXlang app (`apexlang/fel/`):** **ZERO errors, ZERO warnings** (`apex validate` → `Validation successful.`, `apex import` → **App `104` / `FEL104`**, `Field Equipment Loans`).
- **Live URL:** http://127.0.0.1:8181/ords/r/apex_dev/fel104/home (sign in as `FEL_CLERK_A` or `FEL_CLERK_C` with `FEL_TEST_PASSWORD`, or `APEX_DEV_ADMIN` with `APEX_ADMIN_PASSWORD`).
- **Not yet implemented / verified:**
  - Page 2 detail/edit/approve/reject form (`FEL_API.CREATE_REQUEST` / `SUBMIT_REQUEST` / `DECIDE_REQUEST`).
  - Search filters, status badges, and BC Design System header/footer styling.
  - Headless Playwright / pinned-viewport UI regression suite (`1280x720`).

## Contents
- `db/install_fel_apex.sql` — reproducible schema, views, trigger, `fel_current_user`, `FEL_ACCESS`, `FEL_API`, and seed data.
- `apexlang/fel/` — APEXlang `26.2.0+3479` source (`application.apx`, `pages/p00001-home.apx` with `FEL_REQUEST_SUMMARY_V` and `FEL_ACTIVE_EQUIPMENT_V` classic reports).
- `source-manifest.json`, `capability-matrix.json`, `migration-risk-register.json`, `scenario-contract.json` — offline-validated Layer A contracts.
- `db/apex_identity_bridge_draft.sql` — standalone draft helper reference.
