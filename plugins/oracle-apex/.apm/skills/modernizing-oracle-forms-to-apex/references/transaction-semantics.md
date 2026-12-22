# Transaction Semantics (Forms → APEX)

Oracle Forms keeps a stateful database transaction and record lock across user think-time. Oracle APEX runs short, stateless HTTP request transactions over pooled ORDS connections.

## Key Differences to Reconcile

| Behavior | Oracle Forms | Oracle APEX |
|---|---|---|
| Locking | Pessimistic row lock held while editing | Optimistic locking (checksum / row version) |
| Commit scope | `COMMIT_FORM` commits multiple changed blocks | Page submit / explicit PL/SQL process commits request |
| Rollback semantics | `ROLLBACK` can clear Forms buffers (use `FORMS_DDL` in Forms) | Transaction rollback happens per request on unhandled error |
| Unsaved-changes guard | Dirty-form prompt on exit | Warn on Unsaved Changes page/region setting |
| Multi-step workflows | State held in global/parameter variables | Explicit DB persistence or validated server session state |

## Migration Checklist

1. Inventory every `COMMIT`, `ROLLBACK`, `SAVEPOINT`, `POST`, `SELECT ... FOR UPDATE`, and `FORMS_DDL` call in the source Forms triggers and `.pll` libraries.
2. Replace long-held pessimistic locks with deterministic optimistic locking (version column, timestamp, or APEX checksum) and test concurrent edits by two users.
3. Keep multi-table business mutations inside a single atomic PL/SQL API call so partial failures roll back cleanly.
4. Confirm idempotency for submit buttons and retried HTTP requests (no duplicate inserts or double approvals).
5. Document any intentional semantic change from Forms behavior for owner approval.
