# Forms-to-APEX Methodology

Diagram: [migration-lifecycle.mmd](diagrams/migration-lifecycle.mmd).

## Core Principle

Do **not** use the desupported APEX Forms Migration Project (desupported in APEX 21.1). Combine deterministic source extraction, structured semantic analysis, owner-approved redesign, native APEXlang generation via SQLcl, and independent behavioral verification.

## Phases

1. **Source extraction (delegate to `converting-oracle-artifacts`):**
   - Convert `.fmb`/`.mmb`/`.olb` to XML, `.pll` to `.pld`, `.rdf` to report XML (`convert_fmb.py`, `convert_pll.py`, `convert_rpt.py`, `build_dependency_manifest.py`).
   - Follow `converting-oracle-artifacts` references: `batch-dependency-conversion.md`, `forms-xml-schema.md`, `conversion-notes.md`, and `reports-build-and-run.md`.
   - Use `compiling-and-running-oracle-forms` (`validate_forms_xml.py`, `forms-path-and-dependencies.md`, `inheriting-forms-and-xml-roundtrip.md`) to confirm source XML integrity and inherited attributes before inventorying.
   - Preserve source bytes, SHA-256 hashes, tool versions, and provenance in `source-manifest.json`.
   - Distinguish compiled-only gaps and unsupported extraction from successful conversions.
2. **Deterministic inventory (plus `working-with-oracle-database-objects`):**
   - Inventory blocks, items, master-detail links, triggers, program units, LOVs, menu/library attachments, inter-form calls, Java Beans, WebUtil, commit/rollback points, dynamic SQL, and database dependencies.
   - Inspect live DB metadata with `working-with-oracle-database-objects` (`inspect_db_objects.py`, `reading-existing-database-code.md`, `data-dictionary.md`, `forms-and-the-database.md`, `synonyms-and-name-resolution.md`).
   - Flag unresolved symbols and ambiguous dependencies instead of guessing.
3. **Semantic analysis & owner design gate:**
   - Identify capability ownership, personas, state machines, authorization, validation, and transaction semantics.
   - Label every statement as `observed`, `inferred`, `unresolved`, or `owner-confirmed`.
   - Separate required behavior preservation from proposed UX improvements or business changes.
   - Obtain owner sign-off on `capability-matrix.json` and `migration-risk-register.json` before building.
4. **Target build (APEXlang + SQLcl):**
   - Reuse database packages and rules wherever safe.
   - Generate text-based APEXlang with SQLcl using pinned upstream `oracle/skills`.
   - Run `apex validate` (offline & online where supported), `apex import`, and `apex export` round-trip checks — always invoke `apex validate` and `apex import -deployment <file>` in **separate fresh SQLcl sessions** (`26.3.2` allocates a duplicate app ID when both run in one session), and verify `apex_applications` row count afterwards.
5. **Independent verification & retrospective:**
   - Execute Layers A–D ([behavioral-equivalence-testing.md](behavioral-equivalence-testing.md)).
   - Record real pass/fail/unverified counts, lessons learned, and accepted defects converted to deterministic regressions.

## Recommended Pilot Sequence

1. **FEL** (`examples/fel/` → isolated `examples/fel-apex/`): two forms, menu, role approval, office VPD, package APIs. Keep source FEL unchanged.
2. **CSC** (`examples/csc/`): six workflow stages, return loops, office isolation.
3. **JusticeFlow**: deferred until earlier pilots prove the reusable contracts.
