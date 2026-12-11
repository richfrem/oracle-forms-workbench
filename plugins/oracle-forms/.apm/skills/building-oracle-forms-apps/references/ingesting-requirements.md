# Ingesting requirements and existing code

## Contents

- [What can be ingested](#what-can-be-ingested)
- [Protocol](#protocol)
- [Isolation](#isolation)

## What can be ingested

Requirements documents, user guides, tickets, training material, and existing forms (XML from `converting-oracle-artifacts`),
PL/SQL libraries and packages, and the existing schema's constraints and triggers.

## Protocol

1. Ask the requestor for the list (the interview question `n_docs_list`). Read each source; do not guess what is not there.
2. Extract candidate rules and acceptance criteria. Each candidate records its source (document and place, or the form,
   trigger or package) and the status **extracted, not yet confirmed**.
3. Reconcile: where two sources disagree, ask the requestor, one conflict at a time. Do not pick a winner silently.
4. The requestor confirms, edits, splits, merges or rejects each candidate (`manage_rules.py review`). Only confirmed rules
   enter the signed-off catalogue. Rules found in legacy code that are really access control hidden in the screens become
   database rules.
5. Record what was not covered ("the documents say nothing about X") as open questions in the handover.

## Isolation

`.agent/rules/cross-project-isolation.md` applies. Work on a copy under `OFW_WORK_DIR`. Never write external names, file
paths, schema or table names, TNS aliases or logs into this repository; use generic placeholders. Before writing anything
about an ingested app under `examples/`, ask the requestor whether it may live in the public repository. If not, build it
under `OFW_WORK_DIR` (`new_app.py --target`).

## Recording "extracted, not yet confirmed"

`interview_state.py` has no flag for provenance. Write `extracted.json` beside `app.json`: for each node answered from a
document, the node, the source file and passage, and `"status": "extracted, not yet confirmed"`; list conflicts between
sources (for example "12 months" against "calendar year") with both passages. The requestor settles each conflict and
confirms or changes each extracted item before the rules are written. Pick a provisional app code at the start (the folder and
`preflight.py --code` need it); rename before the passwords are generated if the requestor chooses another.
