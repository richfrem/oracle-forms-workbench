# 11: Dual-Runtime Legacy Application Parity & Dynamic Session Harness

> **Status:** Proposed post-G architecture. Track 1's dependency-ordered batch pipeline and live JNLP/WebStart entry-to-main-form launch have been exercised in `forms-server-14c`; Track 2 (native Rust session pinning and multi-form transitions) and cross-engine parity remain unimplemented.

## 1. Vision and goal

Enable a developer or QA analyst to connect either the local Podman Forms 14c server
(`forms-server-14c` with FSAL) or the native Rust workbench (`oracle-forms-server` with
`oracle-thin`) to a shared development database (`<dev-db>`), then exercise legacy 12c
application flows with comparable data, trigger, and security behavior.

The two engines make independent connections to the same database. A meaningful comparison
must establish equivalent users, enabled roles, application context, startup state, input
parameters, and data. A successful connection, compile, or isolated form launch is not evidence
of behavioral parity. The application's login and navigation sequence is part of the test.

## 2. Why entry-form initialization matters

Some legacy applications establish authorization and session state during sign-in rather than
when a target form is opened. Their startup flow may activate granted roles using
`SET ROLE ... IDENTIFIED BY ...` or `DBMS_SESSION.SET_ROLE`, invoke custom PL/SQL logon
packages, initialize application contexts consumed through `SYS_CONTEXT`, and set
`:GLOBAL.*` values. Directly launching a protected form can therefore fail or behave
differently even when the database credentials are valid.

Role activation is not arbitrary user impersonation: the database must grant the role, and
switching users may require a new authenticated connection or a database-approved proxy
mechanism. The harness must report the effective session state rather than assume that a
requested identity or role was applied.

## 3. Session Initialization Contract

Both tracks must make their initialization steps visible and repeatable. A comparison record
should capture the target module, test-user profile identifier, requested and effective roles,
application context, parameter values, and initialization outcome without recording secrets.

### Track 1: Oracle Forms 14c container

1. Resolve the configured `<dev-db>` connection from inside `forms-server-14c`; verify
   `TNS_ADMIN` or Easy Connect resolution in that same container environment.
2. Discover and stage the required `.olb`, `.pll`, `.mmb`, and parent `.fmb` dependencies,
   convert or compile them in dependency order (with Linux case-sensitivity symlinks), and
   publish executable modules to `<OFW_ORACLE_HOME>/forms_apps/<app_name>/` (keeping
   `<OFW_ORACLE_HOME>/forms/` clean for Oracle 14c product binaries).
3. Start the application's login or entry form (for example via FSAL `frmsal.jar` or WebStart/JNLP with `otherparams`, `envFile`, `WebUtilArchive=frmwebutil.jar,jacob.jar` when forms use WebUtil C API, and a `<component-desc/>` extension JNLP for custom client JARs) and run its established authentication, role-provisioning, context, and global-initialization sequence before navigating to the target form (noting that owner-table admin forms may require compiling under the owning schema account while standard forms compile under the app account).
4. Record effective database identity, enabled roles, and relevant context using approved, non-secret diagnostics. A successful compile or servlet response alone is not a pass. For Track 2 (native Rust runtime), ensure the XML/binary loader applies default item `Height`/`ItemType`/`ItemsDisplay` when 12c XML exports omit them so inherited blocks/canvases render consistently with 14c.

### Track 2: Native Rust runtime

1. Create a runtime session connected to the same `<dev-db>` and test-user profile.
2. Run the application's startup triggers, including `WHEN-NEW-FORM-INSTANCE`, and invoke
   approved stored PL/SQL role-activation or context-initialization hooks using the session's
   database connection.
3. Pin each runtime session's database work to one persistent `OracleThinDriver` connection
   (or equivalent connection lease) so enabled roles, temporary-table state, and package
   state survive queries and DML within that session.
4. Preserve `:GLOBAL.*` and `:PARAMETER.*` values through multi-form transitions, including
   `CALL_FORM`, `OPEN_FORM`, and `NEW_FORM`.
5. Expose effective session diagnostics without exposing passwords, tokens, or other secrets.

The persistent-connection behavior and multi-form state contract are future requirements;
they are not claims about the current connection-pool or runtime implementation.

## 4. Phase H / post-G milestones

### H.1 — Multi-form session stack

Implement `CALL_FORM`, `OPEN_FORM`, `NEW_FORM`, and `EXIT_FORM` in
`oracle-forms-runtime` and `oracle-forms-server`. Maintain shared `:GLOBAL.*` state,
`PARAMLIST` values, return behavior, and active-form stack switching. Define transitions and
failure behavior before wiring the launcher to them.

**Acceptance:** deterministic tests cover nesting, return, replacement, parameter passing,
global-state visibility, and cleanup when a transition fails.

### H.2 — Session role and context diagnostics

Expose approved database session state (`USER`, `SESSION_ROLES`, and selected
`SYS_CONTEXT('USERENV', ...)` values) in the runtime session inspector and
`oracle-forms-cli`. Clearly distinguish requested state from state returned by the database.

