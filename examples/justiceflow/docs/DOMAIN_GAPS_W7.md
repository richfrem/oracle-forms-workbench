# JusticeFlow Domain Gap Analysis for Wave 7 (WO-7D)

> Status: **PROPOSED, analysis only.** Static read of `sql/02_sec_tables.sql`, `sql/03_data_tables.sql`, `docs/DATA_MODEL.md`, `docs/DOMAIN_COMPLETENESS.md`, `docs/domain-completeness.json`, `docs/DOMAIN_GAPS.md` and `docs/handoff/DOMAIN_ENTITY_CATALOG.json`. No database was queried and nothing was built. This is a synthetic design, not legal advice. No legal classification is invented here; the catalog itself says it is a candidate inventory, not DDL and not an official spec, and that equivalent existing structures are mapped first. The 54 signed rules stay frozen; anything new would be a `JF-EXT-*` proposal.

## 1. Classification vocabulary

- **implemented**: a table exists and the entity's core purpose and main attributes are covered.
- **partial**: a table or stand-in exists, but material attributes or the procedure that populates it are missing.
- **deferred**: not built; plausibly useful, pending an owner decision or later wave (existing backlog id given where one exists).
- **not needed**: not required for the approved scope. These are the existing proposed OUT_OF_SCOPE items, so this is a recommendation for the owner to confirm, not a ruling.

This agrees with the existing `ENT-00..66` rows in `domain-completeness.json`, with the stricter reading that an entity needing a missing populate procedure or lacking material attributes is partial.

## 2. Counts (computed)

| Class | Entities |
|---|---:|
| implemented | 21 |
| partial | 16 |
| deferred | 24 |
| not needed | 6 |
| **total** | **67** |

## 3. Attribute coverage (computed)

Method: `python3` script (scratch, not committed) parses every `CREATE TABLE` in `sql/02_sec_tables.sql` and `sql/03_data_tables.sql` (62 tables) for column names. For each of the 67 catalog entities the script lists the `proposed_fields` and compares them with the columns of the tables that entity is mapped to above. Tier 1 is an exact column-name match. Tier 2 adds a loose match (substring, or same words ignoring id/at/by/code/ref/flag). The catalog uses logical names that differ from physical names (for example `role_code` vs `party_role_code`), so both tiers are lower bounds; they are not a semantic mapping. The seven `shared_field_candidates` (stable_id, created_at and so on) are not among the 517 and are excluded.

- Catalog attributes: **517** across 67 entities.
- Exact name match in mapped tables: **54** (10.4%).
- Loose match: **71** (13.7%).
- By class (attributes / exact / loose):

| Class | Entities | Attributes | Exact | Loose |
|---|---:|---:|---:|---:|
| implemented | 21 | 183 | 34 | 46 |
| partial | 16 | 120 | 19 | 24 |
| deferred | 24 | 165 | 1 | 1 |
| not needed | 6 | 49 | 0 | 0 |

Reading: even implemented entities match few catalog names because the build deliberately keeps PII-minimal, synthetic-only columns (for example no legal name or birth date on `jf_party`). Low attribute coverage is mostly a design choice; the catalog rules say to collect only where necessary and authorized. Entity classification, not the percentage, is the decision tool.

## 4. Entity classification (all 67)

