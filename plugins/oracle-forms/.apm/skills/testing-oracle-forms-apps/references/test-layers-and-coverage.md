# Test layers and coverage: database, form, user acceptance

What to test, at which layer, and what was learned building the FEL and CSC example apps. Verified with CSC
(2026-12-03): 24 rules, 35 database tests and 8 form scenarios (46 checks), all passed; every rule proven.

## Contents

- [Three layers, three questions](#three-layers-three-questions)
- [Layer 1: database tests, one per rule](#layer-1-database-tests-one-per-rule)
- [Roles: enforced in the database, guided on the screen](#roles-enforced-in-the-database-guided-on-the-screen)
- [Layer 2: form tests](#layer-2-form-tests)
- [Layer 3: user acceptance (UAT)](#layer-3-user-acceptance-uat)
- [Writing expectations that match the design](#writing-expectations-that-match-the-design)
- [Running order](#running-order)
- [Lessons](#lessons)

## Three layers, three questions

| Layer | Question | Tool | Proves |
|---|---|---|---|
| Database | Does the database refuse what the rules forbid, for every account? | the app's `tests/db_tests.py` (SQL as each test account) | The rules and access control. Nothing on the screen can bypass them. |
| Form | Does each screen guide each role correctly: right buttons, right section, right message? | `run_scenario.py`, Robot | Usability (UI/UX) and wiring: buttons call the API; refusals show the rule ID |
| UAT | Does the owner, using the app themselves, accept it? | the owner, the test report, `manage_rules.py signoff --stage uat` | Fitness for use. No script can stand in for this. |

All three use the same rule IDs, so `manage_rules.py report` lines them up per rule.

## Layer 1: database tests, one per rule

The pattern from `examples/csc/tests/db_tests.py` (copy it for a new app):

- `@test("name", 4, 5)` names the rule numbers the test proves; `--json` writes
  `{"app", "suite": "database", "results": [{name, rules, passed, detail}]}` for the reports; the run ends by
  printing the rules that have no database test.
- Log in as the **real test accounts** (credentials from `.env` on standard input), never as the owner or an
  administrator, so roles, VPD and grants all take part.
- A refusal test expects the **rule's own error**: `-20100-n` with `CSC-BR-0nn:` in the text. If the test
  accepts any error, a grant error can pass for a rule check.
- Helper `new_case(stage, ...)` builds a fresh record at any stage through the API (titles start with
  `Test:`), so tests never change the seed data and can run in any order.
- Cover the cross-cutting rules explicitly: `refused_change_leaves_nothing` (atomicity),
  `stale_version_refused` (lost updates), `every_change_has_its_event` (history), `no_invalid_objects`.

## Roles: enforced in the database, guided on the screen

Access control lives in the database; the screen only reflects it. Test both, separately:

| Check | Database test (layer 1) | Form test (layer 2) |
|---|---|---|
| Account not mapped to an app role | `unmapped_account_refused`: every API call fails (BR-001) | (not needed: the database refuses) |
| Owner account | `owner_cannot_log_in` | |
| Wrong role for an operation | `wrong_role_refused`: each operation as a role without it fails (BR-002) | the button is disabled for that role (`check_enabled`) |
| Other office | `vpd_office_isolation_*`: rows are invisible, by id too | search shows only own office |
| Writes outside the API | `no_direct_dml_on_cases`: `INSERT`/`UPDATE` on tables fails | (not reachable) |
| Ownership (creator, assignee) | `only_creator_changes_draft`, `only_assignee_works_case` | the section opens read only for others |
| Separation of duties | `no_self_review_even_with_both_roles` (an account with both roles) | Close and Return disabled for them |
| What the screen may offer | `actions_follow_role_and_status`: `CSC_API.ACTIONS` per role and status | the buttons follow `ACTIONS` |

Keep one account per role per office, plus the awkward ones: two roles at once (`CSC_DUAL_A`), a mapping
marked inactive with no account (`CSC_OFFICER_X`), a read-only reviewer, a second office.

## Layer 2: form tests

One scenario per screen behaviour, tagged with rule IDs ([scenarios.md](scenarios.md)). The CSC set
(`examples/csc/tests/ui_scenarios/`) covers:

- **Start and menus per role**: Search and New case enabled for intake, New case disabled for a reviewer.
- **Default section per status and role**: the coordinator opens a TRIAGE case on Triage as their step
  (`SECTION_SHOWN|...|mode=EDIT|source=DEFAULT`), an officer on Triage read only.
- **Read-only for non-owners**: another officer sees Resolve read only, both buttons disabled.
- **Separation of duties on screen**: the dual-role account cannot Close or Return its own work.
- **Refusal shows the rule**: Return without a reason shows `CSC-BR-015: ...`; nothing changes.
- **A whole step**: intake saves an incomplete draft, is refused with CSC-BR-004, completes it, submits;
  SQL proves TRIAGE and three events.
- **Final state**: after Close, Add note is disabled (CSC-BR-018).

Every data-changing scenario ends with an SQL check as a test user. Screenshots, where the platform allows,
go into the test report as evidence ([test-screenshots.md](test-screenshots.md)).

## Layer 3: user acceptance (UAT)

After layers 1 and 2 pass, the owner uses the app: the rules report and the test report are the checklist,
the screenshots show what to expect. Then the owner runs
`manage_rules.py signoff <catalogue> --stage uat --by <owner> --results <db results> --results <form results>`.
It is refused while a rule is untested, a given test fails or the rules are not signed off. The owner's guide and reply formats: [owner-signoff-and-uat-guide.md](owner-signoff-and-uat-guide.md). Details:
[business-rules-and-tests.md](business-rules-and-tests.md#form-tests-and-user-acceptance-uat).

## Writing expectations that match the design

Write the expectation from the design, not from a guess about the widget, and check the design first:

- **Enabled, then refused, or disabled?** CSC's Submit stays enabled on an incomplete draft (the
  database decides, BR-004, and the message lists what is missing); the first scenario expected it disabled
  and failed. Buttons are disabled only for what `ACTIONS` rules out (role, status, ownership).
- **Count what the design records.** Save plus submit writes three events (created, capture saved,
  submitted), not two.
- **Trace lines that one click produces**: an Open click writes `CASE_LOADED` then `SECTION_SHOWN`; expect
  the last one you care about in the same step (a step with only `expect` is not allowed).

## Running order

1. `install.sh` (a clean seed), then `db_tests.py --json`.
2. Form scenarios one after another (the screen is taken over), each with `--json-out` into one folder.
3. `build_test_report.py --results <db json> --scenarios <folder>` and
   `manage_rules.py report --results <db json> --results <folder>`.
4. The owner reviews, then UAT sign-off.

## Lessons

From the CSC runs (2026-12-03); each found by a form test that the database tests could not see:

- `ROLLBACK` in Forms PL/SQL clears the form; after a refused Return the next button failed with an empty case
  number. Fix and rule: working-with-oracle-database-objects, `forms-and-the-database.md`.
- `GO_BLOCK` into a block whose items were all made read only fails (FRM-40106) and the requery shows stale
  values (same reference).
- The driver lost Shift on the first typed character; a case-sensitive search then found nothing
  ([driving-and-testing-fsal.md](driving-and-testing-fsal.md#pitfalls-found-the-hard-way)).
- An uninstall that kills sessions must wait for them to end (working-with-oracle-database-objects,
  `running-sql-and-loading-data.md`).
