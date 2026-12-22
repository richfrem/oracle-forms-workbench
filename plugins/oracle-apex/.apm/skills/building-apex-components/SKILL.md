---
name: building-apex-components
description: "Designs, scaffolds, validates, and documents reusable Oracle APEX 26.2 UI components (Template Components and Custom Plug-ins using HTML/CSS/JS) as the web-native equivalent of Oracle Forms Java Beans / PJCs (building-forms-java-components). Use when a native APEX region cannot draw the required UI (such as pointed workflow chevrons, custom status badges, timelines, or bespoke interactive widgets). Not for Forms 14c Java VBeans (use building-forms-java-components), APEX testbed setup (use setting-up-oracle-apex-testbed), or Forms-to-APEX migration planning (use modernizing-oracle-forms-to-apex)."
---

# Building APEX Components

Web-native counterpart to `building-forms-java-components` for **Oracle APEX `26.2`**. Prefers **native APEX regions → Template Components → Custom Plug-ins** (never Java).

## Contents
- [Constraints](#constraints) • [Quick start](#quick-start) • [Workflow](#workflow) • [Scripts and assets](#scripts-and-assets) • [Dependencies](#dependencies) • [Verification](#verification) • [References](#references)

## Constraints

1. **Display, not rules.** Components render state and emit untrusted user intent; database packages (`*_API`) and `DBMS_RLS` VPD enforce every rule and authorization check.
2. **Native first.** Check whether Universal Theme regions (Cards, Calendar, JET Gantt, `t-Timeline`, Side Nav, Wizard Progress List) solve the need before authoring a custom component.
3. **Never port Java `VBean` code.** Use **Template Components** (declarative HTML/CSS + substitution strings) for visual patterns and **Custom Plug-ins** (HTML/CSS/JS + PL/SQL) only for bespoke client interaction.
4. **Accessibility & sizing.** Include `role="status"` / `aria-label`, visible focus states, WCAG 2.2 AA contrast, and fluid widths (no clipped labels at `1280×720`).
5. **Pin `#APP_FILES#` static assets.** Never inline large shared stylesheets on every page when a static app CSS file works cleanly.
6. **Honest status.** Mark unverified live browser renders as `unverified`.

## Quick start

```bash
S=<skill-dir>/scripts
python3 $S/validate_component_spec.py assets/specs/process-chevrons.spec.json
```

## Workflow

1. **Select tier** using [template-components-vs-plugins.md](references/template-components-vs-plugins.md) (`native` → `template-component` → `plugin`).
2. **Write component spec JSON** declaring `name`, `tier`, `replaces_forms_bean`, `state_source`, `accessibility`, and `fallback_native`.
3. **Validate spec** with `scripts/validate_component_spec.py`.
4. **Author HTML/CSS/JS** starting from `assets/templates/` (and consulting pinned `oracle/skills` `apex/apexlang-26-2-inventory` for exact component metadata).
5. **Verify visually & structurally** via `testing-oracle-apex-apps` (Playwright / `/browser` at `1280×720` in a clean end-user session).

## Scripts and assets

| Path | Does |
|---|---|
| `scripts/validate_component_spec.py` | Validates APEX component spec JSON (`tier`, `state_source`, accessibility, native fallback, no forbidden DB/authz claims) |
| `assets/specs/process-chevrons.spec.json` | Example spec for pointed workflow chevrons replacing Forms `process_bar.jar` |
| `assets/templates/process-chevrons.css` | Reusable accessible pointed-chevron CSS (`clip-path: polygon(...)`, `✓` checkmarks, rejected/current/done states) |

## Dependencies
Python 3.9+ standard library only. See [DEPENDENCIES.md](DEPENDENCIES.md).

## Verification

```bash
python3 -m unittest discover -s tests -v  # run from skill root
```

Routing cases: `evals/evals.json`.

## References

- [template-components-vs-plugins.md](references/template-components-vs-plugins.md): choosing native APEX vs Template Component vs Custom Plug-in, static `#APP_FILES#` layout, and Forms bean migration guidance
