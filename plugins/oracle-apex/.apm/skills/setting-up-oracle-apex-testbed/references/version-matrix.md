# APEX Testbed Version Matrix

Research snapshot: December 2026. These are documented **minimums** from Oracle's APEX 26.1 installation documentation — not a claim of the latest available release. Verify exact image tags, digests, licensing, and system requirements on implementation day before pulling images.

## Minimum Version Floors

| Component | Documented Minimum | Pinning Rule |
|---|---|---|
| Oracle Database Free | `23.26.0` (26ai Free) | Pin exact container image tag and `@sha256:...` digest |
| ORDS | `26.1.1` | Install/configure **before** APEX for new self-managed installations |
| Oracle APEX | `26.1` | Pin exact release/patchset; match SQLcl offline metadata version |
| SQLcl | `26.1` | Required for `apex generate`, `validate`, `import`, `export` |
| `oracle/skills` | Matching APEX release | Pin exact commit SHA or release tag; do not track floating `main` |

## Compatibility & Drift Rules

1. **Never edit generated APEXlang metadata versions manually.** Regenerate or upgrade through SQLcl when upgrading APEX.
2. **Match offline validation metadata.** `apex validate -input ./app` offline validation requires metadata matching the target APEX version.
3. **Avoid the desupported Forms Migration Workshop.** Desupported in APEX 21.1; do not install old APEX releases to recover it.
4. **Record exact resolved versions** (DB banner, ORDS version, APEX version, SQLcl version, image digest) in the testbed checkpoint after Wave A1/A2 provisioning.

## Verified Downloads & Offline CLI Check (2026-12-21, macOS arm64)

Downloaded outside the repo to `~/oracle-apex-tools/downloads/` (no Oracle login required):

| Artifact | Size | SHA-256 | Verified Version / Status |
|---|---|---|---|
| `sqlcl-latest.zip` | 118 MB | `3b808a192e86b1bba07c9d80c7378c555c6150f72cfe65a7ec3403a873e5bf69` | **SQLcl `26.3.2.0`** (Build `26.3.2.330.1443`), OpenJDK `25.0.1` — **offline `apex generate` (`26.2.0+3479`) and `apex validate` PASS** |
| `apex-latest.zip` | 321 MB | `50e27e5451435aa79205acbcd22ee44353d36d96768634695eb01b93fa02d782` | **APEX `26.2`** (`APEX_260200`) — prerequisite check passed on `23.26.3.0.0`, **install blocked on `database/free:latest-lite` (`ORA-65047`)** |
| `ords-latest.zip` | 191 MB | `f111ff0351b22d583361f852b76553b088d04bcd4bf22227584478e371ac49c1` | **ORDS `26.3.2.r3291616`** unpacked; live setup **not yet verified** |

## Verified Compatibility Blocker (2026-12-21)

- **`container-registry.oracle.com/database/free:latest-lite` (`23.26.3.0.0`) cannot install APEX 26.2 (`APEX_260200`).**
  - Symptom: `@apexins.sql SYSAUX SYSAUX TEMP /i/` passes prerequisites, creates `APEX_260200`, `FLOWS_FILES`, `APEX_PUBLIC_USER`, and `APEX_PUBLIC_ROUTER`, then fails in `core_grants.sql` with `ORA-65047: Object SYS.JSON_DATAGUIDE is invalid or was compiled with errors in the root.`
  - Root cause: `SYS.JSON_DATAGUIDE` is `VALID` in `FREEPDB1` but **missing from `CDB$ROOT`** (64 invalid `SYS`/`XDB`/`MDSYS` root objects in the `-lite` image).
  - Rollback (verified): in `FREEPDB1`, `ALTER SESSION SET "_oracle_script"=true;` then `DROP USER ... CASCADE` for those 4 empty users (plain `DROP USER` fails with `ORA-28014`), then `ALTER SESSION SET "_oracle_script"=false;`.
  - Fix: use the **full** (non-lite) `container-registry.oracle.com/database/free:latest` image or `adb-free` in an isolated `apex-db` container.

## Verified Container & Database (2026-12-21, macOS arm64)

| Resource | Exact Value / Status |
|---|---|
| Image | `container-registry.oracle.com/database/free:latest` (`sha256:18471bf955f7f3832b5f154ae0f545a6f374ec2aba944e5ced78b9969c93e6e7`) |
| Container | `apex-db` on network `apex-testbed-net`, volume `apex-db-data`, port `127.0.0.1:1522:1521` |
| Database | **`Oracle AI Database 26ai Free Release 23.26.4.0.0`** — `SYS.JSON_DATAGUIDE` **`VALID`**, **`0` invalid root objects** |
| PDB | **`APEXPDB1`** (`READ WRITE`, `SAVE STATE`). Note: pre-built `database/free:latest` ignores `ORACLE_PDB`; create `APEXPDB1` explicitly via `CREATE PLUGGABLE DATABASE ...` |

## Verified Live Status (2026-12-21)

- **APEX `26.2.0`** (`APEX_260200`) installed in **`APEXPDB1`** → `VALID` (20/20 Phase 3 actions passed).
- **Workspace `APEX_DEV`** + parsing schema **`APEX_DEV_OWNER`** (`USERS` tablespace created explicitly; `PDB$SEED` omits it).
- **ORDS `26.3.2.r3291616`** installed in `APEXPDB1` and serving `http://127.0.0.1:8181/ords/` (`200 OK`), `/ords/apex_admin` (`200 OK`), `/ords/apex` (`200 OK`).
- **`apex_health_check.py --status`** → **`READY`**; SQLcl `26.3.2.0` connected to `APEXPDB1` as `APEX_DEV_OWNER`.
- **Wave A2 APEXlang round-trip PASS:** `apex generate` (`26.2.0+3479`) → fresh connected `apex validate` (`Validation successful.`) → `apex import` (**App ID `100`**, `Wave A2 Roundtrip`, alias `STARTER-APP`, workspace `APEX_DEV`) → `apex export -exptype APEXLANG` (full `.apx` tree recreated).

## Oracle Version Notes (19c vs 26ai)

- **APEX `26.1+` / `26.2`** requires **Oracle Database 26ai Free `>=23.26.0`** (or supported 19c/23ai enterprise releases per Oracle's matrix). This testbed uses **26ai Free `23.26.4.0.0`** (full non-lite image).
- Do **not** use `database/free:latest-lite` for APEX `26.2` (`ORA-65047` on missing `SYS.JSON_DATAGUIDE` in `CDB$ROOT`).

## Unverified Items

- Live pilot migration (`examples/fel-apex/`, `examples/csc-apex/`) and Playwright viewport/security tests.
