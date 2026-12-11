# Fallback tree: when a step fails

## Contents

- [By symptom](#by-symptom)
- [When to stop and ask](#when-to-stop-and-ask)

## By symptom

| Symptom | Do |
|---|---|
| `gate --stage build` fails | The rules are unsigned or changed since sign-off. Review and have the requestor sign again. Do not use `check` as the gate. |
| A containers or database check fails in preflight | Stop and tell the owner what is down; use `setting-up-oracle-testbed` for the steps they approve. Never start or stop containers. |
| `ORA-12154`, `ORA-12541`, `ORA-01017` | `connecting-to-oracle-databases`. |
| `ORA-01940` on `DROP USER` | An open session blocks it; the app's uninstall ends its sessions first. |
| `PLS-00201`, `ORA-00942`, `ORA-01031`, invalid objects | `working-with-oracle-database-objects` (`inspect_db_objects.py`). Roles do not count in definer-rights PL/SQL. |
| Form XML fails validation | `compiling-and-running-oracle-forms` (`validate_forms_xml.py`); fix the generator, not the XML by hand. |
| Compile fails | Check the build account, the dependency order and case sensitivity (`compiling-and-running-oracle-forms` references). |
| Component not showing | Jar in `forms/java` and listed in the app's `archive=` (`building-forms-java-components`). |
| A form test fails | Stop at the first surprise; read the test-mode trace; prove in SQL as the test user (`testing-oracle-forms-apps`). |
| `audit_run.py` fails | Read the first FAIL line. A stale step means the rules changed: re-run that step and the ones after it. A changed-evidence line means a file was edited after it was recorded: re-run the step. |
| A step cannot be run at all | `run_step.py not-verified` with the reason; it goes in the handover. |

## When to stop and ask

Any container start, stop or rebuild; a visible host run (FSAL takes over the screen); administrator passwords; a rule the
requestor has not confirmed; a conflict between sources; whether an ingested app may be committed to the public repository.
