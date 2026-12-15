# Troubleshooting: Forms 14c, WebLogic, the containers, and the Rust app

Symptom, cause, fix. Windows-only problems (WSL, `/mnt/c`, the Podman runtime directory, Java 26) have their own 16-row table in [windows-podman-setup.md](windows-podman-setup.md) section 10; the full per-error log is in [windows-wsl-change-log.md](windows-wsl-change-log.md). Start with `python3 start_testbed.py --status` to see what is up.

## Installing

| Symptom | Cause | Fix |
|---|---|---|
| `The current user is root or has superuser privilege. The Oracle Universal Installer cannot continue.` | The installer refuses to run as root | The image runs as the non-root `oracle` user (UID 1000, group `oinstall`); use `oracle-forms-14c:latest` as built from `Containerfile.14c` |
| `INST-07319: Validation of Oracle Home location failed. The location specified already exists and is a nonempty directory` | `oraInst.loc` put the central inventory inside the Oracle Home | `inventory_loc=/home/oracle/oraInventory` (outside the Oracle Home) |
| `The OpenJDK JVM is not supported on this platform.` | The installer checks `java.vendor == "Oracle Corporation"` | Use Oracle JDK 17 (`jdk-17.0.12_linux-x64_bin.tar.gz`), as `Containerfile.14c` does |
| `Error: parsing reference " ": invalid reference format` | A space after a line-continuation backslash | Put the command on one line, or remove the trailing spaces |
| `WARNING: image platform (linux/amd64) does not match the expected platform (linux/arm64)` (Apple Silicon) | No explicit platform | Add `--platform linux/amd64` to every `podman run` and `podman build` |
| `exec container process .../fmw_14.1.2.0.0_fr_linux64.bin: Permission denied` | The `.bin` lost its execute bit | `chmod +x` the staged `.bin` |
| `Config option "DomainName" is not valid for updating a domain` (WLST) | `setOption('DomainName', ...)` in offline WLST | Omit it; the domain name comes from the output path of `writeDomain` |

## Starting the Forms server

| Symptom | Cause | Fix |
|---|---|---|
| `Authentication denied: Boot identity not valid` | The domain was renamed away from `base_domain`, which breaks the embedded LDAP path | Keep the name `base_domain`; `boot.properties` goes in `servers/AdminServer/security/` |
| `java.lang.UnsatisfiedLinkError: ... libifopmnwrp.so.0: libopmnperf.so: cannot open shared object file` (BEA-149231) | WebLogic's `setDomainEnv.sh` does not put `oracle_common/lib` on `LD_LIBRARY_PATH` | `bin/setUserOverrides.sh` exporting `LD_LIBRARY_PATH=/oracle_home_14c/lib:/oracle_home_14c/oracle_common/lib:${LD_LIBRARY_PATH}`; `apply_forms14c_config.sh` writes it |
| `FRM-93500: unexpected error while attempting to create the runtime process` with `NullPointerException ... "value" is null` | The development domain runs `formsapp` on the AdminServer; with no `forms.instance` property the instance name is null, and Java 17 rejects the null environment value | `EXTRA_JAVA_PROPERTIES="-Dforms.instance=forms1 ${EXTRA_JAVA_PROPERTIES}"` in `setUserOverrides.sh` |
| `FRM-93131: Cannot find base HTML file basesaa.txt` | The Forms environment is not set for the server | `setUserOverrides.sh` (`FORMS_INSTANCE`, `ORACLE_PATH`, `TNS_ADMIN`, `FORMS_PATH`) plus the `instances/forms1 -> ../forms1` symlink |
| `BEA-090066 ... boot.properties (Permission denied)` | The file or folder is not readable by the container's user | `chmod -R a+rwX` on the domain's `security` folder, then restart the container (Windows) |
| `frmweb: error while loading shared libraries: libiplsn.so.0` or `FRM-93552: runtime process terminated abnormally` | Oracle ships the 16 Forms web libraries as static `.a` files and relinks them at install time; the slim image lacked build tools | `gcc`, `make`, `binutils` are in `Containerfile.14c`; run `genshlib <name> 0` for each missing library (the script does all 16) |
| `Error initialising the Forms Jdapi: no frmjapi in java.library.path` | `libfrmjapi.so` is a link to a file that was never built | Build `libfrmjapi.so.0` with Oracle's makefile (`forms/lib/ins_forms.mk`), not `genshlib`; run Java with `-Djava.library.path=/oracle_home_14c/lib`; needs `libnsl`, `libXt`, `libaio` |
| `libfrmjapi.so.0: libaio.so.1: cannot open shared object file` | The image lacks `libaio` | It is in `Containerfile.14c`; add it to a custom image |
| `Error opening Oracle*Terminal file fmrweb` | `fmrweb.res` is under `forms/templates/resource/US/`, not the default lookup path | Copy it to `forms/admin/resource/US/` and put that folder in `ORACLE_PATH` (the script does both) |
| Server takes 15 to 44 minutes to reach RUNNING (Windows) | The Oracle Home is on the Windows drive | [oracle-home-location.md](oracle-home-location.md) |

