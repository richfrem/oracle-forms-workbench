# oracle-apex Plugin

Generated following the repository's `authoring-plugins` and `oracle-forms` plugin conventions.

## Purpose
Provides isolated Oracle APEX testbed setup (Podman, Database Free, ORDS, APEX, SQLcl) and evidence-based Oracle Forms-to-APEX modernization workflows using Oracle's APEXlang format, reusable PL/SQL packages, pooled-session security verification, and platform-neutral behavioral equivalence testing.

Reuses `oracle-forms` skills (for example `converting-oracle-artifacts` and `testing-oracle-forms-apps`) by delegation only — zero scripts are copied or symlinked across plugins.

## Plugin Components
APM and Claude Code auto-discover primitives under `.apm/`. Do not list individual skills in `.claude-plugin/plugin.json`.

### Skills
- **`setting-up-oracle-apex-testbed`**: Isolated Podman testbed preflight (`apex_preflight.py`), idempotent provisioning plan/setup (`setup_apex.py`), redacted health checks (`apex_health_check.py`), and safe stop of owned resources (`stop_apex_testbed.py`). Keeps existing Forms containers, volumes, ports, and `.env` untouched.
- **`modernizing-oracle-forms-to-apex`**: Evidence-based Forms-to-APEX modernization using Oracle's APEXlang + SQLcl (not the desupported Migration Workshop): deterministic inventory/matrix/scenario contract validation (`validate_migration_artifacts.py`), caller-contract checks (`check_caller_contracts.py`), component mapping, pooled-session identity/VPD security guidance, transaction semantics, behavioral equivalence testing, and acceptance gates.
- **`testing-oracle-apex-apps`**: Companion to `testing-oracle-forms-apps` for APEX `26.2` / ORDS `26.3`: mandatory pooled-session `DBMS_RLS` VPD isolation proofs, DB API allow/deny checks, Playwright / `/browser` end-user screenshot checks, deterministic source-vs-APEX gap checking (`check_source_vs_apex_gaps.py`), and parity report validation (`check_parity_report.py --mode acceptance`).
- **`building-apex-components`**: Web-native counterpart to `building-forms-java-components`: designs and validates reusable APEX `26.2` Template Components & Custom Plug-ins (`validate_component_spec.py`, `process-chevrons.css`), enforcing native-first selection, accessibility, and zero Java/VBean code.

### Sub-Agents

### Hooks

## Directory Structure

```text
oracle-apex/
├── .apm/
│   └── skills/
│       ├── building-apex-components/
│       ├── modernizing-oracle-forms-to-apex/
│       ├── setting-up-oracle-apex-testbed/
│       └── testing-oracle-apex-apps/
├── .claude-plugin/
│   └── plugin.json
├── apm.yml
├── README.md
└── THIRD_PARTY_NOTICES.md
```

## Accreditation & Third-Party Notices
References Oracle's `oracle/skills` (`UPL 1.0`, pinned commit `c49153f27308b7cfafa2eb8c583bf22b18d20b88`) externally and acknowledges Monica Godoy's Oracle APEX modernization blog posts as conceptual inspiration without copying or redistributing archive files. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Status
- Initial plugin and skill scaffolding created from `apex-research` findings (Wave A0/structure).
- Live Podman APEX container provisioning, SQLcl APEXlang round-trip execution, and pilot migration (`examples/fel-apex/`) are **not yet executed / unverified** in this environment.
