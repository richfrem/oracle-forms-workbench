# Synonyms and name resolution

## How Oracle resolves `emp`

For an unqualified name, Oracle looks in order at: an object in the current schema, a **private synonym** in the current schema, then a **public synonym**. Qualified `app_owner.emp` skips synonyms. `ALTER SESSION SET CURRENT_SCHEMA = app_owner` changes where unqualified names resolve (not the privileges).

```sql
-- private, in the caller's schema (CREATE SYNONYM)
CREATE SYNONYM emp FOR app_owner.emp;
-- for everyone (CREATE PUBLIC SYNONYM; avoid name clashes)
CREATE PUBLIC SYNONYM emp FOR app_owner.emp;
DROP SYNONYM emp;
SELECT owner, synonym_name, table_owner, table_name, db_link FROM all_synonyms WHERE synonym_name = 'EMP';
```

A synonym grants nothing: the user still needs the object privilege (`ORA-00942` otherwise, which looks the same as "missing"). A synonym whose target was dropped is left dangling (`ORA-00980`).

## Forms notes

- Forms modules usually name tables and packages unqualified, so they compile and run only where synonyms (or `CURRENT_SCHEMA` set in `ON-LOGON`) resolve them. Compiling against a different database needs the same synonyms there.
- `inspect_db_objects.py access EMP` without `--owner` follows the user's private synonym first, then the public one, and reports which owner it found.
