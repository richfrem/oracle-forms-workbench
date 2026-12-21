# Hearing outcome and charge disposition codes - PROPOSAL (owner review required)

Status: PROPOSED. All lists below are FICTIONAL demonstration classifications invented by the Wave 6 forms agent. None is an authoritative BC source. Court staff record supplied outcomes; they never decide them. The only existing authoritative-to-the-project lookup is HEARING_TYPE (FIRST_APP, ARRAIGN, TRIAL), defined in the seed data.

## A. Hearing outcome (applies to ONE hearing event, once it has occurred)
| Code | Meaning | Applies when | Next lifecycle step |
|---|---|---|---|
| HEARD | Hearing took place and concluded | Hearing was SCHEDULED and held | Hearing COMPLETED; further hearing may be requested |
| ADJOURNED | Hearing opened or was called but moved to a later date | SCHEDULED | Hearing closed; new REQUESTED hearing linked (scheduling-conflict/adjournment scenarios) |
| NOT_PROCEEDED | Hearing did not go ahead (e.g. absent party, no time) | SCHEDULED | Hearing closed; reschedule request |
| WITHDRAWN | Hearing removed because the matter was withdrawn | REQUESTED or SCHEDULED | Hearing cancelled; booking released |
Note: ADJOURNED is recommended to be added to F1's list (HEARD, WITHDRAWN, NOT_PROCEEDED) because the scenario catalogue has adjournment scenarios.

## B. Charge disposition (applies to ONE charge/allegation on a court file, recorded on or after a hearing)
| Code | Meaning | Notes |
|---|---|---|
| CONVICTED | Finding of guilt recorded | Terminal for the charge |
| ACQUITTED | Finding of not guilty recorded | Terminal |
| STAYED | Proceedings on the charge stayed | Terminal in demo; real law allows later recommencement |
| WITHDRAWN | Charge withdrawn | Distinct from hearing outcome WITHDRAWN: affects the charge, not the hearing |
| DISMISSED | Charge dismissed by the court | Terminal |
Distinction: a hearing outcome describes what happened at a sitting; a disposition is the status of an individual charge and may be recorded once per charge, possibly at a different hearing than where other charges were resolved (mixed-outcome scenarios). One hearing may carry several dispositions; a disposition never reopens by itself.

## C. Decisions requested from owner
1. Accept, rename or trim lists A and B (add ADJOURNED?).
2. Confirm they remain labelled as fictional demonstration classifications.
3. Confirm whether charge disposition needs a reason/free-text note and whether dispositions are amendable (correction event) or immutable.
Implementation of unrelated work continues; code lists live in lookup tables so changes are data-only.
