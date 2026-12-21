# JusticeFlow — Independent Aggregate Lifecycles & Handoff Contracts

> **Architectural Rule (`JF-XCTX-001`):** There is **NO global writable `CASE.status`** column. Police, Crown, and Court Administration operate in parallel with **10 independent aggregates**, **4 auxiliary lifecycles**, and **9 versioned handoff contracts**. A shared `correlation_id` groups related records for authorized projections only — it never confers entitlement or write authority.

## 1. Parallel Contexts at One Instant (Illustrative)

| Police | Crown | Courts |
|---|---|---|
| Investigation: `FOLLOW_UP` | Assessment: `FINALIZED` | Registry: `REGISTERED` |
| RCC: `ACKNOWLEDGED` (v2) | Prosecution: `ACTIVE_PROSECUTION` | File: `ACTIVE` |
| Supplement request: `OPEN` | Task: `EVIDENCE_REVIEW` | Hearing A: `COMPLETED`; Hearing B: `SCHEDULED` |

Closing one domain (`JF-XCTX-002`) never automatically closes another.

---

## 2. The 10 Independent Aggregates

### 2.1 `police_investigation` (Owner: `POLICE`)
```mermaid
stateDiagram-v2
  [*] --> OPEN
  OPEN --> INVESTIGATING : start_investigation
  INVESTIGATING --> REPORT_PREPARATION : prepare_report
  REPORT_PREPARATION --> INVESTIGATING : resume_investigation
  REPORT_PREPARATION --> FOLLOW_UP : request_follow_up
  INVESTIGATING --> FOLLOW_UP : acknowledge_follow_up
  FOLLOW_UP --> INVESTIGATING : complete_follow_up
  INVESTIGATING --> CLOSED : close_investigation (POLICE_SUP)
  CLOSED --> INVESTIGATING : reopen_investigation (POLICE_SUP)
```

| From | Command | To | Authority |
|---|---|---|---|
| `OPEN` | `start_investigation` | `INVESTIGATING` | `POLICE` |
| `INVESTIGATING` | `prepare_report` | `REPORT_PREPARATION` | `POLICE` |
| `REPORT_PREPARATION` | `resume_investigation` | `INVESTIGATING` | `POLICE` |
| `REPORT_PREPARATION` | `request_follow_up` | `FOLLOW_UP` | `POLICE` |
| `INVESTIGATING` | `acknowledge_follow_up` | `FOLLOW_UP` | `POLICE` |
| `FOLLOW_UP` | `complete_follow_up` | `INVESTIGATING` | `POLICE` |
| `INVESTIGATING` | `close_investigation` | `CLOSED` | `POLICE_SUPERVISOR` |
| `CLOSED` | `reopen_investigation` | `INVESTIGATING` | `POLICE_SUPERVISOR` |

### 2.2 `rcc_submission` (Owner: `POLICE`)
```mermaid
stateDiagram-v2
  [*] --> DRAFT
  DRAFT --> UNIT_REVIEW : submit_unit_review
  UNIT_REVIEW --> DRAFT : return_draft (POLICE_SUP)
  UNIT_REVIEW --> SUBMITTED : certify_submit (POLICE_SUP)
  SUBMITTED --> ACKNOWLEDGED : apply_validated_receipt
  ACKNOWLEDGED --> RETURNED : apply_validated_return
  SUBMITTED --> RETURNED : apply_validated_return
  RETURNED --> SUPERSEDED : supersede_with_new_revision
  ACKNOWLEDGED --> SUPERSEDED : supersede_with_new_revision
```

| From | Command | To | Authority |
|---|---|---|---|
| `DRAFT` | `submit_unit_review` | `UNIT_REVIEW` | `POLICE` |
| `UNIT_REVIEW` | `return_draft` | `DRAFT` | `POLICE_SUPERVISOR` |
| `UNIT_REVIEW` | `certify_submit` | `SUBMITTED` | `POLICE_SUPERVISOR` |
| `SUBMITTED` | `apply_validated_receipt` | `ACKNOWLEDGED` | `TRUSTED_HANDOFF` |
| `ACKNOWLEDGED` | `apply_validated_return` | `RETURNED` | `TRUSTED_HANDOFF` |
| `SUBMITTED` | `apply_validated_return` | `RETURNED` | `TRUSTED_HANDOFF` |
| `RETURNED` | `supersede_with_new_revision` | `SUPERSEDED` | `POLICE` |
| `ACKNOWLEDGED` | `supersede_with_new_revision` | `SUPERSEDED` | `POLICE` |

