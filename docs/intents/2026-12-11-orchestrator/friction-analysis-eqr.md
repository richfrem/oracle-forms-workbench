# Friction analysis: second simulated run (equipment returns, `eqr`)

Source: the implementer's friction log (38 numbered entries; the agent called it 47 lines). Simulated run, 2026-12-11.
Each fix says where it goes: **doc** (skill or reference), **script** (existing script), **kit** (the generator), **new**.

## Themes and fixes

| # | Entries | What went wrong | Fix | Where | Priority |
|---|---|---|---|---|---|
| A | 23, 7 | Step buttons pass only (id, version); any step with inputs (condition, note, outcome) needed a hand-written XML patch | `inputs` per transition in `app.json`; the kit generates the fields, the API parameters and the button code | kit | **P0** |
| B | 35 | `audit_run` fails a run where the requestor asked to accept the rest "as a set", though `gate --allow-bulk` passes | `audit_run --allow-bulk`, itself logged in the report; owner guide says set acceptance is flagged | script + doc | **P0** |
| C | 19 | `run_step` recorded "done" when `\| tee` hid a failure; generated `db_tests.py` could not find the repo from the app folder | generated commands use `set -o pipefail`; tests find the repo via `OFW_REPO` or the app's `.env`; process.md says so | kit + doc | **P0** |
| D | 24 | Kit tests are tagged `BR-001..003`, clashing with the real catalogue | tag kit tests `KIT-STATUS/ROLE/STALE` (no rule ids) | kit | **P0** |
| E | 12, 13, 36 | No way to add acceptance criteria; bulk `review --all`; form results needed a hand converter | `manage_rules.py add-ac` plus a catalogue template in `assets/`; doc "loop `--id`"; ship `robot_to_results.py` and say "pass output.xml to --results" | script + new + doc | **P1** |
| F | 14 | Kit's generic errors (-20001..-20003) do not carry a rule id, so rule 10 had no message | kit raises `-20003` with a configurable rule id; doc on how to map | kit + doc | P1 |
| G | 29, 37 | Status line shows raw `ORA-20108: EQR-BR-008: ...` plus an `ORA-06512` line | `say()` strips the ORA prefix and stack, shows `RULE-ID: text` | kit | P1 |
| H | 20 | Component previews use another app's sample text; component and forms stages are one script | previews take text from `app.json`; `build_forms.sh` takes a `components\|forms` argument | kit | P1 |
| I | 33 | Generated visible scenarios are placeholders that no longer match a hand-edited API | mark them `placeholder`; generate from inputs once A exists | kit | P1 |
| J | 21, 22, 26 | Headless gotchas: integer click offsets, `sips` crop order (Y then X), flat crops match anywhere, two-pass anchor capture | doc "anchors" section, plus `crop_anchor.py` (takes x y w h, prints the crop and checks it is not flat) and a STRICT capture switch in the resource | doc + new | P1 |
| K | 25 | No way to open the Nth row headless | keyword `Open Row By Keyboard`; generated search form takes an id box | kit + resource | P1 |
| L | 27, 38 | OCR keyword passed vacuously; SikuliX `Get Text` reads only the menu strip | **Done on this branch**: keyword fails if OCR cannot run; Containerfile installs `tesseract-ocr`. Still to do: rebuild the image (owner ok) and verify | resource + image | P1 |
| M | 28 | Headless run takes ~60 s per story; foreground calls stop at 120 s | process.md: run long steps in the background and poll; budget table | doc | P2 |
| N | 1, 8, 16, 17, 18 | Ordering traps: preflight fails on passwords before they exist; spec check needs the catalogue; `--app EQR` refused; `run_step init` cannot add results later | `preflight --stage start`; `validate_app --stage spec --no-catalogue`; accept either case; `run_step add-results`; process.md lists the order | script + doc | P2 |
| O | 2, 4, 5, 7, 9, 10, 11 | Interview misses: no provenance flag, title and code in one node, no "existing data the rules depend on", no "can one person hold two roles", no walk-an-example prompt, confirmation exceeds the 4-question cap, no "proposed" status | tree nodes added; `interview_state.py answer --extracted`; confirmation-round format in process.md (list of rules with CONFIRM/EDIT, exempt from the cap); catalogue drafts as `proposed` | assets + script + doc | P2 |
| P | 6 | "return" is reserved in the kit | auto-map nouns (`return` to `return_case`) and say so | kit + doc | P2 |
| Q | 31, 32, 30 | Run evidence gaps: no step for kit unit tests, runner image id and git sha not recorded; README and UAT checklist generic | `run_step` records the runner image id; add a `kit_tests` step; README generated from rules and roles | script + kit | P2 |
| R | 25, 34 | Row selection brittle; seed deviated from "about 10" | covered by K; note only | none | none |

## What this says about the skill

- The biggest single gap is **A** (step inputs). Both runs needed the same hand patch.
- Most other friction is **doc and ordering**, which is cheap to fix and should make the next cold start smoother.
- Two of the agent's findings were about **my own earlier work**: the OCR keyword (L) and audit strictness (B).

## Suggested order

1. P0: A, B, C, D (one branch, with tests; then rerun `eqr` from scratch with a fresh agent as the check).
2. P1: E to L.
3. P2: M to Q, and the tutorial reference written from the rerun.

## Status (2026-12-11, branch `feat/app-builder-second-run`, not committed)

| Theme | State | Evidence |
|---|---|---|
| A step inputs | Done | kit generates parameters, checks, tests, form items, button arguments; a scratch app with inputs installed, passed 12/12 generated tests, compiled, and its item screen was checked headless; then removed cleanly |
| B audit `--allow-bulk` | Done | test; report says "bulk acceptance allowed" |
| C pipefail, repo lookup | Done | test; `run_step` adds `pipefail`, generated tests fall back to the skill's location |
| D `KIT-*` tags | Done | no `-BR-` in generated SQL or tests; starter catalogue is empty |
| E `add-ac`, template, Robot results | Done | `manage_rules.py add-ac` (2 tests), `assets/rules-catalogue.template.json`, docs |
| F `kit_rule_ids` | Done | test |
| G status line | Done in generator, tests check the code; **not yet seen on screen** | rebuild a form and look |
| H previews, build modes | Done | `personalise_components.py` (test), `build_forms.sh <repo> components\|forms` (test) |
| I scenarios | Partly: not generated for steps with inputs | |
| J crop helper, STRICT | Done | `crop_anchor.py` (3 tests); STRICT tested headless both ways |
| K `Open Row Under Open Button` | Done | tested headless |
| L OCR | Containerfile and keyword fixed; **image not rebuilt** (needs owner's ok) | |
| M to P | Done (docs, preflight `--stage start`, `add-results`, lowercase code, `--no-catalogue`, interview nodes and `--extracted`, reserved-name message) | tests |
| Q | Runner image id recorded automatically for `form_tests`; **README generated from rules and a kit-tests step not done** | |
| Tutorial | Written: `references/tutorial.md` | |

Tests: 80 in the building skill, 16 in the testing skill, 3 more in `test_crop_anchor`; CSC comparison live: PASS.
Not verified: a fresh cold-start agent building a third app with only these changes (the real check).
