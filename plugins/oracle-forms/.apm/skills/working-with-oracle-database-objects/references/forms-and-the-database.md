# Oracle Forms and the database: where each fault comes from

| Symptom in Forms | Usual database cause | Check |
|---|---|---|
| `PL/SQL ERROR 201 ... must be declared` at compile | The compile account cannot see the object: no grant, grant only through a role used by a definer-rights unit, missing synonym, or wrong schema | `inspect_db_objects.py access <OBJ>` as the compile account |
| `FRM-40505: ORACLE error: unable to perform query` | Block's table/columns changed or not visible at run time | `describe <TABLE>`; `Display Error` (Help menu) shows the `ORA-` |
| `FRM-40508/40509: unable to INSERT/UPDATE record` | Constraint, trigger error, missing privilege | The `ORA-` text; `describe` lists constraints and triggers |
| `FRM-40501: unable to reserve record for update` | Row locked by another session, or a view block with no lockable key | `Key Mode`, `ON-LOCK`; [views.md](views.md) |
| `FRM-40654: Record has been updated by another user` | A database trigger changed the row after Forms read it | `DML Returning Value` = Yes; [triggers.md](triggers.md) |
| `ORA-04068: existing state of packages has been discarded` once after a deploy | A package with state was recompiled | [packages.md](packages.md) |
| `ORA-00942` / `ORA-01031` at run time | Missing object privilege or synonym for the logged-in user | `access <OBJ>` logged in as that user (`--user`) |
| After a refused API call the screen is empty and the next button fails (CSC: `CSC-BR-001: Case  is not available`) | `ROLLBACK` in a trigger or program unit: Forms runs it as `CLEAR_FORM`, which clears every block | Use `FORMS_DDL('ROLLBACK')` (and `FORMS_DDL('COMMIT')`) when the work was done by stored procedures, not by the form's blocks; see below |
| `FRM-40106: No navigable items in destination block`, then a requery shows old values | Code made every item of the block non-navigable (read-only state), then `GO_BLOCK` to clear or query it; `CLEAR_BLOCK`/`EXECUTE_QUERY` then act on the wrong block | Make one item navigable before `GO_BLOCK` (`SET_ITEM_PROPERTY(..., NAVIGABLE, PROPERTY_TRUE)`), and let the refresh set editability again |
| Form compiles locally, fails elsewhere | Local account has more privileges (the testbed `FORMS_USER` has `DBA`) | Compile as a minimal account |

## Client and server PL/SQL

Forms triggers, program units and attached `.pll` libraries run in the Forms runtime and send their SQL to the database with the **session's enabled roles**. Stored procedures called from Forms run on the server with **definer's rights** (no roles) unless declared `AUTHID CURRENT_USER`. Logic shared by many forms belongs in database packages (one place, one grant); logic that drives the screen (navigation, item properties, alerts) stays in Forms.

## Transactions when an API does the writes

When every change goes through a database package (CSC's `CSC_API`, definer's rights, no commits inside), the
form does not post its blocks; it calls the package, then commits or rolls back the session itself:

- `FORMS_DDL('COMMIT')` after a successful call; `FORMS_DDL('ROLLBACK')` in the handler of a refused one. A
  plain `COMMIT`/`ROLLBACK` in Forms PL/SQL becomes `COMMIT_FORM`/`CLEAR_FORM`: the first tries to post the
  blocks, the second empties the screen (verified with CSC, 2026-12-03).
- After either, requery the record (the API changed it and its version number), so the screen shows the database.

## Recompile after database changes

Changing a table, view or package spec that a form references leaves the `.fmx` stale; the runtime may raise `FRM-40734`/`ORA-04062` or wrong-column errors. Recompile the affected forms against the changed database (`compiling-and-running-oracle-forms`, `compile_form.py`), and recompile invalid database objects first (`inspect_db_objects.py invalid`, then `ALTER ... COMPILE` or `EXEC DBMS_UTILITY.COMPILE_SCHEMA(USER, FALSE)`).
