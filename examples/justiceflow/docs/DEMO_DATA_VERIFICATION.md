# Wave 7 demo data: the 13 re-run journeys

Run A1 planned 61 journeys (seed in `demo-A1.json`); 48 reached their planned stage and 13 failed. Ordinals 8, 15, 16, 19, 20, 21, 29, 32, 34, 38, 44, 46, 47 were re-run as run A2 (`DEMO7-A2-<ordinal>`, same plan stages).

## Why A1 failed (two causes, neither a defect in the security model)
| Count | Error | Cause | Resolution |
|---|---|---|---|
| 8 | ORA-20999 from `JF_N_SCHED_A` (booking stages) | No open slots: only room 1 had availability and only on 2026-12-22/23, so the slots were used up. | `sql/21_demo_reference_data.sql` adds business-hours availability and holidays (reference data only). |
| 5 | ORA-20124 from `JF_N_CROWN_SUP` (release stages) | `approve_exact_snapshot` correctly refuses when no allegation is approved; the generated plan had declined all allegations for a journey that had to reach `released`. | Generator forces the first decision to PROPOSED_APPROVE for stages at or past `released`. Business rule unchanged. |

## Verification
`python3 tests/wave7_verifier.py --runs A2` gives **13 journeys match, 0 mismatch, 0 not reached** (re-run on this branch). All runs: 48 match, 0 mismatch, 13 not verified (the A1 originals). The verifier reads only JF_VERIFY views and compares each journey with stage-based expectations defined in the verifier (intake, release and receipt states; hearing states; no digest mismatch), not with the runner's own result.

## Limits (be honest)
- The A2 re-runs prove the planned stages were reached and the states are consistent. They do not show the original failures were harmless: the A1 attempts left partial records (`DEMO7-A1-<ordinal>`) which cannot be deleted (committed rows) and are not verified.
- The expectations are coarse (state names); party and allegation counts are plan-derived, not viewable through JF_VERIFY.
- The fix for cause 2 changes the generated plan, not the application.
