# Business personas, the early vertical slice and desktop acceptance

## Contents

- [Early vertical slice](#early-vertical-slice)
- [Personas](#personas)
- [Visual and usability verification](#visual-and-usability-verification)

## Early vertical slice

Before building more modules, one thin end-to-end scenario passes through database, API and (where a display is available) the form: `scripts/slice_gate.py manifest.json`. It runs argv commands without a shell, stops at the first failure, refuses credentials on the command line and records a result. A layer that cannot run is `not_verified` and makes the gate PARTIAL; it is never counted as passed.

## Personas

`scripts/persona_check.py personas.json` validates simulated staff: each persona has its own database account, never a verification, administration or build account; each scenario belongs to an allowed persona; each expectation cites an independent source (rules, acceptance criteria, owner) and ids, never "current behaviour"; at least one scenario is a vertical slice spanning db and api (and fsal with `--require-ui-slice`). Persona runs call the named-user API and drive the form where practical; a separate verifier reads results with the verification account.

## Visual and usability verification

Record the environment of every screenshot (`building-oracle-forms-apps/scripts/display_env.py`). Headless captures and a clean `layout_lint.py` are necessary, not sufficient: desktop FSAL showed more clipping than headless. Acceptance needs desktop screenshots at each supported size and scaling, a keyboard path check and persona scenarios, and is the requestor's decision. See [visual-design-system.md](../../building-oracle-forms-apps/references/visual-design-system.md). Automatable: lint, button and column fit estimates, black-colour and overflow checks. Not automatable: real font overlap, readability, focus feel, task fit.
