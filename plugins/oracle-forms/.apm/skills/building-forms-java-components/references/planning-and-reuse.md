# Planning a component: is it worth a bean, and is it reusable?

A bean costs a Java class, a jar, a deploy step and a `formsweb.cfg` entry, and it is display only (see [how-java-components-work.md](how-java-components-work.md)). Decide before scaffolding using [component-selection.mmd](diagrams/component-selection.mmd) and [component-architecture.md](component-architecture.md). Lessons from the FEL, CSC and parking apps and the sales cockpit (2026-12-11).

## Contents

- [Ask first](#ask-first)
- [Candidates worth a component](#candidates-worth-a-component)
- [Make it reusable](#make-it-reusable)
- [Where a shared component lives](#where-a-shared-component-lives)
- [Not worth a bean](#not-worth-a-bean)

## Ask first

One question at a time; stop at the first "no" that settles it.

1. **Can native Forms items do it?** Colour, a visual attribute, a format mask, a button role, a display item. If yes, use them (the restyle path in `compiling-and-running-oracle-forms`), not a bean.
2. **Does it show state, not take it?** A bean shows values and reports clicks. Anything that decides or enforces stays in the database.
3. **Which screens need it?** Name them. One screen: build it inside that app. Two or more: make it shared (below).
4. **What does it read, and who sets it?** List the properties (all strings) and the PL/SQL that sets them. If the data needs a new query per screen, say so; that is the real cost.
5. **What happens without it?** A form with a bean shows a blank area when the jar is missing. Is there a native fallback, or is the screen unusable?
6. **Who maintains the Java?** If nobody will, prefer the generator's templates and keep the painter small.
7. **Is it accessible?** Give the bean an accessible description of what it shows; check contrast; keep the keyboard path native.

## Candidates worth a component

| Component | Value | Reuse |
|---|---|---|
| Status chevron bar (process stages) | Shows where a record is in its life at a glance; doubles as navigation | Every app with a lifecycle: FEL, CSC, parking, eqr (already shared in kind `process-bar`) |
| Page / app header | Brand, who and where, one consistent top | Every app (kind `page-header`) |
| Status pill / badge | Rounded Draft, Approved, Rejected chips instead of coloured cells | Every grid with a status column |
| KPI tile strip | Counts and money at the top of a list or record | Dashboards, list screens |
| Timeline | History of orders, requests or steps as dots | Any record with a history |
| Gauge / progress ring | Limit used, quota, days left | Credit, loans, budgets |
| Side navigation rail | Sections of one screen or app | Larger apps; needs click events wired to tabs |
| Avatar / identity card | Who the record is about | Customer, employee, borrower screens |

Highest value for least risk: the chevron bar, the header and the status pill. They are small, read one or two properties and look the same everywhere.

## Make it reusable

- **Properties, not app words.** Take `STAGES`, `CURRENT`, `SELECTED`, not `DRAFT_STATUS`. Take colours as roles (`ok`, `warn`, `danger`), not hex.
- **One data string** (`key=value;key=value`) keeps the PL/SQL glue short; keep keys documented in `component.json` and `FORMS-USAGE.md`.
- **Draw to the size you are given**, with a compact mode for short areas, so one component fits several layouts.
- **Theme in one place** (the BC colours), so a token change is one edit.
- **Name it for what it shows**, in a neutral package (for example `bcgov.components`), not after the first app.
- **Test it**: the painter previews headless as a PNG, and the form trace proves what was set (`testing-components.md`).

## Where a shared component lives

Today each example keeps its own copy under `examples/<app>/components/` and its own `[app]` section, which copies code. When a second app needs the same component, move it to a shared folder, one source and one jar, and list that jar in each app's `archive`. Decide this when the second use appears, not before. Record the decision in the plan.

## Not worth a bean

Plain text, a button, a list of values, a calculation, anything a visual attribute or a mask does, a one-off flourish on a form nobody opens often. The cockpit shows it can be done; it does not show it should be done everywhere.