| Entity | Context | Class | Table(s) | Reason |
|---|---|---|---|---|
| ORG_UNIT | REF | **implemented** | jf_org_unit, jf_region, jf_court_location | Hierarchy, type and region present; effective dates, jurisdiction and integration ref absent (JF-EXT-015). |
| PERSONNEL | SECURITY | **partial** | jf_app_principal, jf_membership | Principals and dated memberships exist; no staff ref or appointment period. |
| SCOPE_ASSIGNMENT | SECURITY | **implemented** | jf_membership, jf_case_assignment, jf_case_access_grant, jf_access_request | Role/region/unit/location scope, case assignment and time-limited grants all built and verified. |
| PARTY | PROTECTED | **partial** | jf_party | Synthetic ref, display name and tier only; no legal name, identity status or source by design (PII minimisation). |
| PARTY_ALIAS | PROTECTED | **deferred** | - | No alias table; only needed if a scenario requires alias search; owner call (JF-EXT-003). |
| PARTY_CONTACT | PROTECTED | **partial** | jf_party_contacts_restricted | Restricted VPD table with synthetic summary/address/email; no typed, dated, safe-contact structure. |
| CASE_PARTY | POLICE/CROWN/COURT | **partial** | jf_case_party | Table and role check exist (ACCUSED, WITNESS, VICTIM_SYNTHETIC, COMPLAINANT, LEGAL_REP); no API creates links (CAP-06). |
| PARTY_RELATIONSHIP | PROTECTED | **deferred** | - | No party-to-party relationships; needed only for related-party and conflict scenarios. |
| OCCURRENCE | POLICE | **partial** | jf_police_investigation | Investigation header (external ref, title, status) stands in; no occurrence date/place/type. |
| INVESTIGATOR_ASSIGNMENT | POLICE | **deferred** | - | Scope comes from org unit; no per-file investigator assignment. |
| NARRATIVE_SECTION | POLICE | **partial** | jf_police_report_version | One narrative text per version, not sectioned. |
| RCC | POLICE | **implemented** | jf_police_report | Report header with version pointer, status and tier built and verified. |
| RCC_VERSION | POLICE | **implemented** | jf_police_report_version | Immutable versions with checksum and submit audit built and verified. |
| ALLEGATION | POLICE | **implemented** | jf_report_allegation, jf_allegation | Police allegations per version and Crown working copy (44 seeded). |
| OFFENCE_ELEMENT | REF | **deferred** | - | allegation_code is free text; element tracking needs owner-supplied fictional codes. |
| ALLEGATION_ELEMENT | POLICE | **deferred** | - | Depends on OFFENCE_ELEMENT; no element-level assessment. |
| ALLEGATION_MATERIAL | POLICE/CROWN | **deferred** | jf_report_doc_link (report level only) | Documents link to a report version, not to an allegation (JF-EXT-004). |
| EVIDENCE_ITEM | POLICE | **deferred** | - | No exhibit register; documents are the only evidence-like object (JF-EXT-004). |
| EVIDENCE_TRANSFER | POLICE | **deferred** | - | No chain-of-custody records; depends on EVIDENCE_ITEM. |
| STATEMENT | POLICE | **deferred** | - | No witness/accused statement records (JF-EXT-004). |
| DOCUMENT | POLICE/CROWN/COURT | **partial** | jf_document | Header with category, tier and active version built; no create procedure (CAP-07). |
| DOCUMENT_VERSION | POLICE/CROWN/COURT | **implemented** | jf_document_version | Append-only versions with hash and blob built and verified. |
| SUBMISSION_MANIFEST | POLICE/CROWN | **partial** | jf_report_doc_link | Link table exists but has no API and no required-category check (JF-EXT-002). |
| RCC_DEFICIENCY | CROWN/POLICE | **deferred** | - | Return reason is one free text field (jf_crown_intake.reason_text) (JF-EXT-001). |
| CROWN_INTAKE | CROWN | **partial** | jf_crown_intake | Table and decisions exist; RCC_SUBMITTED does not yet create it (CAP-10). |
| CROWN_ASSIGNMENT | CROWN | **implemented** | jf_case_assignment | Assignee, role and validity window built. |
| ASSESSMENT | CROWN | **implemented** | jf_assessment_version, jf_prosecution_case | Versioned assessments with restricted notes built and verified. |
| ALLEGATION_ASSESSMENT | CROWN | **implemented** | jf_allegation_decision | Per-allegation decision, reason code and review flag built; no automatic score by rule. |
| EVIDENCE_ISSUE | CROWN | **deferred** | - | No structured evidence issues; reason_code/text is the stand-in (JF-EXT-005). |
| PUBLIC_INTEREST_FACTOR | CROWN | **deferred** | - | No factor records; owner decides if single reason code suffices (JF-EXT-005). Never auto-scored. |
| CROWN_CONSULTATION | CROWN | **deferred** | - | No exceptional-threshold consultation record (JF-EXT-006). |
| CHARGE_DECISION | CROWN | **implemented** | jf_allegation_decision, jf_supervisory_review, jf_charging_release | Decision, supervisor review and versioned release with snapshot hash built. |
| DECISION_REVIEW | CROWN | **deferred** | - | jf_supervisory_review is internal Crown review; police-disagreement review not built (JF-EXT-007). |
| APPROVED_CHARGE | CROWN | **implemented** | jf_referral_allegation | Released allegation with approved charge code and summary built. |
| ALTERNATIVE_REFERRAL | CROWN | **deferred** | jf_case_task (task_type only) | No tracking of alternative-measures referral outcome (JF-EXT-008). |
| DISCLOSURE_REVIEW | CROWN | **deferred** | jf_document_release (nearest) | Release class exists, but no disclosure review workflow (JF-EXT-009). |
| DISCLOSURE_PACKAGE | CROWN | **deferred** | - | No package object (JF-EXT-009). |
| DISCLOSURE_ITEM | CROWN | **deferred** | - | No package item object (JF-EXT-009). |
| COURT_REFERRAL | CROWN/COURT | **partial** | jf_charging_release, jf_registry_receipt, jf_outbox_event | Release and outbox exist; REFERRAL_RELEASED does not create receipt (CAP-11). |
| COURT_FILE | COURT | **implemented** | jf_court_file | File with ref, release version, status and location built. |
| FILING | COURT | **deferred** | - | court_file_ref plays the identifier role; no filing/information record (JF-EXT-012). |
| FILED_COUNT | COURT | **implemented** | jf_court_case_charge | Court charge per file with status and disposition code built. |
| PLEA_ELECTION | COURT | **not needed** | - | Proposed out of scope (JF-EXT-017); owner to confirm. |
| COURT_RESOURCE | COURT | **implemented** | jf_court_location, jf_courtroom, jf_resource | Locations, rooms and resources seeded and used by scheduling. |
| RESOURCE_AVAILABILITY | COURT | **implemented** | jf_resource_availability, jf_holiday_calendar | Availability windows and holidays built; verification still open. |
| HEARING_REQUEST | COURT | **partial** | jf_hearing (status REQUESTED) | Status exists but no procedure creates it (CAP-32); no priority/window/interpreter/mode (JF-EXT-010). |
| HEARING | COURT | **implemented** | jf_hearing, jf_hearing_booking, jf_hearing_schedule_history, jf_hearing_outcome | Scheduling, history, conflict-free booking and outcome built. |
| HEARING_RESOURCE | COURT | **partial** | jf_booking_resource | Rooms and officials only; no party participation. |
| HEARING_COUNT | COURT | **deferred** | - | No link from hearing to court charge (JF-EXT-011). |
| HEARING_PARTICIPANT | COURT | **deferred** | - | No party attendance or role at hearing (JF-EXT-011). |
| DISPOSITION | COURT | **partial** | jf_case_disposition | Disposition code is free text; no structured results, conditions or sentence data; unverified. |
| RELEASE_INSTRUMENT | POLICE/COURT | **not needed** | - | Bail/release instruments proposed out of scope (JF-EXT-014/017); owner and legal review needed to include. |
| CONDITION | POLICE/COURT | **not needed** | - | Court conditions proposed out of scope (JF-EXT-014); owner decision. |
| CUSTODY_EVENT | POLICE/COURT | **not needed** | - | Custody records proposed out of scope (JF-EXT-017). |
| WARRANT_RECORD | COURT | **not needed** | - | Warrants proposed out of scope (JF-EXT-017). |
| VICTIM_NOTIFICATION | PROTECTED | **not needed** | - | Proposed out of scope (JF-EXT-017); jf_notification is generic and unrelated. |
| STATUTE | REF | **deferred** | - | No statute reference; owner decision on fictional DEMO codes (JF-EXT-013). |
| PROVISION_VERSION | REF | **deferred** | - | No dated provisions; allegation_code is free text (JF-EXT-013). |
| POLICY_VERSION | REF | **partial** | jf_retention_policy_version | Retention policy versions only, not charging policy. |
| POLICY_APPLICABILITY | REF | **deferred** | - | Depends on POLICY_VERSION extension (JF-EXT-013). |
| REFERENCE_CODE | REF | **partial** | jf_config_lookup | Lookup table exists; only DECISION_REASON and HEARING_TYPE seeded; no effective dating. |
| RECORD_HOLD | OPS | **implemented** | jf_record_hold | Hold request/approval/release built; unverified in UI. |
| RETENTION_REVIEW | OPS | **partial** | jf_retention_review | Dry-run and review table built; approval path partly untested. |
| AUDIT_EVENT | OPS | **implemented** | jf_business_audit_event, jf_access_audit_event, jf_workflow_event | Three append-only audit tables with blocking triggers. |
| REPORT_JOB | OPS | **implemented** | jf_report_job, jf_report_job_row | Scoped report jobs with expiry built. |
| HANDOFF_EVENT | INTEGRATION | **implemented** | jf_outbox_event, jf_inbox_receipt | 13-field envelope outbox/inbox built. |
| WORK_TASK | CONTEXT | **implemented** | jf_case_task | Task with owner context, assignee, status, due date built. |

