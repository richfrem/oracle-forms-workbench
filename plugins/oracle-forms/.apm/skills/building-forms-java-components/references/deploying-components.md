# Deploying a component to Forms 14c

## Where the jar goes

| What | Where (testbed) |
|---|---|
| Jar file | `<Oracle Home>/forms/java/<jar>`: on the host `$OFW_ORACLE_HOME/forms/java` (mounted into the Forms container as `/oracle_home_14c/forms/java`), next to `frmall.jar` |
| URL it is served at | `http://<host>:7001/forms/java/<jar>` (`codebase=/forms/java` in `[default]`) |
| Config that loads it | `formsweb.cfg` section with `archive=frmall.jar,<jar>`: `$OFW_ORACLE_HOME/user_projects/domains/base_domain/config/fmwconfig/servers/AdminServer/applications/formsapp_14.1.2/config/formsweb.cfg` |
| How a client picks the section | `config=<section>` in the URL: `launch_fsal.py <form> --config <section>`; container runner `FORMS_CONFIG=<section>` |

Copying the jar alone does nothing: the client downloads only the jars in its section's `archive`.

## What deploy_component.py does

**Windows/WSL:** the Oracle Home folders under `user_projects/.../applications` belong to container root (uid 100999) and are not readable by the host user, so `deploy_component.py` stops with `PermissionError` on `formsweb.cfg`. Run it as `podman unshare python3 deploy_component.py <dir> --config <section>` (needs `OFW_ORACLE_HOME` and `XDG_RUNTIME_DIR=/run/user/$(id -u)`). Verified with the CSC app 2026-12-03.

1. Copies the jar to `forms/java` (mode 644), backing up an existing one to `$OFW_WORK_DIR/backups/`.
2. Adds the jar to the section's `archive`; creates the section when missing, copying `baseSAAfile` and
   `fsalcheck` from `[standaloneapp]` (FSAL needs the same base file). Backs up `formsweb.cfg` first.
3. Downloads `http://localhost:7001/forms/java/<jar>` and compares it byte for byte.

FEL's section (added 2026-12-03):

```ini
[fel]
# Added by building-forms-java-components: FSAL with custom Java components
baseSAAfile=/oracle_home_14c/user_projects/domains/base_domain/config/fmwconfig/components/FORMS/forms1/server/basesaa.txt
fsalcheck=true
archive=frmall.jar,fel_process_bar.jar
```

No WebLogic or Forms restart was needed: the servlet read the new section on the next launch.

## Client cache

FSAL caches jars per server and version (macOS: `$TMPDIR/frmsal/<host>/14.1.2.0/<dir>`). It logged
"Downloading archive file fel_process_bar.jar" the first time. After a rebuild, if the old look persists,
close FSAL and start it again; if still stale, delete that cache folder.

## Signing

Verified: FSAL 14.1.2 on Java 25 ran the unsigned jar. **Not verified**: Java Web Start or browser
(JNLP) launches, which require jars signed with a trusted certificate (`jarsigner`; see the
compiling-and-running-oracle-forms JNLP reference). Production deployments should sign with the
organisation's code-signing certificate; never commit a keystore or its password.

## Other places

- **Container runner** (testing-oracle-forms-apps): FSAL there downloads the same archive; run with
  `FORMS_CONFIG=fel`. Not verified yet.
- **Windows/WSL**: same paths under the WSL Oracle Home. Not verified.
- **Production servers**: the jar goes in `$ORACLE_HOME/forms/java` on every Forms server, and the
  section is changed through Fusion Middleware Control or WLST rather than by editing the file.
