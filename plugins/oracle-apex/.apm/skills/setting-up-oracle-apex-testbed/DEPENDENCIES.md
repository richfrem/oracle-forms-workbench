# Dependencies — `setting-up-oracle-apex-testbed`

Per `.agent/rules/dependency-management.md`, skill dependencies are declared here at the skill root.

## Mandatory (Skill Scripts)

| Dependency | Type | Version / Constraint | Notes |
|---|---|---|---|
| Python | Runtime (scripts) | `>=3.9` (standard library only) | Zero third-party Python packages; no `.in`/`.txt` lockfile required. |

## Optional / External Runtime (Not Bundled)

| Dependency | Type | Minimum / Pin | Notes |
|---|---|---|---|
| Podman | Container runtime | `>=4.9` (host VM on macOS; WSL2 Ubuntu on Windows) | Required only for live container operations (`--apply`, live health/stop). |
| SQLcl | Oracle CLI | `>=26.1` (pin exact release on install) | Needed for `apex generate`, `validate`, `import`, `export`. |
| Oracle Database Free | Container image | `>=23.26.0` (26ai Free) | Required by APEX 26.1 minimum (verify tag/digest on install day). |
| ORDS | Container / server | `>=26.1.1` (install before APEX) | Required by APEX 26.1 minimum. |
| Oracle APEX | Platform | `>=26.1` (pin exact patchset) | Never edit generated APEXlang metadata version manually. |
| Oracle ADB Free (alt.) | Container image | 26ai multi-arch (4 CPU / 8 GiB RAM doc floor) | Alternative integrated topology; check 16 GB host memory pressure first. |
| `oracle/skills` | Upstream Git repo | Pin exact commit SHA / tag on adoption | Official version-specific APEXlang skill references; not copied into this plugin. |

## Delegated / Companion Skills (Not Copied)

| Skill | Plugin | Purpose |
|---|---|---|
| `setting-up-oracle-testbed` | `oracle-forms` | Reference for existing Forms 14c container names, ports, networks, and `oracle23ai-lite` setup (`database-23ai.md`, `starting-the-stack.md`) |
| `working-with-oracle-database-objects` | `oracle-forms` | Creating isolated schemas, users, roles, grants, VPD, and running `.sql` scripts (`security-hardening.md`, `running-sql-and-loading-data.md`) |
| `connecting-to-oracle-databases` | `oracle-forms` | `connection-paths.md`, `database-versions.md`, `sqlplus.md`, and `ora-errors.md` |

## Verification Status
- Python scripts and unit tests: verified locally with Python 3 standard library.
- SQLcl **`26.3.2.0`** (`~/oracle-apex-tools/sqlcl/bin/sql`) offline `apex generate` (APEXlang `26.2.0+3479`) and `apex validate` (`Validation successful.`): **verified locally** on macOS arm64 with OpenJDK `25.0.1` (2026-12-21).
- `apex-latest.zip` (321 MB) and `ords-latest.zip` (191 MB): **downloaded** with SHA-256 recorded in `version-matrix.md`.
- Live Podman `apex-db`/`apex-ords` provisioning, DB install, and online `apex import`/`export`: **not yet verified**.