## 5. Top material gaps for realistic demonstration data

Ranked by what a reviewer would notice missing in a believable case file. Dispositions are recommendations only.

| # | Gap | Entities | Business impact | Recommended disposition |
|---|---|---|---|---|
| 1 | Parties and documents cannot be created or linked by any procedure (original scope CAP-06, CAP-07), plus no intake, receipt or hearing-request creation (CAP-10, CAP-11, CAP-32) | CASE_PARTY, DOCUMENT, CROWN_INTAKE, COURT_REFERRAL, HEARING_REQUEST | Workflow-generated personas cannot produce an end-to-end history; seed must be SQL-inserted, which the Wave 7 scope forbids. | Wave 7B (original-scope, no approval needed; blocks SC-01..) |
| 2 | Exhibits, statements and allegation-level material links | EVIDENCE_ITEM, STATEMENT, ALLEGATION_MATERIAL, EVIDENCE_TRANSFER | Case files show no exhibits or witness statements; scenarios SC-01 style journeys read thin. | Owner decision; if yes, later wave starting with the link table only (JF-EXT-004) |
| 3 | Disclosure review, package and items | DISCLOSURE_REVIEW, DISCLOSURE_PACKAGE, DISCLOSURE_ITEM | Crown-to-defence disclosure is a visible step in a prosecution; only a release class exists. | Owner decision; largest extension, later wave (JF-EXT-009) |
| 4 | Hearing participants, attendance and hearing-to-count link | HEARING_PARTICIPANT, HEARING_COUNT | Hearings show rooms and officials but not who attends or which charges are heard; weakens calendar and outcome demos. | Wave 7B if SC-15 stays in demo scope, else later (JF-EXT-011) |
| 5 | Court conditions, release/bail instruments, custody, warrants | RELEASE_INSTRUMENT, CONDITION, CUSTODY_EVENT, WARRANT_RECORD | Realistic court records usually carry these; absence limits disposition realism. | Owner decision, with legal review; currently proposed out of scope (JF-EXT-014/017) |
| 6 | Victim and witness handling and notification | VICTIM_NOTIFICATION, CASE_PARTY roles | Role value exists but no notification, safe-contact or protection records; sensitive area. | Owner decision (proposed out of scope, JF-EXT-017) |
| 7 | Structured dispositions and outcome results | DISPOSITION | Disposition code is free text, so reports on outcomes are weak. | Wave 7B small item: constrain via `jf_config_lookup`; richer detail owner decision |
| 8 | Structured RCC deficiency items and required-attachment check | RCC_DEFICIENCY, SUBMISSION_MANIFEST | SC-02 rejection cannot be demonstrated beyond one free-text reason. | Later wave after CAP-10/11; JF-EXT-002 first |
| 9 | Alternative-measures referral tracking | ALTERNATIVE_REFERRAL | Common non-court outcome has no record. | Owner decision (JF-EXT-008) |
| 10 | Reference data coverage and dating | REFERENCE_CODE, STATUTE, PROVISION_VERSION, POLICY_VERSION | Only two lookup domains seeded; allegations use free-text codes; no dated provisions. | Wave 7B for lookup seeding; versioned provisions owner decision using fictional DEMO codes only (JF-EXT-013) |
| 11 | Translation and interpreter needs | (no catalog entity; only a hearing-request attribute in JF-EXT-010) | Realistic hearings often note language support; nothing is modelled. | Owner decision; catalog has no entity, so do not create one without a requirement |