**Acceptance:** diagnostics work for the active session connection, redact secrets, and fail
visibly when the database does not permit a requested inspection.

### H.3 — Pluggable legacy authentication and role hook

Define a generic, allowlisted hook configuration outside the repository, such as in
`OFW_WORK_DIR` or ignored environment configuration. It may identify approved stored PL/SQL
entry points and non-secret parameters; credentials remain supplied through the established
secret configuration mechanism. Do not commit project-specific login logic or arbitrary SQL.

**Acceptance:** an operator can configure, invoke, and diagnose a test hook without changing
tracked source files, and invalid or unauthorized hooks fail closed.

### H.4 — Dual-runtime parity verification

Provide a side-by-side checklist for Forms 14c FSAL and native Rust using the same development
user profile, effective role set, application context, entry flow, and target form. Compare
record data, trigger outcomes, navigation, and relevant runtime state; record differences
instead of treating compile or startup success as parity.

**Acceptance:** each comparison records its preconditions, evidence, and unresolved differences,
and does not claim coverage beyond the exercised scenario.

## 5. Security and scope

This plan is limited to authorized local development and test environments. Database grants,
proxy authentication, application-context policies, and test-user provisioning remain owned by
the database/application administrators. Never bypass production authorization, persist test
passwords in tracked files, or include external project configuration, schema details, or logs
in repository documentation.

## 6. Track 2 Implementation Progress

