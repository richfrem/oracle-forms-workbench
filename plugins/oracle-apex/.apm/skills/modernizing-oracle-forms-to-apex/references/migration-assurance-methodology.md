# Migration Assurance Methodology (Platform-Independent)

Diagram: [migration-assurance.mmd](diagrams/migration-assurance.mmd).

Applies to Oracle Forms migrations targeting **APEX**, and generalizes to future targets (React, Angular, .NET). Combines **three complementary review methods** into one consolidated capability gap register before behavioural verification and owner acceptance.

## Research Hypothesis (Falsifiable)

> Combining deterministic artifact analysis, independent AI semantic review, visual comparison, and multi-role business-process simulation identifies more genuine migration defects than deterministic analysis and automated regression testing alone, at an acceptable incremental cost.

Evaluate progressively across **FEL** (feasibility), **CSC** (reusable skill transfer + Reports + 6-stage workflow), and **JusticeFlow** (multi-agency boundaries + handoffs).

## Five Complementary Methods

| # | Method | Primary Question | Primary Tooling |
|---|---|---|---|
| **1** | **Deterministic analysis** | Did we account for everything structurally? | Python + SQL (`check_source_vs_apex_gaps.py`, `validate_migration_artifacts.py`) |
| **2** | **Independent AI semantic review** | Did we preserve the meaning of the implementation? | Fresh reviewer agent examining source triggers, Java Beans, `.pll` libraries, transaction boundaries, and authz *without* reading the builder's completeness claim first |
| **3** | **Visual & interaction comparison** | Did we preserve what users see and can do? | Paired `1280×720` screenshots (Playwright or `/browser`) + 10-item screen/role/state checklist (information, workflow, actions, navigation, filtering, role awareness, interaction, exceptions, presentation, branding) |
| **4** | **Deterministic behavioural equivalence** | Does the system produce the specified outcomes? | Same Gherkin/scenario contract run against source & target DB/API adapters (`check_parity_report.py --mode acceptance`) |
| **5** | **Multi-role persona simulations (HPBPT)** | Can realistic users complete business processes under varying circumstances? | Independent role subagents, real handoffs, adjudication, and defect-to-regression conversion (delegating to `testing-oracle-forms-apps` `hybrid-persona-business-process-testing.md`) |

## Key Rule Against Confirmation Bias

Run Method 2 (**independent AI semantic review**) and Method 3 (**visual comparison**) **independently of the migration agent's completeness summary**, then merge all findings into one consolidated gap register before acceptance.
