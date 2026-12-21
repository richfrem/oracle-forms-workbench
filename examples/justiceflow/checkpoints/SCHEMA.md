# Checkpoint schema (version 1.0)

One checkpoint = `wave-<N>.json` (machine readable) + `wave-<N>-continue.md` (one page for a fresh session). A mid-wave snapshot uses `wave-<N>-draft.json` and sets `"status":"DRAFT"`; the gate checkpoint replaces it and sets `"status":"FINAL"`. Paths are relative to `examples/justiceflow` unless they start with `$OFW_WORK_DIR`. Never store passwords, tokens or env values.

| Key | Type | Meaning |
|---|---|---|
| `schema_version` | string | `"1.0"` |
| `status` | `DRAFT` or `FINAL` | DRAFT means the wave is not closed |
| `draft_notice` | string | required when DRAFT |
| `wave`, `checkpoint_id` | string | e.g. `"6"`, `wave-6-draft` |
| `written_at`, `written_by` | tz-aware ISO time, string | machine clock zone stated in `time_zone_note` |
| `git` | object | `head`, `branch`, `tracked_dirty_diff_sha256_prefix`, notes, `commits_made_this_wave` |
| `clock` | object | `intervals[]` (id, driver, start, end or null if open, minutes, bound `exact`/`lower_bound`/`open`, sources), `excluded[]`, `active_minutes_provisional`, `elapsed_minutes_since_start`, `owner_uat_minutes`, `agent_minutes`, `caveat`. Derived only from `docs/RUN_LEDGER.jsonl` events; union of intervals, never summed parallel agents |
| `ledger_events_to_date` | string[] | event ids included |
| `evidence_paths` | object | named paths to logs, test results, screenshots, handoff docs |
| `work_orders[]` | objects | `id`, `title`, `file`, `status` (`NOT_STARTED`, `IN_PROGRESS`, `IN_REVIEW_UNCONFIRMED`, `CLOSED`), `evidence[]`, `closed_by_lead` bool, `note` |
| `tests` | object | suite name to `pass/total` string plus `evidence` path; separate `reported_not_rerun` |
| `decisions[]` | objects | `id`, `text`, `source`, optional `status` |
| `open_issues[]` | strings | ISS ids (see `docs/ISSUE_LOG.md`) or short statements |
| `next_actions[]` | strings | ordered |
| `resume` | object | pointer to the continue file and supported agents |

## Clock rules
Take intervals from ledger kinds `active_start`/`resume` (open) and `quota_pause`/`active_end`/`last_observed_write` (close). An unknown stop is bounded by its last observed write and recorded as `lower_bound`. Do not count quota waits, owner waits or abandoned sessions. Add an event to the ledger before the checkpoint that cites it.

## Rules
Write at every wave boundary and before any known pause. Update, never rewrite history in the ledger. A checkpoint may state facts only with an evidence path or mark them unconfirmed. Validate with `python3 -c "import json;json.load(open('checkpoints/wave-6-draft.json'))"`.
