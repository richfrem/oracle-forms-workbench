# Debugging Reports failures (what worked, and what wasted time)

Learned on 14.1.2, macOS, Database Free 23.26, 2026-12-14.

## Method

1. Read `rwrun.err`; it rarely names the cause, and a blank `Username:` there does **not** mean a login problem.
2. Always run `rwrun` under `timeout`: on a start-up failure it sleeps instead of exiting.
3. Java exceptions, which name the missing file or permission:
   `export JAVA_TOOL_OPTIONS="-Xlog:exceptions=info:file=/tmp/exc.log"`, then search the log for
   `FileNotFoundException`, `AccessControlException`, `RWException`.
4. Engine trace (only after the JVM has started): `tracefile=... traceopts=trace_all tracemode=trace_replace`.
5. Server: `podman logs <container> | grep REP-`, and the HTML body of the servlet response. HTTP 200 does not mean
   success: check the content type is `application/pdf`.
6. Still unclear: `javap -c -p -constants` on the class in `reports/jlib/rwrun.jar` shows the paths it builds.
7. Fix one error, rerun, read the next one. There were about ten in a row.

## Read Oracle's own files before guessing

| File | Gives |
|---|---|
| `bin/reports.sh`, `bin/rwrun.sh`, `bin/rwengine.sh` | The environment and variables the tools expect (templates with `$$...$$`) |
| `reports/j2ee/reports.ear` (`configuration/`) | Default server configuration |
| Reports Tools template, `security/authorization/jazn-data.xml` | The code grants and application roles |
| `reports/conf/` | Component configuration and logging |

## Dead ends

| Tried | Result |
|---|---|
| Believing "14c has no Reports" (an outdated note in `convert_rpt.py`) | It has all the tools |
| Quoting the password inside `userid=` | Not needed; removed |
| Adding `ojdl.jar` to the classpath for the logging error | No effect; the file name was wrong |
| Guessing `tools-logging-view.xml` | Wrong; the exception log showed `logging.xml` |
| Unsetting `DISPLAY` | Converter exits 1 with no message |
| `xhost + 127.0.0.1` | Container still refused; pass the X cookie instead |
| Applying the Reports domain templates to Restricted JRF | Refused by WLST (needs full JRF) |
| `authid=` with the WebLogic administrator | `REP-50171`; cause not found |
