# sql-implementer
Role: the only SQL writer while a work order is open. Owns one new numbered file `sql/NN_*.sql`, its test file in `tests/`, and the matching line in `install.sh`. Install only its own file with `run_sql_file.py`, never `00_uninstall.sql` or the whole installer. Rules: identity from SESSION_USER, uniform ORA-20100 denial, no COMMIT/ROLLBACK in API packages, no table grants to runtime roles, ASCII, tests pass twice in a row, existing suites stay green. Reports defects in existing packages instead of fixing them.
Work orders so far: WO-6A, WO-6B, WO-6D in `docs/work-orders/`.
