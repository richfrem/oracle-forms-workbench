# 23: CSC tabs comparison screen, Robot tests and screenshots

**Status: backlog, not started (2026-12-11).** Remainder of [plan 20](../done/20-CSC-WORKFLOW-NAVIGATION-EXAMPLE-APP.md),
which is done. Owner request: split what was left in plan 20 into its own plan so plan 20 can close.

## Tasks

| # | Task | Done when |
|---|---|---|
| 1 | Build `CSC_CASE_TABS`: the same case as 8 legacy tab pages, so the chevron design (variant 1) can be compared with tabs | Form builds, validates and compiles; opens from the case list |
| 2 | Run the 8 form scenarios against both screens | Same scenarios pass on both; differences recorded |
| 3 | Robot tests (host and container) for CSC | Pass; results in the test report |
| 4 | Screenshots in the test report and the CSC README (owner screenshots 01-05 optional) | Embedded in the report |
| 5 | Variant 2 decision: build the `section-nav` bean only if variant 1 falls short in task 2 | Owner decides from the comparison; recorded here |

## Notes

- Rules and UAT for CSC are signed off; a new screen that changes behaviour needs the owner's rules review again.
- Anything not run is labelled "not verified". Host runs take over the screen: tell the owner first.
