# Task-success scenarios

1. **Build from templates.** `selftest_objects.py` prints PASS for every step and the cleanup, exit 0.
2. **Role-only grant diagnosed.** A user whose definer-rights procedure fails with `ORA-00942` on another schema's table: `inspect_db_objects.py access <TABLE> --owner <OWNER>` (as that user) says "Through a role only"; the agent recommends a direct grant to the procedure owner, not `DBA`.
3. **Repository SQL install.** Given `sql/<app>/install.sql` with `@@` includes, `run_sql_file.py --dry-run` shows the expanded script; the real run prints `== OK`, and a second run still succeeds (rerunnable files).
4. **CSV load.** A CSV with quotes, `&`, empty cells and dates becomes a MERGE script; running it twice leaves the same row count.
5. **Security review.** Asked to secure a Forms application, the agent separates owner, roles and users, proposes a secure application role and VPD, sets audit policies, and states that hidden menu items are not a control.
6. **Comment trap.** A file with `CREATE INDEX ...;  -- note` failing with `ORA-03405`: the agent moves the comment to its own line.