### 2.3 `crown_intake` (Owner: `CROWN`)
```mermaid
stateDiagram-v2
  [*] --> RECEIVED
  RECEIVED --> TRIAGE : begin_triage
  TRIAGE --> RETURNED : return_for_correction
  TRIAGE --> ACCEPTED : accept
  ACCEPTED --> ROUTED : route_assign
```

| From | Command | To | Authority |
|---|---|---|---|
| `RECEIVED` | `begin_triage` | `TRIAGE` | `CROWN_INTAKE` |
| `TRIAGE` | `return_for_correction` | `RETURNED` | `CROWN_INTAKE` |
| `TRIAGE` | `accept` | `ACCEPTED` | `CROWN_INTAKE` |
| `ACCEPTED` | `route_assign` | `ROUTED` | `CROWN_INTAKE` |

### 2.4 `crown_assessment` (Owner: `CROWN`)
```mermaid
stateDiagram-v2
  [*] --> ASSIGNED
  ASSIGNED --> ASSESSING : start_assessment
  ASSESSING --> WAITING_INFORMATION : request_information
  WAITING_INFORMATION --> ASSESSING : review_received_information
  ASSESSING --> REVIEW_REQUIRED : submit_review
  REVIEW_REQUIRED --> REVISION_REQUIRED : return_for_revision (CROWN_SUP)
  REVISION_REQUIRED --> ASSESSING : start_revision
  REVIEW_REQUIRED --> FINALIZED : approve_exact_version (CROWN_SUP)
  ASSESSING --> FINALIZED : finalize_if_no_review_required
```

| From | Command | To | Authority |
|---|---|---|---|
| `ASSIGNED` | `start_assessment` | `ASSESSING` | `CROWN_COUNSEL` |
| `ASSESSING` | `request_information` | `WAITING_INFORMATION` | `CROWN_COUNSEL` |
| `WAITING_INFORMATION` | `review_received_information` | `ASSESSING` | `CROWN_COUNSEL` |
| `ASSESSING` | `submit_review` | `REVIEW_REQUIRED` | `CROWN_COUNSEL` |
| `REVIEW_REQUIRED` | `return_for_revision` | `REVISION_REQUIRED` | `CROWN_SUPERVISOR` |
| `REVISION_REQUIRED` | `start_revision` | `ASSESSING` | `CROWN_COUNSEL` |
| `REVIEW_REQUIRED` | `approve_exact_version` | `FINALIZED` | `CROWN_SUPERVISOR` |
| `ASSESSING` | `finalize_if_no_review_required` | `FINALIZED` | `CROWN_COUNSEL` |

### 2.5 `crown_prosecution` (Owner: `CROWN`)
```mermaid
stateDiagram-v2
  [*] --> OPEN
  OPEN --> PREPARATION : begin_preparation
  PREPARATION --> ACTIVE_PROSECUTION : start_prosecution_work
  ACTIVE_PROSECUTION --> REVIEW_PENDING : initiate_reassessment
  REVIEW_PENDING --> ACTIVE_PROSECUTION : record_review_continue
  REVIEW_PENDING --> CONCLUDING : record_review_conclude
  ACTIVE_PROSECUTION --> CONCLUDING : review_dispositions
  CONCLUDING --> CLOSED : close_after_required_work
  CLOSED --> REOPENED : approve_reopen (CROWN_SUP)
  REOPENED --> ACTIVE_PROSECUTION : resume_work
```

| From | Command | To | Authority |
|---|---|---|---|
| `OPEN` | `begin_preparation` | `PREPARATION` | `CROWN_COUNSEL` |
| `PREPARATION` | `start_prosecution_work` | `ACTIVE_PROSECUTION` | `CROWN_COUNSEL` |
| `ACTIVE_PROSECUTION` | `initiate_reassessment` | `REVIEW_PENDING` | `CROWN_COUNSEL` |
| `REVIEW_PENDING` | `record_review_continue` | `ACTIVE_PROSECUTION` | `CROWN_COUNSEL` |
| `REVIEW_PENDING` | `record_review_conclude` | `CONCLUDING` | `CROWN_COUNSEL` |
| `ACTIVE_PROSECUTION` | `review_dispositions` | `CONCLUDING` | `CROWN_COUNSEL` |
| `CONCLUDING` | `close_after_required_work` | `CLOSED` | `CROWN_COUNSEL` |
| `CLOSED` | `approve_reopen` | `REOPENED` | `CROWN_SUPERVISOR` |
| `REOPENED` | `resume_work` | `ACTIVE_PROSECUTION` | `CROWN_COUNSEL` |

