# Multi-Target Replatforming Architecture (Beyond Rust)

**Status:** Thought Plan / Architecture Exploration  
**Date:** 2026-11-28  
**Scope:** Generic (applies to any Oracle Forms corpus; zero project-specific identifiers)

---

## 1. Core Thesis

Proving end-to-end 14c parity in the Rust runtime is not just about shipping a Rust web server or desktop app — it is **building and validating a deterministic Oracle Forms semantics engine and Golden Parity Contract**.

Once a form's UI structure, inheritance, triggers, PL/SQL logic, and Oracle DB interactions are parsed into a canonical model and verified 1:1 against Oracle Forms 14c FSAL, **any target stack** becomes a swap of the presentation/host adapter or code-generation backend:
- **Rust Web (`oracle-forms-server`)** — fast parity harness & dual-runtime diffing
- **Rust Native Desktop (`oracle-forms-desktop`)** — standalone zero-browser/zero-WebLogic desktop binary
- **.NET 10 + React / Vite** — enterprise web API + SPA modernization target
- **.NET 10 + Blazor** — full-stack .NET web UI target

---

## 2. Target-Agnostic Core vs. Target Adapters

To avoid re-solving Oracle Forms quirks (inheritance, attached library resolution, `ON-LOGON` / `FORMS_DDL`, record-group LOVs, `CALL_FORM`/`NEW_FORM` state carry-over) separately for each stack, split the architecture into **two layers**:

### Layer A — Target-Agnostic Source of Truth (Built & Proven Once)
1. **Canonical Form IR (`oracle-forms-core` / JSON schema):** Blocks, items, canvases, windows, LOVs, record groups, alerts, triggers, and resolved inheritance/property classes exported as a clean, versioned JSON/IR graph.
2. **PL/SQL & Built-in Semantics (`oracle-forms-plsql` / `oracle-forms-runtime`):** Tested behavior for navigation (`GO_BLOCK`, `GO_ITEM`), DML/query lifecycle (`EXECUTE_QUERY`, `PRE-QUERY`, `POST-QUERY`), globals/parameters, and DB calls (`call_function`, `FORMS_DDL`).
3. **Golden Parity Harness (14c FSAL vs. Target):** Recorded session transcripts (initial screen state, LOV values, trigger side effects, DB SQL/binds, navigation transitions) that *any* target stack must pass.

### Layer B — Target Delivery Modes

| Target Stack | Mode | Best Fit |
|---|---|---|
| **Rust Web (`oracle-forms-server`)** | **Engine-driven** (interprets Canonical IR + PL/SQL) | Rapid corpus-wide parity testing & side-by-side 14c diffing |
| **Rust Desktop (`oracle-forms-desktop`)** | **Engine-driven** (native GUI + direct Oracle Thin DB) | Drop-in FSAL replacement without WebLogic, browser, or Java |
| **.NET 10 + React / Vite** | **Hybrid / Generated Slice** (IR → .NET API endpoints + React components + shared validation) | Long-term enterprise web modernization with idiomatic UI/API |
| **.NET 10 + Blazor** | **Hybrid / Generated Slice** (IR → Blazor components + C# services/EF or Dapper) | Unified C# stack for teams standardizing on .NET 10 end-to-end |

---

## 3. Two Paths for .NET 10 / React / Blazor Replatforming

1. **Path 1 — Idiomatic Code Generation (Recommended for long-term maintenance):**
   - Feed the **resolved Canonical Form IR** (post-inheritance, post-library-resolution — *not* raw 12c XML) into target-specific emitters:
     - **Backend emitter (`.NET 10`):** Generates typed DTOs, query/DML endpoints, stored-function/package wrappers, and business-rule validators.
     - **Frontend emitter (`React/Vite` or `Blazor`):** Generates form layouts from resolved canvas/tab coordinates, LOV pickers from Record Groups, and data-grid/master-detail bindings.
   - **Verification:** Run the **same Golden Parity Harness** HTTP/UI assertions against the generated `.NET 10` + `React`/`Blazor` slice and compare against 14c FSAL.

2. **Path 2 — Embedded / Sidecar Runtime (Fastest bridge):**
   - Expose the Rust engine as a local/containerized headless Forms state-machine service (or FFI/gRPC) behind a `.NET 10` BFF + `React`/`Blazor` shell while high-priority modules are progressively rewritten into native `.NET 10` + `React`/`Blazor`.

---

## 4. What Our 14c Batch-Compile Triage Already Proved

Even in 14c compilation, the majority of initial failures came from **resolved dependency/inheritance edge cases** (an inherited item referencing an unreferenced canvas on a subclassed block, a versioned library superseding the base library name, missing `<AttachedLibrary>` tags in 12c XML), not business logic. Solving these once in the **Canonical IR + dependency resolver** means `.NET 10`, `React`, `Blazor`, and `Rust Desktop` all inherit clean, resolved inputs automatically.

---

## 5. Recommended Sequence

1. **Finish Track 2 Parity (Items 11–13)** in `oracle-forms-workbench` and verify side-by-side against 14c FSAL.
2. **Export Canonical Form IR JSON** from `oracle-forms-xml` (post-inheritance, post-library-resolution) as a stable contract.
3. **Define the Golden Parity Harness** (reusable HTTP/state assertions per form flow).
4. **Prototype both consumers** from the same Canonical IR:
   - `crates/oracle-forms-desktop` (native desktop runner), and
   - A `.NET 10` + `React/Vite` (or `Blazor`) slice generator verified against the Golden Parity Harness.
