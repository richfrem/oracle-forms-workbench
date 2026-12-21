# JusticeFlow Domain Gaps and Extension Backlog

> Status: **PROPOSED, not approved.** Companion to [DOMAIN_COMPLETENESS.md](DOMAIN_COMPLETENESS.md). Original requirements and the 54 signed rules in `../rules/justiceflow-rules.json` stay frozen. Nothing here changes a rule, and none of it blocks the original build. Source IDs come from [handoff/SOURCES.md](handoff/SOURCES.md); they support concepts only, not this database or UI. This is a synthetic design, not legal advice; the domain owner validates all legal semantics, and no invented statute is to be presented as law.

## A. Original-scope gaps (not extensions)

These are required by the signed material and are tracked in the completeness matrix. They need no approval; they are listed here so they are not confused with the backlog below.

- **CAP-10**: RCC_SUBMITTED never creates the Crown intake/case or acknowledges the police report
- **CAP-11**: REFERRAL_RELEASED never creates the registry receipt
- **CAP-32**: No procedure creates a REQUESTED hearing
- **CAP-07**: No procedure creates a document header or links a document to an RCC version
- **CAP-06**: No procedure creates parties or case-party links
- **CAP-44**: approve_role_change does not create the membership
- **CAP-48**: Report datasets differ from MASTER s9; possible scope leak in CASE_AUDIT_HISTORY / RECORDS_RETENTION
- **RS-01..RS-09**: Missing list/detail read procedures for the Wave 6 screens and Wave 5 pickers

## B. JF-EXT backlog

Approval status for every item: **PROPOSED**. Recommended order if the owner approves anything: JF-EXT-002, JF-EXT-013 (lookup dating part), JF-EXT-008, JF-EXT-005, JF-EXT-011, then the rest. Do none of them before the original-scope P1 gaps are closed.

| ID | Title | Source | Pri | Effort | Status | Recommendation |
|---|---|---|---|---|---|---|
| JF-EXT-001 | Structured RCC deficiency items on return | BC-CHA1 | P2 | M | PROPOSED | Defer until original journeys (CAP-10, CAP-11) work; then approve if owner wants SC-02. |
| JF-EXT-002 | Required-attachment completeness check at RCC certification | BC-CHA1, BC-EDU-RCC | P2 | M | PROPOSED | Small, high-value for SC-02; needs owner to name the required categories (fictional). |
| JF-EXT-003 | Party identity depth: aliases, role-specific safe contact, relationships | BC-EDU-RCC | P3 | L | PROPOSED | Backlog. Do CAP-06 (create/link party) first; add fields only on owner request. |
| JF-EXT-004 | Allegation-material links, statements and exhibit index | BC-EDU-RCC, BC-CHA1, BC-DIS1 | P3 | L | PROPOSED | Backlog; largest data-model addition. Consider only the link table first. |
| JF-EXT-005 | Separate human-entered evidence-standard and public-interest conclusions per allegation | BC-CHA1 | P2 | M | PROPOSED | Owner decision: is the single reason_code sufficient for the demo? If yes, close as not needed. |
| JF-EXT-006 | Exceptional-threshold consultation record | BC-CHA1 | P3 | S | PROPOSED | Backlog; needs owner-signed gating rule or it stays a record only. |
| JF-EXT-007 | Police disagreement / decision review child workflow | BC-CHA11 | P3 | M | PROPOSED | Backlog. |
| JF-EXT-008 | Alternative-measures referral tracking | BC-ALT1 | P2 | M | PROPOSED | Approve if the owner wants SC-09; extends verified CAP-20 without changing it. |
| JF-EXT-009 | Disclosure review and package workflow | BC-DIS1 | P2 | L | PROPOSED | Largest extension; defer behind the Wave 6 originals. Needs owner approval and a scoping interview. |
| JF-EXT-010 | Hearing request attributes (priority reason, requested window, interpreter, remote mode) | BC-COURT-ARR | P3 | S | PROPOSED | Build CAP-32 first; add columns on request. |
| JF-EXT-011 | Hearing participants, attendance and hearing-to-count links | BC-COURT-ARR, BC-COURT | P2 | M | PROPOSED | Approve if SC-15 is in demo scope. |
| JF-EXT-012 | Filing/information identifier and per-count procedural lifecycle | BC-COURT-INIT, BC-COURT | P3 | M | PROPOSED | Backlog. |
| JF-EXT-013 | Effective-dated reference data and policy-version-on-decision | BC-CHA1, plus laws-lois.justice.gc.ca (research candidate) | P2 | M | PROPOSED | Split: lookup effective dates now (small), versioned provisions only with owner decision on DEMO codes. |
| JF-EXT-014 | Release instruments, conditions and variations | BC-BAI1, BC-COURT-INIT | P3 | L | PROPOSED | Recommend OUT_OF_SCOPE for this build unless owner explicitly signs scope and legal review. |
| JF-EXT-015 | Organisation and personnel effective-dating, jurisdiction, cross-agency appointment | BC-EDU-RCC | P3 | S | PROPOSED | Backlog. |
| JF-EXT-016 | Occurrence-centred police model (occurrence, sectioned narrative, investigator assignment) | BC-EDU-RCC | P3 | L | PROPOSED | Recommend not restructuring verified tables; add child tables only on request. |
| JF-EXT-017 | Custody, warrant, victim notification and plea/election records | BC-COURT-INIT, BC-COURT-ARR, BC-BAI1 | P3 | L | PROPOSED | Recommend OUT_OF_SCOPE. |

