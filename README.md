# Oracle Forms Workbench

An **AI-assisted workbench for Oracle Forms**, end to end: you work with a coding agent (GitHub Copilot,
Claude Code and others) and it sets up the environment, authors and creates apps, forms and menus, modernizes
existing ones, and tests them, with Oracle's own toolchain. You stay in the loop: you shape the business rules,
sign them off, and accept the finished app, as the diagram below shows.

It covers the whole lifecycle:

- **Environment setup.** The agent provisions and checks the testbed for you: Oracle Forms 14c and Oracle
  Database Free in Podman containers, on macOS or Windows (WSL), plus database connections and accounts.
- **Authoring and creating.** From your requirements to a rules catalogue with acceptance criteria, then the
  database (tables, APIs, roles, row-level security, audit), forms, menus, libraries and Java beans, all as
  text in Git, converted and compiled with Oracle's tools. No Forms Builder needed.
- **Changing and modernizing.** Convert existing `.fmb`, `.mmb`, `.pll` and reports to text, analyse their
  roles and dependencies, and change them. Turning a legacy app into a rules catalogue and reworking it (for
  example tabs into task-focused sections) is next on the [roadmap](docs/plans/ROADMAP.md).
- **Testing and acceptance.** Database tests per rule and role, headless form tests of each screen, HTML
  reports by rule ID, and your rules sign-off and UAT, recorded in the same catalogue.
- **Quick preview.** A native Rust workbench opens and runs forms without Oracle installed or the containers
  running; the same XML then goes through the full Oracle 14c route.
- **Continuous improvement.** Each build ends with a retrospective: lessons go back into the skills, new work
  into the backlog.

All of it is packaged as agent skills (the `oracle-forms` plugin) and proven on two worked example apps,
[FEL](examples/fel/README.md) and [CSC](examples/csc/README.md). To start and see them: [examples/README.md](examples/README.md).

See the [vision](docs/vision.md) and the [roadmap](docs/plans/ROADMAP.md).

## Contents

