# JusticeFlow — Wave 10 Evidence Plan

> **Status:** `PLANNED — the Wave 10 retrospective and benchmark are NOT executed.`
> **Collector:** `scripts/collect_wave10_evidence.py` (python3 stdlib only; `--dry-run` writes nothing).
> **Scope of this document:** what evidence is preserved now, how it is indexed, and where Wave 10 begins and ends.

## 1. Purpose

Wave 10 needs a defensible record of how JusticeFlow was built: what was asked, what was decided, what was built, what was verified, what broke, what was handed off or paused, and what remains open. This plan defines the evidence categories and the index that points to them. The collector does not copy or move anything; it only writes an index of paths, sizes and SHA-256 hashes so that later work can prove which artifact version it relied on.

## 2. Evidence categories

Each indexed file gets a primary `category` (the first matching category in the order below) and a `categories` list (every match). Counts in dry-run are per category and may overlap.

| # | Category | What it holds | Patterns (relative to `examples/justiceflow`) |
|---|---|---|---|
| 1 | `requirements` | Original and revised requirements, owner decisions | `docs/handoff/*`, `docs/DECISIONS.md` |
| 2 | `architecture_decisions` | Architecture, data model, API contracts, security matrix, lifecycles | `docs/DECISIONS.md`, `ARCHITECTURE.md`, `DATA_MODEL.md`, `API_CONTRACTS.md`, `SECURITY_MATRIX.md`, `LIFECYCLES.md` |
| 3 | `source_to_artifact` | Authored sources and generated outputs referenced in docs | `sql/*`, `forms/*`, `components/*`, `docs/ERD.mmd` |
| 4 | `work_orders` | Work orders and progress logs | `docs/work-orders/*`, `docs/progress/*` |
| 5 | `verified_rules_dependency` | Signed rules, scenario and workflow contracts, traceability | `rules/*`, `docs/TRACEABILITY.md`, `docs/traceability.json` |
| 6 | `defect_history` | Issue log | `docs/ISSUE_LOG.md` |
| 7 | `skill_changes_tests` | Skill backport candidates, wave summaries, test suites | `docs/SKILL_BACKPORT_CANDIDATES.md`, `docs/wave-summaries/SUMMARY-*`, `tests/*` |
| 8 | `handoffs_interventions` | Run ledger, checkpoints, handoffs, quota pauses, human interventions | `docs/RUN_LEDGER.jsonl`, `checkpoints/*`, `docs/wave-summaries/HANDOFF-*`, `docs/handoff/*` |
| 9 | `screenshots` | Any PNG under the app | `*.png` |
| 10 | `known_limitations` | Feature status gaps and domain gaps | `docs/F3_STATUS.md`, `docs/DOMAIN_GAPS.md` |

Files matching no category are counted as `unclassified_files` and are not listed in the index.

## 3. What is preserved now

- **Index only.** `path`, `size`, `sha256`, `category`, `categories` per file, plus per-category counts. No file is copied, and no content is included in the index.
- **Repository-relative paths.** The index records `root: examples/justiceflow`, not an absolute machine path.
- **Skip rules, applied by name before any file is opened:** hidden files and directories, anything starting with `.env`, anything matching `*.bak*`, `__pycache__`, and every symlink. Symlinks are never followed. A symlink whose target resolves outside `examples/justiceflow` is counted as refused. No credential file is opened, hashed or printed.
- **Scope guard.** Every walked path is resolved and must stay under the app root. Nothing outside `examples/justiceflow` is walked.
- **Dry run.** `--dry-run` prints counts per category as JSON and writes nothing.
- **Index write.** `--out <path>` is required for a real run. The collector refuses an `--out` that is a symlink.

Snapshot dry-run at the time of writing (154 files indexed, 48 unclassified, 2 hidden/env/bak/pycache entries skipped, 0 symlinks, 0 PNG screenshots): requirements 10, architecture_decisions 6, source_to_artifact 72, work_orders 29, verified_rules_dependency 7, defect_history 1, skill_changes_tests 18, handoffs_interventions 19, screenshots 0, known_limitations 2. These counts move as other work orders write files; a later dry-run is the current figure.

