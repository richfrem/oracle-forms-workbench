---
name: modernizing-oracle-forms-to-apex
description: "Plans, validates, and guides evidence-based Oracle Forms-to-APEX modernization using Oracle's APEXlang text format, SQLcl, reusable PL/SQL packages, pooled-session security verification, and platform-neutral behavioral equivalence testing. Reuses oracle-forms conversion skills by delegation rather than copying scripts, and avoids the desupported APEX Forms Migration Workshop. Use when inventorying a Forms app for APEX migration, mapping Forms blocks/triggers/Java Beans to native APEX components, adapting USERENV/VPD for pooled ORDS sessions, validating migration JSON contracts, checking Forms caller contracts, or designing equivalence tests. Not for setting up the APEX Podman testbed (use setting-up-oracle-apex-testbed) or pure Forms 14c builds/tests (use compiling-and-running-oracle-forms or testing-oracle-forms-apps)."
---

# Modernizing Oracle Forms to APEX

Evidence-based modernization from Oracle Forms 14c to **Oracle APEX** via **APEXlang + SQLcl**, preserving database business rules and proving equivalence. **Status:** skill contracts, references, and validators are ready; live pilot migration (`examples/fel-apex/`) is **not yet verified**.

## Contents
- [Constraints](#constraints) • [Quick start](#quick-start) • [Workflow](#workflow) • [Scripts and templates](#scripts-and-templates) • [Dependencies](#dependencies) • [Verification](#verification) • [References](#references)

## Constraints

1. **No legacy Migration Workshop.** Oracle desupported the APEX Forms Migration Project in 21.1. Never design around it.
2. **Delegate, never duplicate.** Reuse `converting-oracle-artifacts` for Forms2XML/PLL/RDF extraction and `setting-up-oracle-apex-testbed` for the isolated stack. Never copy or symlink scripts across plugins.
3. **Database enforces rules; pooled sessions change identity.** Never accept client-supplied identity, weaken VPD, or widen base-table grants to make APEX screens work.
4. **Verify caller contracts before altering behavior.** Check whether Forms triggers echo selection/state back before mapping interactive flows (`check_caller_contracts.py`).
5. **Pin viewports in UI checks.** Playwright tests assert functional state **and** default-viewport geometry (no unintended scroll, clipping, or overflow).
6. **Honest evidence labels.** Separate *observed*, *inferred*, *unresolved*, and *owner-confirmed* facts; mark unrun steps as not verified.

## Quick start

```bash
S=<skill-dir>/scripts
python3 $S/validate_migration_artifacts.py --artifact assets/templates/source-manifest.template.json --kind source-manifest
python3 $S/validate_migration_artifacts.py --artifact assets/templates/capability-matrix.template.json --kind capability-matrix
python3 $S/check_caller_contracts.py examples/justiceflow/forms/w6_calendar.py --event BOOKING_SELECTED --echo-prop SELECTED_ID
```

## Workflow

1. **Extract source evidence** by delegating to `converting-oracle-artifacts` (`Forms2XML`, `convert_pll.py`, `convert_rpt.py`). Preserve source hashes and provenance ([forms-to-apex-methodology.md](references/forms-to-apex-methodology.md)).
2. **Inventory & contracts:** Populate `source-manifest.json`, `capability-matrix.json`, `migration-risk-register.json`, and `scenario-contract.json` from `assets/templates/`; validate with `validate_migration_artifacts.py`.
3. **Design target & security:** Map Forms constructs to native APEX components first ([forms-component-mapping.md](references/forms-component-mapping.md)), resolve pooled-session identity/VPD ([identity-and-security-migration.md](references/identity-and-security-migration.md)) and transaction semantics ([transaction-semantics.md](references/transaction-semantics.md)). Get owner sign-off.
4. **Build in APEXlang:** Generate, validate, import, and export via SQLcl (`apex generate|validate|import|export`) using pinned upstream `oracle/skills`.
5. **Verify (Layers A–D):** Offline APEXlang validation → unit/contract checks → Playwright pinned-viewport UI → pooled-session security & equivalence ([behavioral-equivalence-testing.md](references/behavioral-equivalence-testing.md), [migration-acceptance-gates.md](references/migration-acceptance-gates.md)).

## Scripts and templates

| File | Purpose |
|---|---|
| `scripts/validate_migration_artifacts.py` | Strict validator for `source-manifest`, `capability-matrix`, `migration-risk-register`, and `scenario-contract` JSON |
| `scripts/check_caller_contracts.py` | Scans Forms trigger/generator files to confirm whether events echo selection/state properties back |
| `assets/templates/*.template.json` | Single canonical template track for migration manifests, matrices, risk registers, and scenarios |

## Dependencies
Python 3.9+ standard library only. Runtime tools (SQLcl `>=26.1`, APEX `>=26.1`, Playwright) are documented in [DEPENDENCIES.md](DEPENDENCIES.md).

## Verification

```bash
python3 -m unittest discover -s tests -v
```

Routing cases: `evals/evals.json`.

## References

- [forms-to-apex-methodology.md](references/forms-to-apex-methodology.md): wave-based extraction, analysis, owner design gate, APEXlang build loop
- [forms-component-mapping.md](references/forms-component-mapping.md): native-first Forms-to-APEX mapping caveats
- [java-beans-to-apex.md](references/java-beans-to-apex.md): replacing Forms Java Beans (PJCs) with native APEX 26.2 components & parity checklist
- [identity-and-security-migration.md](references/identity-and-security-migration.md): pooled ORDS/APEX sessions, `APEX$SESSION`, VPD, fail-closed checks
- [transaction-semantics.md](references/transaction-semantics.md): commit/rollback boundaries, optimistic locking, stateless requests
- [behavioral-equivalence-testing.md](references/behavioral-equivalence-testing.md): Layers A–D, platform-neutral scenarios, Playwright viewport assertions
- [planning-and-scope-gates.md](references/planning-and-scope-gates.md): preflight, 4-bucket classification, Required Page Ledger, master-detail contract, completion statuses, Oracle attribution
- [UPSTREAM-ORACLE-CAPABILITY-REVIEW.md](references/UPSTREAM-ORACLE-CAPABILITY-REVIEW.md): pinned `oracle/skills` (`c49153f2`) review, delegation matrix, and blog ZIP inspection
- [migration-assurance-methodology.md](references/migration-assurance-methodology.md): 5-method platform-independent assurance framework & falsifiable hypothesis
- [migration-acceptance-gates.md](references/migration-acceptance-gates.md): hard gates, evidence labels, owner acceptance
- Diagrams: [migration-lifecycle.mmd](references/diagrams/migration-lifecycle.mmd) • [behavioral-equivalence.mmd](references/diagrams/behavioral-equivalence.mmd) • [migration-assurance.mmd](references/diagrams/migration-assurance.mmd) • [proposed-architecture.mmd](references/diagrams/proposed-architecture.mmd)
