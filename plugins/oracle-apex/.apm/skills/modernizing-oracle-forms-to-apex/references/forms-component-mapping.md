# Forms-to-APEX Component Mapping

This table is a design reference — **not** an automatic 1:1 converter. Prefer native APEX components first; add custom components only for proven, generic gaps.

| Oracle Forms Construct | Preferred Native APEX Target | Key Caveat |
|---|---|---|
| Single-record block | Form region | Re-verify defaults, validation timing, and transaction boundaries |
| Multi-record block | Interactive Grid | Verify edit rights, row locking, and lost-update protection |
| Read-only query block | Interactive Report | Verify search, filtering, column visibility, and export rights |
| Master-detail blocks | Master-detail pages or linked regions | Enforce FK and cascading rules in the database |
| LOV | Popup LOV or Select List | Enforce authorized/dependent value scoping server-side |
| Tabs / stacked canvases | Regions, tabs, or task-focused pages | Preserve workflow clarity; avoid copying obsolete pixel layouts |
| Modal window | Modal dialog | Explicitly return and refresh caller state |
| Menu module (`.mmb`) | Navigation menu | Apply server-side authorization schemes to every entry and page |
| Program unit / `.pll` | PL/SQL package | Prefer database reuse; audit session-state assumptions |
| Forms trigger | Validation, Process, Dynamic Action, or package | Reconcile execution phase, order, and side effects |
| Process-bar Java Bean | Native step/wizard display or template component | Server owns workflow state and allowed transitions |
| Scheduler/calendar Bean | Calendar region | Keep conflict checks and authorization in the database |
| Oracle Reports (`.rdf`) | APEX reports or document service | Check output fidelity, pagination, and report entitlement |
| WebUtil | Browser APIs or controlled server services | Desktop filesystem/client execution does not transfer directly |

## Caller-Contract Rule

Before changing an interactive component's selection or action behavior in APEX, run `scripts/check_caller_contracts.py` on the Forms caller/trigger source to verify whether the caller echoes selection/state properties back after the event.

## Cross-References in `oracle-forms`

- **Java Beans / PJCs:** `building-forms-java-components` (`component-architecture.md`, `component-governance.md`, `property-and-event-contracts.md`, `forms-side.md`) — especially for verifying which properties/events carry untrusted UI intent versus server-owned state.
- **Oracle Reports:** `converting-oracle-artifacts` (`reports-authoring.md`, `reports-build-and-run.md`).