## 4. Known gaps in what is preserved

- **No screenshots yet.** The app has no PNG files, so the screenshot category is empty. Screenshots taken during Wave 7B visual review need to be placed under the app tree before Wave 10 can cite them.
- **Hashes are of the working tree.** The index does not record the git commit. The Wave 10 run should pair the index with the repository commit (and must not rely on the uncommitted progress files, which are untracked at the time of writing).
- **Generated outputs are not inventoried.** Only generated artifacts that docs reference by name (for example `ERD.mmd`) are in scope. Build outputs, compiled `.fmx` files and rendered reports are not in the index.
- **Quota-pause timestamps are partly unknown.** `RUN_LEDGER.jsonl` records a quota pause whose exact start is `UNKNOWN`; the index can prove the ledger's content, not the missing timestamp.

## 5. Wave 10 boundary

Wave 10 has two parts. Only the first is in scope for planning here; neither is executed.

**Part A: Retrospective (internal).** A review of this build's own record, using the index above. It would cover decisions, defects, handoffs and interventions, and skill changes. It is a separate deliverable from the benchmark and is **not executed yet**.

**Part B: Independent legacy reverse-engineering benchmark.** JusticeFlow is to act as a blind acceptance benchmark for the `oracle-legacy-analysis` plugin (see `docs/WAVE9_BENCHMARK_PLAN.md`). This part is **not executed yet**, and the following constraints apply:

1. **No source exposure to a blind discovery agent.** The discovery input fixture (Forms, database objects, Java, configuration) must live in a directory physically separate from the ground-truth dataset (rules, traceability, decisions, test evidence, this index). A discovery agent receives only the fixture, never the index, the plan, the rules file or any test output.
2. **Evidence index is not a discovery input.** `docs/` and `checkpoints/` are ground truth or process records. They must not be copied into the fixture.
3. **No other repository is opened without explicit owner approval.** This includes `oracle-legacy-analysis`. Nothing in this plan authorizes opening it. Wave 9 and Wave 10 need a separate, written owner approval before any read, search or write there.
4. **Frozen datasets.** Before Part B starts, the fixture and the ground truth are frozen with SHA-256 hashes and an exact commit reference, using this collector's index as the hash source for the ground-truth side.
5. **Credentials stay out.** No `.env`, backup or credential file is included in the fixture or the index.
6. **Isolation rule for every subagent.** Any agent spawned in Wave 10 must be told in its prompt that only `examples/justiceflow` (and the repo skills it is given) is in scope.

Nothing in this document starts Part A or Part B. Starting either requires an owner instruction.

## 6. Open questions for the owner

1. **Is the retrospective (Part A) a written document, a JSON report, or both?** The index supports either, but the output format is not chosen.
2. **Which generated outputs count as evidence?** For example, should rendered PDFs, the rules HTML report and FSAL verification images be indexed, and under which category?
3. **Should `docs/handoff/` count as requirements, handoffs, or both?** It is indexed under both today, which double-counts it in the per-category totals.
4. **Where does the discovery fixture live?** A separate directory outside `examples/justiceflow`, or a sub-tree inside it that the collector and discovery agent both respect?
5. **Who approves opening `oracle-legacy-analysis`, and in what form?** A written instruction in the repository, or a per-session message?
6. **Should the index record the git commit and dirty-tree status?** This would tie hashes to a commit, but the collector does not run git today.
7. **How long is the quota-pause gap accepted as unknown?** The ledger marks the exact pause time as `UNKNOWN`, and Wave 10 needs to decide whether that is acceptable evidence.
8. **Are test results (`tests/`) to be indexed as raw files or summarised?** The collector indexes the files as they are; summarising them would be a separate step.
