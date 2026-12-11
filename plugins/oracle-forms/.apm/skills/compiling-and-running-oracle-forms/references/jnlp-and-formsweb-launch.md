# JNLP & `formsweb.cfg` Launch Reference (Legacy Web Start vs. FSAL)

This reference documents the sanitized, generic JNLP and `formsweb.cfg` templates under `assets/` and summarizes when to use **FSAL (`frmsal.jar`)** vs. **Java Web Start (`.jnlp`)** on Oracle Forms 14c.

## Assets

| File | Purpose |
|---|---|
| [`../assets/sample_local.jnlp`](../assets/sample_local.jnlp) | Sanitized, generic localhost `.jnlp` descriptor (`config=orders`, `orders_entry.fmx`). Local testbed only—never use plain HTTP or unpinned JARs on non-local networks. |
| [`../assets/formsweb.cfg.template`](../assets/formsweb.cfg.template) | Security-annotated `formsweb.cfg` named-section template (`webstart=enabled`, `restrictedURLparams`, `allowStaticHTML=false`, no `userid=`). |

## Choosing a Client Vector

1. **FSAL (`frmsal.jar` via `launch_fsal.py`) — Preferred:** Runs on patched Java 17 or 21 without browser plugins or Java Web Start (`config=standaloneapp`, interactive logon by default).
2. **Java Web Start (`.jnlp`) — Legacy Only:** Use only when an application requires `<component-desc/>` / `<extension>` client JAR descriptors that cannot be loaded via FSAL. Requires JDK 8 `javaws` or OpenWebStart, `<all-permissions/>`, and explicit `formsweb.cfg` hardening (`restrictedURLparams`, `allowStaticHTML=false`).
3. **Native Rust Web UI (`Preview in Rust`) — Zero Thick-Client:** Eliminates workstation JAR downloads and JNLP descriptors entirely.

## Named configurations and startup parameters

The workbench environment selects a Forms configuration; it does not create or modify the server's `formsweb.cfg` section or its referenced environment file. For an application that needs server-defined startup parameters, check the active server configuration and its `envFile` and runtime `FORMS_PATH`, then select the named section with `launch_fsal.py --config <section> --interactive`. Check the printed URL for the intended `config` value. A `--param` URL argument is not proof that a form received a parameter: parameter restrictions and the section's templates can affect delivery. Verify the actual form behavior using the application's own documented procedure.

Keep application executables in their configured application runtime directory and client JARs in the Oracle Home's `forms/java` directory. Before copying JARs, compare names and hashes with the authorized source, and preserve the Oracle installation's own JARs. A successful launcher or servlet check does not establish application login or database access.

## Security & Hardening Controls

- Never embed `userid=` or database credentials in `.jnlp` descriptors, launch URLs, or `formsweb.cfg`.
- Require HTTPS (`https://`) for `codebase` and `frmservlet` on any non-loopback 14c server.
- Lock down `restrictedURLparams` in `formsweb.cfg` (`envFile,userid,serverURL,otherparams,record,tracegroup,recordFileName,...`) to prevent query-string overrides. Include the trace keys: Forms Trace output is unencrypted and contains typed values and returned rows, and without them any client can switch tracing on for its own launch from the URL.
- Full threat matrix (`JNLP-R1`–`R5`) and hardening checklist (`S15.1`–`S15.4`): `docs/plans/15-JNLP-AND-LEGACY-LAUNCH-SECURITY-RISK-ANALYSIS.md` (in the repository).
