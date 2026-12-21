# Build and maintain practices

Habits that stop a build from drifting after the first green run. Each item names the check or procedure.

## (a) Seed versus created

Seeded rows prove a screen can read data. They do not prove the application can create it.
Before seeded tests count as evidence for a feature, run one **vertical slice created through the normal,
authorized entry points**: a real user in the right role creates the record, hands it on, and the next
role finds it, with no direct inserts. Mark the evidence "created" or "seeded" in the test report. A feature
that passes only on seeded records is "not verified", whatever the pass count says.

## (b) Classify every open item

Each open item is exactly one of:

| Class | Meaning | Action |
|---|---|---|
| signed-rule violation | the build contradicts a rule the owner signed off | fix; this is a defect |
| missing approved capability | approved scope with no implementation | build it; track as a gap |
| proposed requirement | not approved or not in any signed rule | ask the owner; do not build or enforce |
| accepted limitation | owner knowingly accepted the gap | record who accepted and when |

Owner questions (for example an ordering rule nobody specified) must not be enforced silently. Enforcing
a guess turns an open question into an invisible rule. Keep owner questions in their own list, apart from
defects.

```mermaid
flowchart TD
    I[Open item] --> Q{Contradicts a signed rule?}
    Q -- yes --> V[Signed-rule violation: fix as defect]
    Q -- no --> A{Approved scope with no implementation?}
    A -- yes --> M[Missing approved capability: build and track]
    A -- no --> L{Owner accepted the gap?}
    L -- yes --> C[Accepted limitation: record who and when]
    L -- no --> P[Proposed requirement: ask owner, do not enforce]
```

## (c) Patch ownership

Numbered SQL patch files are installed in order, so a later file that carries a stale copy of an object
overwrites a newer trusted body. Convention: every patch begins with `-- OWNS: name1, name2` listing the
objects it creates, and `-- SUPERSEDES: <earlier file>` when it deliberately takes one over.
Run `scripts/check_patch_ownership.py --dir sql --strict` before installing; it fails on unowned objects,
owned-but-not-created objects and duplicate owners. Add `--marker OBJECT:regex` for a critical routine that
must still appear in the last owner of its package. A patch that needs to change a package body edits the
owning file, or supersedes it explicitly; it never pastes a second copy.

## (d) Source to deployed drift check (manual procedure)

Run after any patch round and before declaring a fix done:

1. Pick one object that changed (package body, trigger, view).
2. Extract its source from the source folder and its deployed text from the database data dictionary
   (read-only query by owner, name and type).
3. Normalize line endings and trailing whitespace, then compare. Any difference is drift.
4. Decide which side is right. If the source is right, deploy through the patch runner only. If the
   deployed copy is right, bring the source up to date and re-run (c).
5. Never reinstall the live application to fix drift; that discards state and hides the cause.
6. Record object, comparison result and the commit in the checkpoint.

## (e) Checkpoint convention

A checkpoint has an append-only `events` list ({at, kind, text}) and one rewritten `current` view (branch,
commit, merged, pushed, regression results with the commit they ran on, open decisions). History never
becomes "current" text, so "nothing pushed" cannot outlive the push. Run
`scripts/check_checkpoint.py checkpoint.json` before ending a session; it flags merged-but-not-pushed
without a note, stale phrases in `status` or `remote`, and regression results for another commit. Files
without `events`/`current` are reported as legacy (information only; `--strict` fails them).

## (f) Enforced versus shown

For every restriction the app displays (greyed button, hidden field, message):

1. Find the **read path** that shows it (item property, view, form trigger).
2. Find the **write path** that enforces it (package procedure, trigger, policy).
3. If there is no write path, the restriction is cosmetic: classify it under (b).
4. Test the write API directly, outside the form, with a probe that is **rolled back**: call the procedure
   as the disallowed role and expect an error; call it as the allowed role and expect success; then roll back.
5. Admin or owner accounts under row-level security (VPD) can see zero rows by policy, so probe with the
   owning application role that the policy actually admits, and say which role was used.
6. Pair every visible refusal with a status message naming the role (see
   `process-visualization-and-stage-areas.md`).
