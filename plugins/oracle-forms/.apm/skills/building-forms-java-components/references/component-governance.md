# Component governance

Rules for reusable Java components (beans / PJCs). Whether to build one is decided first in [component-selection-guide.md](../../building-oracle-forms-apps/references/component-selection-guide.md); this page is what a component must satisfy.

## Contents

- [Before creating](#before-creating)
- [The contract](#the-contract)
- [Catalogue](#catalogue)

## Before creating

Read `assets/catalogue.json` (rebuild with `component_catalogue.py build`). Reuse or extend an entry before adding one. Walk through [component-selection.mmd](diagrams/component-selection.mmd) first: prefer native Forms controls, then Profile A (lightweight), and only use Profile B (structured) when interactive/multi-region complexity warrants it. A new component needs the written justification in the component decision template named in the selection guide linked above (usability need, native alternatives, existing components, reuse, cost, native fallback, accessibility, test contract).

## The contract

- No application business rules, database access or authorization decisions inside a component (`component_catalogue.py contract <src>` flags JDBC, role checks and security mechanisms). The form and the database decide; the component draws and reports.
- Custom events represent **untrusted user intent** and never grant authority or commit authoritative state on the client.
- Behaviour comes from configurable properties validated safely as strings; results leave through typed events with stable identifiers.
- Profile B components keep Model, Layout, and Painter free of `oracle.forms.*` imports and compile/test independently of `frmall.jar`.
- The jar is versioned; the theme comes from properties so every app looks consistent.
- Keyboard: focusable where the user acts, a visible focus ring, the same keys as native items.
- A native fallback exists and is documented, so a missing jar degrades to a list, not a blank screen.
- Each kind documents an integration example and a preview image.

## Catalogue

`assets/catalogue.json` lists each kind with its summary, properties, events, preview examples and limitations, generated from `kind.json`. Components built inside one application (for example a scheduler calendar) move into the catalogue only after reuse across a second application is demonstrated; until then they are listed as app-local. Larger refactoring of such components is deferred to Wave 9 of the originating build.
