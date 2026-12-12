# The app spec (`app.json`)

## Contents

- [Two stages](#two-stages)
- [Fields](#fields)
- [Checks](#checks)

## Two stages

The interview writes raw answers under `interview` and copies each to its field (`interview_state.py answer`). Before the
rules are written the agent turns the raw answers into the structured spec below and shows it to the requestor.
`validate_app.py --stage interview` checks the case and the acceptance criteria exist; `--stage spec` checks the structure.

## Fields

| Field | Holds | Drives |
|---|---|---|
| `identity` | `code` (3-8 lowercase letters or digits), `title`, `purpose`, optional `offices` | Schema owner and account names, `formsweb.cfg` section, folder |
| `roles` | `code`, `name`, `can`, optional `accounts` | Roles, test accounts, test personas |
| `entities` | `name`, `fields` | Tables |
| `lifecycle` | `statuses`, `transitions` (`from`, `to`, `action`, `actor`) | State machine in the API, process-bar stages, default section per status and role |
| `rules` | `catalogue` path | Rules, tests, reports |
| `screens` | `code`, `title`, `roles`, `purpose` | Forms generator input |
| `architecture` | `design`, `navigation`, `security_model`, `components` | App kit parts, Java components |
| `data` | `source` (synthetic, csv, extract), `sensitive`, `volume`, `statuses_seeded` | Seed data |
| `acceptance_criteria` | The requestor's own success criteria in business words | Rule acceptance criteria and the UAT checklist |

## Checks

`validate_app.py --stage spec --no-catalogue` skips the catalogue check (the spec is shown before the rules are written). It also checks: every transition uses known statuses and a known actor role, every screen names known roles,
every status is reached by a transition, the rules catalogue exists, and sensitive data means synthetic data.
Example: `examples/csc/app.json` (written from the built app on 2026-12-11, not from an interview).

## From interview answers to the structured spec (what the kit needs)

`interview_state.py answer` copies raw answers into `roles`, `lifecycle`, `entities` and `screens`; the agent then
**overwrites** them with the structured form (the raw answers stay under `interview.answers`). `new_app.py` needs:

- every role has `accounts` (database account names, one per person); a person who holds two roles is listed under both;
- the create transition has `"from": null`; `lifecycle.entity` names the primary entity (the one that carries the status);
- fields are `name[:type[:len]]` with `*` as a **suffix** for required: `plate:text:8*`, `qty:number*`. Types: text, long, number, date;
- `data.sensitive` is a boolean (the interview's "yes"/"no" text is accepted by `validate_app.py`);
- `kit_rule_ids` (optional): names the app rule that a generic check implements;
- `rules.catalogue` may be relative to the repository root or to the app folder, or absolute.

### Step inputs (fields a step sets)

A step that records something (a verified condition, a note, a reject reason, an outcome) lists `inputs` on its transition.
Each input is `name[:type[:len]]` with `*` for required, or an object `{"name", "type", "len", "required", "choices"}`.
It must be a field of the primary entity and **not** marked required there (the column is empty until the step runs; the
create panel never asks for it). The kit then generates: a parameter on the step procedure that sets the column, a check
that refuses a missing required input or a value outside `choices` (`KIT-INPUT`, `-20004`, with a test), an item on the item form
below the step buttons (shown for an existing item), the button's arguments, and clears the item after the step. Conditions
that depend on other data (a note needed only for a late return) are rules: write them at the step's `RULE-HOOK`.

```json
{"from": "RETURNED", "to": "CLEARED", "action": "Inspect OK", "actor": "INSPECTOR",
 "inputs": [{"name": "verified_condition", "required": true, "choices": ["Good", "Worn"]}, "inspector_note:text:200"]}
```

### Rule ids for the kit's generic checks

The kit's role, status, stale-version and input checks are tagged `<CODE>-KIT-ROLE` / `STATUS` / `STALE` / `INPUT`, never
with a rule id (a generated `BR-001` once clashed with a real catalogue). If one of your rules *is* one of these checks (for
example "two people cannot act on the same item at once" is the stale-version check), name it in `app.json`:
`"kit_rule_ids": {"STALE": "EQR-BR-010"}`; the message then carries that id and the rule's test can be the generated one.

Limits of the kit (version 1): one actor role per step; a step can branch only by being two steps (for example Inspect OK and
Flag damage are two buttons; the API refuses the wrong one); only a search form and an item form are generated (no per-role screens such as a
read-only look-up); input items are text, number or date (no pick lists: list the allowed values in `choices`, they show in
the prompt); views are open `SELECT *`; row security, four-eyes and other rules are written by hand at the `RULE-HOOK`
markers. An entity named with an Oracle reserved word (`return`) is refused: prefix it with the code or add a suffix, and let
the screen text say "Return". A step named with one (a "Return" action) is renamed `return_step` automatically. Generated
visible scenarios are placeholders (they are not generated for a step with inputs); write your own. Re-running
`new_app.py --force` is refused when a generated file was edited; copy the rules out first and use `--discard-edits`.

### The rules catalogue shape

Start from `assets/rules-catalogue.template.json` (one rule with two criteria). Add more with `manage_rules.py add` and
`manage_rules.py add-ac --rule ID --as ... --given ... --when ... --then ... --test <test name>` (numbers the criterion;
`--tests-only` for one proven by tests alone and left off the acceptance checklist).

## Form screens the kit generates (and what the first visible run taught)

- The item form's fields are read-only **text** items. A block whose items are all Display Items cannot be entered, so
  `GO_BLOCK` fails when the screen opens (the double-click error in the first run).
- The process bar lists the statuses in order. A status that no step leaves and that is not the last terminal one (for
  example Rejected) is a **side exit**: it shows in the last stage's place, in the danger colour, only when it is the
  current status; it never appears as its own stage.
- A new item shows the create panel (below empty fields); an existing item shows its step buttons and no create panel. Every table column is
  shown (`model.json` `columns`); `extra_items` names hand-added inputs (such as a reject reason) to show and hide with the fields.
- `load_item` moves the cursor to `BTN_BACK` before hiding items: Forms cannot hide the item the cursor is in (FRM-41016).
- The item fields are **never hidden** (Forms cannot enter a block whose items are all hidden: `FRM-40106`); a new item shows them empty with the create panel below, an existing item hides the create panel.
- Form code uses `FORMS_DDL('COMMIT')` / `FORMS_DDL('ROLLBACK')`, never a bare `COMMIT;`: that is a form commit and raises the dialog `FRM-40401: No changes to save`, which blocks the screen until someone clicks OK (a test sees only a missing trace line).
- Look at the screen before calling it done: the owner's first reaction to a generated form was about layout, not rules.
- The status line shows `RULE-ID: text`: the form drops the `ORA-20nnn:` prefix and the `ORA-06512` stack lines (the trace keeps the raw text).
- Item inputs (step inputs above) sit under the step buttons; at about 4 rows of fields the screen is full, so a form with many
  columns or inputs needs a hand layout.
