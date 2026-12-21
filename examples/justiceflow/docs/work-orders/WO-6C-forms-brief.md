# WO-6C - Wave 6 Forms workspaces (shared brief)

Lead: Claude Code. Implementation: forms agents. Each agent owns the listed `forms/w6_<name>.py` modules only.

## Objective
Build the Wave 6 workspaces as real, usable Oracle Forms screens that call the signed JF_API packages and the new `JF_WORKSPACE_API` (see `WO-6A-workspace-api.md`, exact signatures; `WO-6B` adds `JF_CASEWORK_API` for Police and Crown later). Not diagnostic screens: no typed internal IDs, no raw action codes, no idempotency-key fields.

## Inputs to read first
`forms/generate_wave5_forms.py` (helpers `make_shell`, `card_rect`, `static_text`, `text_item`, `display_item`, `push_button`, `bean_item`, `program_unit`, `trigger`, `finish_shell`; study `build_case_form` for stacked canvases and tab buttons, `build_queue_form` for a paged list), `forms/w6_common.py` (list_panel, pager, fill_unit, add_save_discard, field_row), `forms/jf_common.pld` (shell: `start_shell(title, SCREEN_CODE)`, `set_status`, `set_dirty`, `safe_error_message`, `route_nav_code`), `docs/UI_WIREFRAMES.md`, `docs/LIFECYCLES.md`, `docs/SECURITY_MATRIX.md`, `rules/justiceflow-rules.json` (read only), the package specs in `sql/07..08` and the work orders, `components/*/FORMS-USAGE.md`.

## Module contract
`forms/w6_<name>.py` exposes `FORM_FILE = "jf_<name>_fmb.xml"` and `build(theme_vas) -> ET.Element` (a `<Module>`). Screen codes for `start_shell`: REGISTRY_FILE (jf_registry), SCHEDULER (jf_calendar), HEARING_OUTCOME (jf_hearing), DOCUMENTS (jf_documents), RECORDS_HOLDS (jf_records), ACCESS_ADMIN (jf_access_admin), AUDIT_LOG (jf_audit), REPORTS (jf_reports). Form names are `JF_REGISTRY`, `JF_CALENDAR`, ... in upper case. `make_shell(..., nav_index=0)`: that argument is no longer used.

## Rules for every screen
1. Non-database blocks only (`DatabaseBlock="false"`); lists are filled from package OUT arrays (`fill_unit`); no `SELECT` in forms; no `COMMIT`/`ROLLBACK` except `FORMS_DDL('COMMIT'|'ROLLBACK')` inside `do_save`/`do_discard` (plain ROLLBACK clears the form). Mutations call the API, set `jf_common.set_dirty('Y')` and tell the user the change is not saved until Save is pressed (or save immediately after a successful mutation where the workflow is single-step; choose one consistently per form and say which in the form docstring).
2. Identity, role and scope are never taken from the screen. Hiding or disabling a button is usability only: every action must still be attempted through the API (it will refuse), and the refusal is shown as a plain sentence via `jf_common.safe_error_message` (look at what it maps).
3. The user picks things from lists (select a row, use a poplist), never types an internal ID. Idempotency keys are generated in code (for example `'REG-' || receipt_id || '-' || version`). Version numbers come from the selected row.
4. Business labels, no codes. Poplists show readable text and keep the code as the value (use `List Item` items with elements; check `forms-14c.xsd` for the element name). Status values shown to the user are title-case words (map them in PL/SQL).
5. Layout: window 1400x680, rail 200 px, main area x 224..1376. Compact scale (headings 11-13 pt via size 1100-1300, body default), consistent 16 px card padding, aligned rows, label above field, selected row highlighted (`list_panel` does that), read-only fields use display items (visually distinct), buttons right-aligned in an action row; at most one primary button per card. Empty, denied and conflict states have text ("No referrals waiting", "You do not have access to this workspace", "Another user changed this record, refresh and try again"). Do not repeat the role or context in several places; the header already shows it. No oversized KPI typography.
6. Pure ASCII everywhere (no smart quotes, em dashes). Bare `&` in a button label becomes a mnemonic: avoid it.
7. `WHEN-NEW-FORM-INSTANCE`: `DEFAULT_VALUE(NVL(:PARAMETER.UI_TRACE,'N'),'GLOBAL.JF_UI_TRACE'); GO_BLOCK('<first block>'); jf_common.start_shell('<Title>', '<CODE>');` then load the first list. Remember focus must leave `CTL.BTN_PRIMARY` before colours are applied (ISS-021).
8. If the user's role cannot use the workspace the first API call raises ORA-20100; the form must then show "Restricted" in the status pill and an explanatory line, not an empty broken screen.
9. Dirty-state: navigation is already guarded by `jf_common` (GLOBAL.JF_DIRTY).
10. Trace lines for key actions with `jf_common.trace_line` (action name and ids, never free text or secrets).

## Validation you can run without touching the database or containers
`python3 forms/generate_wave6_forms.py --theme "$OFW_WORK_DIR/justiceflow/theme/bcds_theme_olb.xml" --out <scratch dir> --only w6_<name>` then
`python3 plugins/oracle-forms/.apm/skills/building-oracle-forms-apps/scripts/lint_forms.py <scratch>/jf_<name>_fmb.xml` and
`python3 plugins/oracle-forms/.apm/skills/compiling-and-running-oracle-forms/scripts/validate_forms_xml.py <scratch>/jf_<name>_fmb.xml`.
Use `$OFW_WORK_DIR/justiceflow/scratch-<agent>/` as the scratch dir (never inside the repo, never `src/` or `build/`). You must NOT compile with frmcmp, start or stop containers, run SQL, edit `jf_common.pld`, `generate_wave5_forms.py`, `w6_common.py` or any file you do not own (report a needed change instead).

## Evidence in your reply
For each module: the screens and lists it has, every API procedure it calls with the parameter list you used (checked against the package spec text), lint and XSD results, any signature mismatch or API gap you found, and anything you could not verify. Do not claim runtime behaviour: nothing runs until the lead compiles it.
