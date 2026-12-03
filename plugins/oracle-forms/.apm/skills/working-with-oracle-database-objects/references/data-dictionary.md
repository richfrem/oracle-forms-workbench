# The data dictionary: where to look

`USER_*` = objects you own; `ALL_*` = objects you can access; `DBA_*` = everything (needs `SELECT_CATALOG_ROLE` or `SELECT ANY DICTIONARY`). `inspect_db_objects.py` wraps the common queries.

| Question | View(s) | Script |
|---|---|---|
| Which objects exist, valid or not | `ALL_OBJECTS` (`status`) | `objects`, `invalid` |
| Columns of a table or view | `ALL_TAB_COLUMNS` / `ALL_TAB_COLS` (`data_default` is `LONG`; `data_default_vc` in 23ai) | `describe` |
| Constraints and their columns | `ALL_CONSTRAINTS`, `ALL_CONS_COLUMNS` (`search_condition_vc` for checks) | `describe` |
| Indexes | `ALL_INDEXES`, `ALL_IND_COLUMNS`, `ALL_IND_EXPRESSIONS` | `describe` |
| PL/SQL source | `ALL_SOURCE` (by line) | `source` |
| View query | `ALL_VIEWS.TEXT` (`LONG`), `TEXT_VC` | `source` |
| Full DDL | `DBMS_METADATA.GET_DDL` | `ddl` |
| Compile errors | `ALL_ERRORS` | `invalid` |
| Dependencies | `ALL_DEPENDENCIES` | `deps` |
| Triggers | `ALL_TRIGGERS` (`trigger_body` is `LONG`) | `describe` |
| Sequences, identity | `ALL_SEQUENCES`, `ALL_TAB_IDENTITY_COLS` | `objects`, `describe` |
| Synonyms | `ALL_SYNONYMS` | `access` |
| My privileges and roles | `SESSION_PRIVS`, `SESSION_ROLES`, `USER_ROLE_PRIVS`, `USER_SYS_PRIVS`, `USER_TAB_PRIVS_RECD` | `privs` |
| Grants on an object | `ALL_TAB_PRIVS` (direct, PUBLIC), `ROLE_TAB_PRIVS` (through roles) | `access` |
| Comments | `ALL_TAB_COMMENTS`, `ALL_COL_COMMENTS` | - |
| Users, quotas | `ALL_USERS`, `USER_TS_QUOTAS`, `DBA_USERS` | `privs` |
| Database version, container | `V$VERSION`, `SYS_CONTEXT('USERENV','CON_NAME')` | `privs` |
| Find any column by name | `SELECT owner, table_name FROM all_tab_columns WHERE column_name = 'EMP_ID'` | - |

## LONG columns

Several dictionary columns are `LONG` (`ALL_VIEWS.TEXT`, `ALL_TAB_COLUMNS.DATA_DEFAULT`, `ALL_TRIGGERS.TRIGGER_BODY`). They cannot be used in expressions, `WHERE`, `||` or functions (`ORA-00932`), and SQL*Plus `SET MARKUP CSV ON` prints them without the closing quote (found 2026-12-02). Select them on their own with `SET LONG 2000000`, or use the `_VC` column where one exists.

## Names are stored in upper case

Unless created with double quotes, names are upper case in the dictionary: `WHERE table_name = 'EMP'`, not `'emp'`. A quoted mixed-case name (`"Emp"`) must be quoted everywhere afterwards; avoid them.
