# Upstream Oracle Capability Review (2026-12-21)

Diagram: [proposed-architecture.mmd](diagrams/proposed-architecture.mmd) • Matrix: [upstream-capability-matrix.json](upstream-capability-matrix.json).

## 1. All Inspected Upstream Sources (No Scripts Executed, No Files Vendored)

| Resource | URL / Source | Version / Commit / SHA-256 | License | Status |
|---|---|---|---|---|
| **`oracle/skills`** | `https://github.com/oracle/skills` | Commit `c49153f27308b7cfafa2eb8c583bf22b18d20b88` (`2026-12-14`) | **UPL 1.0** | **Inspected** (`apex/`, `LICENSE.txt`, scripts) |
| **`agent.zip`** | `https://blogs.oracle.com/apex/wp-content/uploads/sites/15/2026/10/agent.zip` | SHA-256 `f6a46ded39efa0287bdf907652260d14aa9da9f94648baf2515bbd7674b7a909` | **No LICENSE in archive** (do not redistribute) | **Inspected** (1 file: `oracle-forms-migration.agent.md`, 209 lines, 0 scripts) |
| **`modernize-oracle-forms-to-apex.zip`** | `https://blogs.oracle.com/apex/wp-content/uploads/sites/15/2026/10/modernize-oracle-forms-to-apex.zip` | SHA-256 `e2c877a7284eb1024b183a91762f850775fd3b0f982bb121dfa3f1bfa2b82b5d` | **No LICENSE in archive** (do not redistribute) | **Inspected** (5 files: `SKILL.md`, `openai.yaml`, 3 refs, 0 scripts) |

## 2. Key Findings from Reading Both Blog Archives

- **Pure Markdown/YAML only (zero executable scripts)** — both ZIPs are structured prompts/rubrics, not turnkey automation.
- **Hardcoded author path:** `modernize-oracle-forms-to-apex/SKILL.md` and `output-contract.md` reference `C:\Users\Monica\.codex\skills\apexlang\SKILL.md`, which does not match current `oracle/skills` (`apex/apexlang-router`, `apexlang-26-2-inventory`, `apexlang-compile`, `apexlang-deploy`).
- **Missing license:** neither ZIP includes a license file — **do not copy or vendor** them into this repo.
- **Strong ideas worth adopting conceptually (in our own words):**
  1. **Required Page Ledger & `UNAUTHORIZED_PAGE_SCOPE` gate** — every user-facing page must map to a requirement or approved workflow; never infer pages from table names or Forms canvases.
  2. **Two-stage master-detail UX contract** — `Faceted Search` + `Classic Report` workbench → protected parent-context detail page covering `parentEdit`, `childCreate`, `childEditDetail`, and `pageLevelCreate`.
  3. **Explicit completion-gate statuses** — `BLOCKED`, `VALIDATED-BUT-NOT-IMPORTED`, `IMPORTED-BUT-NOT-RUNTIME-VERIFIED`, `COMPLETE` (never convert missing evidence into success).
  4. **4-bucket logic classification** — `Reuse as-is`, `Refactor into package`, `Re-implement in APEX`, `Discard`.
  5. **`.apexlang/application-spec.md` & `.apexlang/app-ux-contract.json`** planning artifacts before drafting non-trivial `.apx` files.
  6. **Explicit `oracle-forms-migration.agent.md` preflight** — fail fast if required XML/spec inputs or schema access are missing.

## 3. What Neither Oracle Archive Covers (Our Core Differentiators)

- **Zero** isolated Podman / `apex-db` (`23.26.4.0.0`, `APEXPDB1`) / ORDS / SQLcl testbed automation (`setting-up-oracle-apex-testbed`).
- **Zero** pooled-session `DBMS_RLS` VPD + `APEX$SESSION.APP_USER` proof or least-privilege workspace user creation (`testing-oracle-apex-apps`).
- **Zero** deterministic comment-stripped source-vs-target gap checker (`check_source_vs_apex_gaps.py`) or acceptance validator (`check_parity_report.py --mode acceptance`).
- **Zero** Playwright / `/browser` visual screenshot parity or `1280×720` geometry assertions.
- **Zero** BC Design System (`applying-bc-design-system`) integration.
- **Zero** Java Bean / `process_bar` chevron / `check_caller_contracts.py` handling.
- **Zero** HPBPT multi-role persona simulation.
- **Zero** Forms2XML / PLL / RDF extraction (already owned by `converting-oracle-artifacts`).

## 4. Consolidation & Next Step

1. Keep **`oracle/skills`** (`c49153f2`, `UPL 1.0`) pinned externally as the **authoritative APEXlang `26.2` grammar, example, compile, and deploy reference**.
2. Do **not** install `modernize-oracle-forms-to-apex` globally alongside `modernizing-oracle-forms-to-apex` (direct routing collision on nearly identical names).
3. Fold the **6 best concepts** above (Required Page Ledger, master-detail `actionCoverage`, completion-gate statuses, 4-bucket classification, planning contracts, strict preflight) into our own `modernizing-oracle-forms-to-apex` references — cleanly authored in our own words with zero copied text.
4. Proceed to **`examples/csc-apex/`** only after our `FEL` Page 2 runtime check (`Save draft`, `Submit`, `Approve`, `Reject`) and **1** clean rebuild test pass.
