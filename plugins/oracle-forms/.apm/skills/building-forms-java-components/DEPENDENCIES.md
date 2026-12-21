# Dependencies — `building-forms-java-components`

Per `.agent/rules/dependency-management.md`, skill dependencies are declared here at the skill root. Detailed setup and version notes live in [references/dependencies.md](references/dependencies.md).

## Mandatory

| Dependency | Type | Version / Constraint | Notes |
|---|---|---|---|
| Python | Runtime (scripts) | `>=3.8` (standard library only) | Zero mandatory third-party Python packages; no `.in`/`.txt` lockfile required. |
| JDK (`javac`, `jar`, `java`) | Build / test / preview | `>=17` (verified JDK 25 compiling `--release 17`) | Standalone Model/Layout/Painter/Test compile requires only JDK 17+. |
| `frmall.jar` | Compile-time only (`-cp`) | Oracle Forms `14.1.2` (Java 17 bytecode) | Needed only for compiling `<Class>.java` (`VBean`). Never bundled in component JARs or committed. |

## Optional

| Dependency | Type | Version / Constraint | Notes |
|---|---|---|---|
| `jinja2` | Python package (optional) | `>=3.1.6` | Not required. `scripts/new_component.py` uses `jinja2` (`StrictUndefined`) if installed; otherwise it uses its built-in strict stdlib subset renderer. |
| `@mermaid-js/mermaid-cli` (`mmdc`) + Chrome | Diagram rendering (optional) | `>=11.0` | Used to render `references/diagrams/*.mmd` to SVG/PNG. |
| Oracle Forms 14c testbed & FSAL | Runtime deploy/integration | `14.1.2` | Needed only for `deploy_component.py` and Layer D live FSAL testing. |