### JF-EXT-001 Structured RCC deficiency items on return

- **Approval status**: PROPOSED
- **Source IDs**: BC-CHA1
- **Catalog entities**: RCC_DEFICIENCY
- **Rationale**: Policy summary says an incomplete RCC is returned with what is missing. Today return_for_correction stores one free-text reason (jf_crown_intake.reason_text) and the outbox payload.
- **Impact**: Police sees item-by-item defects, due date, and the response that closes each; supports SC-02/SC-03.
- **Security note**: Deficiency text is a Crown-to-police released projection: no Crown assessment notes; police cannot close Crown-owned items (same rule as AO-044).
- **Tests needed**: DB: return with 2 items, police responds to one, Crown closes; AO-style denial for police closing; version lineage intact.
- **Priority / effort**: P2 / M
- **Recommendation**: Defer until original journeys (CAP-10, CAP-11) work; then approve if owner wants SC-02.

### JF-EXT-002 Required-attachment completeness check at RCC certification

- **Approval status**: PROPOSED
- **Source IDs**: BC-CHA1, BC-EDU-RCC
- **Catalog entities**: SUBMISSION_MANIFEST
- **Rationale**: certify_submit currently requires at least one allegation only (sql/07:1712). SC-02 expects a rejection when a required attachment is missing.
- **Impact**: Config-driven list of required document categories checked on certify; depends on CAP-07 (documents can be linked).
- **Security note**: Check counts categories only; never reads document content.
- **Tests needed**: DB: certify without required category raises; correct and certify succeeds; submitted snapshot unchanged.
- **Priority / effort**: P2 / M
- **Recommendation**: Small, high-value for SC-02; needs owner to name the required categories (fictional).

### JF-EXT-003 Party identity depth: aliases, role-specific safe contact, relationships

- **Approval status**: PROPOSED
- **Source IDs**: BC-EDU-RCC
- **Catalog entities**: PARTY, PARTY_ALIAS, PARTY_CONTACT, PARTY_RELATIONSHIP
- **Rationale**: Catalog proposes alias, birth date, relationship and effective-dated contact tables. Only jf_party and a restricted contact table exist, with no API.
- **Impact**: Richer police parties screen; dedup review.
- **Security note**: Highest PII risk in the catalog (birth date, aliases, protected address). No automatic merge; no global search; VPD on every new table; collect only where necessary (catalog rule 3).
- **Tests needed**: VPD fail-closed for FORMS_USER; cross-region party name overlap (SC-26); no leak via LOV/search/count (SC-17).
- **Priority / effort**: P3 / L
- **Recommendation**: Backlog. Do CAP-06 (create/link party) first; add fields only on owner request.

### JF-EXT-004 Allegation-material links, statements and exhibit index

