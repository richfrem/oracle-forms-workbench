# Agency workflow state map (Wave 7B)

Three bounded contexts keep **independent** lifecycles. No global case status exists and none is created. The same correlation reference can be `ACKNOWLEDGED` for Police and `REVIEW_REQUIRED` for Crown at the same time (owner observation, correct by design). Status words below come from the CHECK constraints in `sql/03_data_tables.sql`; no business status was added and the signed rules are untouched. Data for the bars comes from `jf_api.jf_process_api.get_process_bar(context, key)` (`sql/22_process_bar_api.sql`), which is **visualization only**: every change still goes through the workflow APIs and their authorization (JF-SEC-003/004, JF-XCTX-008). Clicking a stage never changes state.

## Stage grouping (derived, not illustrative)

| Context (key) | Stages | Source of each stage |
|---|---|---|
| Police (investigation_id) | Investigation, RCC Draft, Unit Review, Submitted, Acknowledged | investigation status; report status; `POLICE_REPORT` workflow events for UNIT_REVIEW, SUBMITTED, ACKNOWLEDGED |
| Crown (case_id) | Intake, Assessment, Supervisory Review, Release, Prosecution | latest intake row; assessment_status; release row (status, supervisory_review_id); prosecution_status |
| Court (court_file_id) | Referral, Registration, Scheduling, Hearings, Disposition, Closure | registry receipt status; court file status; hearing rows (REQUESTED, SCHEDULED, ADJOURNED with/without successor, COMPLETED) |

Deliberate differences from the illustrative stages in the work order:
- **Crown has no separate "Decision" stage.** Per-allegation decisions are proposed during Assessment and made final by the supervisory approval that creates the release; there is no independent decision lifecycle. Folded into Supervisory Review.
- **Police ends at Acknowledged.** It is the only cross-agency milestone Police may see (the receipt applied through the trusted handoff). Crown and court progress are never shown to Police.
- **Court "Referral" is the registry receipt**, which arrives only through the authorised release.

## State vocabulary (existing JfProcessBar, no component change)
done, current, todo, waiting (blocked or returned), success (final), unknown. `unknown` means the record is past a stage but **no recorded milestone proves it** (never inferred as done), or the supporting row is missing. `todo` means not reached. Skipped stages cannot be drawn distinctly (no `skipped` state in the component): they show `todo` or `unknown`; a backward-compatible `skipped` state is a proposed component extension, not built.

## Mermaid state diagrams

```mermaid
stateDiagram-v2
  [*] --> OPEN: start_investigation
  OPEN --> INVESTIGATING
  INVESTIGATING --> REPORT_PREPARATION
  REPORT_PREPARATION --> FOLLOW_UP
  FOLLOW_UP --> CLOSED
  state "RCC report" as R {
    [*] --> DRAFT
    DRAFT --> UNIT_REVIEW: submit_unit_review
    UNIT_REVIEW --> SUBMITTED: certify_submit (trusted handoff to Crown)
    SUBMITTED --> ACKNOWLEDGED: apply_validated_receipt
    DRAFT --> RETURNED: return_draft
    RETURNED --> DRAFT: revise
    ACKNOWLEDGED --> SUPERSEDED
  }
```

```mermaid
stateDiagram-v2
  state "Intake" as I {
    [*] --> RECEIVED
    RECEIVED --> TRIAGE: begin_triage
    TRIAGE --> ROUTED: accept_and_route
    TRIAGE --> RETURNED: return to police
  }
  state "Assessment (assessment_status)" as A {
    [*] --> ASSIGNED
    ASSIGNED --> ASSESSING: start_assessment
    ASSESSING --> WAITING_INFORMATION: information request
    WAITING_INFORMATION --> ASSESSING: response
    ASSESSING --> REVIEW_REQUIRED: submit_for_review
    REVIEW_REQUIRED --> REVISION_REQUIRED: supervisor returns
    REVISION_REQUIRED --> ASSESSING
    REVIEW_REQUIRED --> FINALIZED: approve
  }
  state "Release" as L {
    [*] --> DRAFT
    DRAFT --> APPROVED: approve_exact_snapshot
    APPROVED --> RELEASED: confirm_instrument_and_release
    RELEASED --> AMENDMENT_PENDING
    AMENDMENT_PENDING --> SUPERSEDED
  }
  state "Prosecution (prosecution_status)" as P {
    [*] --> OPEN
    OPEN --> PREPARATION
    PREPARATION --> ACTIVE_PROSECUTION
    ACTIVE_PROSECUTION --> REVIEW_PENDING
    REVIEW_PENDING --> CONCLUDING
    CONCLUDING --> CLOSED
    CLOSED --> REOPENED
  }
```

```mermaid
stateDiagram-v2
  state "Registry receipt" as RR {
    [*] --> PENDING: deliver_release_to_registry
    PENDING --> RECEIVED
    RECEIVED --> CLARIFICATION_REQUESTED
    CLARIFICATION_REQUESTED --> CLARIFICATION_RESOLVED
    RECEIVED --> REGISTERED
    CLARIFICATION_RESOLVED --> REGISTERED
  }
  state "Court file" as CF {
    [*] --> REGISTERED
    REGISTERED --> PRE_HEARING
    PRE_HEARING --> ACTIVE
    ACTIVE --> DISPOSITION_RECORDED
    ACTIVE --> ADMIN_CLOSED
    DISPOSITION_RECORDED --> ADMIN_CLOSED
  }
  state "Hearing (many per file)" as H {
    [*] --> REQUESTED
    REQUESTED --> SCHEDULED
    SCHEDULED --> COMPLETED
    SCHEDULED --> ADJOURNED: successor hearing via predecessor_hearing_id
    SCHEDULED --> CANCELLED
  }
```

## Cross-agency milestones (authorised handoff only)
Police submit (certify_submit) -> Crown intake RECEIVED -> Police report ACKNOWLEDGED (receipt, visible to Police) ; Crown release RELEASED -> court receipt PENDING (visible to Court). Nothing else crosses a boundary.

## Evidence and gaps
- Tests: `tests/wave7_process_bar_tests.py` (15/15) compare the API with states expected from each generated journey's planned stage and with the independent JF_VERIFY hearing view; negative tests cover wrong role, wrong region, wrong context and absent keys; the police output carries no Crown/court status words.
- Not exercised (not fabricated): an adjourned hearing **without** a successor (state `waiting`) does not exist in the dataset.
- Findings: `jf_charging_release.supervisory_review_id` is populated for only 1 of 37 releases, so the supervisory approval milestone is read from the release status instead (consistent with ISS-045, audit gaps); baseline fixtures have few workflow events, so older police rows can show `unknown` for milestones that are not recorded.
- **Done (7B close-out):** the bars are placed on Police RCC, Court files and Referral inbox, and the Crown bar uses `get_process_bar_by_corr` (ISS-050, ISS-052 resolved). Earlier text here said this was not done; corrected in Wave 10. Headless tests: `bar_police`, `bar_inbox`, `bar_files`. No dedicated Crown bar interaction run exists yet (Wave 10 SIB-037).