### 2.6 `charging_release` (Owner: `CROWN`)
`JF_CHARGING_RELEASE` binds `assessment_version_id` (exact `FINALIZED` version), `supervisory_review_id` (matching that exact version when review is required), and immutable `snapshot_hash` (canonical SHA-256 over `assessment_version_id` + sorted approved allegation IDs/codes/party links).

```mermaid
stateDiagram-v2
  [*] --> DRAFT
  DRAFT --> APPROVED : approve_exact_snapshot
  APPROVED --> RELEASED : confirm_instrument_and_release
  RELEASED --> AMENDMENT_PENDING : request_amendment
  AMENDMENT_PENDING --> SUPERSEDED : supersede_with_approved_release
```

| From | Command | To | Authority | Guard |
|---|---|---|---|---|
| `DRAFT` | `approve_exact_snapshot` | `APPROVED` | `CROWN_AUTHORIZED` | Exact `FINALIZED` `assessment_version_id`; matching `supervisory_review_id` when review required; immutable `snapshot_hash` frozen |
| `APPROVED` | `confirm_instrument_and_release` | `RELEASED` | `CROWN_AUTHORIZED` | `release.status = 'APPROVED'`; `release.assessment_version_id = assessment.current_version_id`; recomputed hash of frozen `JF_REFERRAL_ALLEGATION` rows equals `snapshot_hash` and caller's `expected_snapshot_hash`; confirmed `instrument_ref` |
| `RELEASED` | `request_amendment` | `AMENDMENT_PENDING` | `JFR_COUNSEL` / `JFR_CROWN_SUP` | Assigned counsel may request amendment; cannot self-approve release/supersession when review is required |
| `AMENDMENT_PENDING` | `supersede_with_approved_release` | `SUPERSEDED` | `CROWN_AUTHORIZED` | Replacement release `APPROVED` for exact finalized version; `supervisor_id != proposed_by` when review required |

### 2.7 `registry_receipt` (Owner: `COURT_REGISTRY`)
```mermaid
stateDiagram-v2
  [*] --> PENDING
  PENDING --> RECEIVED : acknowledge
  RECEIVED --> CLARIFICATION_REQUESTED : request_clarification
  CLARIFICATION_REQUESTED --> CLARIFICATION_RESOLVED : apply_clarification_response (TRUSTED_HANDOFF)
  CLARIFICATION_RESOLVED --> CLARIFICATION_REQUESTED : request_clarification
  CLARIFICATION_RESOLVED --> REGISTERED : register_valid_referral
  CLARIFICATION_REQUESTED --> SUPERSEDED : supersede_with_amendment (TRUSTED_HANDOFF)
  RECEIVED --> REGISTERED : register_valid_referral
```

| From | Command | To | Authority | Guard |
|---|---|---|---|---|
| `PENDING` | `acknowledge` | `RECEIVED` | `REGISTRY_CLERK` | Valid released referral envelope received |
| `RECEIVED` | `request_clarification` | `CLARIFICATION_REQUESTED` | `REGISTRY_CLERK` | Explicit clarification message; Crown source remains immutable |
| `CLARIFICATION_REQUESTED` | `apply_clarification_response` | `CLARIFICATION_RESOLVED` | `TRUSTED_HANDOFF` | Validated internal envelope from `JF_HANDOFF_INTERNAL` matching receipt & correlation |
| `CLARIFICATION_RESOLVED` | `request_clarification` | `CLARIFICATION_REQUESTED` | `REGISTRY_CLERK` | Further ambiguity found; explicit message required |
| `CLARIFICATION_RESOLVED` | `register_valid_referral` | `REGISTERED` | `REGISTRY_CLERK` | Envelope `payload_hash = charging_release.snapshot_hash` and confirmed `instrument_ref` |
| `CLARIFICATION_REQUESTED` | `supersede_with_amendment` | `SUPERSEDED` | `TRUSTED_HANDOFF` | Validated amended referral envelope supersedes prior receipt |
| `RECEIVED` | `register_valid_referral` | `REGISTERED` | `REGISTRY_CLERK` | Envelope `payload_hash = charging_release.snapshot_hash` and confirmed `instrument_ref` |

