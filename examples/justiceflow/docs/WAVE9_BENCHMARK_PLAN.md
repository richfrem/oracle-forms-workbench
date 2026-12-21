# JusticeFlow — Wave 9 Benchmark Plan (`oracle-legacy-analysis`)

> **Status:** `PROPOSED (Wave 9 deliverable — do NOT modify oracle-legacy-analysis yet)`
> **Purpose:** Establish JusticeFlow as an independent, blind acceptance benchmark for the `oracle-legacy-analysis` plugin and its 10 skills (to be enumerated verbatim during Wave 9 without guessing names now).

## 1. Strategic Guardrail

- Do **not** expand the current JusticeFlow build unnecessarily for benchmark purposes.
- Do **not** modify the `oracle-legacy-analysis` plugin yet.
- Complete JusticeFlow first, freeze the two datasets below with SHA-256 hashes and exact commit references, and then execute a **separately authorized** Wave 9 acceptance mission.

---

## 2. Two Strictly Separated Datasets (Freeze at Wave 9)

To prevent answer leakage, the discovery input fixture and the ground-truth reference dataset MUST live in physically separate directories so a fresh agent running blind discovery never sees expected answers.

### A. Discovery Input Fixture (Blind Reverse-Engineering Input Only — Zero Expected Answers)

- Actual Oracle Forms source and official XML exports (`forms2xml`)
- Menu (`.mmb`/XML), PL/SQL library (`.pll`/`.pld`), object library (`.olb`/XML if used), and Oracle Reports artifacts (`.rdf`/XML)
- Deployed database object definitions, PL/SQL source, constraints, indexes, triggers, types, synonyms, grants, and VPD policies
- Sanitized synthetic entitlement data (zero credentials)
- Java PJC source, configuration, and Forms event bindings
- Runtime and deployment configuration (e.g. `formsweb.cfg` `[justiceflow]` section, `default.env` delta — **excluding credentials/secrets**)
- Artifact manifests, SHA-256 source hashes, and exact repository commit references

### B. Independent Ground-Truth Reference Dataset (Evaluation Only)

- Approved requirements and signed-off business rules (`justiceflow-rules.json`)
- Workflow specifications (`LIFECYCLES.md`, `workflow-contracts.json`)
- Architecture documentation (`ARCHITECTURE.md`, `DATA_MODEL.md`, `API_CONTRACTS.md`)
- Security policy oracle (`access-oracle.csv`, `SECURITY_MATRIX.md`)
- Independently validated dependency graphs and traceability records (`TRACEABILITY.md`, `traceability.json`)
- Actual test evidence (`jf-*.json`, HTML rules/test reports, FSAL/PDF verification artifacts)

---

## 3. Source-vs-Exported-vs-Deployed Diff Log (Template)

Track any drift between authored sources (`.xml`/`.pld`/`.sql`), official `forms2xml` exports, and live deployed database metadata (`DBA_SOURCE` / data dictionary):

| Artifact | Authored Hash | Official Export Hash (`forms2xml`) | Deployed DB Metadata Hash | Drift Detected? | Notes / Resolution |
|---|---|---|---|---|---|
| `<form_name>` | `<sha256>` | `<sha256>` | `N/A` | `No` | `<notes>` |
| `<library_name>` | `<sha256>` | `<sha256>` | `N/A` | `No` | `<notes>` |
| `<package_or_trigger>` | `<sha256>` | `N/A` | `<sha256>` | `No` | `<notes>` |

---

## 4. Six-Phase Benchmark Plan

1. **Blind discovery:** A fresh agent receives **only** the Discovery Input Fixture (no docs, no rules JSON, no test files).
2. **Independent comparison:** Score discovered outputs against the Ground-Truth Reference Dataset (precision/recall on business rules, database objects, cross-artifact dependencies, and VPD/security policies).
3. **Documentation enrichment:** Evaluate generated documentation clarity, evidence grounding, and gap flagging.
4. **Ontology composition:** Test mapping discovered entities, rules, and guarded actions into a consistent operational vocabulary.
5. **Incremental source change handling:** Apply a bounded source change and measure whether the plugin detects and updates only affected records.
6. **Controlled mutation testing:** Inject deliberate defects (e.g., removing a scope guard or altering a workflow transition) and verify whether the plugin flags the violation.

---

## 5. Note on Target Plugin Skills

This benchmark targets the `oracle-legacy-analysis` plugin and its **10 skills**. Those 10 skill names will be enumerated verbatim from the installed plugin manifest during Wave 9 rather than guessed here.
