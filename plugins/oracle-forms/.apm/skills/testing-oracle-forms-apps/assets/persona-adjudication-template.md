# Persona findings and adjudication (template)

Run: `<run id>` • Mode: `API` / `UI` • Personas: `<names>` • Case: `<correlation id>` • Commit: `<sha>`

Rules: the persona report is a lead, not a result. Reproduce each finding by an independent route (a different code path, a read-only view, or source reading) before classifying it. Expected behaviour comes from a rule, a wireframe or an owner statement, never from the implementation's current output. API-driven findings make no claim about the screen.

| Id | Persona / mode | Capability | Observed | Expected (source) | Reproduction | Conf. | Class | Adjudication (method, result) | Disposition |
|---|---|---|---|---|---|---|---|---|---|
| PSIM-01 | police / API | CAP-... | | (rule id) | `cmd ...` | high | confirmed_defect | | fixed_with_regression: test id |

Classes: confirmed_defect • missing_requirement_candidate (owner decision, do not enforce silently) • data_artifact • false_positive • usability • harness_issue.
Dispositions: open • fixed_with_regression (test written first) • owner_decision • accepted_limitation • no_action • backlog.

Summary: confirmed `<n>`, owner questions `<n>`, false positives `<n>`; what the run did not cover: `<list>`.
Schema: `assets/persona-finding.schema.json`.
