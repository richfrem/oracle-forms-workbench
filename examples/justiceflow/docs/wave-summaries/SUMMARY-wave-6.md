# Wave 6 summary (FINAL with open items; 2026-12-21 02:10)
Scope: JF_REGISTRY, JF_CALENDAR, JF_HEARING, JF_DOCUMENTS, JF_RECORDS, JF_ACCESS_ADMIN, JF_AUDIT, JF_REPORTS forms; shared nav >10 entries; Police RCC + Crown master-detail rework; JF-UI-003/004 runtime evidence.
## Delivered and verified (orchestrated regression run.n44TID: 16/16 steps PASS on ROTATED credentials - build, layout lint, 10 DB suites, FSAL wave5/wave6/interactive/dirty_fp)
- APIs: JF_WORKSPACE_API (22 procs, +sql/16 gaps), JF_CASEWORK_API (16), trusted handoff (sql/12-14, ADR-011/012: context JF_HANDOFF_CTX, INSERT policy JF_VPD_PROS_CASE_INS), release->registry receipt, role approval membership, register_court_file via receipt, replay idempotency, end_session (sql/18, ADR-014), nav targets (sql/17).
- JF_VERIFY read-only verification schema (sql/15, ADR-013).
- Forms: 17 forms compile; layout fixed (headings, no black rects/dividers, flat tables, empty states, calendar bean lane fix via NVL); business wording; shared finalizer + lint wired into build; Police/Crown rework (smoke only).
- Side nav: scrolling to 64, keyboard support (Alt+W,N then arrows/Enter), click + keyboard + compact interactive tests pass.
- JF-UI-004: dirty alert Save/Discard/Cancel, sign-out clearing; cancel/discard/signout tests pass twice (WO-6Q); typed-without-Tab detection fixed (WO-6R); false-prompt check 15/15 after resetting dirty at form start; Documents Check content BLOB verified at runtime (bytes=44, hash matches).
- Orchestration: scripts/orchestrate.sh; personas, scenario families, verifier + fixtures specs (docs only); checkpoints; run ledger.
## Known open / partial
- JF-UI-003 partial: scroll code not exercised with real role data (max 7 entries); resize, timeline/calendar item select, native fallback list not tested. JF-UI-004: Save path, second-user login after sign-out, stale PJC state not tested.
- Police RCC/Crown new forms: start only; no data-path tests. Allowed-actions API (button enablement from workflow state), counsel case list, report_version_id, pending-release id: deferred to Wave 7B.
- Defects ISS-030..037, ISS-040 residue (leaked certified test rows), hearing codes pending owner review.
- Rules report not regenerated (needs Wave 8 results run). Credential rotation DONE (INC-001). Visible FSAL walkthrough + local commit: see HANDOFF-wave-6-final.md.
## Time
Active clock (provisional, from ledger): approx 365 active minutes (I1 103.6 + ~286 since takeover minus ~25 min rate-limit stall); recompute from docs/RUN_LEDGER.jsonl.
## Open questions for owner
1. Hearing outcome/disposition code lists (docs/HEARING_CODES_PROPOSAL.md).
2. JF-UI-004 'END_SESSION clears context' satisfied by stateless design + audited logout + UI clearing? (ADR-014)
3. Wave 6.5 instructions.
4. P3 case-overview rule: baseline preserved; confirm no narrowing.
5. Credential incident INC-001 resolved by rotation; please delete old .env.bak-* files when satisfied.