Not proposed: creating all 24 deferred entities. Items 2, 3, 5, 6, 9 and 11 should not be built until the owner names the scenarios that need them.

## 6. Questions for the owner

1. Is Wave 7 demo data allowed to be richer than the current model, or must every demo history come only from the existing procedures (which means closing CAP-06, CAP-07, CAP-10, CAP-11 and CAP-32 in Wave 7B first)?
2. Do you want exhibits, statements and a link from allegations to documents (JF-EXT-004) in the demonstration, or are documents on the report sufficient?
3. Is disclosure (JF-EXT-009) in demo scope? If so, which scenario, and will you name the fictional document categories?
4. Should the six proposed out-of-scope entities (plea/election, release instrument, conditions, custody, warrants, victim notification) stay out? If any should come in, who performs the legal review and what fictional codes may we use?
5. Is SC-15 in demo scope, so that hearing participants and hearing-to-charge links (JF-EXT-011) should be built?
6. Should dispositions be constrained to a lookup list, and who approves the DEMO values? (A related open item is the hearing-code proposal in `docs/HEARING_CODES_PROPOSAL.md`.)
7. Is a single reason code per allegation decision enough for the demo, or do you want separate evidence and public-interest records (JF-EXT-005)? Either way no automatic score will be built.
8. Is translation or interpreter support a requirement at all? If yes, what is the minimum (a flag on the hearing request, or a record)?
9. How much party identity depth (aliases, relationships, dated contacts) should the demo show, given the PII-minimisation design?
