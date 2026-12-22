# Identity & Security Migration (Forms → APEX/ORDS)

Security failure is a **hard migration gate**. Reuse the database hardening and package patterns from `working-with-oracle-database-objects` (`security-hardening.md`, `packages.md`, `forms-and-the-database.md`) and connection semantics from `connecting-to-oracle-databases` (`connection-paths.md`, `database-versions.md`).

## Core Architectural Shift

| Concern | Oracle Forms 14c | Oracle APEX / ORDS |
|---|---|---|
| Database identity | Named database user per interactive session | Pooled ORDS connection executing as parsing schema |
| Current user lookup | `USER` / `SESSION_USER` / `USERENV` | `APEX$SESSION` (`APP_USER`, `APP_SESSION`, trusted context) |
| Transaction lifetime | Stateful session across screens | Stateless HTTP requests sharing pooled DB connections |
| VPD context | Often set once at logon | Must be set per request/call and **always cleared** before pool reuse |

## Mandatory Design Rules

1. **Fail closed.** Deny access by default if trusted session context is missing, expired, or invalid.
2. **Never trust client-supplied identity.** Never read usernames, office IDs, or roles from URL parameters, hidden items, or client JSON without server verification.
3. **Never weaken VPD or widen base-table grants** just to make an APEX region render.
4. **Preserve audit attribution.** Record the authenticated end user (not the pooled parsing schema) in audit columns and event logs.
5. **Re-verify entitlements on every entry point:** page load, AJAX/process submit, Direct URL manipulation, report/document download, and LOV queries.

## Required Security Verification Matrix

- Role, office/region, and assignment isolation (allow **and** deny cases).
- Connection pool reuse: User A action followed immediately by User B on the same pool must show zero context leakage.
- Logout and expired-session behavior.
- Tampered URL/page item/checksum manipulation.
- Document/report entitlement check.
- Separate read-only verifier views to prove database state independently.

## Verified Pilot Pattern (`examples/fel-apex`, 2026-12-21)

Verified live on `APEXPDB1` (`Oracle AI Database 26ai Free 23.26.4.0.0`, `APEX 26.2.0`):
- Centralize user lookup in `fel_current_user` (`APEX$SESSION.APP_USER` first, `USERENV.SESSION_USER` fallback).
- Enforce office isolation via `DBMS_RLS` (`FEL_REQUEST_VPD`, `FEL_LINE_VPD`) comparing against `fel_current_user`.
- Prove pool-reuse safety on a single DB connection with `apex_session.create_session` / `delete_session`: unmapped parsing schema sees `0` rows, `FEL_CLERK_A` sees `4` Alder / `0` Cedar, `FEL_CLERK_C` sees `0` Alder / `4` Cedar, and post-cleanup returns to `0` rows.
