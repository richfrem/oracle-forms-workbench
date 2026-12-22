---
name: setting-up-oracle-apex-testbed
description: "Provisions, checks, and stops an isolated Oracle APEX Podman testbed (Oracle Database Free or ADB Free, ORDS, APEX, SQLcl, and pinned upstream oracle/skills references) on macOS Apple Silicon, Linux, or Windows WSL2 without touching existing Oracle Forms containers, volumes, or databases. Use when checking APEX testbed prerequisites, selecting a topology, planning isolated ports/volumes/networks, checking ORDS/APEX/SQLcl health, or stopping APEX containers. Not for the Oracle Forms 14c testbed (use setting-up-oracle-testbed) or migrating Forms apps to APEX (use modernizing-oracle-forms-to-apex)."
---

# Setting Up Oracle APEX Testbed

Manages an **isolated** Oracle APEX development stack in Podman alongside (never inside) the Oracle Forms 14c testbed. **Status:** scripts and references are scaffolded; live APEX container provisioning and SQLcl round-trips are **not yet verified**.

## Contents
- [Constraints](#constraints) • [Quick start](#quick-start) • [Workflow](#workflow) • [Scripts](#scripts) • [Dependencies](#dependencies) • [Verification](#verification) • [References](#references)

## Constraints

1. **Explicit isolation.** Default to dedicated `apex-*` containers (full non-lite `database/free:latest` or `adb-free`), `apex-testbed-net`, loopback ports (`127.0.0.1`), and a restricted workspace/parsing schema. **Do not** install APEX 26.2 into `database/free:latest-lite` (`ORA-65047`, see [version-matrix.md](references/version-matrix.md)). Never stop or alter `forms-server-14c`.
2. **Approval before mutations.** `apex_preflight.py`, `apex_health_check.py`, and `setup_apex.py` (without `--apply`) are read-only / dry-run. Never run container creates, starts, stops, or pulls without owner approval.
3. **Zero secrets in output or git.** Never print passwords, tokens, or full environment dumps; read credentials only at runtime from an explicit git-ignored env file.
4. **Pin versions explicitly.** Pin Database, ORDS, APEX, SQLcl, container image tags/digests, and upstream `oracle/skills` refs; never edit generated APEXlang metadata versions by hand.
5. **macOS Apple Silicon first** (Podman VM + Rosetta for `linux/amd64` if needed); Windows WSL2 and Linux paths are documented as unverified until run.
6. **Honest status.** Mark every unrun check, topology, or platform as not verified.

## Quick start

```bash
S=<skill-dir>/scripts
python3 $S/apex_preflight.py                                      # read-only host/port/tool check
python3 $S/setup_apex.py --topology db-free-ords-apex             # dry-run plan (no changes)
python3 $S/apex_health_check.py --status                          # redacted runtime check
python3 $S/stop_apex_testbed.py --dry-run                         # preview stopping apex-* only
```

## Workflow

1. **Preflight (read-only):** Run `apex_preflight.py` to check OS, arch, Podman, SQLcl, memory, disk, and loopback port availability against existing Forms ports (`7001`, `1521`).
2. **Choose topology:** Compare options in [testbed-architecture.md](references/testbed-architecture.md) and [version-matrix.md](references/version-matrix.md) (`db-free-ords-apex` vs `adb-free`). Get owner sign-off on CPU/RAM budget and ports.
3. **Plan & provision:** Run `setup_apex.py --topology <choice>` (dry-run) to inspect generated plan and pinned refs ([upstream-oracle-skills.md](references/upstream-oracle-skills.md)). Pass `--apply --approve` only after owner approval.
4. **Health check:** Run `apex_health_check.py --status` to verify DB/PDB, ORDS, APEX, SQLcl, and workspace readiness with redacted output.
5. **Smoke test & stop:** Run a scratch APEXlang generate/validate/import/export check (see `modernizing-oracle-forms-to-apex`). Stop only owned containers with `stop_apex_testbed.py`.

## Scripts

| Script | Responsibilities |
|---|---|
| `scripts/apex_preflight.py` | Read-only Podman, OS/arch, memory, disk, SQLcl, and port checks (avoids Forms ports) |
| `scripts/setup_apex.py` | Dry-run-first isolated provisioning plan (`db-free-ords-apex` or `adb-free`), restricted workspace config, pinned `oracle/skills` ref check |
| `scripts/apex_health_check.py` | Redacted DB/PDB, ORDS, APEX, SQLcl, and workspace readiness check (`--status`) |
| `scripts/stop_apex_testbed.py` | Stops only `apex-*` containers (`--dry-run` default); never removes volumes or touches Forms |

## Dependencies
Python 3.9+ standard library only. Runtime tools (Podman, SQLcl `>=26.1`, DB Free/ADB Free, ORDS, APEX) are documented in [DEPENDENCIES.md](DEPENDENCIES.md).

## Verification

```bash
python3 -m unittest discover -s tests -v
```

Routing cases: `evals/evals.json`.

## References

- [live-install-runbook.md](references/live-install-runbook.md): verified macOS Apple Silicon install steps and assumptions-vs-reality log
- [verifying-connectivity-and-startup.md](references/verifying-connectivity-and-startup.md): starting/stopping `apex-db` + ORDS, SQLcl & HTTP checks, and `start_testbed.py` separation
- [testbed-architecture.md](references/testbed-architecture.md): topology options, isolation boundaries, ports, persistent volumes, platform status
- [version-matrix.md](references/version-matrix.md): documented APEX/ORDS/DB/SQLcl minimums and pinning rules
- [upstream-oracle-skills.md](references/upstream-oracle-skills.md): pinning and delegating to `oracle/skills` APEXlang references
- Diagram: [podman-testbed.mmd](references/diagrams/podman-testbed.mmd)