### 2.8 `court_file` (Owner: `COURT_ADMIN`)
```mermaid
stateDiagram-v2
  [*] --> REGISTERED
  REGISTERED --> REGISTERED : apply_amended_referral
  REGISTERED --> PRE_HEARING : begin_pre_hearing
  PRE_HEARING --> PRE_HEARING : apply_amended_referral
  PRE_HEARING --> ACTIVE : activate_file
  ACTIVE --> ACTIVE : apply_amended_referral
  ACTIVE --> DISPOSITION_RECORDED : record_all_required_dispositions
  DISPOSITION_RECORDED --> ADMIN_CLOSED : close_administration
```

| From | Command | To | Authority | Guard |
|---|---|---|---|---|
| `REGISTERED` | `begin_pre_hearing` | `PRE_HEARING` | `COURT_CLERK` | Assigned venue; active court file |
| `PRE_HEARING` | `activate_file` | `ACTIVE` | `COURT_CLERK` | Pre-hearing checklist complete |
| `REGISTERED` / `PRE_HEARING` / `ACTIVE` | `apply_amended_referral` | *(same state, version incremented)* | `REGISTRY_CLERK` | Requires `predecessor_release_version = court_file.current_release_version`; stale releases rejected; identical duplicate (same idempotency key + payload hash) replays safely; duplicate with different idempotency key rejected by unique `(court_file_id, release_version)` constraint. Historical `JF_COURT_CASE_CHARGE` rows are NEVER overwritten/deleted (undisposed prior rows marked `SUPERSEDED_BY_AMENDMENT`; already-disposed charges remain untouched). |
| `ACTIVE` | `record_all_required_dispositions` | `DISPOSITION_RECORDED` | `COURT_CLERK` | Every active charge has a recorded disposition |
| `DISPOSITION_RECORDED` | `close_administration` | `ADMIN_CLOSED` | `COURT_CLERK` | Zero active hearings, zero unresolved charges, closure prerequisites met |

### 2.9 `hearing` (Owner: `COURT_ADMIN`)
```mermaid
stateDiagram-v2
  [*] --> REQUESTED
  REQUESTED --> SCHEDULED : reserve_slot (SCHEDULER)
  SCHEDULED --> SCHEDULED : reschedule (SCHEDULER)
  SCHEDULED --> CANCELLED : cancel (SCHEDULER)
  SCHEDULED --> COMPLETED : record_completion (COURT_CLERK)
  SCHEDULED --> ADJOURNED : record_adjournment (COURT_CLERK)
```

| From | Command | To | Authority |
|---|---|---|---|
| `REQUESTED` | `reserve_slot` | `SCHEDULED` | `SCHEDULER` |
| `SCHEDULED` | `reschedule` | `SCHEDULED` | `SCHEDULER` |
| `SCHEDULED` | `cancel` | `CANCELLED` | `SCHEDULER` |
| `SCHEDULED` | `record_completion` | `COMPLETED` | `COURT_CLERK` |
| `SCHEDULED` | `record_adjournment` | `ADJOURNED` | `COURT_CLERK` |

### 2.10 `record_hold` (Owner: `RECORDS`)
```mermaid
stateDiagram-v2
  [*] --> HOLD_ACTIVE
  HOLD_ACTIVE --> HOLD_RELEASE_PENDING : request_hold_release
  HOLD_RELEASE_PENDING --> HOLD_RELEASED : approve_independent_release (RECORDS_APPROVER)
  HOLD_RELEASE_PENDING --> HOLD_ACTIVE : reject_release (RECORDS_APPROVER)
```

| From | Command | To | Authority |
|---|---|---|---|
| `HOLD_ACTIVE` | `request_hold_release` | `HOLD_RELEASE_PENDING` | `RECORDS` |
| `HOLD_RELEASE_PENDING` | `approve_independent_release` | `HOLD_RELEASED` | `RECORDS_APPROVER` (`JFR_RECORDS_APPROVER` / `JF_N_RECORDS_SUP`, mutually exclusive with `JFR_RECORDS`; `requested_by != approved_by`) |
| `HOLD_RELEASE_PENDING` | `reject_release` | `HOLD_ACTIVE` | `RECORDS_APPROVER` (`JFR_RECORDS_APPROVER` / `JF_N_RECORDS_SUP`, mutually exclusive with `JFR_RECORDS`; reason required) |

