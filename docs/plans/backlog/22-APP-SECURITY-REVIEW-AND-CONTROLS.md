# 22: App security review and baseline controls (every app, form and change)

**Status: backlog, not started.** Owner request (2026-12-03), from the continuous-improvement question after
the CSC rules review: a security review of the whole app with the `forensic-code-auditor` skill, including
account controls such as locking an account after a few bad passwords and password rules. First on CSC,
then a standard step of the process (plan 21, task 21.12).

## Why

The rules review covers business rules. Security controls (who can log in, how, what is logged, what an
account can reach outside the app) are partly built into CSC but never reviewed as a set or tied to
acceptance criteria. CSC today, from `examples/csc/sql/01_accounts.sql` and `08_audit.sql`:

| Control | CSC now | To decide |
|---|---|---|
| Lock after failed logins | `FAILED_LOGIN_ATTEMPTS 5`, `PASSWORD_LOCK_TIME 1` (day) | 3 or 5 attempts? lock time? who unlocks? |
| Password rules | `ORA12C_VERIFY_FUNCTION`; life 90 days; reuse 10 / 365 days | stronger function? grace time? |
| Owner account | `CSC_OWNER` cannot log in (tested) | |
| Least privilege | one role, SELECT + EXECUTE on the API; no direct DML (tested) | `PUBLIC` grants, `CREATE SESSION` only |
| Row-level security | VPD by office (tested) | bypass paths (`EXEMPT ACCESS POLICY`, definer code) |
| Audit | unified audit policies for API calls and logons | failed logons reviewed? retention? alerting? |
| Idle and concurrent sessions | not set | `IDLE_TIME`, `SESSIONS_PER_USER`? |
| Network and launch | local testbed, FSAL; JNLP risks in plan 15 | encryption in transit for a real deployment |
| Secrets | passwords only in `.env`, generated; leak check before commit | |

## Approach

1. **Run the review** with `forensic-code-auditor` on CSC: business-logic invariants, authorization data,
   Oracle Forms permissions (menus and buttons are guidance, not control), cross-entry-point authority
   (previewer, direct SQL, other tools), account and password controls. Plus the database skill's
   `security-hardening.md` checklist.
2. **Findings become rules** in the same catalogue (one JSON): security controls as rules (for example
   `CSC-BR-025: an account locks after N failed logins`) with acceptance criteria (as, given, when, then),
   tests (database tests can prove lockout, profile settings, grants and audit records), and UAT checks where a
   person can see them. Then the owner reviews them like any rule: set or one by one, completeness question,
   improvement question.
3. **Fix** what the owner approves; rerun all tests; findings the owner accepts are recorded with a reason.
4. **Make it standard:** a baseline security rule set (account lockout, password rules, least privilege, no
   direct DML, owner cannot log in, audit of logons and changes, VPD where data is partitioned) that every new
   app starts from (plan 21 app kit) and every modernization checks the legacy app against (plan 21.7); the
   security-review nodes in the graph templates (21.12); lessons into `security-hardening.md` and the
   testing skill.

## Tasks

| # | Task | Status |
|---|---|---|
| 22.1 | Run `forensic-code-auditor` (and the hardening checklist) on CSC; findings file with the test results | open |
| 22.2 | Owner decisions on the controls table (lockout attempts and time, password rules, idle and session limits, audit review) | open |
| 22.3 | Security rules with acceptance criteria and database tests in `csc-rules.json`; owner review | open |
| 22.4 | Fixes and reruns; accepted findings recorded | open |
| 22.5 | Baseline security rule set and template for new apps; checks for modernized apps; skill references updated | open |
| 22.6 | Same review for FEL | open |

## Acceptance

- Every finding is a rule with criteria and a test, a fix, or the owner's written acceptance.
- `manage_rules.py check` shows the security rules proven; the owner has reviewed and signed off.
- A new app (plan 21) starts with the baseline security rules already in its catalogue.