| # | Item | Status | Notes |
|---|---|---|---|
| 1 | SID (`sid:<SID>`) & raw TNS connect-descriptor support in `OracleThinDriver` (`crates/oracle-forms-db/src/thin.rs`) | **Done** (`feat/login-plan-w2-w3-defaults`) | 22/22 `oracle-forms-db` tests pass (`connect_string_supports_service_sid_and_descriptor`). |
| 2 | Stored DB function OUT-bind execution (`BEGIN :ret := f(...); END;`) for role/DML functions (`oracle-forms-db` + `oracle-forms-runtime/src/interpreter.rs`) | **Done** (`feat/login-plan-w2-w3-defaults`) | Added `DatabaseDriver::call_function` + `OracleThinDriver::call_function` and `ORA-14551`/`ORA-14552` PL/SQL OUT-bind fallback gated on `!session.read_only` (`mutating_db_function_falls_back_to_plsql_out_bind_when_writable_and_blocks_read_only`). |
| 3 | `LOGON` / `LOGOUT` built-ins & `ON-LOGON` trigger support (`oracle-forms-runtime`) | **Done** (`feat/login-plan-w2-w3-defaults`) | Added `LogonHandler`, `db_connect_string`, `ON-LOGON` pre-`PRE-FORM` trigger hook (`session.rs`), `LOGON` / `LOGOUT`, and `GET_APPLICATION_PROPERTY(CONNECT_STRING \| DATASOURCE)` with password redaction (`builtins.rs`, `87/87` `oracle-forms-runtime` tests pass). |
| 4 | `FORMS_DDL` / `DBMS_SESSION.SET_ROLE` password-safe role recovery (`oracle-forms-runtime` + `oracle-forms-db`) | **Done** (`feat/login-plan-w2-w3-defaults`) | Enabled `FORMS_DDL` via `driver.execute` gated on `!session.read_only` with `IDENTIFIED BY ***` password redaction in `trace_log` and errors (`builtins.rs`, `forms_ddl_and_dbms_session_set_role_redact_passwords_and_respect_read_only`, `88/88` `oracle-forms-runtime` tests pass). |
| 5 | Persistent DB session pinning & `:GLOBAL.*` / role carry-over across `NEW_FORM` / `CALL_FORM` / `OPEN_FORM` (`oracle-forms-server`) | **Done** (`feat/login-plan-w2-w3-defaults`) | Synced shared `driver`, `db_username`, and `db_connect_string` across `sync_in`/`sync_out`/`build_session` in `form_app.rs` (excluding `OPEN_FORM(..., SESSION)` and restoring on `NEW_FORM` startup failure; `db_session_username_connect_string_and_globals_carry_over_across_new_form`, `77/77` `oracle-forms-server` tests pass). |
| 6 | Default item `Height` / `ItemType` / `ItemsDisplay` when omitted in 12c XML (`oracle-forms-xml/src/reader.rs`) | **Done** (`feat/login-plan-w2-w3-defaults`) | Applied default `Height` (`20`) for canvas items without inheritance/property-class (plus `service.rs` post-inheritance fallback) and inferred `"Push Button"` for labeled items with `ParentName` (`omitted_height_and_push_button_type_with_parent_class_get_safe_defaults`, `13/13` `oracle-forms-xml` tests pass). |
| 7 | `FORMS_MDI_WINDOW` constant & `formsweb.cfg` `otherparams` wiring (`oracle-forms-runtime`, `oracle-forms-server`) | **Done** (`feat/login-plan-w2-w3-defaults`) | Added `FORMS_MDI_WINDOW` to `FORMS_CONSTANTS` (`builtins.rs`), `parse_formsweb_otherparams` / `formsweb_otherparams` (`oracle_preview.rs`), and `forms_config` / `OFW_APP_NAME` parameter merging in `start_session` (`routes.rs`; `89/89` runtime, `78/78` server tests pass). |
| 8 | WebUtil Phase 1 (unblock logon) → Phase 2 (functional equivalents, no permanent no-ops) (`oracle-forms-runtime`) | **Done** (`0f1beba`) | Added `crates/oracle-forms-runtime/src/webutil.rs` implementing `WEBUTIL_CLIENTINFO.*`, `CLIENT_WIN_API_ENVIRONMENT.GET_ENVIRONMENT_STRING` (allowlisted safe env lookup), `CLIENT_TEXT_IO.*` (virtual sandbox), `CLIENT_HOST` / `WEBUTIL_HOST.HOST` (`HostPolicy`), `WEBUTIL_BROWSER.*`, and `WEBUTIL_CORE.IS_WEBUTIL_LOADED` (`webutil_clientinfo_env_and_client_text_io_run_without_jacob`, `90/90` runtime tests pass). |
| 9 | `LOGON('', '')` → `ON-LOGON`, `form_app.rs` `LogonHandler`, local record member access, active-canvas auto-follow & `ConcealData` masking | **Done** (`8287e39` + `fix/ui-active-canvas-and-conceal-data`) | PR #60 fixed empty `LOGON` → `ON-LOGON`, `form_app.rs` `LogonHandler`, and local record member access (`process.handle`); `fix/ui-active-canvas-and-conceal-data` adds `activeCanvasName` (`cursorItem`/`cursorBlock` auto-follow) and `ConcealData` password masking (`41/41` UI, `14/14` XML, `79/79` server tests pass). |
| 10 | Unified Rust dependency resolver across `OFW_FORMS_PATH_EXTRA` / `OFW_WORK_DIR` (`oracle-forms-server`) | **Done** (`fix/ui-active-canvas-and-conceal-data`) | `extra_forms_dirs()` now includes `$OFW_WORK_DIR/source`, `resolve_library_in` / `resolve_all_libraries` resolve `.pld`/`.txt`/`.pll` recursively, `get_or_load_module` falls back to `.fmb`, and `find_parent_xml` searches `extra_forms_dirs()` (`resolve_all_libraries_handles_pld_txt_and_recursive_attachments`, `80/80` server tests pass). |
| 11 | MDI window & dialog layout parity + live `<ListItemElement>` dropdowns (`ui/`) | **Done** (`feat/mdi-dialog-layout-and-list-items`) | Centered modal/dialog windows over `FORMS_MDI_WINDOW` (`.canvas-viewport.has-modal-dialog` / `.oracle-window-shell.modal-dialog` in `ui/app.js` + `ui/styles.css`) and populated `<ListItemElement>` `<select>` options even when `runtimeLists` has an empty array or `itemType` is omitted (`ui/preview.js`, `43/43` UI tests pass). |
| 12 | Live dual-runtime parity verification (`H.2`–`H.4`) | **Next** | Side-by-side 14c FSAL vs Rust verification (logon, role handshake, app list, main module navigation, record queries). |
| 13 | Versioned library aliasing & tolerant subclass/item parity (`oracle-forms-server` / `oracle-forms-xml`) | **Done** (`feat/mdi-dialog-layout-and-list-items`) | `resolve_library_in` prefers `$OFW_WORK_DIR/build/stage` and `OFW_LIBRARY_ALIASES`, and `resolve_inheritance` clears unreferenced inherited `CanvasName` values on child forms while tolerating `QueryLength < MaximumLength` overrides in 12c XML (`81/81` server tests pass). |

---

## 7. Post-Parity Experiment: Standalone Native Desktop Runner (`crates/oracle-forms-desktop`)

Once Track 1 and Track 2 reach end-to-end parity in `oracle-forms-server`:
- **Goal:** Add a standalone native desktop binary crate (`crates/oracle-forms-desktop`, e.g., `egui`/`eframe` or native GUI shell) inside the `oracle-forms-workbench` Cargo workspace that embeds `oracle-forms-core`, `oracle-forms-xml`, `oracle-forms-binary`, `oracle-forms-db`, `oracle-forms-plsql`, and `oracle-forms-runtime` directly in-process — launching forms, executing PL/SQL, handling multi-form navigation (`NEW_FORM` / `CALL_FORM` / `OPEN_FORM`), and connecting directly to Oracle DB without an HTTP server, browser, WebLogic, or FSAL.
- **Separation:** All generic desktop UI and host wiring lives in `oracle-forms-workbench/crates/oracle-forms-desktop`; downstream project repositories keep only a launch playbook pointing `oracle-forms-desktop` at their local `OFW_FORMS_PATH_EXTRA` and database alias.