### 2.11 Authority Label Mapping
- **`RECORDS_APPROVER`**: distinct DB role `JFR_RECORDS_APPROVER` (persona `JF_N_RECORDS_SUP`, mutually exclusive with `JFR_RECORDS`). Granted `EXECUTE` ONLY on `JF_RECORDS_API.APPROVE_HOLD_RELEASE`, `REJECT_HOLD_RELEASE`, `APPROVE_RETENTION_DRY_RUN`, and read-only review queries; enforces `requested_by != approved_by`.
- **`CROWN_AUTHORIZED`**: policy-gated split — assigned `JFR_COUNSEL` for non-restricted / non-review-required finalized cases; distinct `JFR_CROWN_SUP` (`supervisor_id != proposed_by`, plus explicit P4 grant if sealed) for restricted or review-required cases. `JFR_COUNSEL` may `request_amendment` but never self-approve release/supersession when review is required.
- **`TRUSTED_HANDOFF`**: internal package `JF_HANDOFF_INTERNAL` inside `JF_API` with Oracle `ACCESSIBLE BY` whitelist (`JF_CROWN_API`, `JF_REVIEW_API`, `JF_REGISTRY_API`, `JF_HEARING_API`, `JF_RECORDS_API`); **never** granted to any human runtime role/user (`JFR_*`/`JF_*`).

---

## 3. Auxiliary Lifecycles (4)

### 3.1 `allegation_decision` (Owner: `CROWN`)

| From | Command | To | Authority | Guard |
|---|---|---|---|---|
| `PENDING` | `propose_approve` | `PROPOSED_APPROVE` | `CROWN_COUNSEL` | Assigned counsel; reason code + text required; versioned |
| `PENDING` | `propose_decline` | `PROPOSED_DECLINE` | `CROWN_COUNSEL` | Assigned counsel; reason code + text required; versioned |
| `PENDING` | `propose_alternative` | `PROPOSED_ALTERNATIVE` | `CROWN_COUNSEL` | Assigned counsel; explicit human decision; reason code + text required |
| `PENDING` / `PROPOSED_*` | `defer_decision` | `DEFERRED` | `CROWN_COUNSEL` | Explicit deferral reason; remains excluded from charging release |
| `DEFERRED` | `resume_decision` | `PENDING` | `CROWN_COUNSEL` | New linked version preserves deferred history |
| `PROPOSED_APPROVE` | `finalize_approve` | `FINAL_APPROVE` | `CROWN_AUTHORIZED` | Exact `assessment_version_id`; `supervisor_id != proposed_by` if review required |
| `PROPOSED_DECLINE` | `finalize_decline` | `FINAL_DECLINE` | `CROWN_AUTHORIZED` | Exact `assessment_version_id`; excluded from court referral (`JF-CWN-005`) |
| `PROPOSED_ALTERNATIVE` | `finalize_alternative` | `FINAL_ALTERNATIVE` | `CROWN_AUTHORIZED` | Exact `assessment_version_id`; creates linked alternative-measures follow-up task; NO referral unless later versioned reassessment |
| `FINAL_ALTERNATIVE` | `complete_alternative_task` | `FINAL_ALTERNATIVE` *(task `COMPLETED`)* | `CROWN_COUNSEL` | Human completion notes recorded; preserves decision immutability; no auto-referral (`JF-XCTX-009`) |
| `FINAL_*` | `reassess_with_new_version` | `PENDING` *(new version)* | `CROWN_COUNSEL` | Prior final version remains immutable; new version required before any referral change |

### 3.2 `court_charge` (Owner: `COURT_ADMIN`)

| From | Command | To | Authority | Guard |
|---|---|---|---|---|
| *(new)* | `file_charge_from_release` | `FILED` | `REGISTRY_CLERK` | Valid confirmed `charging_release` snapshot with matching `payload_hash` |
| `FILED` | `activate_charge` | `ACTIVE` | `COURT_CLERK` | Parent `court_file` active at assigned venue |
| `FILED` / `ACTIVE` | `supersede_by_amendment` | `SUPERSEDED_BY_AMENDMENT` | `REGISTRY_CLERK` | Only via validated `apply_amended_referral` with matching predecessor version; undisposed charges only |
| `ACTIVE` | `record_charge_disposition` | `DISPOSITION_RECORDED` | `COURT_CLERK` | Source-backed synthetic disposition reference; does NOT auto-dispose other charges or auto-close prosecution (`JF-XCTX-007`) |

### 3.3 `information_request` (Owner: `CROWN` — response by `POLICE`)

