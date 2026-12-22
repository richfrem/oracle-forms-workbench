# Live Install Runbook (macOS Apple Silicon, `db-free-ords-apex`)

Captured live on **2026-12-21** (`Darwin arm64`, Podman `5.7.0`, OpenJDK `25.0.1`). Every item separates **verified actual behavior** from **initial assumptions**.

## Assumptions vs. Verified Reality

| Topic | What We Thought | What Actually Happened (Verified) |
|---|---|---|
| Host free disk | Assumed 20+ GiB available | Only **14.1 GiB** free initially (`apex_preflight.py` blocked). Cleared unused Rust `target/` folders (`22.3 GiB`) + package caches + dangling Podman images → **43.3 GiB** free. |
| Oracle downloads | Might require Oracle login / Linux-specific APEX | **No login required.** All three official ZIPs (`sqlcl-latest.zip`, `apex-latest.zip`, `ords-latest.zip`) downloaded directly via `HTTP 200` and are platform-independent. |
| SQLcl / APEXlang version | Docs cited SQLcl `26.1+` / APEX `26.1` | Latest download resolved to **SQLcl `26.3.2.0`**, **APEXlang `26.2.0+3479`**, **APEX `26.2` (`APEX_260200`)**, **ORDS `26.3.2.r3291616`**. |
| Reusing `oracle23ai-lite` | Thought a separate workspace/schema inside existing `oracle23ai-lite` would work | **FAILED.** `database/free:latest-lite` (`23.26.3.0.0`) omits `SYS.JSON_DATAGUIDE` from `CDB$ROOT` (64 invalid root objects). `apexins.sql` failed in `core_grants.sql` with **`ORA-65047`**. Partial empty users required `ALTER SESSION SET "_oracle_script"=true;` to drop (`ORA-28014` otherwise). |
| Full `database/free:latest` | Thought `-e ORACLE_PDB=APEXPDB1` would create `APEXPDB1` | **Pre-built image ignored `ORACLE_PDB`** and created only `FREEPDB1`. Created `APEXPDB1` explicitly with `CREATE PLUGGABLE DATABASE APEXPDB1 ...` + `OPEN READ WRITE` + `SAVE STATE`. |
| Root dictionary health | Needed clean `CDB$ROOT` for APEX 26.2 | Full `database/free:latest` (`23.26.4.0.0`) has **`SYS.JSON_DATAGUIDE` `VALID`** and **`0` invalid root objects**. |

## Verified Step-by-Step Sequence

### 1. Download & unpack Oracle tools (outside the repo)
```bash
mkdir -p ~/oracle-apex-tools/downloads
curl -fL -o ~/oracle-apex-tools/downloads/sqlcl-latest.zip "https://download.oracle.com/otn_software/java/sqldeveloper/sqlcl-latest.zip"
curl -fL -o ~/oracle-apex-tools/downloads/apex-latest.zip "https://download.oracle.com/otn_software/apex/apex-latest.zip"
curl -fL -o ~/oracle-apex-tools/downloads/ords-latest.zip "https://download.oracle.com/otn_software/java/ords/ords-latest.zip"
unzip -qo ~/oracle-apex-tools/downloads/sqlcl-latest.zip -d ~/oracle-apex-tools/
unzip -qo ~/oracle-apex-tools/downloads/apex-latest.zip -d ~/oracle-apex-tools/
mkdir -p ~/oracle-apex-tools/ords && unzip -qo ~/oracle-apex-tools/downloads/ords-latest.zip -d ~/oracle-apex-tools/ords
```
Verified offline: `~/oracle-apex-tools/sqlcl/bin/sql /nolog` → `apex generate` (`26.2.0+3479`) and `apex validate` (`Validation successful.`).

### 2. Provision isolated `apex-db` with dedicated PDB `APEXPDB1`
Store generated passwords in git-ignored `.env` (`APEX_DB_SYS_PASSWORD`, `APEX_ADMIN_PASSWORD`, `APEX_DEV_OWNER_PASSWORD`, `ORDS_PUBLIC_PASSWORD`, `APEX_WORKSPACE=APEX_DEV`, `APEX_PARSING_SCHEMA=APEX_DEV_OWNER`, `APEX_PDB=APEXPDB1`) — never print or commit values.

