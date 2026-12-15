# Build, compile and run a report on Forms and Reports 14c (no Reports Server)

Oracle Forms and Reports 14.1.2 **does include Reports** (`rwconverter`, `rwrun`, `rwbuilder`, `rwserver`). A
Forms-only WebLogic domain has no Reports Server, but `rwrun` renders a report without one. Verified 2026-12-14 on
macOS with Database 23ai; not yet run on Windows/WSL.

Script: `compiling-and-running-oracle-forms/scripts/run_report.sh REPORT.xml DB_USER PASSWORD_ENV_VAR [PARAM=VALUE]`.
Example: `examples/csc/reports/run_report.sh`. For the URL-driven server see the testbed skill's `reports-server-setup.md`.

## Steps

| Step | Command | Output |
|---|---|---|
| 0. Validate | `validate_forms_xml.py report.xml` (compiling skill) | DTD check |
| 1. XML to binary | `rwconverter stype=xmlfile source=r.xml dtype=rdffile dest=r.rdf userid=... batch=yes overwrite=yes` | `.rdf` |
| 2. Compile | `rwconverter stype=rdffile source=r.rdf dtype=repfile dest=r.rep userid=... batch=yes overwrite=yes compile_all=yes` | `.rep` |
| 3. Run | `rwrun report=r.rep userid=... destype=file desformat=pdf desname=r.pdf batch=yes errfile=rwrun.err` | PDF |

## What a Forms-only install is missing

| Symptom | Cause | Fix |
|---|---|---|
| `Can't open printer configuration file: uiprint.txt`, then `REP-3000` | Printer files never created | Re-run `apply_forms14c_config.sh` (step 5b), or create `guicommon/tk/admin/uiprint.txt` and `uiscreenprint.txt` with the lines in that step |
| `REP-3000`, or the converter exits 1 with no message | The toolkit needs an X display, even with `batch=yes` | macOS: XQuartz plus its cookie (below). WSL: WSLg `DISPLAY=:0`. A headless Xvfb was not tried |
| `Authorization required` | XQuartz refuses the container | `xauth nlist :0 \| sed 's/^..../ffff/' \| podman exec -i <container> xauth -f <file> nmerge -`, then `XAUTHORITY=<file>`. No `xhost +` needed |
| `rwrun: Permission denied` | `bin/rwrun` installed without execute bit | Run a temporary copy with `chmod +x` |
| `Error reading Reports runtime logging configuration` | `rwrun.sh` is an unfilled template | Set `COMPONENT_NAME`, `COMPONENT_CONFIG_PATH`, `REPORTS_INSTANCE`; copy `reports/conf/*` there and `reports/conf/ReportsTools/tools-logging.xml` as **`logging.xml`** (replace `$$component_name$$`) |
| `rwrun` hangs with blank `Username:` in `rwrun.err` | Any start-up failure; it never exits | Always wrap in `timeout` |
| `RWException` in `RWCache.start`, hang | Cache folders under `DOMAIN_HOME/servers/<component>` missing | Point `DOMAIN_HOME` at a temporary folder for `rwrun` and create `cache` and `reports/cache` in it |

## Layout

A `repeatingFrame` repeats only inside its enclosing frame. If the outer `frame` is one row high you get one row
per page; make it as tall as the body.

## Debugging `rwrun`

`rwrun.err` rarely names the cause. `export JAVA_TOOL_OPTIONS="-Xlog:exceptions=info:file=/tmp/exc.log"` shows the
Java exception and the file path it wanted; `tracefile=... traceopts=trace_all` traces the engine once it starts.

## Credentials

`userid=user/password@FREEPDB1` is visible in the container's process list while the tool runs. Do not quote the
password inside the value. Use this only on the local testbed.