- [How an app is built: prompt-driven, rules-first, owner in the loop](#how-an-app-is-built-prompt-driven-rules-first-owner-in-the-loop)
- [The Rust workbench: quick preview without Oracle installed](#the-rust-workbench-quick-preview-without-oracle-installed)
- [From an existing application to an updated running form](#from-an-existing-application-to-an-updated-running-form)
- [Capabilities and formats](#capabilities-and-formats)
- [Quickstart: native design and execution](#quickstart-native-design-and-execution)
- [Compile and launch in Oracle 14c](#compile-and-launch-in-oracle-14c)
- [AI-assisted authoring](#ai-assisted-authoring)
- [CLI toolkit](#cli-toolkit)
- [Screenshots](#screenshots)
- [Architecture and repository layout](#architecture-and-repository-layout)
- [Preservation and current limits](#preservation-and-current-limits)
- [Development checks](#development-checks)
- [Key Documentation Links](#key-documentation-links)
- [License](#license)

## How an app is built: prompt-driven, rules-first, owner in the loop

```mermaid
flowchart LR
  subgraph AGENT["Agent: define, author, build"]
    direction TB
    U["Owner + coding agent<br/>(GitHub Copilot, Claude Code, ...)<br/>prompts and interview"]
    R["Rules + acceptance criteria<br/>one JSON per app<br/>HTML rules report"]
    S1{{"Owner reviews and<br/>signs off the rules"}}
    X["Source as text<br/>SQL, form and menu XML, .pld"]
    B["Agent build<br/>skills, Python tooling,<br/>Oracle 14c utilities"]
    A[".fmb / .mmb / .pll"]
    U --> R --> S1 --> X --> B --> A
  end
  AUTH(["Owner<br/>authentication"])
  subgraph OWNER["Owner: compile, accept"]
    direction TB
    C["Compile against the<br/>DEV database"]
    D[("DEV Oracle<br/>database")]
    RT["Local 14c runtime<br/>.fmx / .mmx in FSAL"]
    T["Database and form tests<br/>by rule ID<br/>HTML test report"]
    S2{{"Owner UAT on the same<br/>acceptance criteria"}}
    C --> D
    C --> RT --> T --> S2
  end
  L["Retrospective<br/>lessons into the skills<br/>new work into the backlog<br/>then refine and rebuild"]
  AGENT --> AUTH --> OWNER --> L
```

## The Rust workbench: quick preview without Oracle installed

A native Rust development workbench for **Oracle Forms & Reports**: open existing artifacts, convert them to XML, design and modify forms, run them against a database, and compile and view the updated forms in **Oracle Fusion Middleware**. XML and PL/SQL also make the workflow accessible to AI coding agents.

**The milestone: a working form-authoring loop across two runtimes.** Forms designed or edited as XML can be previewed and executed by the Rust runtime, then converted to FMB, compiled to FMX, and launched in the real Oracle Forms 14c client through the optional reference environment. Employee Directory, Orders, and Sales have exercised this pipeline; detailed evidence and remaining gaps are in the [implementation status](docs/plans/cancelled/10-NEXT-PHASE-SESSION-PROMPT.md).

The native workbench requires **no JVM, Node.js, Oracle Forms installation, or Oracle Client libraries**. Official Oracle conversion, compilation, and desktop execution use a separate, optional toolchain.

## From an existing application to an updated running form

1. **Open and understand.** Browse `samples/` (and any read-only `OFW_FORMS_PATH_EXTRA` folders configured in `.env`) or upload artifacts. Inspect the object navigator, form canvas, properties, XML, triggers, program units, menus, libraries, and report definitions. Use official converters when a fuller XML representation is needed than direct binary extraction provides.
2. **Create or modify.** Use the Data Block & Layout Wizard to create a named form or add/replace a block, discover database table columns, and generate form or tabular layouts. Edit supported geometry, labels, colors, and properties in Layout mode. Author XML and PL/SQL directly with your editor or an AI coding agent.
3. **Save the definition.** **Save Form** updates the form's one XML file, `samples/<module>_fmb.xml`, in place. Binary `.fmb` sources are never modified. **Save Record** is a separate database action during runtime.
4. **Preview in Rust (standalone).** Use **Preview in Rust** (above the form) or **▶ Rust Preview** (in the form toolbar) to run native form sessions against Oracle Thin (Service/SID/TNS + PL/SQL OUT-bind calls), SQLite, or Mock. Track 2 (`Plan 11`) adds multi-form navigation (`CALL_FORM`/`OPEN_FORM`/`NEW_FORM` with persistent DB session & `:GLOBAL.*` carry-over), `LOGON`/`LOGOUT`/`ON-LOGON`, password-redacted `FORMS_DDL` role recovery, `formsweb.cfg` `otherparams`, and WebUtil client/file/host equivalents (`webutil.rs`). An upfront notice links directly to **Launch in 14c** when full Oracle Forms rendering or unimplemented built-ins are needed.
5. **Compile or launch in Oracle 14c.** Use **Build → Compile Only (14c)** to save XML, convert to FMB, compile `.fmx` against local `FREEPDB1` or a non-local **Target database**, and deploy to WebLogic (`forms_apps/<app_name>/`) without opening FSAL. Choose **Build → Build & Compile (14c)** to also launch FSAL immediately, or **Run / Preview → Launch in 14c** to open an already-compiled `.fmx` directly via FSAL.
6. **Compare and iterate.** Compare a baseline with multiple forms or uploaded versions in Form Diff, review structural and layout changes, and compare the Rust preview with the real Oracle window.

```mermaid
flowchart TD
    Dev["1. Author or Modify Source<br/>(*_fmb.xml, *_mmb.xml, *_olb.xml, *.pld, *_report.xml)"] --> Inner

    subgraph Inner["2. Rust Native Inner Loop (Zero Containers)"]
        direction TB
        Designer["Web IDE (:7070) & CLI<br/>ROS.60050 / XML inspect, SVG Designer, PL/SQL Studio"]
        RustPreview["Preview in Rust (FormSession / Reports)<br/>Oracle Thin, SQLite, or Mock"]
        RustBin["Build Binary (Rust) & Parity Check<br/>RosBinaryWriter (offline round-trip only)"]
        Designer --> RustPreview --> RustBin
    end

    Inner -->|Revise XML / PLD| Dev
    Inner -->|Ready for Oracle 14c| S1

    S1["3. Stage 1: Validate XML (forms-14c.xsd)<br/>validate_forms_xml.py"] --> S2["4. Stage 2: Build 14c Binaries (logon=no)<br/>XML2Forms / build_dependency_manifest.py"]
    S2 --> DBChoice{Target DB for Stage 3<br/>frmcmp_batch?}

    DBChoice -->|Local Testbed| Local["5a. Compile / Preview vs. FREEPDB1<br/>Web UI: Compile Only (14c) / Build & Compile (14c)<br/>CLI: run_form.py / compile_form.py"]
    DBChoice -->|Dev DB Server| DevDB["5b. Compile vs. Dev Database<br/>Web UI: Target database field<br/>CLI: compile_form.py -u user@db / compile_from_manifest.py"]

    Local --> Publish["6. Deploy to forms_apps/&lt;app_name&gt;/<br/>(.plx, .mmx, .fmx)"]
    DevDB --> Publish
    Publish --> FSAL["7. Live Oracle Desktop<br/>Launch in 14c / launch_fsal.py (FSAL)"]
```

## Capabilities and formats

| Area | Available workflow |
|---|---|
| Forms (`.fmb`, Forms2XML `.xml`) | Contiguous `ROS.60050` binary decoding (`ros_props.rs`, `parent_vptr` + `0x0c` wrappers, `0x0505` B-tree PL/SQL) or schema-preserving XML (`RawXmlNode`, `extra_attrs`/`extra_children`); SVG preview, property/layout editing, wizard authoring, in-place XML saves, offline `ROS.60050` binary build (`export-binary`), native execution, and Oracle 14c `XML2Forms`→`frmcmp_batch`→FSAL deployment. |
| Menus (`.mmb`, menu XML) | Parse/inspect structure, attach menu modules to forms, view `MenuItem` PL/SQL (`0x01d0` / `MenuItemCode`) in PL/SQL Studio, export `_mmb.xml` / offline `ROS.60050` `.mmb`, or convert via Oracle 14c (`Forms2XML`). A dedicated standalone visual menu-tree editor/inspector and UI `Save Form` for `.mmb` remain outstanding. |
| Object libraries (`.olb`, object-library XML) | Native `ROS.60050` extraction/inspection (including compact 8 KB `.olb`), inheritance resolution, `_olb.xml` / offline `ROS.60050` `.olb` export, and Oracle 14c conversion. No standalone visual OLB editor. |
| PL/SQL libraries (`.pld`, `.pll`) | Native `ROS.60050` `.pll` & `.pld` parsing, source inspection in PL/SQL Studio, `.pld` export (`export-xml`), and Oracle 14c `convert_pll.py` conversion. Authoring/refactoring edits `.pld` text directly (UI `Save Form` is form-only). |
| Reports (report XML, `.rdf`, `.rpt`) | Native `ROS.60050` `.rdf` parsing (`parse_rdf_report`), `_rdf.xml` export, offline `write_rdf_report` via CLI (`export-binary`), Oracle 14c `rwconverter` conversion (`convert_rpt.py`), parameterized data-model execution, HTML5 report preview, and browser print/PDF. Native export covers the modeled data definition rather than full Oracle paper-layout editing. |
| Form Diff | Baseline versus multiple targets/uploads, scoped trigger and model changes, and geometry comparison at a shared scale. CLI supports pairwise diffs. |
| PL/SQL Studio | Source browsing (`Form`, `Block`, `Item`, `PropertyClass`, `MenuItem` triggers & program units), split view, code analysis, and runtime diagnostics for the implemented PL/SQL subset. |
| Database access | Pure-native Oracle Thin, embedded SQLite, and explicit Mock backend. An optional SQL*Plus testbed driver is also available. |

> **What is `ROS.60050`?** `ROS` stands for Oracle's **Resource Object Store**, the binary container format whose `ROS.60050` ASCII header sits at offset `0x00` of Oracle Forms source binaries (`.fmb`, `.mmb`, `.olb`, and `.pll`). Although commonly associated with Forms 6i, Oracle Forms 14c (`XML2Forms` / `frmbld`) still writes `ROS.60050` source binaries (distinct from compiled `.fmx`/`.mmx`/`.plx` runtime executables and Oracle Reports `.rdf` files). XML/`PLD` workflows in this workbench do not require binary parsing at all; `crates/oracle-forms-binary` decodes `ROS.60050` (and `.rdf`) directly in Rust so you can inspect legacy or 14c binary files offline with no Oracle install.

Native `ROS.60050` binary parsing (`oracle-forms-binary`) is structurally accurate across most sample forms/menus, while `Forms2XML` (`Convert via Oracle (14c)`) remains authoritative when complete Oracle XML attribute fidelity is required. `RosBinaryWriter` (`Build Binary (Rust)` / `export-binary`) emits `ROS.60050` binaries for **offline Rust round-trip testing**—it does not emit Oracle's `0x3000..0x8000` internal dictionary tables, so deploying to Oracle Fusion Middleware always compiles from XML/PLD through Oracle 14c (`XML2Forms` → `frmcmp_batch`). Native execution interprets the supported form model and PL/SQL subset; it does not produce `.fmx` executables.

## Quickstart: native design and execution

From the repository root, with Rust and Cargo installed:

```bash
cargo run -p oracle-forms-server
```

Open **[http://127.0.0.1:7070](http://127.0.0.1:7070)**. Use **Browse / Open** to select `ofw_demo_employees_fmb.xml`, `orders_fmb.xml`, or your own artifact. Enter **Layout** mode to edit, or open **Wizard** to generate a form/block. Click **Save Form** to update the form's XML file.

To exercise a standalone form in Rust, click **Preview in Rust** (or **▶ Rust Preview** in the form toolbar), review the limitations notice, choose a backend, and click **Connect & Run**. SQLite and Mock support offline work. Oracle Thin connects directly to your database; the local reference database uses `localhost:1521/FREEPDB1`. Supply your database credentials in the login dialog. Database-connected compilation in **Build & Compile (14c)** has separate credential fields.

For server configuration, environment credential opt-in, custom ports, and runtime details, see [HOW-TO-RUN.md](HOW-TO-RUN.md).

## Compile and launch in Oracle 14c

- **Compile Only (14c)** (`Build → ⚡ Compile Only (14c)`) saves the current form XML, converts to FMB, compiles `.fmx` against local `FREEPDB1` or any container-reachable **Target database** (TNS alias or `host:port/service`), and deploys to WebLogic (`forms_apps/<app_name>/`) without launching FSAL.
- **Build & Compile (14c)** (`Build → 🔨 Build & Compile (14c)`) runs the same build/compile/deploy pipeline and launches the FSAL Java desktop window **on the computer running the Rust server**.
- **Launch in 14c** (`Run / Preview → 🚀 Launch in 14c` or **🚀 14c**) runs an already-compiled `.fmx` deployed under `OFW_FORMS_APPS_DIR/<OFW_APP_NAME>/` or `<OFW_ORACLE_HOME>/forms/` directly via FSAL. It shows whether the currently open source form matches a deployed `.fmx` or needs compilation first.

This optional path needs Python 3, Podman, a provisioned and running Forms 14c/WebLogic installation, host Java 17+, the FSAL launcher JAR, and access to any referenced database schema, menus, or libraries. Oracle installers must be supplied separately. The dialog includes a dependency checklist and setup/startup instructions; it does not install the stack automatically. See the [Oracle automation plugin](plugins/oracle-forms/README.md) and [Forms & Reports testing guide](plugins/oracle-forms/.apm/skills/setting-up-oracle-testbed/references/forms-and-reports-testing-guide.md).

**Validated platforms.** The reference stack has been run on two hosts:

- **macOS (Apple Silicon):** Podman machine with Rosetta 2 for the `linux/amd64` Forms image. This is the original path, documented in [podman-setup-guide.md](plugins/oracle-forms/.apm/skills/setting-up-oracle-testbed/references/podman-setup-guide.md) and [the Mac setup guide](plugins/oracle-forms/.apm/skills/setting-up-oracle-testbed/references/podman-setup-guide.md).
- **Windows 11 (x86-64):** everything runs inside an Ubuntu WSL2 distribution with no emulation: Podman and the containers, Python, Java 21, and the Rust app itself. This is the recommended Windows setup, and it needs no Visual Studio. Verified: Forms 14.1.2 installed; Oracle Database 23ai Free running with seeded data; the WebLogic Forms server on port 7001; the Rust app building and serving on port 7070 in WSL; **Save & launch in Oracle** converting, compiling, and opening a sample form (`ofw_demo_employees`) with live database rows; `launch_fsal.py` run from the Ubuntu shell; and the AGENTS.md gate in WSL (`cargo check` with 0 errors, `cargo test` with 128 passed and 0 failed, and `node --test tests/ui_*.test.cjs` with 25 passed and 0 failed). The ordered steps are in [the clean-clone checklist](plugins/oracle-forms/.apm/skills/setting-up-oracle-testbed/references/clean-clone-checklist.md), the setup log and troubleshooting are in [windows-podman-status-log.md](plugins/oracle-forms/.apm/skills/setting-up-oracle-testbed/references/windows-podman-status-log.md), and the skill runbook is [windows-podman-setup.md](plugins/oracle-forms/.apm/skills/setting-up-oracle-testbed/references/windows-podman-setup.md). A native Windows build of the app (Visual Studio and C++) was tried first and was a red herring: it took far more setup and was slower, so do not use it. The record is in [DEPENDENCIES.md](DEPENDENCIES.md) section 3.1.

Also verified in WSL (2026-11-14): `health_check.py`, `compile_form.py`, `convert_fmb.py --check`, `ofw_sales.fmb`, the `frmbld` GUI through WSLg, and a cold stop and start with `start_testbed.py`. Artifact conversions are tested by `plugins/oracle-forms/.apm/skills/converting-oracle-artifacts/scripts/test_conversions.py` (9 PASS, 2 BLOCKED, 1 SKIP; results in that skill's `SKILL.md`).

Use database-connected compilation for PL/SQL that references schema objects. Offline compilation is an explicit option and can fail on unresolved database objects. A successful compile or launch establishes a pipeline result; visual and behavioral comparison is still required.

The same pipeline can be driven from the terminal once the reference environment is configured:

```bash
# Check the configured containers, servlet, and database
python3 plugins/oracle-forms/.apm/skills/setting-up-oracle-testbed/scripts/health_check.py

# Convert a binary form to Oracle XML using the reference converter
python3 plugins/oracle-forms/.apm/skills/converting-oracle-artifacts/scripts/convert_fmb.py samples/simple_module.fmb

# Convert XML, compile with a supplied database logon, and launch interactive FSAL
# Set OFW_PREVIEW_DB_LOGON in your environment; do not store it in project files.
python3 plugins/oracle-forms/.apm/skills/compiling-and-running-oracle-forms/scripts/run_form.py \
  samples/ofw_sales_fmb.xml --compile-from-env --interactive
```

## AI-assisted authoring

Forms can be authored as reviewable **XML and PL/SQL files**, allowing an AI coding agent to create a new form or modify an existing one using the repository's models, samples, CLI, and [Oracle automation skills](plugins/oracle-forms/README.md). The Rust UI provides the visual editing and execution loop, and the optional Oracle stack validates conversion, compilation, and actual Oracle rendering. This workflow uses your coding agent; an embedded chat or AI generation service is not required or currently provided by the UI.

For example, ask a coding agent:

> Create a sales-entry form as Forms XML using the existing samples and my schema. Add order and line blocks, labels, navigation buttons, and the required PL/SQL triggers. Preserve the source form, save a new XML artifact, inspect the changes, and explain unsupported behavior. Validate it in the native runtime, then use the configured Oracle reference environment to compile and preview it.

Provide the real schema and intended behavior, review generated SQL/PL/SQL, and validate both runtimes. The wizard discovers columns; neither it nor successful compilation guarantees that generated business logic is correct. [AGENTS.md](AGENTS.md) describes the authoring, preservation, credential, and verification rules for agents.

## CLI toolkit

```bash
# Inspect the modeled artifact as JSON for human or agent tooling
cargo run -p oracle-forms-cli -- inspect samples/orders_fmb.xml --json

# Inspect a binary artifact (prefers sibling XML when present)
cargo run -p oracle-forms-cli -- inspect samples/simple_module.fmb

# Extract PL/SQL sidecars
cargo run -p oracle-forms-cli -- dump-sql samples/orders_fmb.xml -o ./extracted-sql

# Compare two form definitions
cargo run -p oracle-forms-cli -- diff samples/orders_fmb.xml samples/claims_fmb.xml --json

# Query directly using Oracle Thin; set OFW_DB_USER / OFW_DB_PASSWORD first
cargo run -p oracle-forms-cli -- query samples/test_db_fmb.xml --backend oracle-thin
cargo run -p oracle-forms-cli -- query samples/orders_fmb.xml --backend mock

# Inspect and render a report with the native engine
cargo run -p oracle-forms-cli -- report inspect samples/ofw_employee_directory_report.xml
cargo run -p oracle-forms-cli -- report run samples/ofw_employee_directory_report.xml --backend mock -o ./report.html
```

`export-xml` (summary XML, `.pld`, or `_rdf.xml`) and `export-binary` (offline `ROS.60050` `.fmb`/`.mmb`/`.olb`/`.rdf` round-trip binaries) are also available in the CLI and the UI's grouped **Export / Convert**, **Build**, and **Run / Preview** menus. Use the UI's original-XML patch path (`Save Form`) or official converters (`Convert via Oracle (14c)`) when full attribute preservation is required, and use **Build & Compile (14c)** (`XML2Forms` → `frmcmp_batch`) to produce Fusion Middleware `.fmx` executables.

## Screenshots

### A modern Forms 14c app built with the skills (FEL example)

The [FEL example app](examples/fel/README.md) running in Oracle Forms 14c (FSAL): standard Forms items styled
with the BC Design System theme, plus two Java beans from `building-forms-java-components`: the white header
with the gold border, and a full-width process bar that shows where a request is (like a Dynamics 365
business process bar). The database enforces every rule; the look is presentation only.

![FEL search: loan requests with status colours](examples/fel/screenshots/01-search-loan-requests.png)

| Draft | Submitted | Rejected |
|---|---|---|
| ![Draft request](examples/fel/screenshots/02-request-draft.png) | ![Submitted request](examples/fel/screenshots/03-request-submitted.png) | ![Rejected request](examples/fel/screenshots/04-request-rejected.png) |

The process bar's states, drawn headless by the component's build (no Forms needed):

![Process bar states](examples/fel/screenshots/05-process-bar-states-preview.png)

How: [modern look and design system](plugins/oracle-forms/.apm/skills/compiling-and-running-oracle-forms/references/modern-look-and-design-system.md) and [Java components](plugins/oracle-forms/.apm/skills/building-forms-java-components/SKILL.md).

### Workflow navigation instead of tabs (CSC example)

The [CSC example app](examples/csc/README.md) replaces a many-tab screen with the stage bar: each chevron shows
only its stage's section, the record's status and the user's role choose where it opens, and the gold
underline shows the section being viewed. Every refusal names its business rule (`CSC-BR-008: ...`); the
24 rules, each with acceptance criteria, are tied to the database and to 43 passing tests (35 database,
8 form) in HTML rules and test reports; the owner reviewed and signed off the rules, then UAT, with the
same criteria ([UAT checklist](examples/csc/UAT-CHECKLIST.md)).

![CSC stage bar: states and the section shown](examples/csc/screenshots/07-process-bar-states-preview.png)

### The native workbench and the Oracle reference workflow

Current captures of the native workbench and the Oracle reference workflow. Rust and Oracle use different themes, zoom, and date formatting; these screenshots demonstrate the workflow rather than exact visual parity.

### Sales orders and line items

Native Sales runtime showing database records, tab pages, and master-detail blocks.

![Sales orders and line items](docs/screenshots/workbench/sales-orders-runtime.png)

### PL/SQL Studio

Trigger and program-unit navigation with source and the property palette.

![PL/SQL Studio](docs/screenshots/workbench/plsql-studio.png)

### Reports Engine

Employee Directory report preview, grouped totals, data model, and print/PDF controls.

![Reports Engine](docs/screenshots/workbench/reports-engine.png)

### Designer with PL/SQL drawer

Employee Directory design alongside the selected program unit.

![Designer with PL/SQL drawer](docs/screenshots/workbench/plsql-split-drawer.png)

### Native Employee Directory runtime

Live Oracle Thin session with record navigation and calculated display fields.

![Native Employee Directory runtime](docs/screenshots/workbench/live-run-oracle-23ai.png)

### XML source inspection

Selected block XML alongside its data-source and layout properties.

![XML source inspection](docs/screenshots/workbench/xml-source.png)

### Structural and visual Form Diff

Baseline and comparison selection with block and item changes.

![Structural and visual Form Diff](docs/screenshots/workbench/form-diff.png)

### Save and launch in Oracle

Versioned XML save, compilation mode, connection fields, and environment checks. Compilation and runtime logon are separate.

![Save and launch in Oracle](docs/screenshots/workbench/oracle-preview-launcher.png)

---

## Architecture and repository layout

```text
├── Cargo.toml                # Virtual workspace root
├── crates/                   # Pure Rust multi-crate workspace
│   ├── oracle-forms-core/    # Canonical AST models, sidecars, geometry
│   ├── oracle-forms-xml/     # quick-xml streaming parser (XML & PLD)
│   ├── oracle-forms-binary/  # ROS 60050 stream & heuristic binary extractor
│   ├── oracle-forms-db/      # Direct DB query engine (Oracle 23ai, SQLite, Mock)
│   ├── oracle-forms-plsql/   # PL/SQL lexer, parser, AST, and code analysis
│   ├── oracle-forms-runtime/ # Form sessions, interpreter, reports evaluation/rendering
│   ├── oracle-forms-cli/     # Inspect, export, diff, query, and reports CLI
│   └── oracle-forms-server/  # Axum APIs, editing/saving, sessions, optional Oracle bridge
├── ui/                       # Vanilla HTML/CSS/JS frontend
├── samples/                  # Shared fixtures and one saved XML per form
├── examples/csc/             # Second example app (civic service cases): chevron sections instead of tabs, rules catalogue, rule-tagged tests
├── examples/fel/             # Example app (field equipment loans): SQL, data, Forms generator, tests; setup in examples/fel/README.md (samples/ stays the workbench's fixture folder)
│
├── plugins/oracle-forms/     # Agent skills for Oracle Forms & Reports 14c (the single source of truth for setup how-to)
│   ├── .apm/skills/
│   │   ├── setting-up-oracle-testbed/       # Podman, Forms 14c, database, Rust app: references/ has every setup page (start: clean-clone-checklist.md)
│   │   ├── connecting-to-oracle-databases/  # tnsnames.ora aliases (manage_tns.py), connection checks (check_tns.py), Instant Client and env vars (check_client_env.py), ORA- errors
│   │   ├── working-with-oracle-database-objects/ # Tables, views, packages, users, roles, security; SQL templates, run_sql_file.py, csv_to_inserts.py, inspect_db_objects.py
│   │   ├── converting-oracle-artifacts/     # Forms2XML, XML2Forms, PLL, Reports converters; Forms XML schema extraction
│   │   ├── compiling-and-running-oracle-forms/ # XML schema validation, headless compiler, live desktop FSAL runner
│   │   ├── testing-oracle-forms-apps/       # Test a running form end to end: UI scenarios (trace + SQL), Robot Framework on host and in a headless container
│   │   ├── building-forms-java-components/  # Java beans for Bean Area items: component factory, build against frmall.jar, PNG preview, deploy to forms/java + formsweb.cfg
│   │   ├── testing-forms-parity/            # Oracle 14c vs the Rust workbench: compile, servlet, query parity
│   │   └── comparing-forms-features/        # Feature and built-in compatibility scoring
│   └── README.md
│
├── plugins/oracle-apex/      # Separate APM plugin for isolated APEX testbed & Forms-to-APEX modernization
│   ├── .apm/skills/
│   │   ├── setting-up-oracle-apex-testbed/     # Preflight, dry-run setup, redacted health check, safe stop (apex-* only)
│   │   └── modernizing-oracle-forms-to-apex/   # APEXlang + SQLcl methodology, contract validator, caller-contract check
│   └── README.md
│
├── oracle-reference-stack/   # Podman image recipe, installer templates, config and provisioning scripts, seed SQL (map: references/oracle-reference-stack-map.md)
├── tests/                    # Rust conformance tests, Python runner tests, frontend tests
├── docs/                     # plans/ (roadmap, status, UI backlog) and screenshots/
├── temp/                     # [GITIGNORED] Local work files, conversion test output, logs
├── .agent/rules/             # Mandatory agent rules (read before working)
│
├── start_testbed.py          # Start and confirm the containers and the Rust app: python3 start_testbed.py
├── README.md                 # This file
├── architecture.md           # Where Oracle Fusion Middleware and the Rust app run, how they fit together, repository map
├── AGENTS.md                 # Operational guidelines and constraints for AI agents
├── CLAUDE.md                 # Points Claude to AGENTS.md, the rules, and architecture.md
├── DEPENDENCIES.md           # Rust toolchain and crate bill of materials (Oracle stack: the setup skill)
└── HOW-TO-RUN.md             # Run the Rust server, the CLI, and forms live
```

## Preservation and current limits

Save Form updates the form's one XML file in place and never modifies a binary `.fmb`. If only the lossy model summary is available and the XML file already exists, it writes a numbered `_edited_<n>_fmb.xml` instead, so a complete XML is never replaced by a partial one. Item edits can patch the original XML while retaining unmodeled content (`patchedOriginal`); newly authored forms, structural regeneration, and binary-derived exports may use a potentially lossy model summary (`summary`). The Oracle launcher stages its own copy and logs compatibility adjustments before conversion. Generated FMB/FMX staging files remain under ignored `temp/`.

Remaining work includes exact Oracle font/theme/zoom/DPI parity, persistence of UI-only font edits, broader built-in and dependency coverage, complex tab/overlay behavior, a dedicated menu inspector, and full report layout round trips. See the [roadmap](docs/plans/done/06-IMPLEMENTATION-ROADMAP-AND-MILESTONES.md) and [continuation status](docs/plans/cancelled/10-NEXT-PHASE-SESSION-PROMPT.md) for completed, partial, and unverified work.

## Development checks

Run from the repository root:

```bash
cargo check
cargo test
node --test tests/ui_*.test.cjs
python3 tests/test_reference_pipeline.py
```

Node is only used here for frontend regression tests; the native application has no Node build or runtime requirement. Reference-pipeline unit tests are separate from live Oracle compilation and runtime checks.

## Key Documentation Links

- **[Start here: clean-clone checklist](plugins/oracle-forms/.apm/skills/setting-up-oracle-testbed/references/clean-clone-checklist.md)**: Ordered steps from a fresh `git clone` to a running testbed, on macOS and on Windows (Ubuntu WSL2).
- **[How to Run Native Viewer & CLI](HOW-TO-RUN.md)**: Server configuration, custom ports, CLI commands, and desktop FSAL runner.
- **[Windows status log (WSL2)](plugins/oracle-forms/.apm/skills/setting-up-oracle-testbed/references/windows-podman-status-log.md)**: Status log, prerequisites, memory budget, and troubleshooting log for the verified Windows path. The runbook is `windows-podman-setup.md` next to it.
- **[Oracle Forms APM Plugin](plugins/oracle-forms/README.md)**: APM skills for setup, database connections, database objects and security, conversion, compilation, and live desktop execution.
- **[Oracle APEX APM Plugin](plugins/oracle-apex/README.md)**: Separate APM plugin for isolated APEX Podman testbed management (`setting-up-oracle-apex-testbed`) and evidence-based Forms-to-APEX modernization (`modernizing-oracle-forms-to-apex`). Live APEX containers and pilot migration are not yet verified.
- **[Database connections](plugins/oracle-forms/.apm/skills/connecting-to-oracle-databases/SKILL.md)**: `tnsnames.ora` aliases, checking a connection from the Forms container, SQL*Plus, Oracle Instant Client, connection errors and supported database versions.
- **[Database objects and security](plugins/oracle-forms/.apm/skills/working-with-oracle-database-objects/SKILL.md)**: SQL templates for every object type, running repository `.sql` files, loading CSV data, users, roles and defense-in-depth security, schema inspection.
- **[Java components for Forms](plugins/oracle-forms/.apm/skills/building-forms-java-components/SKILL.md)**: Scaffold a Java bean (for example a Dynamics-style process bar or a BC Design System header) from a template, compile it against `frmall.jar`, preview it as a PNG, deploy the jar to `forms/java` and a formsweb.cfg section, and drive it from PL/SQL. Used by FEL's header and request form.
- **[Testing Forms apps](plugins/oracle-forms/.apm/skills/testing-oracle-forms-apps/SKILL.md)**: Drive a running form in FSAL without screenshots (accessibility tree, `java.awt.Robot`, a test-mode trace, SQL), business scenarios with refusal cases, Robot Framework suites on the Mac or in a `linux/amd64` Xvfb container, test screenshots.
- **[Key findings for building and testing Forms apps](AGENTS.md#building-and-testing-forms-apps-key-findings)**: role-based UI is presentation, not access control; `otherparams` for form parameters; font size units; key maps; headless test lessons; generated test passwords.
- **[Containers and networks](architecture.md#containers-and-networks-including-the-test-runner)**: the Forms, database and test-runner containers, the two Podman networks, and why attaching a network needs a Forms restart.
- **[CSC example app](examples/csc/README.md)**: Civic Service Cases, a six-stage case workflow where the chevrons replace tabs; 24 business rules tied to the database and to 35 tagged tests, with HTML rules and test reports and owner sign-off. Setup: `examples/csc/SETUP.md`.
- **[Business rules and tests](plugins/oracle-forms/.apm/skills/testing-oracle-forms-apps/references/business-rules-and-tests.md)**: rules and their acceptance criteria first, in one JSON with the owner's review and UAT results; rule IDs in database errors and tests; `manage_rules.py` check, report, review, uat, checklist and sign-off. Owner guide: [owner-signoff-and-uat-guide.md](plugins/oracle-forms/.apm/skills/testing-oracle-forms-apps/references/owner-signoff-and-uat-guide.md); test layers: [test-layers-and-coverage.md](plugins/oracle-forms/.apm/skills/testing-oracle-forms-apps/references/test-layers-and-coverage.md).
- **Skills from other repositories**: authoring audits, `orchestrating-agent-work` and `cli-agent` come from `richfrem/agent-plugins-skills`; the theme and BC Sans from `richfrem/bc-gov-design-system`.
- **[FEL example app](examples/fel/README.md)**: A small Forms 14c app built with these skills: owner/role/VPD database with five fictional test accounts, BC design system theme, search and request forms, menu, database tests and UI scenarios. Setup: passwords in `.env`, `examples/fel/install.sh`, `examples/fel/forms/build_forms.sh`. It lives in `examples/` because `samples/` is the fixture folder the Rust workbench scans.
- **[Native Rust Workbench Architecture](plugins/oracle-forms/.apm/skills/setting-up-oracle-testbed/references/native-rust-workbench-architecture.md)**: Active system architecture, delivered capabilities, and technical roadmap.
- **[System Dependencies & SBOM](DEPENDENCIES.md)**: Complete dependency audit for Rust workspace, Podman container, and host systems.
- **[Running Official Forms Builder GUI](plugins/oracle-forms/.apm/skills/setting-up-oracle-testbed/references/forms-builder-gui.md)**: Launching native Oracle Forms Builder (`frmbld`) for visual ground-truth comparison: verified on Windows 11 inside WSL2 (WSLg), original method on macOS via XQuartz (12c; the 14c command is not yet verified on a Mac).
- **[Forms & Reports 14c Testing Guide](plugins/oracle-forms/.apm/skills/setting-up-oracle-testbed/references/forms-and-reports-testing-guide.md)**: Full verification blueprint for Forms 14c, Reports Server, FSAL live execution, and 23ai Database integration.
- **[System Architecture](architecture.md)**: Data pipelines, crate contracts, coordinate math, and sequence diagrams.
- **[Vision](docs/vision.md)**, **[roadmap](docs/plans/ROADMAP.md)** and **[plans board](docs/plans/README.md)**: agent skills for building, testing and modernizing Forms 14c apps, proven on the example apps; plans as a kanban (backlog, in progress, done, cancelled). The native Rust workbench track is closed ([cancelled](docs/plans/cancelled/README.md)).
- **[Agent Guidelines](AGENTS.md)**: Rules and invariants for automated coding agents.
- **[Setup index](plugins/oracle-forms/.apm/skills/setting-up-oracle-testbed/references/index.md)**: Every setup, run, test, and troubleshooting page in one list.

---

## License

This project is dual-licensed under [MIT](LICENSE-MIT) or [Apache-2.0](LICENSE-APACHE).
