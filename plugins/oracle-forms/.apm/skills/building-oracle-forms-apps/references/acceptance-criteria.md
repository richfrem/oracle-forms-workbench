# Acceptance criteria for this skill

## Contents

- [The skill](#the-skill)
- [A run](#a-run)

## The skill

- `audit_skill.py --mode source` and `--mode installed` pass.
- `python3 -m unittest discover -s tests` passes (interview, run audit); the gate tests in `testing-oracle-forms-apps` pass.
- `check_skill_map.py` passes; `render_tree_mmd.py --check` passes; `validate_app.py` passes on `examples/csc/app.json`.
- Routing evals in `evals/evals.json` behave: build requests trigger; compile, test, database-change and tns requests do not.

## A run

- `audit_run.py --complete` passes; a simulated run is labelled and is never reported as an acceptance by a person.
- Every rule in the catalogue is signed off before the build, named in the SQL, tagged in a test, and every acceptance
  criterion was accepted by the requestor one at a time (`gate --stage uat`).
- The app's uninstall leaves nothing behind (checked by snapshot, once `snapshot_diff.py` exists).
- Anything not run is listed as not verified in the handover.
