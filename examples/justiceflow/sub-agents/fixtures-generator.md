# Fixtures generator spec (Waves 7-9) - DRAFT

## Purpose
Deterministic, seeded, scalable synthetic data for regression and volume tests, complementing the persona agents (which exercise realistic journeys at small scale). Same seed + same generator version must give byte-identical manifests and identical row content except the `RUN_TAG`.

## Isolation and access
Writes only manifests under `$OFW_WORK_DIR/justiceflow/fixtures/<RUN_TAG>/`. Creates database rows only through the authorised `JF_API` packages as the named persona accounts (police creates investigations, registry registers, etc.), never through owner schemas or direct DML. Everything uses fictional names and `DEMO-` prefixed synthetic references; no real people, agencies or identifiers. No passwords in manifests. A generator that needs a procedure the API does not offer reports a gap; it does not bypass.

## Interface
`python3 tests/fixtures_gen.py --seed N --profile curated|volume --scale S --run-tag T [--waves 7,8,9] [--dry-run]` (script to be written in Wave 7; owner path `tests/`, not created by this spec). Environment holds connection details; the script reads them but never prints them.

## Determinism rules
1. One PRNG: `random.Random(seed)`; derive a child per entity kind (`Random(f"{seed}:{kind}")`) so adding a kind never shifts others.
2. No wall-clock input: all dates are `BASE_DATE + offset` (`BASE_DATE` fixed, 2026-12-01, time zone explicit per location; avoid ambiguous DST hours except in the dedicated DST fixtures).
3. All ids and keys derive from `(RUN_TAG, kind, ordinal)`; idempotency key `<RUN_TAG>-<kind>-<ordinal>`. Text uses fixed word lists (no external data).
4. Entity creation order is sorted and sequential per account; parallel loads shard by account with deterministic ordinals.
5. Cleanup list is written before the first create (`cleanup.json`, ids by kind) so a crashed run can be undone through APIs, or left identifiable by the run tag.

## Profiles
### curated (small, hand-shaped, one per scenario family)
Fixed named cases that line the personas up for SC-01..SC-28, for example: a three-allegation RCC with two accused and two witnesses (SC-01); an RCC missing a required attachment (SC-02); a v1/v2 supplementary pair (SC-03); a contradictory-statement link (SC-04); a three-allegation mixed-decision case (SC-05); two rooms with one contested slot (SC-13); a DST-boundary week (SC-25); a protected-witness canary (SC-17); a hold-before-retention case (SC-23). Roughly 30-60 rows total; always produced the same way. `manifest.json` lists each fixture with scenario ids, owning account alias, entity ids, preconditions and expected-outcome hooks that the verifier reads.

### volume (scalable)
`--scale S` multiplies a base shape: 100 investigations per S, 1-4 RCC versions each, 1-6 allegations per RCC (seeded distribution), 20 percent returned once, 10 percent supplementary evidence, 15 percent mixed decisions, 5 rooms per court location, 8 hearing slots per room per day over 20 court days, 3 percent adjournments, 2 percent holds. Region and location distribution weighted 70/30 North/Coast with a mirrored Harbourview/Northridge court split. Targets: S=1 (100 cases) for CI, S=10 (1000) for Wave 8 performance, S=50 for Wave 9 stress. Each batch commits only through API transactions; the generator records per-API latency (p50, p95), error counts and denial counts in `manifest.json` `stats`.

## Manifest (machine-readable)
```json
{"generator_version":"1","seed":0,"profile":"curated","scale":1,"run_tag":"...","git_head":"...",
 "fixtures":[{"id":"FX-0001","kind":"investigation","scenarios":["SC-01"],"account":"JF_N_POL_A","entity_ids":{"investigation":0},"canaries":[]}],
 "counts":{"investigation":0,"report":0,"allegation":0,"hearing":0,"booking":0},
 "stats":{"api_latency_ms":{"p50":0,"p95":0},"errors":0}}
```
Manifest hash (sha256 of the canonical JSON without `git_head` and `stats`) must be identical across two runs with the same seed, which is itself a regression check (`fixtures_gen.py --self-check`).

## Hygiene (ISS-028)
Every committed fixture carries `RUN_TAG`; no fixed references or idempotency keys. The signed duplicate-reference rule (ORA-20117) is never relaxed.

## Hand-off
Persona runs consume the curated manifest; the verifier uses the same manifest for expected ids and counts; volume runs feed Wave 8-9 performance, benchmark and discovery tests (see `docs/WAVE9_BENCHMARK_PLAN.md`).
