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

`validate_app.py` also checks: every transition uses known statuses and a known actor role, every screen names known roles,
every status is reached by a transition, the rules catalogue exists, and sensitive data means synthetic data.
Example: `examples/csc/app.json` (written from the built app on 2026-12-11, not from an interview).

## From interview answers to the structured spec (what the kit needs)

`interview_state.py answer` copies raw answers into `roles`, `lifecycle`, `entities` and `screens`; the agent then
**overwrites** them with the structured form (the raw answers stay under `interview.answers`). `new_app.py` needs:

- every role has `accounts` (database account names, one per person); a person who holds two roles is listed under both;
- the create transition has `"from": null`; `lifecycle.entity` names the primary entity (the one that carries the status);
- fields are `name[:type[:len]]` with `*` as a **suffix** for required: `plate:text:8*`, `qty:number*`. Types: text, long, number, date;
- `data.sensitive` is a boolean (the interview's "yes"/"no" text is accepted by `validate_app.py`);
- `rules.catalogue` may be relative to the repository root or to the app folder, or absolute.

Limits of the kit (version 1): one actor role per step; every non-system field is asked for at create time (fields a later
step sets, such as a reject reason or a permit number, need a hand edit of the API, `model.json` and the form); only a search
form and an item form are generated (no per-role screens such as a read-only look-up); views are open `SELECT *`; row
security, four-eyes and other rules are written by hand at the `RULE-HOOK` markers. Generated scenarios use placeholder
values that may break your rules (a plate that is too long, a lot that does not exist): adapt them before running. Re-running
`new_app.py --force` is refused when a generated file was edited; copy the rules out first and use `--discard-edits`.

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
