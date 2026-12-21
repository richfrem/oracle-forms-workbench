# Synthetic gap/acceptance scenarios
These supplement original acceptance tests; do not replace or renumber them. Labels are proposed JF-EXT-SC IDs. Map to existing fixtures and rules first. Use fictitious people, agencies, payloads, references and IDs; derive exact allowed outcomes from signed policy oracle. Run UI where applicable plus independent API/DB assertions. Never seed real cases. For proposed features not approved, record deferred rather than falsely failing original rules.

| ID | Journey | Expected independently observable result |
|---|---|---|
| SC-01 | Police author creates occurrence, two accused, three allegations, two witnesses and linked exhibits | Relational cardinalities correct; no orphan records; role-specific UI loads same authorized data. |
| SC-02 | Submit RCC missing required attachment then correct | Signed completeness check rejects/returns with reasons; submitted snapshot unchanged; new version lineage. |
| SC-03 | Crown receives RCC v1 then supplement v2 | Received snapshot preserved, precise new version/ack and reassessment task if approved. |
| SC-04 | Same evidence linked to two allegations, contradictory statement linked to one | Material discoverable without implying guilt; link provenance; authorized reviewers can record concern. |
| SC-05 | Crown makes mixed decisions on three allegations | Distinct outcomes; only eligible approved referral counts transmitted; police recommendations untouched. |
| SC-06 | Crown requests more information | Police receives permissible task and responds; Crown private rationale remains inaccessible. |
| SC-07 | Review evidentiary standard then public interest | Authorized human conclusions with policy version; no numeric auto decision; validate missing inputs per signed rules. |
| SC-08 | Exceptional consultation or review | Required authority checked if modeled/approved; no universal supervisor requirement; reviewer history retained. |
| SC-09 | Alternatives referral and return | Independent referral states; return prompts authorized reassessment, no automatic guilt or charge. |
| SC-10 | Police disagreement with decision | If implemented, separate review workflow preserving earlier decision and reason. |
| SC-11 | Crown sends minimal court referral | Court only receives authorized payload; duplicate replay idempotent; private RCC/Crown notes absent. |
| SC-12 | Registry correction request and refile | Correct lineage/receipt; count states independent; no duplicate file. |
| SC-13 | Two schedulers race on same room/time | At most one incompatible booking commits; conflict correct, both views refresh. |
| SC-14 | Adjournment and rebooking | Original appearance retained; replacement link; updated resource availability. |
| SC-15 | Mixed charge dispositions across two hearings | Each count has authorized decision; case not prematurely closed. |
| SC-16 | Proposed release condition vs authorized recorded order and variation | Proposed terms not operative; order version explicit; historical condition view consistent. |
| SC-17 | Protected witness record | Unauthorized user cannot retrieve through API, search, LOV, metrics, timeline, report or guessed IDs. |
| SC-18 | Disclosure version contains restricted contact and contradictory statement | Authorized review of both; released/redacted derivative distinct; no sensitive content leaked via metadata; retrieval audited. |
| SC-19 | Entitlement removed while user/session and report job active | Lock-then-authorize affects target principal; access and report download fail closed as signed; no partial mutation. |
| SC-20 | PJC forged navigation/action event | Does not authorize or leak; keyboard/native equivalent verified. |
| SC-21 | Save stale record from another session | Version conflict without lost update, audit correct; rollback atomic. |
| SC-22 | Report worker guesses a different principal/job | Trusted job claim rejected; correct scoped PDF rows independently reconciled; retry doesn't duplicate records. |
| SC-23 | Retention hold vs disposition | Hold prevents prohibited destruction, role restrictions and audit enforced. |
| SC-24 | Policy reference changes effective date after assessment | Old assessment points to prior version; new uses valid version; no accidental historic rewrite. |
| SC-25 | Calendar DST and local date | No double booking or time ambiguity; explicit timezone persisted/rendered. |
| SC-26 | Distinct regional/agency role logins with overlapping party names | Authorized workloads/counts only, no global identity leakage. |
| SC-27 | Multi-role full demonstration journey | Police submit → Crown assess/release approved subset → court receive/file/schedule/record outcome; each named user sees correct independent state. |
| SC-28 | New evidence arrives after charge approval | Reassessment history linked; appropriate workflow triggered; never automatically decide prosecution. |

For each enabled scenario record baseline fixture seed, actor account alias (not password), IDs, preconditions, action, expected allowed/denied fields and transitions, DB state, UI witness, audit, cleanup and reproducible test command. Add direct negative probes and restricted-data canaries. Never expose secrets in test logs.
