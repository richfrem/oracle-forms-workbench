# Pooled-Session Security Tests (Oracle APEX / ORDS)

Security is a **hard gate** — never claim feature parity if any isolation check fails or is unrun.

## Mandatory 4-Check Proof (Single Reused DB Connection)

Simulate ORDS connection pool reuse with `apex_session.create_session` and `apex_session.delete_session` inside one SQLcl session:

```sql
-- 1. Direct unmapped parsing schema (no APEX session) -> MUST return 0 rows
-- 2. apex_session.create_session(app_id, page_id, 'FEL_CLERK_A') -> ONLY Office A rows
-- 3. apex_session.delete_session; create_session(..., 'FEL_CLERK_C') -> ONLY Office B rows
-- 4. apex_session.delete_session -> back to 0 rows (zero pool leakage)
```

## Verified Baseline (`examples/fel-apex`, `FEL104`, 2026-12-21)

```text
PASS unmapped_fail_closed: total=0 ALDER=0 CEDAR=0 user=APEX_DEV_OWNER
PASS FEL_CLERK_A_alder_only: total=4 ALDER=4 CEDAR=0 user=FEL_CLERK_A
PASS FEL_CLERK_C_cedar_only: total=4 ALDER=0 CEDAR=4 user=FEL_CLERK_C
PASS post_cleanup_no_leak: total=0 ALDER=0 CEDAR=0 user=APEX_DEV_OWNER
```

## End-User Account Hygiene

- Provision workspace accounts matching `*_USER_ACCESS` with `p_developer_privs => NULL` (`IS_ADMIN = No`, `IS_APP_DEV = No`).
- Verify each user sees **no** APEX Developer Toolbar in a clean Incognito/separate browser profile.
- Test DB API refusals (`-200xx` / `-201xx`) for unmapped users, wrong role, cross-office IDs, and four-eyes violations.
