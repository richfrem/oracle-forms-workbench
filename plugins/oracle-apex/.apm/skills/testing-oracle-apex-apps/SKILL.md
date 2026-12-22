---
name: testing-oracle-apex-apps
description: "Tests running Oracle APEX applications end to end as a companion to testing-oracle-forms-apps: verifies pooled-session DBMS_RLS VPD isolation and fail-closed security, runs allow/deny DB API checks, drives UI journeys with Playwright or /browser at pinned viewports in clean end-user sessions, and compares side-by-side screenshots against Oracle Forms baselines to iterate toward parity. Use when testing an APEX app, checking APEX/ORDS pooled-session security, capturing/comparing Forms-vs-APEX screenshots, or validating parity gaps. Not for testing Forms 14c FSAL apps (use testing-oracle-forms-apps), setting up the APEX testbed (use setting-up-oracle-apex-testbed), or migrating inventory/design contracts (use modernizing-oracle-forms-to-apex)."
---

# Testing Oracle APEX Apps

Companion to `testing-oracle-forms-apps` for **Oracle APEX `26.2` / ORDS `26.3`**. Enforces **security first**, then **functional + screenshot parity iteration** against the Oracle Forms baseline.

## Contents
- [Constraints](#constraints) • [Quick start](#quick-start) • [Workflow](#workflow) • [Scripts](#scripts) • [Dependencies](#dependencies) • [Verification](#verification) • [References](#references)

## Constraints

1. **Security is a hard gate.** Every app must pass unmapped fail-closed (`0` rows), office A vs B isolation on a **reused DB connection** (`apex_session.create_session` / `delete_session`), and post-cleanup (`0` rows) before claiming parity.
2. **Test as mapped end users, not workspace admins.** Use non-admin, non-developer accounts matching `*_USER_ACCESS` in a **clean Incognito/separate session** (no APEX Developer Toolbar leaked from an admin builder cookie).
3. **Never leak secrets into browser agents or logs.** Read passwords only from git-ignored `.env` inside DB/script runners; never pass passwords to `/browser` prompts or print them.
4. **Side-by-side parity iteration.** Compare live APEX screenshots against the Forms baseline (`examples/<app>/screenshots/`) at a pinned viewport (`1280x720`), log gaps (`security`, `functional`, `filtering`, `ux`), fix, and re-verify.
5. **Honest status.** Mark every unrun check, browser journey, or security case as `unverified`.

## Quick start

```bash
S=<skill-dir>/scripts
python3 $S/check_source_vs_apex_gaps.py --forms-dir examples/fel --apex-dir examples/fel-apex
python3 $S/check_parity_report.py <app>/parity-report.json
```

Use Playwright (automated CI/headless) or `/browser` (interactive CLI agent) depending on which AI CLI tool you are running ([playwright-and-browser-parity.md](references/playwright-and-browser-parity.md)).

## Workflow

1. **Layer 1 — Pooled-session security (mandatory gate):** `unmapped_fail_closed`, office A vs B on a single reused DB connection, `post_cleanup_no_leak`, and non-developer account check ([pooled-session-security-tests.md](references/pooled-session-security-tests.md)).
2. **Layer 2 — DB API allow/deny:** Prove every signed business rule (`-200xx` / `-201xx` refusals and valid boundaries) directly against the database API package (reuse `testing-oracle-forms-apps` `business-rules-and-tests.md` rule IDs).
3. **Layer 3 — Browser UI & screenshot parity:** Capture pinned-viewport (`1280x720`) screenshots, compare against the Forms baseline, verify filters, sorting, status badges, date format (`YYYY-MM-DD`), header/footer, and CRUD flows; iterate until gaps are closed.
4. **Layer 4 — Owner acceptance:** Record results and sign-off following `testing-oracle-forms-apps` (`owner-signoff-and-uat-guide.md`).

## Scripts

| Script | Does |
|---|---|
| `scripts/check_source_vs_apex_gaps.py` | Compares Forms source inventory (Java components, reports, VPD/audit SQL, screens) against APEX target `.apx`/`db/*.sql` |
| `scripts/check_parity_report.py` | Validates a Forms-vs-APEX parity report JSON (fails if any `security` item is `gap`/`fail` or missing status) |

## Dependencies
Python 3.9+ standard library only. Optional runtime tools: SQLcl (`>=26.1`), Playwright + Chromium or AI CLI `/browser`. See [DEPENDENCIES.md](DEPENDENCIES.md).

## Verification

```bash
python3 -m unittest discover -s tests -v  # run from skill root
```

Routing cases: `evals/evals.json`.

## References

- [pooled-session-security-tests.md](references/pooled-session-security-tests.md): verified `FEL104` `apex_session` pool-reuse proof pattern and fail-closed SQL assertions
- [playwright-and-browser-parity.md](references/playwright-and-browser-parity.md): choosing Playwright vs `/browser`, Incognito end-user check, screenshot parity iteration loop