- **Approval status**: PROPOSED
- **Source IDs**: BC-EDU-RCC, BC-CHA1, BC-DIS1
- **Catalog entities**: ALLEGATION_ELEMENT, ALLEGATION_MATERIAL, EVIDENCE_ITEM, EVIDENCE_TRANSFER, STATEMENT
- **Rationale**: Only jf_report_doc_link ties a document to a report version. SC-04 needs one item linked to two allegations plus a contradicting statement linked to one, with favourable/adverse/uncertain relation.
- **Impact**: Per-allegation evidence view for Crown; supports SC-01/SC-04.
- **Security note**: Index is not admissibility (DOMAIN_REQUIREMENTS A); relation labels are human-entered; no counts that imply proof; custody records synthetic.
- **Tests needed**: DB: cardinalities, no orphans, cross-matter link rejected (JF-SEC-008); sealed material not listed to unauthorised roles.
- **Priority / effort**: P3 / L
- **Recommendation**: Backlog; largest data-model addition. Consider only the link table first.

### JF-EXT-005 Separate human-entered evidence-standard and public-interest conclusions per allegation

- **Approval status**: PROPOSED
- **Source IDs**: BC-CHA1
- **Catalog entities**: ALLEGATION_ASSESSMENT, PUBLIC_INTEREST_FACTOR, EVIDENCE_ISSUE
- **Rationale**: Existing decision row has one reason_code + reason_text (EVID_SUFF, EVID_INSUFF, PUB_INT_ALT). The two-part assessment in BC-CHA1 is recorded as separate rationales in the proposal (SC-07).
- **Impact**: Two free-text conclusion fields per allegation decision; missing inputs flagged by a signed rule only.
- **Security note**: No score, weighting, probability or conviction metric anywhere (catalog rule 5). Indigenous or sensitive context only when lawfully known; restricted tier.
- **Tests needed**: DB: both rationales required before FINAL status only if owner signs a rule; no numeric column exists (schema assertion).
- **Priority / effort**: P2 / M
- **Recommendation**: Owner decision: is the single reason_code sufficient for the demo? If yes, close as not needed.

### JF-EXT-006 Exceptional-threshold consultation record

- **Approval status**: PROPOSED
- **Source IDs**: BC-CHA1
- **Catalog entities**: CROWN_CONSULTATION
- **Rationale**: Policy mentions consultation for exceptional assessment routes. Existing model has review_required plus independent supervisor only (JF-CWN-003).
- **Impact**: Child record with actor, date, outcome.
- **Security note**: Gate a decision on it only if a signed rule requires; not a universal supervisor approval (DOMAIN_REQUIREMENTS B).
- **Tests needed**: DB: absent consultation blocks finalisation only when the flag is signed on; history retained (SC-08).
- **Priority / effort**: P3 / S
- **Recommendation**: Backlog; needs owner-signed gating rule or it stays a record only.

### JF-EXT-007 Police disagreement / decision review child workflow

- **Approval status**: PROPOSED
- **Source IDs**: BC-CHA11
- **Catalog entities**: DECISION_REVIEW, CHARGE_DECISION.difference_reason
- **Rationale**: Distinct from routine approval; escalation route when police disagree with a Crown decision (SC-10).
- **Impact**: Review request, authority, outcome; original decision preserved.
- **Security note**: Never discloses private Crown deliberation to police; no automatic override.
- **Tests needed**: DB: earlier decision and reason untouched after review; police sees permitted subset only.
- **Priority / effort**: P3 / M
- **Recommendation**: Backlog.

### JF-EXT-008 Alternative-measures referral tracking

- **Approval status**: PROPOSED
- **Source IDs**: BC-ALT1
- **Catalog entities**: ALTERNATIVE_REFERRAL
- **Rationale**: Existing support is a Crown task (record_alternative_task, complete_alternative_task). Provider, acknowledgement, completion and return-to-reassessment are not modelled (SC-09).
- **Impact**: Referral states independent of prosecution; return prompts an authorised reassessment (initiate_reassessment exists).
- **Security note**: No automatic guilt or prosecution from failure; victim communication subset only.
- **Tests needed**: DB: return does not create a charge; reassessment version linked (SC-09, SC-28).
- **Priority / effort**: P2 / M
- **Recommendation**: Approve if the owner wants SC-09; extends verified CAP-20 without changing it.

### JF-EXT-009 Disclosure review and package workflow

