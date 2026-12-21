# JusticeFlow — Living Documentation Index

> **Application:** JusticeFlow (Integrated Justice Case Management — Oracle Forms 14c reference app)
> **Rules baseline:** 54 rules `OWNER_ACCEPTED` by `richard` (`2026-12-20 19:59`, fingerprint `41a5b640988f7158`)
> **Current phase:** WO-5D (Wave 5 Forms/Menu build `9/9`, live headless FSAL `7/7 PASS, 0 FRM-40105`, HTML rules report `54 rules, 51 proven, 0 failing, 3 untested; sign-off: signed`)

## Documentation Hub

| Document | Description | Status | Last Updated Wave | Owner |
|---|---|---|---|---|
| [INDEX.md](INDEX.md) | This living documentation hub | `IMPLEMENTED` | WO-5D | Docs Scribe |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Bounded contexts, multi-schema layout, component overview | `PROPOSED` | Wave 1 | App Team |
| [DATA_MODEL.md](DATA_MODEL.md) | `JF_SEC` (11 tables + SoD trigger) + `JF_DATA`, 6/6 VPD policies, 20 smoke fixtures | `VERIFIED (Wave 3 DB Foundation)` | Wave 3D | Docs Scribe |
| [DECISIONS.md](DECISIONS.md) | Architecture Decision Records (`ADR-001` through `ADR-010`) | `VERIFIED (Wave 2 Spike)` | Wave 2D-2 | App Team / Owner |
| [ERD.mmd](ERD.mmd) | Mermaid entity-relationship diagram | `PROPOSED` | Wave 1 | App Team |
| [LIFECYCLES.md](LIFECYCLES.md) | Independent aggregate and auxiliary lifecycle specifications | `PROPOSED` | Wave 1 | App Team |
| [SECURITY_MATRIX.md](SECURITY_MATRIX.md) | Role, scope, and sensitivity tier authorization matrix | `PROPOSED` | Wave 1 | App Team |
| [UI_WIREFRAMES.md](UI_WIREFRAMES.md) | Workspace layouts, locked palette, native-first rule, 3-pass visual refinement | `VERIFIED (Wave 5 Live FSAL)` | WO-5D | App Team |
| [ISSUE_LOG.md](ISSUE_LOG.md) | Open issues, ambiguities, findings, and resolutions (`ISS-001`..`ISS-027`) | `IMPLEMENTED` | WO-5D | Docs Scribe |
| [JAVA_COMPONENTS.md](JAVA_COMPONENTS.md) | All 6 PJCs: 5 `VERIFIED (Wave 5 Live FSAL)` + `JfSchedulerCalendar` (Wave 6 pending) | `VERIFIED (Wave 5 Live FSAL)` (5/6) | WO-5D | Docs Scribe |
| [REPORTING_AND_TESTING.md](REPORTING_AND_TESTING.md) | 6 reports, `98/98` DB, `7/7` Wave 5 FSAL, 7 screenshots, HTML rules report | `VERIFIED (Wave 5 Live FSAL)` | WO-5D | Docs Scribe |
| [TRACEABILITY.md](TRACEABILITY.md) | Bidirectional traceability matrix for all 54 rules (`51 proven, 0 failing, 3 untested`) | `OWNER_ACCEPTED` (rules) / `VERIFIED` (Wave 2–5) | WO-5D | Docs Scribe |
| [traceability.json](traceability.json) | Machine-readable JSON companion to `TRACEABILITY.md` | `OWNER_ACCEPTED` (rules) / `VERIFIED` (Wave 2–5) | WO-5D | Docs Scribe |
| [API_CONTRACTS.md](API_CONTRACTS.md) | All 15 `JF_API` packages + `JF_HANDOFF_INTERNAL` (`ACCESSIBLE BY`) | `VERIFIED (Wave 4 DB)` | Wave 4D | Docs Scribe |
| [SKILL_COVERAGE.md](SKILL_COVERAGE.md) | Workbench skill coverage, Wave 0 fixes, and Wave 9 backport candidates | `IMPLEMENTED` | WO-5D | Docs Scribe |
| [WAVE9_BENCHMARK_PLAN.md](WAVE9_BENCHMARK_PLAN.md) | Blind acceptance benchmark plan for `oracle-legacy-analysis` (2 separated datasets, 6 phases) | `PROPOSED — Wave 9` | Wave 5 (pre) | Docs Scribe |

## Related Rules & Component Sources

- Signed-off rules catalogue (read-only): [justiceflow-rules.json](../rules/justiceflow-rules.json)
- Access oracle expectations: [access-oracle.csv](../rules/access-oracle.csv)
- Scenario acceptance specifications: [scenario-acceptance.json](../rules/scenario-acceptance.json)
- `JfProcessBar` source metadata & usage: [component.json](../components/process_bar/component.json) | [FORMS-USAGE.md](../components/process_bar/FORMS-USAGE.md)
- `JfActivityTimeline` source metadata & usage: [component.json](../components/activity_timeline/component.json) | [FORMS-USAGE.md](../components/activity_timeline/FORMS-USAGE.md)

---
## Wave 6 Pointers (WO-6K)

- [HEARING_CODES_PROPOSAL.md](HEARING_CODES_PROPOSAL.md) — proposed hearing code set (contents not re-checked in this pass)
- [SKILL_BACKPORT_CANDIDATES.md](SKILL_BACKPORT_CANDIDATES.md) — candidate skill fixes to feed back to the workbench (contents not re-checked in this pass)
- [F3_STATUS.md](F3_STATUS.md) — forms builder status, Wave 6 layout and casework rework
- [checkpoints/](../checkpoints/) — wave checkpoints and draft state (`wave-6-draft.json`, `wave-6-draft-continue.md`)
- [sub-agents/](../sub-agents/) — sub-agent role definitions used for the build
- [scripts/orchestrate.sh](../scripts/orchestrate.sh) — orchestration script for the wave build
- [work-orders/](work-orders/) — WO-6A to WO-6F work orders
- [progress/](progress/) — per-work-order progress logs (`WO-6E` to `WO-6K`)