## Using the server and forms

| Symptom | Cause | Fix |
|---|---|---|
| `Welcome to WebLogic Server 14.1.2: The original administration console is no longer supported and has been removed` | WebLogic 14.1.2 dropped the in-browser `/console` | Use the desktop WebLogic Remote Console on `http://localhost:7001`; Forms status is at `/forms/frmservlet/admin` |
| `Unexpected end of file from server` from FSAL | FSAL pointed at port 9001; in the development domain the Forms application is on the AdminServer | Use port 7001: `http://localhost:7001/forms/frmservlet?config=standaloneapp&form=<form>.fmx` |
| `Unexpected end of file from server` from FSAL on port 7001, right after the Forms container (re)started | WebLogic is still booting. The servlet can return HTTP 200 before the server reaches RUNNING | Wait until `podman logs <forms container>` shows `Server state changed to RUNNING` (or `start_testbed.py` confirms Forms), then launch again |
| Compile step exits 0 with no output and no `.fmx` | The script is piped to `podman exec ... /bin/sh -s` without `-i`, so Podman does not pass stdin to the container | Keep `podman exec -i -u oracle <container> /bin/sh -s` for stdin-fed scripts |
| `FRM-91500: Unable to start/complete the build.` from `frmcmp_batch` | `TERM` / `ORACLE_TERM` not set in the non-interactive container shell | Export `TERM=vt220 ORACLE_TERM=vt220` before running `frmcmp_batch` |
| `ORA-12154`, `ORA-12543`, `ORA-12541`, `ORA-12514`, `ORA-28040` (any connection error from Forms, `frmcmp_batch` or `sqlplus`) | A `tnsnames.ora` alias, name lookup, network or protocol problem | Moved to the `connecting-to-oracle-databases` skill (its ora-errors page). First run its `check_tns.py --probe --login --alias FREEPDB1` |
| The native Oracle **Logon** dialog appears | The form was opened without `userid`, or the alias did not resolve | Enter `DB_USER`, `DB_PASSWORD`, and `DB_SERVICE` (from `.env`); or use `launch_fsal.py`, which builds the URL from `.env` |
| `ORA-01017: invalid credential` | The wrong password | The `DB_USER` password in `.env` must match the one the seed script used |
| `FRM-40010: Cannot read form`; `FRM-10221: Cannot read file ...mmx` | The shipped `.fmx` or `.mmx` was compiled elsewhere | Recompile in the container (`compile_form.py`, or the sample compiles in `apply_forms14c_config.sh`) |
| `FRM-10044: Cannot create file` | `frmcmp_batch` cannot write into `/work` or the Oracle Home `forms/` | Compile in a job directory, then copy the result in; on Windows `compile_form.py` runs as root |
| `FRM-30174: Checked and Unchecked check box values must be distinct` | A check box item has no `CheckedValue` and `UncheckedValue` | Set them in the XML (for example `CheckedValue="Y" UncheckedValue="N"`), regenerate the `.fmb` with XML2Forms, recompile |
| `FRM-10039: Unable to start up the Form Builder` | The bare `bin/frmbld` was run; its environment script is an unfilled template | Use the filled command in `forms-builder-gui.md` |
| `must be declared AMOUNT` while compiling | The `test_items` table lacks the `amount` column | Re-run the seed script ([database-23ai.md](database-23ai.md)) |
| Form canvas renders with solid black background (`#000000`) and black text becomes invisible | The `.fmb` or an attached `.olb` was regenerated from XML via headless `XML2Forms` on Linux where named colors (such as `BackColor="gray"`) failed to resolve against the system colormap and defaulted to palette index `0` (black). Explicit canvas properties override global `lookAndFeel` or `colorScheme` parameters in `formsweb.cfg` and `.jnlp`. | Either compile `.fmx` from the original `.fmb`/`.olb` binaries (no `XML2Forms` round-trip; verified fix), or, when only XML exists, use explicit palette colours. **Verified fix from XML (2026-11-27):** a canvas that subclasses an object-library canvas and has no `BackColor` of its own is stored without a colour by headless `XML2Forms` and renders black, even after the library itself carries a correct colour. Give every such canvas an explicit `BackColor` in the staged XML. Palette names are percentages (0-100 per channel, `rNNgNNbNN`; `r75g75b75` is the Windows light grey); 0-255 values such as `r212g208b200` are invalid. Recipe: (1) list colours: `grep -o -E '(Back|Fore)Color="[^"]*"' *_fmb.xml *_olb.xml | sort | uniq -c`, and canvases that inherit: `grep -o -E '<Canvas [^>]*ParentName="[^"]*"[^>]*>' <form>_fmb.xml`; (2) in the **staged copies** only (back them up), replace named colours (`gray` -> `r75g75b75`, `white` -> `r100g100b100`, `cyan` -> `r0g100b100`, `yellow` -> `r100g100b0`) and add `BackColor="r75g75b75"` (or the parent's colour) to each inheriting `<Canvas>` that has none; (3) convert the object library first, then the forms; (4) check the result before compiling by converting the new `.fmb` back to XML (`convert_fmb.py`): each canvas must show its `BackColor`; (5) recompile. Verified on a 14c login form against a remote development database: canvas grey, prompts visible. Not checked: other inherited colour properties (items, frames) and `grayNN` names, which rendered acceptably here. Changing `lookAndFeel` or `colorScheme` does not help. |

## Converting

| Symptom | Cause | Fix |
|---|---|---|
| `PDE-PER001` on PLL to PLD | `frmcmp_batch` on 14c needs batch mode | `batch=yes` (the converters add it) |
| `rwconverter: error while loading shared libraries: libnsl.so.2` | The image lacks `libnsl2` | `libnsl2` is in `Containerfile.14c`; rebuild the image |
| Report `REP-3000` or a silent exit 1 | No X display, or printer files missing | [reports-server-setup.md](reports-server-setup.md); converting skill `reports-build-and-run.md` |
| `rwrun` hangs, blank `Username:` in `rwrun.err` | Start-up failure, not a login problem | Converting skill `reports-debugging-playbook.md` |
| `/reports/rwservlet` returns 404 | Forms-only domain | `scripts/enable_reports_servlet.sh` |
| `REP-52266`, `REP-54005`, `REP-56022`, `REP-50141` from `rwservlet` | Missing grants, folders or engine scripts | [reports-server-setup.md](reports-server-setup.md) |
| `REP-51019` or `REP-50171` from `rwservlet` | Reports security sign-in | [reports-server-setup.md](reports-server-setup.md), "Report security" |
| PLD to PLL writes no `.pll` | `frmcmp_batch` cannot build a library from `.pld` text, and `Forms2XML` rejects libraries | No command-line route found; see [reports-conversion.md](reports-conversion.md) and the converting skill's known limits |
| XML to OLB or FMB fails on a 12c-format file | The dotted `12.2.1.19.0` Module version is not a number | Use `validate_forms_xml.py` first, and a numeric version such as `141020000` |

## The stack and the Rust app

| Symptom | Cause | Fix |
|---|---|---|
| `Podman runtime directory missing` in `--status` | `/run/user/<uid>` is gone after a reboot or `wsl --shutdown` (Windows) | `python3 start_testbed.py` recreates it and asks for the WSL password |
| `podman` shows no containers on Windows | You are using the Windows `podman` (the stopped `podman-machine-default`), not Ubuntu's | Run `podman` only in the Ubuntu shell |
| The workbench reports `Failed to connect to Oracle at 'localhost:1521/...': No connection could be made because the target machine actively refused it` | The database container is not running (WSL stops with Windows) | `python3 start_testbed.py`; confirm with `--status`; then click **Connect & Run** again. `Test-NetConnection 127.0.0.1 -Port 1521` from PowerShell (use `127.0.0.1`, not `localhost`) |
| `podman start` prints `"/" is not a shared mount` or `failed to connect to syslog` | Harmless warnings in rootless Podman on WSL | Ignore them; `podman info` shows the same `"/" is not a shared mount` line and the containers still work |
| The Rust app: `Address already in use` | Another copy holds port 7070 | `lsof -i :7070`; stop only a process you started |
| Preview in Oracle reports a check as missing | A container, the servlet, Java, or Python is not available to the server | `GET http://127.0.0.1:7070/api/forms/oracle-preview/readiness`; the list of what must be true first is in [windows-podman-status-log.md](windows-podman-status-log.md) |
| Samples keep appearing as `samples/*_edited_N_fmb.xml` | An old running app, or Save & launch used for testing | Restart the app on the current build; do not use Save & launch to test |
| Live form in the Rust app has wrong sizes, colours, item types or windows | The XML export has no `ParentName` links (12c export without its parent modules) | Re-export with 14c Forms2XML beside the dependencies; see `inheriting-forms-and-xml-roundtrip.md` section 4b |
| Message icon or other `READ_IMAGE_FILE` image is missing | The file is not in a folder the server searches | Put it in a `public*` or `images` folder of `OFW_WORK_DIR`, beside the form, or list folders in `OFW_IMAGES_DIR` |

## Dependency lookup and external databases

- **A dependent module fails to convert or compile although its source exists:** inspect the declared parent, attached-library, and menu references; check exact filename case and ensure providers are discoverable from the staged folder or `FORMS_PATH`. A flat staging folder is a troubleshooting strategy, not a proven universal same-directory requirement. Do not assume that XML2Forms uses the same lookup rules as `frmcmp_batch`.
- **A host-side database check succeeds but compilation or FSAL fails:** repeat reachability and Oracle Net alias checks from the Forms container/runtime that makes the connection. A host result does not prove container DNS, routing, or `TNS_ADMIN` configuration.
- **The compiler logs in but reports unresolved database identifiers:** verify object visibility using the same account used by `frmcmp_batch`. A successful login does not prove the required tables, views, or packages are visible to the compiler.
- **A form works when opened directly but not through the application flow:** test the intended entry form and navigation sequence, including required module parameters. A direct launch does not reproduce state initialized by an entry form.

## Compile: `must be declared` for database objects, or `FRM-10043`

- **`PL/SQL ERROR 201 ... identifier '<NAME>' must be declared`, `FRM-30312`, no output file:** the compile account cannot see those database objects. Try an account that can; compare `all_objects` and `session_roles` between accounts. See [module-dependencies-and-compile-order.md](module-dependencies-and-compile-order.md).
- **`FRM-10043: Cannot open file` on a `.pll`:** it was compiled as a form. Pass `--type library` (or `menu` for `.mmb`).
- **PLL export (`convert_pll.py`) writes nothing and prints nothing:** copy the attached libraries into the input's folder; the converter stages them automatically.
- **`error while loading shared libraries: libig.so.0`:** a pasted `export` line was split by the terminal; use short separate lines.
