# Forms Trace: logging SQL for a session (CSC, `oracle-forms-14c`)

How to turn on Oracle Forms Trace for a single launch of this example app, where its output lands, and exactly what it does and does not capture. Written against the real `ftrace.cfg`/`formsweb.cfg` in the `oracle-forms-14c` container — not a generic template.

## Prerequisite: the trace directory must exist

Forms writes traces to `<domain>/system_components/FORMS/forms1/trace/` (the default when `FORMS_TRACE_DIR` is unset in `default.env`). On a fresh `oracle-forms-14c` container this directory does **not exist**, and tracing silently produces nothing. Create it once, owned by `oracle`:

```bash
podman exec oracle-forms-14c bash -lc \
  'D=/oracle_home_14c/user_projects/domains/base_domain/system_components/FORMS/forms1/trace; mkdir -p $D && chmod 750 $D'
```

It lives only in the running container, so re-create it after a rebuild. Verified working on 2026-12-10 (see "Verified result" below).

## What Forms Trace actually is (read this before using it)

Forms Trace is a **middle-tier diagnostic log**, produced by the `frmweb` runtime process. It records events — form/session start, SQL parse, SQL execute, each fetch — as they happen. It is:

- **Not a filter.** It cannot limit, cap, or change what a query returns. There is no trace-group setting that caps a result set at N rows.
- **Not limited to SQL text.** In this build the `debug` group also records the values typed into form items and the rows returned to the block (e.g. case IDs and titles). Bind placeholders (`:1`..`:5`) appear without values; the values show up in the form-state updates instead. Treat trace files as sensitive data (see "Security" below).

If the goal is "see what SQL a user's search generates," Forms Trace is the right tool. If the goal is "limit the actual data returned," Forms Trace is the wrong layer — that would require either a form-level query change (e.g. `ROWNUM`/`FETCH FIRST n ROWS` in the block's base query) or database-side auditing, both of which change what the application does, not just what gets logged.

## Files involved (this container, `forms1` instance)

| File | Path (inside `oracle-forms-14c`) | Role |
|---|---|---|
| `ftrace.cfg` | `/oracle_home_14c/user_projects/domains/base_domain/config/fmwconfig/components/FORMS/instances/forms1/server/ftrace.cfg` | Defines named **event groups** as numeric event-ID ranges. Shipped as-is in this container — see below. |
| `formsweb.cfg` | `/oracle_home_14c/user_projects/domains/base_domain/config/fmwconfig/servers/AdminServer/applications/formsapp_14.1.2/config/formsweb.cfg` | Defines named launch configs (`[csc]`, `[default]`, etc.) and the `record`, `tracegroup`, `recordFileName` keys that control tracing. |

The real `ftrace.cfg` in this container, verbatim:

```
# ******************************************************************
# example ftrace.cfg file
# This file is used to specify event groups for use with Forms Trace
#
# The file format is
# name1: event1,event2,...,event_n
# name2: event1-event_m
# ******************************************************************
debug: 0-159,169-196
errors: 0-3
custom1: 32-46,65,66,96,194
```

It is the Oracle-shipped **example** file — the three group names (`debug`, `errors`, `custom1`) are generic, and this file does not document what each numeric event ID means. That mapping is in Oracle's Forms Trace reference documentation, not in this container. We have not independently confirmed which specific IDs are "SQL execute" vs. "fetch" vs. something else for this build — treat the group choice below as a deliberately broad net for a first test, not a precision filter.

## Enabling trace for one launch (no server file edits)

`record`, `tracegroup`, and `recordFileName` are each individually overridable per-request — none of them appear in `formsweb.cfg`'s `restrictedURLparams` line (`pageTitle,HTMLbodyAttrs,HTMLbeforeForm,HTMLafterForm,log`). That means tracing can be turned on for a single `launch_fsal.py` invocation via `--param`, with **no edit to any file on the server** and nothing to revert afterward:

```bash
DB_USER=csc_officer_a DB_PASSWORD="$CSC_TEST_PASSWORD" python3 \
  plugins/oracle-forms/.apm/skills/compiling-and-running-oracle-forms/scripts/launch_fsal.py \
  csc_search.fmx --config csc \
  --param "record=forms" \
  --param "tracegroup=debug" \
  --param "recordFileName=csc_sql_trace.trc"
```

- `record=forms` — turns Forms Trace recording on for this session (this `record` value is Forms Trace; it is unrelated to the separate Record & Playback/`recordFileName`-as-macro feature that the same config key name is historically also used for — here it's the trace output path).
- `tracegroup=debug` — selects the broadest shipped group (`0-159,169-196`) so a first test isn't blocked by guessing the wrong narrow ID range.
- `recordFileName=csc_sql_trace.trc` — requested file name. **Not honoured in this build:** output went to `forms_<pid>.trc` in the trace directory regardless.

Run your queries in the form, then close it — Forms Trace typically flushes its output when the session/form ends.

## Reading the output

The `.trc` file is binary-ish; read it with `strings`:

```bash
podman exec oracle-forms-14c bash -lc \
  'strings -n 8 /oracle_home_14c/user_projects/domains/base_domain/system_components/FORMS/forms1/trace/forms_*.trc | grep -i CSC_CASE_V'
```

## Verified result (2026-12-10)

- The `RUN_SEARCH` statement appears in full: `SELECT CASE_ID,STATUS,PRIORITY,TITLE,... FROM CSC_OWNER.CSC_CASE_V WHERE (:1 = 'ALL' OR status = :2) AND (:3 IS NULL OR UPPER(title) LIKE '%' || UPPER(:4) || '%') AND (:5 = 'ALL' OR REGEXP_LIKE(csc_owner.csc_api.actions(case_id), ...)) order by updated_at DESC, case_id DESC`, once per execution.
- Search terms typed into `CTL.F_TEXT` appear as `<ITEM_DELTA Name="F_TEXT"><Value>...</Value>` entries; status/scope values appear the same way.
- Returned rows appear as case IDs and titles in block updates, and zero-row searches show `FRM-40350`.

## Security

Trace files are unencrypted and contain what users searched for and what came back. Keep the trace directory at `750`, leave `record`/`tracegroup` off in shared `formsweb.cfg` sections, and consider adding `record,tracegroup,recordFileName` to `restrictedURLparams` so clients cannot switch tracing on from a URL. Findings and threat discussion: `experiments/security-results/CVE-2026-21992.md` (local, not committed).

## Narrowing the event group afterward

Once a trace capture using `debug` confirms tracing works end-to-end, the next step (not done yet) is to identify which specific numeric IDs within `0-159` correspond to SQL execute/fetch events for this build, and define a narrower named group in `ftrace.cfg` (e.g. `sql_only: <ids>`) so routine tracing doesn't capture unrelated UI/navigation events. That requires either Oracle's Forms Trace event-ID reference or empirical narrowing (enable subsets, compare output), and has not been attempted in this container yet.
