# Acceptance criteria

## Scaffold
1. `new_component.py --kind <k>` writes the three legacy Java files, `component.json` and `FORMS-USAGE.md`; refuses bad names and an existing component without `--force`.
1b. `new_component.py --spec <json>` (or `--profile lightweight|structured`) validates the spec (identifiers, Java keywords, dimensions, unique properties/events, visual states, native fallback), renders `.j2` templates with zero unresolved delimiters, and writes `src/` + `test/` + `component.json` + `FORMS-USAGE.md`.

## Standalone Verification (No Oracle Jars)
1c. Profile A `Painter`, `Preview`, and `PainterTest` compile cleanly with `javac --release 17` and pass Layer C checks.
1d. Profile B `Model`, `Layout`, `Painter`, `Preview`, and `ModelTest`/`LayoutTest`/`PainterTest` compile cleanly with `javac --release 17` without `frmall.jar` and pass Layers A, B, and C.

## Build
2. `build_component.py` compiles with `--release 17` against `frmall.jar` with **no javac warnings**, writes the jar under `$OFW_WORK_DIR/components/`, and a PNG preview whose rows match `describe()`.
3. The jar holds only the component's classes and a manifest (no Oracle classes).

## Deploy
4. `deploy_component.py --dry-run` changes nothing; a real run backs up `formsweb.cfg` and any replaced jar, never edits `[default]` or `[standaloneapp]`, and passes the byte-for-byte check from `/forms/java/`.

## In the app
5. FSAL launched with `--config <section>` logs downloading the jar and shows the component; no FRM class-loading error.
6. The form sets properties from one place and traces them in test mode; business rules stay in the database.
7. Anything not run (JNLP, signing, WSL, container) is marked not verified in the references.