- **Approval status**: PROPOSED
- **Source IDs**: BC-DIS1
- **Catalog entities**: DISCLOSURE_REVIEW, DISCLOSURE_PACKAGE, DISCLOSURE_ITEM
- **Rationale**: Only jf_document_release(recipient_context, release_class) exists. Proposal separates police-to-Crown transmission from Crown-to-defence disclosure with reviewer, rationale, redacted derivative, receipt.
- **Impact**: New Crown screen and tables; SC-18.
- **Security note**: Sensitivity label is not a legal withholding decision; redacted derivatives must not leak contact data in filename, metadata, hash text or logs; no public download route.
- **Tests needed**: DB: restricted contact withheld; derivative distinct and linked; retrieval audited; metadata scan for leaks.
- **Priority / effort**: P2 / L
- **Recommendation**: Largest extension; defer behind the Wave 6 originals. Needs owner approval and a scoping interview.

### JF-EXT-010 Hearing request attributes (priority reason, requested window, interpreter, remote mode)

- **Approval status**: PROPOSED
- **Source IDs**: BC-COURT-ARR
- **Catalog entities**: HEARING_REQUEST
- **Rationale**: Original REQUESTED state exists; the extra fields do not. Core creation is original-scope gap CAP-32, not an extension.
- **Impact**: Optional columns on jf_hearing or a request child row.
- **Security note**: Custody/escort fields only if lawful and in scope (DOMAIN_REQUIREMENTS D); interpreter need may be personal data.
- **Tests needed**: DB: optional fields validated; scheduling unaffected.
- **Priority / effort**: P3 / S
- **Recommendation**: Build CAP-32 first; add columns on request.

### JF-EXT-011 Hearing participants, attendance and hearing-to-count links

- **Approval status**: PROPOSED
- **Source IDs**: BC-COURT-ARR, BC-COURT
- **Catalog entities**: HEARING_PARTICIPANT, HEARING_COUNT
- **Rationale**: jf_booking_resource covers rooms/officials only. SC-15 needs mixed charge dispositions across two hearings.
- **Impact**: Link table hearing -> court charge; participant attendance rows.
- **Security note**: Participants limited to what scheduling needs; no Crown notes in calendars.
- **Tests needed**: DB: charge link must be same court file; disposition per charge independent of hearing completion.
- **Priority / effort**: P2 / M
- **Recommendation**: Approve if SC-15 is in demo scope.

### JF-EXT-012 Filing/information identifier and per-count procedural lifecycle

- **Approval status**: PROPOSED
- **Source IDs**: BC-COURT-INIT, BC-COURT
- **Catalog entities**: FILING, FILED_COUNT
- **Rationale**: Existing court_file_ref and jf_court_case_charge status cover the signed demo. Proposal separates filing identifier, count number and supersession.
- **Impact**: Extra identifiers; clearer amendment lineage.
- **Security note**: Filing is a recorded demo event on behalf of authorised humans, not a legal instrument.
- **Tests needed**: DB: amendment keeps prior counts (JF-REG-001); count_number unique per file.
- **Priority / effort**: P3 / M
- **Recommendation**: Backlog.

### JF-EXT-013 Effective-dated reference data and policy-version-on-decision

- **Approval status**: PROPOSED
- **Source IDs**: BC-CHA1, plus laws-lois.justice.gc.ca (research candidate)
- **Catalog entities**: STATUTE, PROVISION_VERSION, OFFENCE_ELEMENT, POLICY_VERSION, POLICY_APPLICABILITY, REFERENCE_CODE
- **Rationale**: allegation_code is free text; jf_config_lookup has no dates; only jf_retention_policy_version is versioned. SC-24 needs old decisions to keep pointing at the version that applied.
- **Impact**: Versioned provision/policy tables; lookup effective dates; FK from decision to version.
- **Security note**: Use invented DEMO codes unless the owner verifies real wording, jurisdiction, date and amendments (SOURCES.md). Never present invented statutes as law.
- **Tests needed**: DB: historic decision keeps old version after a new version becomes effective; overlapping interval rejected.
- **Priority / effort**: P2 / M
- **Recommendation**: Split: lookup effective dates now (small), versioned provisions only with owner decision on DEMO codes.

### JF-EXT-014 Release instruments, conditions and variations

- **Approval status**: PROPOSED
- **Source IDs**: BC-BAI1, BC-COURT-INIT
- **Catalog entities**: RELEASE_INSTRUMENT, CONDITION
- **Rationale**: SC-16 (proposed vs operative conditions, order version). Not in MASTER_PROMPT or the 54 signed rules.
- **Impact**: New court sections; large legal semantics surface.
- **Security note**: Proposed terms must never be treated as enforceable; no automatic breach inference.
- **Tests needed**: DB: only recorded orders operative; version history consistent.
- **Priority / effort**: P3 / L
- **Recommendation**: Recommend OUT_OF_SCOPE for this build unless owner explicitly signs scope and legal review.