| From | Command | To | Authority | Guard |
|---|---|---|---|---|
| *(new)* | `request_information` | `OPEN` | `CROWN_COUNSEL` | Assigned counsel; scoped prompt & due date; preserves assessment history (`JF-CWN-002`) |
| `OPEN` | `respond_information_request` | `ANSWER_RECEIVED` | `POLICE` | Own-unit police officer; permitted response/document versions only; no assessment mutation |
| `ANSWER_RECEIVED` | `mark_response_reviewed` | `REVIEWED` | `CROWN_COUNSEL` | Assigned counsel acknowledges response without silently overwriting assessment |
| `REVIEWED` | `close_information_request` | `CLOSED` | `CROWN_COUNSEL` | Crown-only closure (`POLICE` denied); assessment history remains preserved |

### 3.4 `retention_review` (Owner: `RECORDS`)

| From | Command | To | Authority | Guard |
|---|---|---|---|---|
| `NOT_ELIGIBLE` | `evaluate_retention_eligibility` | `ELIGIBILITY_REVIEW` | `RECORDS` (`JFR_RECORDS`) | Synthetic 365-day post-closure elapsed AND zero active `HOLD_ACTIVE`/`HOLD_RELEASE_PENDING` holds |
| `ELIGIBILITY_REVIEW` | `approve_dry_run_eligibility` | `DRY_RUN_APPROVED` | `RECORDS_APPROVER` (`JFR_RECORDS_APPROVER`) | Distinct approver (`requested_by != approved_by`); zero active holds; dry-run only — NO hard purge (`JF-REC-002`) |
| `ELIGIBILITY_REVIEW` / `DRY_RUN_APPROVED` | `revert_on_new_hold` | `NOT_ELIGIBLE` | `RECORDS` (`JFR_RECORDS`) | New active hold placed or file reopened; clears dry-run eligibility flag with audit event |

> **Immutability:** Submitted RCCs, released instruments/referrals, final decisions, and hearing histories are immutable; replacements are always linked new versions.

---

## 4. Versioned Handoff Contracts (9)

### 4.1 Required 13-Field Event Envelope
Every outbox/inbox event carries all 13 fields:
1. `event_id`
2. `event_type`
3. `schema_version`
4. `correlation_id`
5. `entity_id`
6. `entity_version`
7. `producer_context`
8. `recipient_context`
9. `authenticated_actor_id`
10. `created_at`
11. `idempotency_key`
12. `payload_hash`
13. `release_class`

### 4.2 Handoff Table

| Event | Producer | Recipient | Projection (Included) | Excluded | Receipt Rule |
|---|---|---|---|---|---|
| `RCC_SUBMITTED` | `POLICE` | `CROWN` | Certified report version, released allegation/party/evidence manifest, routing | Internal investigative work notes not explicitly released | Deduplicate by sender and version; create independent intake record |
| `RCC_RECEIPT_OR_RETURN` | `CROWN` | `POLICE` | Report/version reference, acknowledged/returned, safe reason or request | Crown assessment notes | Validated system applies acknowledgement/return on own submission; no mutation of certified content |
| `INFORMATION_REQUEST` | `CROWN` | `POLICE` | Request ID, RCC version, authorized prompt, due target | Privileged analysis | Police work item; no forced investigation state |
| `INFORMATION_RESPONSE` | `POLICE` | `CROWN` | Request ID, permitted response and released document versions | Unsent police work | Crown request answer recorded; assessment change remains explicit |
| `REFERRAL_RELEASED` | `CROWN` | `COURT_REGISTRY` | Approved version, synthetic confirmed charging instrument reference, approved charge/party subset | Drafts, declined allegations, privileged notes, unreleased evidence | Validate exact release version; no registry file until explicit register |
| `REGISTRY_RECEIPT` | `COURT_REGISTRY` | `CROWN` | Release reference, registered court ref or safe clarification request | Unrelated court files | Crown receives status only; does not auto-close assessment/prosecution |
| `REFERRAL_AMENDMENT_RELEASED` | `CROWN` | `COURT_REGISTRY` | Version, predecessor version, permitted amended data | Internal reasoning | Never overwrite earlier release; reject duplicate mismatch; require predecessor |
| `COURT_DISPOSITION_RECORDED` | `COURT_ADMIN` | `CROWN` | Court file/charge/hearing reference, authorized recorded outcome metadata | Other court matters or nonreleased notes | Crown reviews; no automatic prosecution closure |
| `RELEASED_MILESTONE` | `AUTHORIZED_CONTEXT` | `AUTHORIZED_CONTEXT` | Minimal permitted progress notice | All private statuses and unrelated identifiers | Projection-only; cannot mutate authoritative other domain state |
