# Verifying Connectivity & Starting the APEX Testbed

## Relationship to `start_testbed.py`

The repo-root `start_testbed.py` manages the **Oracle Forms 14c** stack (`oracle23ai-lite`, `forms-server-14c`, and the Rust workbench on port `7070`). To keep the APEX plugin self-contained and avoid accidentally starting both DBs inside an 8 GiB Podman VM, APEX testbed startup lives inside `setting-up-oracle-apex-testbed` (separate container `apex-db`, PDB `APEXPDB1`, port `127.0.0.1:1522`, ORDS on `127.0.0.1:8181`).

## Start / Stop Commands

```bash
# Start apex-db (if stopped)
podman start apex-db

# Check redacted status (containers, DB port 1522, ORDS port 8181, SQLcl)
python3 <skill-dir>/scripts/apex_health_check.py --status

# Start ORDS serving APEX static images (/i/) on loopback port 8181
~/oracle-apex-tools/ords/bin/ords --config ~/oracle-apex-tools/ords-config serve \
  --port 8181 --apex-images ~/oracle-apex-tools/apex/images

# Stop only apex-* containers (dry-run default; never touches Forms)
python3 <skill-dir>/scripts/stop_apex_testbed.py --dry-run
```

## Connectivity Verification Checklist

1. **Container & listener (`apex-db`):**
   ```bash
   podman ps --filter name=^apex-db$ --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
   podman exec apex-db lsnrctl status | grep -i apexpdb1
   ```
2. **SQLcl direct connection to `APEXPDB1`** (never print passwords):
   ```bash
   ~/oracle-apex-tools/sqlcl/bin/sql /nolog
   # connect apex_dev_owner/<password>@127.0.0.1:1522/APEXPDB1
   # SELECT SYS_CONTEXT('USERENV','CON_NAME') FROM dual;
   ```
3. **ORDS / APEX HTTP endpoint:**
   ```bash
   curl -sI http://127.0.0.1:8181/ords/ | head -n 5
   curl -sI http://127.0.0.1:8181/ords/apex_admin | head -n 5
   ```
   Open `http://127.0.0.1:8181/ords/` in your browser (workspace: `APEX_DEV`, user: `APEX_DEV_ADMIN` / `ADMIN` for instance admin).

## Verification Status
**Verified live on 2026-12-21 (macOS arm64):**
- `apex-db` (`Oracle AI Database 26ai Free 23.26.4.0.0`, PDB `APEXPDB1`): healthy, listener `READY` on `127.0.0.1:1522`.
- `apex_health_check.py --status`: **`Testbed status: READY`** (DB `1522: UP`, ORDS `8181: UP`).
- HTTP `http://127.0.0.1:8181/ords/`, `/ords/apex_admin`, `/ords/apex`: all **`HTTP/1.1 200 OK`**.
- SQLcl `26.3.2.0` live query as `APEX_DEV_OWNER@127.0.0.1:1522/APEXPDB1`: returned `CON_NAME=APEXPDB1`, `DB_USER=APEX_DEV_OWNER`.
- Wave A2 SQLcl APEXlang round-trip: `apex generate` → `apex validate` → `apex import` (App `100` `STARTER-APP` in `APEX_DEV`) → `apex export -exptype APEXLANG` all passed.
- Still not run: live pilot migration (`examples/fel-apex/`, `examples/csc-apex/`) and Playwright browser checks.
