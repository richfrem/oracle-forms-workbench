# SQL templates

Copy a template, replace the `<PLACEHOLDERS>`, save it as a `.sql` file, then run it with `scripts/run_sql_file.py`. Every template is rerunnable where Oracle allows it (`CREATE OR REPLACE`, or a guard block for tables and sequences), ends each PL/SQL unit with `/`, and contains no password. Comments never follow a `;` on the same line (SQL*Plus would join the next statement: `ORA-03405`). Names in angle brackets are placeholders; keep them upper case without quotes.

| File | Creates |
|---|---|
| `table.sql` | Table with named primary key, unique, check and foreign key constraints, FK index, comments |
| `view.sql` | View with check option; read-only variant |
| `index.sql` | B-tree, composite, function-based indexes |
| `sequence.sql` | Sequence (and the identity-column alternative) |
| `procedure.sql`, `function.sql` | Stored procedure and function with `%TYPE`, error handling |
| `package.sql` | Package spec and body |
| `trigger.sql` | Row trigger and INSTEAD OF trigger |
| `schema_owner_and_roles.sql` | Owner schema, read/edit roles, user account, grants, synonyms (run as an administrator) |
| `security_hardening.sql` | Password profile, secure application role, row-level security policy, audit policy |
| `data_load.sql` | Insert, MERGE (upsert) and loading from a staged table |
