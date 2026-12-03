# Driving and testing a running form (FSAL) without screenshots

How an agent operates a form in the Forms Standalone Launcher, sees what happened, and proves the result, on macOS. Found while testing the FEL example app (2026-12-03). The whole flow below ran without a screenshot: a clerk created, saved, corrected and submitted a request; a supervisor found it through a menu and approved it.

## Contents

- [The method: find, act, see, prove](#the-method-find-act-see-prove)
- [Options compared](#options-compared)
- [Find: the accessibility tree](#find-the-accessibility-tree)
- [Act: java.awt.Robot](#act-javaawtrobot)
- [See: a trace test mode in the form](#see-a-trace-test-mode-in-the-form)
- [Prove: the database](#prove-the-database)
- [Pitfalls found the hard way](#pitfalls-found-the-hard-way)
- [Windows and other tools](#windows-and-other-tools)

## The method: find, act, see, prove

| Step | Tool | Gives |
|---|---|---|
| Find | macOS accessibility through System Events (`osascript`) | Every Forms item by prompt, hint or label, with screen position and size |
| Act | `java.awt.Robot` (`scripts/fsal_robot.java`) | Real clicks and keystrokes |
| See | A trace file the form writes in test mode | Form starts, status-line messages, errors |
| Prove | SQL as the test user | The rows the action created or changed |

`scripts/drive_fsal_ui.py` combines the first three: it finds the element, clicks its centre with Robot, prints the new trace lines and stops at an unexpected error.

```bash
S=plugins/oracle-forms/.apm/skills/testing-oracle-forms-apps/scripts
T=$OFW_WORK_DIR/fel/ui-trace.log
python3 $S/drive_fsal_ui.py list                                   # what is on screen
python3 $S/drive_fsal_ui.py --trace $T click AXButton "New request"
python3 $S/drive_fsal_ui.py --trace $T fill "Why the equipment is needed" "Culvert survey"
python3 $S/drive_fsal_ui.py --trace $T fill "Quantity" 2 1            # row 1 of a multi-record block
python3 $S/drive_fsal_ui.py --trace $T click AXButton "Save draft"
python3 $S/drive_fsal_ui.py --trace $T seq click:112:77 wait:600 key:down key:enter   # a menu
```

Needs: Accessibility permission for the terminal (System Settings > Privacy & Security > Accessibility) and a JDK on `PATH`. Screen Recording is not needed. Grant it only if you also want screenshots (`screencapture` fails with "could not create image from display" without it).

## Options compared

| Approach | Works on macOS | Limits |
|---|---|---|
| System Events: find elements | Yes | No field values, no press action on Forms items |
| System Events: `click at {x,y}` | **No effect on Forms items** (the click reached nothing) | Use Robot |
| `java.awt.Robot` input | Yes, with Accessibility permission | Must not take focus (below) |
| `java.awt.Robot` screen capture | Only with Screen Recording permission | Same permission as `screencapture`; no way around it |
| Trace test mode | Yes | Shows what the form reports, not pixels |
| Screenshots from the user | Always | Slow; use for look and layout, not for every step |

## Find: the accessibility tree

FSAL's Java client publishes a real accessibility tree on macOS. What `drive_fsal_ui.py list` showed for FEL:

- Buttons by label: `AXButton | New request | 1235 | 244 | 144 | 34` (role, description, x, y, width, height in screen points).
- Text items by **hint** when they have one, otherwise by **prompt**: `AXTextField | Why the equipment is needed (up to 200 characters) Required`. Forms appends ` Required` to required items, so match on the start.
- A multi-record block gives one element per visible row, top to bottom: pick the row by index.
- Poplists are `AXComboBox` with `AXRow` children; display items are `AXTextField` with the description `text field` when they have no prompt.
- The calling form's items stay in the tree after `CALL_FORM` but report position 0,0: ignore them.
- The Forms menu bar is one `AXMenuBar` element (0,62 1303x30 in a maximized 1440-point window); its menus and popup items are **not** in the tree. Click the menu title by position and choose items with the keyboard.
- Values are not exposed (`value` is empty), and Forms buttons have no actions. Read results from the trace or the database.

Speed: asking each element for its properties takes over 20 s on a 12-row grid. Ask each container for all its children's properties at once (`role of every UI element of e`), about 3 s. A plain list variable does not work for that (`Can't get role of {...}`); use the object specifier.

Give items prompts and hints that say what they are. They are the agent's locators, as they are a screen reader's.

## Act: java.awt.Robot

`fsal_robot.java` runs as a source file (`java -Dapple.awt.UIElement=true fsal_robot.java click X Y`), with commands `click`, `dclick`, `key`, `type`, `filltext` and `seq`. Robot takes macOS screen points, the same units System Events reports.

- **`-Dapple.awt.UIElement=true` is required.** Without it the Robot JVM becomes the active app: its clicks still land (they go to the window under the pointer), but its keystrokes go to itself. The first symptom was "Field must be entered" on a field that had just been "typed".
- **Replacing text:** Forms text items ignore Cmd+A, so typing appended to the old value. `filltext` clicks, presses End, then Shift+Home, and types over the selection.
- **Menus and dialogs need one run (`seq`).** Activating FSAL before each step closes an open popup menu, and the "menu" keys then go to the form: in testing they changed a field and ran another menu item. `seq click:40:77 wait:600 key:down key:down key:down key:down key:enter` chose Requests > Exit. Down presses count disabled items in some menus and skip them in others; choose a count that reaches the item either way, and confirm with the trace.

## See: a trace test mode in the form

The form writes one line per form start, status message and error, only when a test asks for it. In FEL (`examples/fel/forms/fel_common.pld`):

1. The first form has a module parameter `UI_TRACE` (default `N`) and copies it to a global in `WHEN-NEW-FORM-INSTANCE`, so forms it calls inherit it.
2. The library's `trace` procedure writes only when the global is `Y`, using `TEXT_IO`, to the work folder; the routines that show messages and start forms call it. Any failure is ignored.
3. Launch with the parameter: `launch_fsal.py fel_search.fmx --param otherparams=UI_TRACE=Y`.

```
05:41:50 FEL_CLERK_A FEL_REQUEST REQ.PURPOSE | SUCCESS: Draft saved.
05:43:01 FEL_SUP_A FEL_SEARCH RESULTS.REQUEST_ID | INFO: 3 request(s) found.
```

Facts behind it:

- **Form parameters must be passed through `otherparams`.** A plain `--param UI_TRACE=Y` puts `UI_TRACE=Y` on the servlet URL, which the servlet ignores. `otherparams=UI_TRACE=Y` on the URL replaces the section's `otherparams` and reaches the form. (The default section's `otherparams` only passes debugging switches, which are empty unless set.)
- `TEXT_IO` runs in the Forms runtime (the container), so the path is a container path (`/oracle_home_14c/ofw-work/...`), read on the host as `<OFW_WORK_DIR>/...`. Times are the container's (UTC).
- Keep it off by default. Normal runs write nothing.

## Prove: the database

Query as the test user, since row-level security may hide the rows from other accounts:

```bash
python3 plugins/oracle-forms/.apm/skills/working-with-oracle-database-objects/scripts/run_sql_file.py \
  --user fel_clerk_a --password-env FEL_TEST_PASSWORD check.sql
```

The administrator-like `DB_USER` saw "no rows selected" for a row the clerk had just created: the VPD policy filters by session user.

## Pitfalls found the hard way

- **Check after every step, stop at the first surprise.** Blind keystrokes edited a field, and the exit dialog's default button (Yes) then saved it. `drive_fsal_ui.py` stops when the trace shows an error; pass `--expect-error` for negative tests.
- **Exit with unsaved changes asks "Do you want to save the changes you have made?"; Enter means Yes.**
- **A modal dialog blocks accessibility calls.** A call that hangs usually means a dialog is open. The driver times out and says so; check with `osascript -e 'tell application "System Events" to get name of every window of process "java"'`.
- **Down past the last row of a query-only block** raises FRM-40602 ("Cannot insert into or update data in a view").
- **A typed capital can lose its Shift** right after the Shift+Home selection (`fill` typed "uI scenario" for "UI scenario"; a case-sensitive search then found nothing). `fsal_robot.java` now waits 150 ms before typing and holds Shift 40 ms per character. When a search finds nothing or a saved value differs, read the value back with SQL before suspecting the form.
- **Data-changing scenarios use up seed data** (closing case 1005 cannot happen twice): reinstall the example (`install.sh`) before a full run, or create the record inside the scenario.
- **One FSAL at a time** (see "Running FSAL" in the compiling-and-running-oracle-forms skill's colours-fonts-and-window-size.md).

## Windows and other tools

Not verified here. On Windows, Java applications expose accessibility through the Java Access Bridge (switched on in the JRE's `accessibility.properties`), which tools such as SikuliX, AutoIt or WinAppDriver can use; `java.awt.Robot` works without special permissions. Oracle Application Testing Suite (OATS) records Forms with Forms-specific commands but is a separate commercial product. Selenium does not apply: Forms draws its own Java components, not HTML.
