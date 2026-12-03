# 12: Form Previewer: Launch Any Compiled Form as the Signed-In User

> **Done for Forms 14c (archived 2026-12-03):** steps P0-P5 delivered as `build_form_previewer.py` in compiling-and-running-oracle-forms (PR #69). P6 (the native Rust control) is cancelled with the Rust workbench track.

> **Status:** Proposed. Nothing here is implemented or verified unless it says so.
> **Revised:** 2026-11-28. The earlier version also specified user switching and role impersonation; section 2 says why
> that is out. The file name is kept so existing links work.

## 1. Purpose

After logging on through an application's normal entry form, a developer or tester picks any compiled form from a list and
opens it, with the identity, roles and session state they already have, without finding the menu path that leads to it. The
reference engine is Oracle Forms 14c. The native Rust workbench gets the same function later.

## 2. Scope decision: no impersonation

| Out | Why |
|---|---|
| Choosing another user, proxy authentication | Roles are often enabled by a logon handshake tied to the user; a swapped identity would not have them |
| Choosing roles, `SET ROLE`, role-switch hooks | `SET ROLE` replaces the enabled set and can need passwords or keys; results would not match any real user |
| Sign-in and sign-out inside the previewer | The application's entry form does this. To test as someone else, close the session and log on as them |
| Arbitrary SQL or a typed file path | The form name must come from the catalog |

The previewer never changes identity, roles or application context. It shows what the **current** session gives.

**What a preview proves:** the form opens, how it looks, and what data the database lets this user see.
**What it does not prove:** that the user can reach the form. Where access is enforced by hiding menus and buttons, opening a
form directly bypasses that control. Every preview must say so.

## 3. Design for Forms 14c

```text
any form  ->  menu item "Preview a form..."  ->  picker form (CALL_FORM, modal)
                                                    | user picks form, mode, parameters
                                                    v
              picker writes its choice to :GLOBAL.OFW_PV_* and exits
                                                    |
any form  <-  menu code reads the choice  ---------+
     `--> OPEN_FORM / CALL_FORM / NEW_FORM  target form
```

**The picker returns a choice; the menu code launches.** The target is then opened by the form the user was in, as normal
navigation is. Launching from inside the modal picker would leave the target behind a modal form.

### 3.1 Pieces

| Piece | What it is |
|---|---|
| `ofw_form_previewer.fmb` | Small modal form. No database blocks, no inheritance, no attached libraries |
| Menu item | One item in the application's shared menu module, in a menu that is visible in every form |
| Catalog file | Text file generated from the compiled-forms folder |
| Preset file (optional) | Saved parameter values per form, kept outside the repository |

### 3.2 Menu item

Menus are loaded by name at run time, so one changed `.mmx` should reach every form that names that menu, without recompiling
the forms. *To verify on 14c first; the design depends on it.*

```sql
DECLARE
  l_form VARCHAR2(64);
  l_mode VARCHAR2(20);
  l_list PARAMLIST;
BEGIN
  IF GET_APPLICATION_PROPERTY(CALLING_FORM) IS NOT NULL THEN
    MESSAGE('Close this dialog first, then preview a form.');
    RAISE FORM_TRIGGER_FAILURE;
  END IF;
  COPY('', 'GLOBAL.OFW_PV_FORM');
  CALL_FORM('ofw_form_previewer', NO_HIDE, NO_REPLACE);
  l_form := NAME_IN('GLOBAL.OFW_PV_FORM');
  IF l_form IS NULL THEN RETURN; END IF;                    -- cancelled
  l_mode := NAME_IN('GLOBAL.OFW_PV_MODE');
  l_list := GET_PARAMETER_LIST('OFW_PV_LIST');              -- built by the menu code from GLOBAL.OFW_PV_P1..Pn
  ...
END;
```

Menu code cannot use `:GLOBAL` directly, so it uses `NAME_IN` and `COPY`. Parameter lists are built by the menu code, in the
form that launches. Menu code should call the application's own open-form routine where it has one, so bookkeeping (open-form
stacks, window titles) stays correct.

### 3.3 Launch modes

| Mode | Use for | Built-in |
|---|---|---|
| Open, new session | Default when the application normally does this | `OPEN_FORM(form, ACTIVATE, SESSION, list)` |
| Open, same session | Sharing the current transaction | `OPEN_FORM(form, ACTIVATE, NO_SESSION, list)` |
| Call | Dialogs and forms that check for a caller | `CALL_FORM(form, NO_HIDE, NO_REPLACE, NO_QUERY_ONLY, list)` |
| Call, query only | Looking without accidental saves | `CALL_FORM(form, NO_HIDE, NO_REPLACE, QUERY_ONLY, list)` |
| Replace | Main-menu forms | `NEW_FORM(form, TO_SAVEPOINT, NO_QUERY_ONLY, list)` |

The catalog suggests a mode per form; the user can change it. `QUERY_ONLY` limits block operations; SQL in triggers and
packages can still write.

### 3.4 Picker

- Search by module name or title; filter by application; sort.
- Shows title, suggested mode, parameters, and whether the form reads `:GLOBAL` values.
- Parameter grid: name, type, default, value. Load and save a preset.
- A banner: "Opened outside the normal access path. Shows what your database roles allow, not what you can reach."
- Buttons: **Open**, **Cancel**. The choice is recorded on screen (time, form, mode, parameter names), never values.

### 3.5 Catalog

Forms cannot list a server folder without `HOST`, so a script generates a delimited text file that the picker reads with
`TEXT_IO` on the application server. No database objects are needed.

| Column | From |
|---|---|
| module, title | Compiled file name; form XML |
| application, group | Name prefix map (configuration) |
| suggested mode | Form property class, or how existing code opens the form |
| parameters | `ModuleParameter` names, types, defaults, limited to those the form's code reads |
| needs globals | `:GLOBAL` names the form reads |
| menu module | So forms that cannot show the menu item are marked |

Only modules with a compiled file are listed. Regenerate after each build. The script is generic
(`plugins/oracle-forms/.apm/skills/compiling-and-running-oracle-forms/scripts/build_form_catalog.py`, to write) and its output
goes to the app folder, never into this repository.

## 4. Keep it out of the normal build

Run it as a **separate application configuration** so the baseline is untouched and removal is deleting a folder:

- `<OFW_ORACLE_HOME>/forms_apps/<app>_preview/` holds only the picker `.fmx`, the changed menu `.mmx` and the catalog.
- A `[<app>_preview]` section in `formsweb.cfg` and its own env file put that folder **first** on `FORMS_PATH`, ahead of
  `forms_apps/<app>/`.
- The normal `[<app>]` configuration keeps its original menu.

## 5. Guardrails

- Development and test only. The menu code and the picker both check the connect string against an allowlist
  and refuse otherwise. A missing check or value means refuse.
- Never deployed to production or included in a release build. A build check fails if the picker module is in a release folder.
- The form name must be in the catalog: plain name, letters, digits and underscore.
- No passwords, role names with passwords, keys or connection strings in the picker, catalog, presets or logs.
- Writes are real. The default mode follows the application, and the banner says that saving changes data.
- Presets can hold record identifiers; keep them in the work folder with test data only.

## 6. Native Rust workbench

After 14c works: a **Launch form** control in a live session that lists catalog forms and sends the choice to the session.
The server already loads forms by name for `OPEN_FORM`, `CALL_FORM` and `NEW_FORM`; it needs one new session event that queues
the same navigation with parameters, on the current connection. Not required for the 14c previewer.

## 7. Lessons from earlier 14c work that apply

1. Keep compiled files per application under `forms_apps/<app>/`, not in the product folder.
2. Missing helper forms, menus or images show up as blank dialogs or `FRM-47109` in the target, not in the previewer.
3. On Linux, module names are case-sensitive: the catalog holds the exact file name.
4. XML to binary can drop overridden code in inheriting modules. Give the picker no inheritance, and compare the rebuilt menu
   with the original (convert back and diff) before using it.
5. Never replace Oracle's own client JARs.

## 8. Steps and acceptance

| Step | Work | Accept when |
|---|---|---|
| P0 | Spike: copy a menu, add one item that shows a message, run it in a preview configuration | The item appears in unchanged forms, with no form recompiled |
| P1 | Catalog script | Lists exactly the compiled modules; parameters match a hand-checked sample of ten |
| P2 | Picker form in `samples/`, with a synthetic catalog | Validates against the Forms 14c schema, compiles, returns a choice and a cancel |
| P3 | Menu code with launch modes and guardrails | Each mode opens and returns; refused on a connection that is not allowed |
| P4 | Parameters and presets | Values reach `:PARAMETER.*`; a missing required parameter is reported before launch |
| P5 | Sweep: open every catalog form once with no parameters and record the outcome | A table of opened, needs parameters, error; no unexplained failures |
| P6 | Rust control | Same catalog and choice work in a live native session |

Not a goal: making every form usable without its normal context. A form that needs parameters or globals may open empty or
report an error. The sweep records that; it is a finding, not a previewer defect.

## 9. Open questions

- Does a menu change reach compiled forms without a recompile (P0)?
- Does opening a form from a menu item in a form that was itself started with `CALL_FORM` behave well? Until tested, refuse.
- In new-session mode, are the roles a form needs enabled in the second session by the form itself?

Project-specific details (menu module, form counts, context globals, accounts) belong in the project's own repository; see
[cross-project isolation](../../../.agent/rules/cross-project-isolation.md). Related:
[11: Dual-runtime parity and session harness](../cancelled/11-DUAL-RUNTIME-DEV-PARITY-AND-SESSION-HARNESS.md).
