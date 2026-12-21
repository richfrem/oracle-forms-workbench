# Process visualization and stage areas

How to show where a business case stands (a process bar, a stage list, a status strip) without
pretending the display enforces anything, and without inventing a status that the data does not hold.

## Principles

1. **Visualization is not enforcement.** The bar only reads. Rules live in packages and triggers; the bar
   never decides what a user may do. A stage that looks "done" must still be rejected by the write path if
   its rule is not met.
2. **One state machine per bounded context, no global status.** Each context (intake, review, hearing,
   and so on) owns its own states. Do not add one master "case status" column that every context must
   keep in step; it will always be stale in some context.
3. **Derive stages from the data model and recorded milestones.** A stage is complete because a row, a
   date or a recorded event exists, not because someone typed a status. If no milestone is recorded for a
   stage, the stage cannot be shown as done.
4. **Unknown, todo and waiting are different.** Showing "unknown" as "todo" invents a backlog; showing it
   as "done" hides a gap.
5. **Cross-context projection only from released milestones.** Context A may show context B's stage only
   when B has released that milestone (published it for others to read). Never read B's working tables.

## The six display states

| State | Meaning |
|---|---|
| done | milestone recorded |
| current | the context is working on this stage now |
| todo | expected later, nothing blocks it |
| waiting | blocked on someone or something outside this context |
| skipped | legitimately not needed for this case |
| unknown | the data cannot say (no milestone source, or not released) |

```mermaid
stateDiagram-v2
    [*] --> unknown
    unknown --> todo: milestone source known
    todo --> current: work starts
    current --> waiting: blocked externally
    waiting --> current: unblocked
    current --> done: milestone recorded
    todo --> skipped: not needed for this case
    waiting --> skipped: no longer needed
    done --> [*]
    skipped --> [*]
```

`skipped` is not part of most bean builds. Treat it as a candidate bean extension: until the component
supports it, map `skipped` to a muted `done` plus a detail string, and record the gap in the open items.

## Thin adapter

- Each context has one data procedure that returns three strings: `stages` (ordered names), `states`
  (one state word per stage, same order) and `detail` (a short human sentence or tooltip text).
- The form only copies those strings into the bean item. No logic, no `IF` on stage names in the form.
- Changing a stage, adding one or changing a rule is then a package change plus a re-test, not a form change.
- The procedure takes the case key and the viewing role, and applies the released-milestone rule itself.

## Native or custom

- Use a **custom bar** (a Java bean) when the sequence is the point of the screen and there are
  **four or more stages**. Fewer than that: a native display item or a short text line is clearer.
- **Always keep a plain status text item**, even with a bar. It is the accessible, copyable and
  testable fallback, and what the bar shows is repeated there in words.
- A bean that fails to load must leave the form usable with only the text.

## Reserve the space from the start

- The workspace template reserves the stage area (the height and width of the bar plus the status text
  line) before any screen content is placed. Adding it later forces every canvas to move and is the usual
  reason a specified stage area never ships.
- If a wireframe shows a stage area, the layout check should fail when the form has no item in that area.

## Trace line per refresh

Every refresh writes one trace line, so tests can wait for it and read it instead of guessing:

```
PROCESS_BAR ctx=<context> key=<case key> states=<state words in order>
```

An L3 interaction test opens the screen, waits for this line, and compares `states` with the expected
values for that seeded or created case.

## Declared stages need a stage area and a test

Every workspace in the capability register that declares stages must have (a) a stage area item in the
form and (b) an L3 interaction test that reads the trace line. A register row with stages but no stage
area is a defect in the build, not a note.

```mermaid
flowchart LR
    A[Workspace declares stages in capability register] --> B{Stage area present in form?}
    B -- no --> F1[Fail: add stage area to workspace]
    B -- yes --> C{PROCESS_BAR trace line written on refresh?}
    C -- no --> F2[Fail: add trace line]
    C -- yes --> D{L3 interaction test reads the trace line?}
    D -- no --> F3[Fail: add interaction test]
    D -- yes --> E[Covered]
```

## Role-gated buttons need a visible reason

A button that is only greyed out looks like a defect to every user who is not allowed to press it.

- When a role cannot use an action, keep the button visible and give the reason in the status message,
  naming the missing role: "Needs the Registrar role to release this file."
- Write a trace line for the refusal too (action, role, reason), so tests can tell "denied by design"
  from "broken".
- The package that performs the action still checks the role itself (see enforced vs shown in
  `build-and-maintain-practices.md`). The message is explanation, not protection.

## Checklist before sign-off

- [ ] one state machine per context; no global status column
- [ ] each stage maps to a recorded milestone; unknown is shown as unknown
- [ ] data procedure returns `stages`, `states`, `detail`; the form only copies them
- [ ] bar used only when the sequence matters and there are four or more stages; status text always present
- [ ] stage area reserved in the workspace template and present in every workspace that declares stages
- [ ] trace line written per refresh; L3 test reads it
- [ ] every role-gated button shows a reason and writes a trace line
- [ ] `skipped` handling decided (mapped, or logged as a bean extension candidate)
