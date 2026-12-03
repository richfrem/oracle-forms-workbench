# Reading an existing schema: finding the rules in it

For a schema you did not write (a legacy application behind Forms), read the database the way a reviewer would. Work read-only (`inspect_db_objects.py`), and keep another project's code and findings in that project, never in this repository.

## Where business rules hide

| In the database | Usually means |
|---|---|
| `CHECK`, `NOT NULL`, `UNIQUE` constraints | Validation and uniqueness rules |
| Foreign keys and their `ON DELETE` | Relationships and what may be deleted |
| `IF ... THEN RAISE_APPLICATION_ERROR(-20xxx, '...')` in packages and triggers | Validation rules, with the user-facing message |
| `UPDATE ... SET status = '...'` | Workflow state transitions |
| Calls such as `has_role(...)`, checks of `USER` / `SYS_CONTEXT` | Security rules (check they are enforced, not just displayed) |
| Calculations assigned to columns | Derivation rules |
| Audit triggers writing to `*_LOG`/`*_HIST` tables | Audit requirements (which columns are tracked) |
| View `WHERE` clauses, VPD policy functions | Data visibility rules |

## Order of reading

1. `objects` and `invalid`: what exists and what is broken.
2. Tables: `describe` each core table (constraints are the cheapest rules to read).
3. Package specs (`source <PKG>` prints spec then body): the API the forms call.
4. Bodies and triggers: the rules above.
5. `deps <OBJECT>` in both directions, and `access <OBJECT>` as the application account: who can do what.
6. Compare with the forms (their triggers duplicate or contradict database rules surprisingly often).

## For large legacy schemas

When the code arrives as exported SQL dumps across hundreds of objects, use the analysis skills if they are installed: `mapping-code-inventory` (split dumps into one file per object and inventory them), `extracting-business-knowledge` (register rules and workflows), `analyzing-roles-and-access` (roles, menus and reachability), `tracing-relationships` (dependencies). This skill covers the live database and writing new objects.
