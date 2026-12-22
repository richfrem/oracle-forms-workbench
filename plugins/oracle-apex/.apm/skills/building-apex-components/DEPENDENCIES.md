# Dependencies — `building-apex-components`

Per `.agent/rules/dependency-management.md`, skill dependencies are declared here at the skill root.

## Mandatory (Skill Scripts)

| Dependency | Type | Version / Constraint | Notes |
|---|---|---|---|
| Python | Runtime (scripts) | `>=3.9` (standard library only) | Zero third-party Python packages; no `.in`/`.txt` lockfile required. |

## Delegated Companion Skills (Not Copied)

| Skill | Plugin | Purpose |
|---|---|---|
| `building-forms-java-components` | `oracle-forms` | Source Forms Java Bean / PJC contracts, properties, events, and reuse governance |
| `modernizing-oracle-forms-to-apex` | `oracle-apex` | Forms-to-APEX mapping (`java-beans-to-apex.md`) and `oracle/skills` APEXlang routing |
| `testing-oracle-apex-apps` | `oracle-apex` | Browser visual checks (`1280×720`) and parity verification |
| `applying-bc-design-system` | global | Authoritative BC Design System tokens and BC Sans provenance |

## Optional / External Runtime
- `oracle/skills` (commit `c49153f27308b7cfafa2eb8c583bf22b18d20b88`, **UPL 1.0**): `apex/apexlang-26-2-inventory` for exact `template-component/` metadata.
- SQLcl `>=26.1` + Oracle APEX `26.2` (live import & runtime check).

## Verification Status
- `scripts/validate_component_spec.py` and unit tests: verified locally with Python 3 stdlib.
- Live deployment of `process-chevrons.css` into `FEL` App `108`: **pending**.
