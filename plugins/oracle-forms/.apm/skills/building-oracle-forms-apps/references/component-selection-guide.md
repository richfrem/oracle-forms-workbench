# Choosing a component: native, existing or new

Decide in this order and record it ([component-decision-template.md](../assets/component-decision-template.md)). The how-to for building a component stays in [building-forms-java-components](../../building-forms-java-components/SKILL.md); its [planning-and-reuse.md](../../building-forms-java-components/references/planning-and-reuse.md) holds the earlier checklist, and its [component-governance.md](../../building-forms-java-components/references/component-governance.md) the contract rules.

## Contents

- [Order of decision](#order-of-decision)
- [Justification required for a new component](#justification-required-for-a-new-component)
- [Not worth a component](#not-worth-a-component)

## Order of decision

1. Can native items, canvases, LOVs or alerts do it acceptably?
2. Can shared native patterns (property classes, visual attributes, library routines) do it?
3. Does the component catalogue (`building-forms-java-components/assets/catalogue.json`) already have it? Reuse, configure, do not fork.
4. Only then write a new component.

## Justification required for a new component

Business usability requirement; native alternatives tried; catalogue entries considered; expected reuse across apps; maintenance and deployment cost; native fallback; accessibility and keyboard behaviour; test and configuration contract. `scripts/check_ui_design.py component` fails a decision with any section empty.

## Not worth a component

Decoration, a one-off look, a function a property class can do, or anything that needs business rules, database access or authorization inside the component (forbidden: those stay in the database and the form).
