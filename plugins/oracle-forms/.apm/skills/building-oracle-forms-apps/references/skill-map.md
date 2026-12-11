# Skill map: which skill owns which part of an app build

Each skill keeps its own how-to. This skill calls them by name and never copies their scripts or steps.
`scripts/check_skill_map.py` checks that every skill named here exists, that every skill in the plugin is either
mapped or listed under "Not used", and that no script is duplicated across skills.

## Contents

- [Used by this process](#used-by-this-process)
- [From other repositories](#from-other-repositories)
- [Not used by this process](#not-used-by-this-process)

## Used by this process

| Stage | Skill | Owns |
|---|---|---|
| Preflight | `setting-up-oracle-testbed` | The Forms 14c and 23ai containers, health checks, starting the stack (never done by this skill) |
| Preflight | `connecting-to-oracle-databases` | tnsnames, Instant Client, SQL*Plus logins, ORA-12xxx errors |
| Rules, acceptance, tests | `testing-oracle-forms-apps` | `manage_rules.py` (catalogue, review, sign-off, `gate`), `run_scenario.py`, reports, test accounts |
| Database | `working-with-oracle-database-objects` | Tables, packages, users, roles, grants, CSV loading, `run_sql_file.py`, `inspect_db_objects.py` |
| Components | `building-forms-java-components` | Component factory, build, deploy to `forms/java` and `formsweb.cfg` |
| Forms | `converting-oracle-artifacts` | `.fmb`/`.mmb`/`.olb`/`.pll` and XML conversions |
| Forms | `compiling-and-running-oracle-forms` | Validate XML, `frmcmp_batch` compile, FSAL launch |

## From other repositories

Installed globally; the preflight checks they are present.

| Used for | Skill |
|---|---|
| Graph validation and run state | `orchestrating-agent-work` |
| Audits of this skill | `authoring-skills`, `authoring-plugins` |
| Optional external reviews | `cli-agent` |

## Not used by this process

| Skill | Why |
|---|---|
| `testing-forms-parity` | Compares the Rust workbench with 14c; the Rust track is closed |
| `comparing-forms-features` | Feature comparison reports, not part of building an app |
