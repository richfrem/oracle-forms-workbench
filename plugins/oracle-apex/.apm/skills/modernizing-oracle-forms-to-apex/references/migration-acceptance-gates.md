# Migration Acceptance Gates

Do not claim a Forms-to-APEX migration is complete until all applicable gates have verified evidence.

## Evidence Labels

Every claim in a capability matrix or risk register must use one of:
- `observed` — directly extracted from source artifacts or recorded runtime output
- `inferred` — derived by analysis, not yet directly verified
- `unresolved` — missing source, ambiguous call target, or open question
- `owner-confirmed` — explicitly signed off by the business/technical owner

## Hard Gates

| Gate | Requirement | Blocker If Failed |
|---|---|---|
| **G1 — Source fidelity** | Source hashes recorded; binary vs XML gaps explicit | Unexplained missing modules |
| **G2 — Owner design sign-off** | Capability matrix, risks, and intended behavior changes approved | Building unapproved redesigns |
| **G3 — APEXlang round-trip** | SQLcl `validate` → `import` → `export` succeeds cleanly | Hand-edited metadata version or failed import |
| **G4 — Pooled-session security** | Allow/deny authz, VPD, pool reuse, audit attribution pass | Any cross-user/office leak or weakened VPD |
| **G5 — UI & viewport fidelity** | Playwright journeys + pinned default viewport checks pass | Clipped labels, unintended scroll, missing UI action |
| **G6 — Behavioral equivalence** | Normalized source vs target outcomes match signed rules | Unadjudicated state/audit/authz mismatch |
| **G7 — Owner acceptance** | UAT sign-off + retrospective lessons routed to skills | Claiming completion without owner approval |

## Pilot-Learned Parity Checklist (From `examples/fel-apex`, 2026-12-21)

Before claiming a migrated APEX screen matches its Oracle Forms baseline, check all six:

1. **Mapped end-user accounts:** Create non-admin, non-developer workspace accounts matching `*_USER_ACCESS` (never test only as the workspace admin).
2. **Pooled-session VPD proof:** Register `DBMS_RLS` policies against the `APEX$SESSION.APP_USER` helper and verify `0` rows when unmapped, strict office A vs B isolation on a reused connection, and `0` rows after `apex_session.delete_session`.
3. **Interactive CRUD parity:** A read-only report is **not** screen parity — wire `Open`, `New`, edit, line items, submit, approve, and reject actions through the database API package (`*_API`).
4. **Side-by-side UX parity:** Check filter bar (`Status`, date range, `Search`/`Clear`), default sort order, status color badges, date format (`YYYY-MM-DD` vs locale `MM/DD/YYYY`), and agency header/footer branding against the Forms screenshot.
5. **Single app ID / alias:** Remove stale duplicate imports (SQLcl `apex import` allocates a new ID and suffixes the alias, e.g. `FEL104`, when an earlier import exists).
6. **Clean end-user session:** Test non-developer users in an Incognito/separate browser profile to confirm no APEX Developer Toolbar leaks from an admin builder cookie.

## Honesty Rule

Report exact counts for `pass`, `fail`, `blocked`, and `unverified`. Never imply that standalone script tests establish live APEX/ORDS/FSAL compatibility.