```bash
podman network create apex-testbed-net
podman volume create apex-db-data
podman pull container-registry.oracle.com/database/free:latest
podman run -d --name apex-db --network apex-testbed-net \
  -p 127.0.0.1:1522:1521 -v apex-db-data:/opt/oracle/oradata \
  -e ORACLE_PWD="$APEX_DB_SYS_PASSWORD" \
  container-registry.oracle.com/database/free:latest
```
Wait for `DATABASE IS READY TO USE!` (~37s on macOS arm64). Then create `APEXPDB1`:
```sql
CREATE PLUGGABLE DATABASE APEXPDB1
  ADMIN USER apex_pdb_admin IDENTIFIED BY "<APEX_DB_SYS_PASSWORD>"
  FILE_NAME_CONVERT = ('/opt/oracle/oradata/FREE/pdbseed/', '/opt/oracle/oradata/FREE/APEXPDB1/');
ALTER PLUGGABLE DATABASE APEXPDB1 OPEN READ WRITE;
ALTER PLUGGABLE DATABASE APEXPDB1 SAVE STATE;
```
Verified: `lsnrctl status` registers `Service "apexpdb1"` as `READY`; `apex-db` healthy on `127.0.0.1:1522`.

### 3. Install APEX `26.2`, workspace `APEX_DEV`, and ORDS `26.3.2` — **VERIFIED**

**Extra gotchas caught live:**
- `APEXPDB1` created from `PDB$SEED` has **no `USERS` tablespace** yet (`ORA-00959`). Create `USERS` (`50M AUTOEXTEND MAXSIZE 2G`) before creating `APEX_DEV_OWNER`.
- `apex_util.edit_user` signature differs in APEX 26.2; check `IF apex_util.get_user_id('ADMIN') IS NULL` before calling `apex_util.create_user(...)` for `ADMIN`.
- Always pass `--apex-images ~/oracle-apex-tools/apex/images` to `ords serve`.

**Verified results (2026-12-21):**
- `@apexins.sql SYSAUX SYSAUX TEMP /i/` → **`Thank you for installing Oracle APEX 26.2.0`** (20/20 Phase 3 actions passed, `6.45` min; `DBA_REGISTRY` `APEX 26.2.0 VALID`).
- `@apex_rest_config_core.sql /tmp/apex/ ...` unlocked `APEX_PUBLIC_USER`, `APEX_PUBLIC_ROUTER`, `APEX_REST_PUBLIC_USER`.
- Workspace **`APEX_DEV`** (`7.2006E+15`) + isolated least-privilege parsing schema **`APEX_DEV_OWNER`** + user **`APEX_DEV_ADMIN`** created.
- `ords install` (config at `~/oracle-apex-tools/ords-config`, `127.0.0.1:1522/APEXPDB1`) succeeded in 33s.
- `ords serve --port 8181 --apex-images ~/oracle-apex-tools/apex/images` running in background.
- HTTP checks: `http://127.0.0.1:8181/ords/` → **`200 OK`**, `/ords/apex_admin` → **`200 OK`**, `/ords/apex` → **`200 OK`**.
- `apex_health_check.py --status` → **`Testbed status: READY`** (`apex-db` healthy, DB `127.0.0.1:1522: UP`, ORDS `127.0.0.1:8181: UP`).
- Live SQLcl connect (`apex_dev_owner@127.0.0.1:1522/APEXPDB1`) → **`CON_NAME = APEXPDB1`, `DB_USER = APEX_DEV_OWNER`**.
- Existing Forms stack (`oracle23ai-lite`, `oracle-forms-14c`) remained untouched and healthy throughout.

### 4. Wave A2 — SQLcl `26.3.2.0` APEXlang Round-Trip — **VERIFIED**
- `apex generate -name "Wave A2 Roundtrip" -dir <dir>` → generated `starter-app` (`APEXlang 26.2.0+3479`).
- **Gotcha caught (validate vs. generate):** running `apex validate` in the **same `/nolog` session** right after `apex generate` prints `APEXlang version 26.2.0+3479 is not supported by this SQLcl version.` Run `apex validate` and `apex import` in a **fresh connected SQLcl session** instead.
- **Gotcha caught (validate vs. import):** running `apex validate` followed by `apex import -deployment dev.json` in the **same SQLcl `26.3.2` session** caused SQLcl to ignore the pinned app ID (`108`) and allocate a duplicate app (`110`, alias `FEL110`). Always invoke `apex validate` and `apex import` in **separate fresh SQLcl sessions**, and verify `SELECT application_id, alias FROM apex_applications` afterwards.
- Connected as `APEX_DEV_OWNER@127.0.0.1:1522/APEXPDB1`:
  - `apex validate -input <dir>/starter-app` → **`Validation successful.`**
  - `apex import -input <dir>/starter-app` → **`Importing application ID: 100 into workspace: APEX_DEV` / `Import successful.`**
  - `apex export -applicationid 100 -dir <exp> -exptype APEXLANG` → **exit `0`**, full `.apx` tree recreated (`application.apx`, `pages/*.apx`, `shared-components/*.apx`, `deployments/default.json`, `.apex/apexlang.json`).
- Live app URL: `http://127.0.0.1:8181/ords/r/apex_dev/starter-app/home` (redirects `302` to `/login`; pass `-c`/`-b` cookies when checking with `curl`).