### JF-EXT-015 Organisation and personnel effective-dating, jurisdiction, cross-agency appointment

- **Approval status**: PROPOSED
- **Source IDs**: BC-EDU-RCC
- **Catalog entities**: ORG_UNIT, PERSONNEL, SCOPE_ASSIGNMENT
- **Rationale**: jf_org_unit has no dates/jurisdiction; membership already has effective dates; no staff_ref.
- **Impact**: Few columns; admin screen fields.
- **Security note**: Case jurisdiction stays separate from org ownership; cross-agency sharing only through grants.
- **Tests needed**: DB: interval consistency; scope tests (AO-009/030) still pass.
- **Priority / effort**: P3 / S
- **Recommendation**: Backlog.

### JF-EXT-016 Occurrence-centred police model (occurrence, sectioned narrative, investigator assignment)

- **Approval status**: PROPOSED
- **Source IDs**: BC-EDU-RCC
- **Catalog entities**: OCCURRENCE, INVESTIGATOR_ASSIGNMENT, NARRATIVE_SECTION, RCC/RCC_VERSION fields
- **Rationale**: Signed model is investigation -> RCC -> versions with one narrative text. Proposal splits occurrence from RCC and adds sections, synopsis, chronology.
- **Impact**: Large restructure of verified tables if done wholesale.
- **Security note**: Facts, not findings of guilt; submitted snapshots immutable.
- **Tests needed**: DB: submitted-version immutability (JF-POL-002) must keep passing.
- **Priority / effort**: P3 / L
- **Recommendation**: Recommend not restructuring verified tables; add child tables only on request.

### JF-EXT-017 Custody, warrant, victim notification and plea/election records

- **Approval status**: PROPOSED
- **Source IDs**: BC-COURT-INIT, BC-COURT-ARR, BC-BAI1
- **Catalog entities**: CUSTODY_EVENT, WARRANT_RECORD, VICTIM_NOTIFICATION, PLEA_ELECTION
- **Rationale**: Not in MASTER_PROMPT or signed rules; MASTER s4.D says 'No real adjudication logic'.
- **Impact**: Liberty and safety data; legal semantics unverified.
- **Security note**: Protected-party data; no automated judicial decisions; victim contact limited to a safe subset.
- **Tests needed**: n/a until scope signed.
- **Priority / effort**: P3 / L
- **Recommendation**: Recommend OUT_OF_SCOPE.

## C. Not proposed

Per the catalog rules and DOMAIN_REQUIREMENTS: no conviction or public-interest score, weighted checklist, probability, prosecutorial priority from demographics, automatic guilt or prosecution from a failed alternative, automatic party merge, public document download route, or real legal threshold. These are deliberately absent from the backlog.

## D. Owner decisions needed (consolidated)

- **CAP-06** Create parties and link them to a matter (accused, witness, complainant): MASTER s6 lists PARTY, CASE_PARTY, PARTY_CONTACT_RESTRICTED; s8 JF_POLICE_REPORT shows parties
- **CAP-27** Related-case links with safe projection: MASTER s4.F and s6 CASE_RELATION
- **CAP-37** Maintain resources, availability blocks and holiday calendar: MASTER s4.D: 'Conflicting availability change follows a documented reject or authorized reschedule workflow'
- **CAP-41** Forms-side upload/download of BLOB content: Forms blocks are non-database; how a Forms user supplies or receives bytes (WebUtil, server-side staging, synthetic generated content) is undecided
- **CAP-46** Scoped, redacted, filterable audit browser: SECURITY_MATRIX says AUDITOR reads 'scoped' metadata; the code returns every row
- **CAP-48** Report datasets match MASTER s9 definitions and respect requester scope: MASTER s9 requires: aging with due indicators; pipeline by phase; docket by venue/time/hearing type; utilization booked/available minutes; role-scoped case history; closed records + eligibility
- **CAP-49** Report parameters (date range, venue, status filter) and requester-readable output: MASTER s9 'scope-aware parameters'
- **JF-EXT-xxx** all items in section B: approve, defer or reject each; until then they stay PROPOSED.
