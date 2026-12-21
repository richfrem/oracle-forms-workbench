---
name: building-forms-java-components
description: "Scaffolds, builds, previews and deploys Java components (Java beans on a Bean Area item, the kind Oracle calls Pluggable Java Components) for Oracle Forms 14c apps. A component factory generates the Java classes from templates, compiles them against frmall.jar, renders a headless PNG preview, copies the jar to the Oracle Home forms/java folder, adds it to a formsweb.cfg section, and writes the Bean Area XML and PL/SQL to drive it. Use when a form needs UI that Forms items cannot draw, such as a process (stage) bar, a chart or a custom control. Not for compiling forms (use compiling-and-running-oracle-forms) or testing them (use testing-oracle-forms-apps)."
---

# Building Forms Java Components

Adds Java-drawn UI (`oracle.forms.ui.VBean` in a Bean Area item) to Oracle Forms 14c apps. Supports **Profile A (Lightweight: Bean + Painter)** and **Profile B (Structured: Bean + Model + Layout + Painter)**. Verified 2026-12-03 on macOS (Forms 14.1.2, FSAL, JDK 25 `--release 17`).

## Contents
- [Constraints](#constraints) • [Quick start](#quick-start) • [Workflow](#workflow) • [Scripts](#scripts) • [Dependencies](#dependencies) • [Verification](#verification) • [References](#references)

## Constraints

1. **Display, not rules.** A component shows state and reports clicks; the database enforces every rule. Never put a business rule only in Java. Custom events represent untrusted user intent.
2. **Compile with `--release 17`** against the Oracle Home's `frmall.jar` (Forms 14c is Java 17 bytecode). Do not ship `frmall.jar` or copy Oracle classes into your jar.
3. **Zero Oracle coupling in presentation layers.** Profile A puts drawing in a plain-AWT `<Class>Painter`; Profile B separates pure-Java `<Class>Model`, `<Class>Layout` (shared `LayoutResult` for painting and hit testing), and `<Class>Painter` so all three compile and test independently of `frmall.jar`.
4. **Deploy = jar in `<Oracle Home>/forms/java` + the jar in the `archive` of a formsweb.cfg section.** Use your own section (for example `[fel]`); never edit `[default]` or `[standaloneapp]`. Back up before changing (the script does).
5. **Generated source is the app's source**: keep it with the app (for example `examples/fel/components/`); build output goes to `$OFW_WORK_DIR/components`, outside the repository.
6. **Every property is a string**; validate safely without throwing on malformed input; clear stale selection on refresh; set them after the form starts (WHEN-NEW-FORM-INSTANCE or later).
7. Mark anything not run as not verified (Windows/WSL, the container runner, signed jars, JNLP/browser, deferred live FSAL tests).

## Quick start

```bash
set -a; source .env; set +a
S=plugins/oracle-forms/.apm/skills/building-forms-java-components/scripts
python3 $S/new_component.py --list
python3 $S/new_component.py --kind process-bar --name ProcessBar --package myapp.components --out <app>/components/process_bar
python3 $S/new_component.py --spec assets/specs/example-lightweight-status.json --out <app>/components/status_header
python3 $S/new_component.py --spec assets/specs/example-structured-timeline.json --out <app>/components/resource_timeline
python3 $S/build_component.py <app>/components/process_bar           # jar + PNG preview
python3 $S/deploy_component.py <app>/components/process_bar --config myapp --dry-run
```

## Workflow

0. Before scaffolding, ask the questions in [planning-and-reuse.md](references/planning-and-reuse.md): can native items do it, which screens need it, is it reusable.
1. Pick a kind (`--list`) or start from `blank`; scaffold with `new_component.py`. It writes the Java source, `component.json` and `FORMS-USAGE.md` (Bean Area XML, PL/SQL, trigger).
2. Change the painter; build with `build_component.py` and look at the PNG preview before touching Forms.
3. Add the Bean Area and the PL/SQL from `FORMS-USAGE.md` to the form ([forms-side.md](references/forms-side.md)); compile the form (compiling-and-running-oracle-forms).
4. Deploy with `deploy_component.py --config <section>` ([deploying-components.md](references/deploying-components.md)); run FSAL with `launch_fsal.py --config <section>`.
5. Prove it: the FSAL log shows "Downloading archive file <jar>"; the form traces what it set; tests use the trace and `DESCRIPTION` ([testing-components.md](references/testing-components.md)). Show the person the preview or the app.

## Scripts

| Script | Does |
|---|---|
| `scripts/new_component.py` | Component factory: kind templates in `assets/templates/<kind>/` -> Java source, `component.json`, `FORMS-USAGE.md` |
| `scripts/build_component.py` | `javac --release 17` against `frmall.jar`, jar with a Forms-style manifest, headless PNG preview |
| `scripts/deploy_component.py` | Copy the jar to `forms/java`, add it to a formsweb.cfg section, back up, check the server serves it |

Template kinds: `process-bar` (stage chevrons, BC Design System colours, click event, optional `SELECTED` stage for chevron navigation), `page-header` (BC-style app header with gold border), `side-nav` (dark left rail, click switches sections) and `blank` (text, one property, one event). Add a kind: a folder with `kind.json` and `__CLASS__*.java.tmpl` files ([component-factory.md](references/component-factory.md)).

## Dependencies
JDK 17+ (`javac`, `jar`, `java`), `frmall.jar` (compile time only), Python 3.8+ stdlib only (optional `jinja2>=3.1.6`). See [DEPENDENCIES.md](DEPENDENCIES.md) and [references/dependencies.md](references/dependencies.md).

## Verification

```bash
python3 $S/new_component.py --kind blank --name HelloBean --package demo.components --out "$OFW_WORK_DIR/components/src/hello_bean"
python3 $S/build_component.py "$OFW_WORK_DIR/components/src/hello_bean"     # no javac warnings, a PNG
```

Gates: [acceptance-criteria.md](references/acceptance-criteria.md). Routing cases: `evals/evals.json`.

## References

- [component-architecture.md](references/component-architecture.md): native vs Profile A (Lightweight) vs Profile B (Structured), server authority, trade-offs
- [layout-and-interaction.md](references/layout-and-interaction.md): shared `LayoutResult`, font metrics/scaling, clipping, overflow, focus/keyboard/accessibility, workspace patterns
- [property-and-event-contracts.md](references/property-and-event-contracts.md): `component-spec.json`, string validation, stale selection refresh, untrusted event payloads, native fallback
- [how-java-components-work.md](references/how-java-components-work.md): VBean, properties, events, the client/server split
- [forms-side.md](references/forms-side.md): Bean Area XML, SET/GET_CUSTOM_PROPERTY, WHEN-CUSTOM-ITEM-EVENT
- [deploying-components.md](references/deploying-components.md): forms/java, formsweb.cfg `archive`, caching, signing, the container runner
- [component-factory.md](references/component-factory.md): kinds, Profile A/B `.j2` templates, `--spec` validation, adding a kind
- [planning-and-reuse.md](references/planning-and-reuse.md): ask first whether a bean is worth it and whether it should be shared; candidate components
- [component-governance.md](references/component-governance.md): the reuse contract (no business rules, database access or authorization), catalogue and `scripts/component_catalogue.py build|check|contract`; decide first with the [component selection guide](../building-oracle-forms-apps/references/component-selection-guide.md)
- [testing-components.md](references/testing-components.md) • [dependencies.md](references/dependencies.md) • [acceptance-criteria.md](references/acceptance-criteria.md) • [building-forms-java-components-flow.mmd](building-forms-java-components-flow.mmd)
- Diagrams: [component-architecture.mmd](references/diagrams/component-architecture.mmd) • [component-selection.mmd](references/diagrams/component-selection.mmd) • [component-event-lifecycle.mmd](references/diagrams/component-event-lifecycle.mmd) • [component-testing-lifecycle.mmd](references/diagrams/component-testing-lifecycle.mmd) • [component-dependency-boundaries.mmd](references/diagrams/component-dependency-boundaries.mmd)
