# Planning, Scope Gates & Oracle Upstream Attribution

Synthesizes planning and scope-control practices for Oracle Forms-to-APEX modernization in our own words, pairing with our executable validators, pooled-session VPD proofs, and parity harness.

## 1. Strict Preflight (Fail Fast)
Before generating any `.apx` file, verify:
- Authoritative source XML / FRS / schema metadata exist and are readable.
- Target mode is declared explicitly: **`Offline`** (cannot claim live schema/runtime/import success) or **`Live DB`** (requires exact APEX workspace name and SQLcl connection target).
- Missing inputs fail fast with explicit remediation — never invent tables, columns, or business rules.

## 2. 4-Bucket Logic Classification
Assign every material Forms trigger, program unit, or package call to exactly one bucket with rationale:
- **Reuse as-is** — existing database API/constraint/trigger already enforces the rule safely.
- **Refactor into database package** — shared or transactional business rule currently trapped in Forms PL/SQL.
- **Re-implement in APEX** — interaction, validation UX, filtering, or presentation logic.
- **Discard** — Forms-only UI mechanics (canvases, windows, built-in key triggers, boilerplate LOV lookups, dead code).

## 3. Required Page Ledger & Scope Gate
Before authoring APEXlang pages, every user-facing page must map to an explicit requirement ID or approved derived workflow ID (with unique purpose and non-duplication rationale). Do **not** infer pages from table names, Forms canvases, or legacy menus. Flag any unmapped page as `UNAUTHORIZED_PAGE_SCOPE`.

## 4. Two-Stage Master-Detail Contract
For parent-child business workflows, default to:
1. **Discovery/workbench page:** Search/facets + Classic Report linking the verified primary key (never a display name) to the detail page.
2. **Detail page:** Read-only parent summary + parent-scoped child region, explicitly accounting for `parentEdit`, `childCreate`, `childEditDetail`, and `pageLevelCreate` actions (with refresh/close rules and server-side parent-key enforcement).

## 5. Explicit Completion-Gate Statuses
Never turn missing evidence into success. Report one of:
- `BLOCKED` — required input, validation, or runtime gate could not run
- `VALIDATED-BUT-NOT-IMPORTED` — APEXlang compiler validation passed; import not run
- `IMPORTED-BUT-NOT-RUNTIME-VERIFIED` — import succeeded; runtime/security checks not yet passed
- `COMPLETE` — all required gates passed (including reproducibility across two clean generations)

## 6. Relevant `oracle/skills` Domains (External Delegation)
At pinned commit `c49153f27308b7cfafa2eb8c583bf22b18d20b88` (**UPL 1.0**), consult externally:
- **APEXlang:** `apex/apexlang-router`, `apex/apexlang-26-2-inventory`, `apex/apexlang-26-2-example-applications`, `apex/apexlang-compile`, `apex/apexlang-deploy`
- **Database companions:** `db/ords/`, `db/sqlcl/`, `db/plsql/`, `db/security/`, `db/migrations/`, `db/containers/`

## Sources & Accreditation
- **Oracle Skills (`oracle/skills`)** — Copyright (c) 2025 Oracle and/or its affiliates, **UPL 1.0** (`https://github.com/oracle/skills`). Referenced externally; not vendored.
- **Oracle APEX Blog (Monica Godoy)** — concepts informed by *Transforming Oracle Forms to Oracle APEX in the AI Era: AI Agent* (`https://blogs.oracle.com/apex/transforming-f2a-agent`) and *Introducing the Modernization Forms to APEX Skill* (`https://blogs.oracle.com/apex/transforming-f2a-skill`). No archive text is copied or redistributed (see `THIRD_PARTY_NOTICES.md`).
