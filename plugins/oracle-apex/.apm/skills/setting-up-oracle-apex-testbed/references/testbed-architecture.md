# APEX Testbed Architecture & Isolation

This skill manages an **isolated** Oracle APEX environment in Podman alongside (never inside) the existing Oracle Forms 14c testbed. Diagram: [podman-testbed.mmd](diagrams/podman-testbed.mmd).

## Topology Options

| Topology | Components | Fidelity to Forms DB | Documented Resource Floor | Notes |
|---|---|---|---|---|
| `db-free-ords-apex` (recommended — **required** if Forms uses `database/free:latest-lite`) | Isolated full Oracle Database Free (`latest`, **non-lite**) + ORDS + APEX | High (same grants, package APIs, VPD model as Forms) | ~6–8 GiB RAM, 2–4 CPUs, ~15–20 GiB disk | Zero impact on Forms DB; on 8 GiB Podman VMs, pause Forms while running APEX. ORDS installed before APEX for APEX 26.1+. |
| `adb-free` | Integrated Oracle Autonomous AI Database Free (APEX + ORDS bundled) | Lower (Autonomous-specific restrictions/privileges) | 4 CPUs, 8 GiB RAM (per Oracle README) | Fast single container; verify memory pressure on 16 GB Apple Silicon hosts. |
| `shared-db-isolated-schema` (**blocked on `database/free:latest-lite`**) | Existing `oracle23ai-lite` (from `setting-up-oracle-testbed`) + isolated APEX workspace | Maximum (same DB engine as Forms) | Lowest incremental RAM | **Verified failure (2026-12-21):** `database/free:latest-lite` omits `SYS.JSON_DATAGUIDE` from `CDB$ROOT` (64 invalid root objects), so APEX 26.2 (`apexins.sql` → `core_grants.sql`) fails with `ORA-65047`. Only viable on a full (non-lite) DB image. |

## Linkage to `setting-up-oracle-testbed`

When using `shared-db-isolated-schema`, delegate database container lifecycle and DB setup details to `setting-up-oracle-testbed` (`database-23ai.md`, `starting-the-stack.md`, `oracle-home-location.md`) and connection troubleshooting to `connecting-to-oracle-databases` (`connection-paths.md`, `database-versions.md`, `sqlplus.md`). Do not duplicate container setup or `.env` instructions here.

## Isolation Boundaries

| Resource | Existing Forms Testbed (Do Not Touch) | Isolated APEX Testbed (`apex-*`) |
|---|---|---|
| Network | `oracle-reference-stack_oracle-net`, `forms-test-net` | `apex-testbed-net` |
| Container prefix | `oracle-forms-14c` / `forms-server-14c`, `oracle23ai-lite` | `apex-db`, `apex-ords` (or `apex-adb-free`) |
| Loopback ports | `127.0.0.1:7001`, `127.0.0.1:1521`, `127.0.0.1:7070` | `127.0.0.1:1522` (DB), `127.0.0.1:8181` (ORDS/APEX) |
| Volumes | Existing Forms/DB volumes & `OFW_ORACLE_HOME` | `apex-db-data`, `apex-ords-config` |
| Env file | Repo `.env` (Forms) | Dedicated git-ignored `.env.apex` (or explicit path via `--env-file`) |
| Data | Live/seed Forms schemas | Synthetic fixtures and isolated parsing schema only |

## Security & Operational Rules

1. Bind all published development ports to `127.0.0.1` (loopback only).
2. Use a least-privilege APEX workspace and dedicated parsing schema; never run migrated apps as `SYS`, `SYSTEM`, or a DBA account.
3. Never print secrets, wallet contents, or full environment dumps in script output or logs.
4. Keep `setup_apex.py` idempotent: rerun must preserve persisted volume state and report existing resources cleanly.
5. `stop_apex_testbed.py` stops only `apex-*` containers and never deletes volumes unless an explicit manual cleanup is authorized by the owner.

## Platform Verification Status

| Platform | Status |
|---|---|
| macOS (Apple Silicon, Podman VM) | Primary target; **not yet verified** live |
| Linux (native Podman) | Supported design; **not yet verified** |
| Windows 11 (Ubuntu WSL2 + Podman) | Supported design; **not yet verified** |
