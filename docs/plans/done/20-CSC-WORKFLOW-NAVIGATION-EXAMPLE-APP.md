# 20: Second example app: Civic Service Cases (CSC), workflow navigation instead of tabs

**Status (2026-12-11): done, with the remainder moved to [plan 23](../backlog/23-CSC-TABS-COMPARISON-AND-ROBOT-TESTS.md).**
Variant 1 is built and merged (PRs #73, #77, #80): database (`CSC_API`, VPD, audit, seed), 24-rule catalogue,
35 database tests covering every rule, rules and test reports, header and process-bar beans, CSC_SEARCH,
CSC_CASE (chevron sections on stacked canvases, side panel, next-step line), CSC_MENU (Go to), csc_common,
build and deploy (`[csc]`), README, SETUP. The 8 rule-tagged form scenarios in `tests/ui_scenarios/` passed
(46 checks, 2026-12-03). The owner signed off the rules and UAT on 2026-12-03 (`manage_rules.py check
--require-uat` passes). Not rerun on 2026-12-11. **Moved to plan 23:** the `CSC_CASE_TABS` comparison screen,
Robot tests, screenshots in the test report, and the variant 2 decision. Done items:
[CSC-EXAMPLE-APP-AND-RULES-COMPLETED.md](CSC-EXAMPLE-APP-AND-RULES-COMPLETED.md).

Original status: proposed design. Owner request (2026-12-03): a second example app that replaces
legacy multi-tab screens with chevron, workflow-style navigation (Dynamics 365 business process flow) and
re-exercises every oracle-forms skill to validate them. Designed by Codex (persona Astra, `gpt-6-astra`,
cli-agent skill, isolated run on a bundle of the plans, FEL README and skill descriptions). The design
below is Astra's output, unedited; the builder's review notes come first.

## Builder's review notes (Claude)

1. **Good fit.** Case to resolution has six stages, four roles that hand work to each other, returns, and a
   four-eyes rule: it shows why the screen should change as work moves between people.
2. **One navigation decision for the owner.** Astra proposes two navigators: the ProcessBar for the
   lifecycle and a new vertical `section-nav` bean for sections. The owner's idea is that the chevrons
   *are* the navigation. Suggested start: the ProcessBar's click shows that stage's section (read only
   when it is not the user's turn); Overview, Notes and History live in the side panel; build
   `section-nav` only if the stages are not enough. Either way the click never changes status.
3. **Effort (owner's correction).** Astra's "about 16 focused hours" is far too high. FEL, the three
   skills built with it and the Java components took under three hours of agent time in total; with that
   reuse (generator, PLL, theme, beans, test runners) the owner expects CSC in about **one hour**. The only
   real unknowns are spikes, kept short: stacked-canvas switching and focus in FSAL, and the new
   navigation bean if it is needed. If a spike fails, report it and continue with the fallback.
4. **Prerequisites from plan 19:** rerun FEL's tests against the new layout first (C4); the rules
   catalogue and rules-to-tests report (section B) are built *with* CSC rather than for FEL alone.
5. **Small additions:** `create_env.py --generate` must learn `CSC_TEST_PASSWORD` and
   `CSC_BUILD_PASSWORD`; an `examples/csc/SETUP.md` like FEL's; screenshots for the README.
6. **Messages state the rule** (`CSC-BR-008 — High priority needs an explanation ...`): this is the
   "rules made visible" demonstration the owner asked for.

## Decision (owner, 2026-12-03)

- **Variant 1 (build now):** the ProcessBar chevrons are the navigation. A click shows that stage's
  section (read only when it is not the user's turn); Overview, Notes and History sit in a side panel; the
  status and role choose the default section; a click never changes status.
- **Variant 2 (later, depending on variant 1's results):** Astra's design with a second navigator, the
  vertical `section-nav` bean kind (sections separate from lifecycle stages, states complete, current,
  error and not started, keyboard support).

## Astra's design

**Recommend Case to Resolution: a small internal service-case application called Civic Service Cases (CSC).** It gives the clearest demonstration of why the screen should change as work moves between people: intake staff capture the issue, a coordinator assigns it, an officer resolves it, and a supervisor checks the result.

This is a proposed design based on the supplied bundle. No implementation, runtime verification, or skill validation is claimed. The two-day target assumes an operational testbed and reuse of FEL’s patterns.

**1. Three candidates**

Scores are 1–5; higher is better. For size, 5 means easiest to fit into two days.

| Candidate | Process area | Demonstration | Size | FEL reuse | Rule richness | Total |
|---|---|---:|---:|---:|---:|---:|
| Civic Service Cases — CSC | Case to resolution | 5 | 5 | 5 | 5 | **20** |
| Equipment Service Requests — ESR | Service to deliver | 4 | 4 | 5 | 4 | 17 |
| Purchase Request Review — PRR | Source to pay | 5 | 2 | 4 | 5 | 16 |

**CSC — Civic Service Cases.** Fictional regional offices handle internal workplace service issues such as damaged signage, meeting-room faults, and access-card enquiries. Capture, assignment, investigation, review, and closure need different fields and different people. This naturally replaces a crowded tabbed form with a task-focused screen. Public-sector framing is straightforward without modelling real citizens, sensitive casework, or statutory deadlines.

**ESR — Equipment Service Requests.** Staff request a small equipment service, a coordinator schedules it, a technician records work, and a supervisor accepts delivery. Scheduling and completion sections offer good workflow navigation, and FEL’s equipment and office patterns transfer easily. However, it risks looking like another equipment-loan application; inventory, parts, and scheduling would need firm exclusions.

**PRR — Purchase Request Review.** Staff request a purchase, document quotations, obtain approval, record receipt, and confirm completion. This exposes rich rules around delegated authority and separation of duties. It also creates pressure to model suppliers, financial coding, purchase orders, invoices, and procurement policy. A two-day version would demonstrate only a bounded request-to-receipt slice, not the full source-to-pay process.

**Recommendation:** CSC has enough decisions and returns to demonstrate meaningful navigation without needing a financial or inventory subsystem.

---

**2. Recommended app: story, roles, and stages**

**Name:** Civic Service Cases  
**Code:** `CSC`  
**Story:** An Alder office intake clerk records a meeting-room fault. A coordinator classifies and assigns it. An officer investigates and proposes a resolution. A supervisor either returns it with an explanation or closes it. Every screen explains what the current user can do and which rule prevents the next action.

**Scope:** One case at a time, one current assignee, one office, one resolution, append-only notes and history. No attachments, emails, external integrations, SLA calculations, payments, deletion, or reopening closed cases.

All people and offices are fictional.

| Account | Role | Office | Main permissions |
|---|---|---|---|
| `CSC_INTAKE_A` | Intake | 10 Alder | Create, edit, and submit own drafts |
| `CSC_INTAKE_B` | Intake | 10 Alder | Second creator for ownership tests |
| `CSC_COORD_A` | Coordinator | 10 Alder | Classify, assign, and reassign |
| `CSC_OFFICER_A` | Officer | 10 Alder | Work assigned cases and propose resolutions |
| `CSC_OFFICER_B` | Officer | 10 Alder | Alternate assignment target |
| `CSC_SUP_A` | Supervisor | 10 Alder | Return or close cases awaiting review |
| `CSC_DUAL_A` | Officer + supervisor | 10 Alder | Prove self-review is refused despite both roles |
| `CSC_REVIEW_A` | Reviewer | 10 Alder | Read cases and history |
| `CSC_INTAKE_C` | Intake | 20 Cedar | Prove office isolation |
| `CSC_OFFICER_C` | Officer | 20 Cedar | Prove cross-office assignment is refused |
| `CSC_BUILD` | Compile only | — | Compile modules; no operational role |

Use a non-login `CSC_OWNER`, following FEL’s ownership pattern. Test passwords belong in git-ignored `.env`; extending generation for CSC variables is new work.

The process bar has six stages:

**Capture → Triage → Assigned → Resolve → Review → Closed**

| Stage / status | Purpose and visible fields | Who acts | Entry and exit rules | Read-only information |
|---|---|---|---|---|
| **Capture / DRAFT** | Capture section: title, description, location. Summary shows creator and office. | Draft creator with intake role | Entry: create in own office. Exit: required capture fields present. | Office, creator, timestamps |
| **Triage / TRIAGE** | Triage section: category, priority, priority reason, assignee. Capture summary remains visible. | Coordinator | Entry: submitted draft. Exit: valid classification and an active officer in the same office. | Original capture fields |
| **Assigned / ASSIGNED** | Assignment section: assignee, classification, location, “Start work” action. | Assigned officer; coordinator may reassign | Entry: valid assignment. Exit: current assignee starts work. | Capture and classification; assignee editable only through coordinator action |
| **Resolve / IN_PROGRESS** | Resolution section: work summary, resolution code, resolution text. Notes beside it. | Assigned officer | Entry: start work or return from review. Exit: complete resolution submitted for review. | Capture, classification, assignment |
| **Review / REVIEW** | Decision section: proposed resolution, reviewer comment, Return and Close actions. | Supervisor who did not submit the resolution | Entry: complete resolution. Exit: close, or return with a reason. | Entire case except the decision input |
| **Closed / CLOSED** | Outcome summary: resolution, closer, closure time; history expanded on demand. | Nobody changes the case | Entry: independent supervisor closes it. No outgoing transition in this example. | Everything |

A reviewer lands on **Overview** at every status. Other users land on the current stage’s section; it is editable only when their role, ownership, and assignment permit action. A supervisor viewing an unfinished case sees an informative summary, not an empty decision form.

---

**3. Data model and state machine**

| Table | Key columns and purpose |
|---|---|
| `CSC_OFFICE` | `office_id`, `office_name`, `active_flag` |
| `CSC_USER_ACCESS` | `db_username`, `office_id`, `role_code`, `active_flag`; one row per role |
| `CSC_CATEGORY` | `category_code`, `label`, `active_flag` |
| `CSC_CASE` | `case_id`, `office_id`, `created_by`, `created_at`, `title`, `description`, `location`, `status`, `category_code`, `priority`, `priority_reason`, `assignee`, `work_summary`, `resolution_code`, `resolution_text`, `resolution_submitted_by`, `closed_by`, `closed_at`, `version_no` |
| `CSC_NOTE` | `note_id`, `case_id`, `office_id`, `author`, `created_at`, `note_text`; append-only |
| `CSC_CASE_EVENT` | `event_id`, `case_id`, `office_id`, `event_type`, `from_status`, `to_status`, `actor`, `occurred_at`, `case_version`, `reason`, `change_summary`; append-only |

Use foreign keys, constrained status/priority/resolution values, and length limits. Keep event and note office identifiers consistent with their parent case through a composite relationship.

`CSC_API` is the only application write interface:

```text
create_case
save_capture
submit_case
assign_case
reassign_case
start_work
save_resolution
submit_resolution
return_case
close_case
add_note
```

Every update accepts an expected `version_no`. The package locks the case, checks authorization and version, validates the operation, changes the row, increments the version, and appends its event in one transaction. Failed operations leave no partial changes. The caller commits or rolls back the complete operation; avoid hidden commits inside individual package procedures.

Identity comes from the authenticated database session. Caller-supplied usernames never establish authority.

| From | Operation | To | Authorized actor |
|---|---|---|---|
| — | Create | DRAFT | Intake |
| DRAFT | Submit | TRIAGE | Creator with intake role |
| TRIAGE | Assign | ASSIGNED | Coordinator |
| ASSIGNED | Start work | IN_PROGRESS | Current assignee |
| IN_PROGRESS | Submit resolution | REVIEW | Current assignee |
| REVIEW | Return | IN_PROGRESS | Independent supervisor |
| REVIEW | Close | CLOSED | Independent supervisor |

Saving fields, adding notes, and reassignment do not advance the workflow. Reassignment is allowed only in `ASSIGNED`; the example deliberately excludes reassignment during investigation.

**Row security:** Apply VPD to cases, notes, and events using office membership derived from the session account. Users with no active membership see no case rows. Application roles receive read access to secured views and execution rights on `CSC_API`, with no direct table DML. Package writes independently check office and role permissions.

**Seed data:** Two fictional offices; four categories; one Alder case at each status; one returned case; one Cedar case. Include missing-field examples for validation messages. Automated tests create their own cases with a unique run identifier rather than changing the demonstration records.

---

**4. Business-rule catalogue**

These are proposed IDs and application errors. Use `RAISE_APPLICATION_ERROR` with the negative numeric equivalent, and include the rule ID in the message. Oracle privilege and constraint failures retain their native errors.

| Rule | Plain-language statement | Database enforcement | Error | UI support |
|---|---|---|---|---|
| CSC-BR-001 | Users can see and act on cases only in their active office. | VPD; `CSC_API` scope check | Reads filtered; API `ORA-20101` | Office fixed; out-of-scope IDs reported as unavailable |
| CSC-BR-002 | Each operation requires its stated role. | Common API authorization check | `ORA-20102` | Show only actions available to the user |
| CSC-BR-003 | Only the creator can change or submit a draft. | `save_capture`, `submit_case` | `ORA-20103` | Other users see read-only capture |
| CSC-BR-004 | Title, description, and location are required before submission. | `submit_case` | `ORA-20104` | Missing-fields checklist; focus first missing field |
| CSC-BR-005 | Submission locks the original capture fields. | `save_capture` status check | `ORA-20105` | Capture section becomes read-only |
| CSC-BR-006 | Assignment requires an active category. | `assign_case`; category FK | `ORA-20106`; native FK error | Category list; explain invalid or retired choice |
| CSC-BR-007 | Assignment requires a supported priority. | `assign_case`; priority check constraint | `ORA-20107`; native constraint error | Priority list and required marker |
| CSC-BR-008 | High priority requires an explanation. | `assign_case` | `ORA-20108` | Show priority-reason field when High is selected |
| CSC-BR-009 | The assignee must be an active officer in the case’s office. | `assign_case`, `reassign_case` | `ORA-20109` | Filter assignee list; explain rejected selection |
| CSC-BR-010 | Reassignment is allowed only before work starts. | `reassign_case` | `ORA-20110` | Reassign available only in Assigned |
| CSC-BR-011 | Only the current assignee can start work or edit and submit its resolution. | `start_work`, `save_resolution`, `submit_resolution` | `ORA-20111` | Other officers see read-only work |
| CSC-BR-012 | Status changes must follow the defined workflow. | Common transition guard; status constraint | `ORA-20112` | Chevrons navigate; they never change status |
| CSC-BR-013 | A resolution requires a work summary, supported code, and resolution text. | `submit_resolution`; code constraint | `ORA-20113` | Resolution checklist |
| CSC-BR-014 | A person cannot review a resolution they submitted. | `return_case`, `close_case` | `ORA-20114` | “Another supervisor must review this resolution.” |
| CSC-BR-015 | Returning a case requires a reason. | `return_case` | `ORA-20115` | Required return comment |
| CSC-BR-016 | A returned case resumes work with its existing assignee and resolution retained. | `return_case` atomic update | `ORA-20116` if retained assignment is no longer eligible | Resolve opens with return reason and previous text |
| CSC-BR-017 | Closing requires a review comment and records who closed the case and when. | `close_case` | `ORA-20117` | Required decision comment; closure receipt |
| CSC-BR-018 | Closed cases cannot be changed or receive notes. | Common mutation guard | `ORA-20118` | Closed screen is entirely read-only |
| CSC-BR-019 | Notes must contain text and may be added only by an operational role before closure. | `add_note` plus common role/status checks | `ORA-20119` for empty text | Note entry visible only when permitted |
| CSC-BR-020 | Notes and history cannot be edited or deleted by application accounts. | No update/delete grants or API methods | Native `ORA-01031` | Display-only lists |
| CSC-BR-021 | A stale screen must not overwrite another user’s change. | Lock and version check in every mutation | `ORA-20121` | Explain conflict; refresh before retry |
| CSC-BR-022 | Every successful change records its actor, time, action, and resulting version atomically. | Shared event writer inside API transaction | No dedicated refusal code; event failure rolls back mutation | History shows the committed event |
| CSC-BR-023 | Application accounts must use the API for writes. | Grants; no direct DML | Native `ORA-01031` | All form actions call API methods |
| CSC-BR-024 | Case identity, creator, and office are assigned by the database and cannot be changed. | `create_case`; no setters; protected columns | No dedicated error; direct DML denied | Display-only identity fields |

Example message:

> **CSC-BR-008 — High priority needs an explanation. Enter why this case needs urgent attention.**

Checks run in a documented order: scope and role first, then closed-state/version checks, operation-specific permissions, transition, and field requirements. Tests assert the intended failure by satisfying all earlier checks.

---

**5. Forms and Java component design**

| Module | Responsibility |
|---|---|
| `CSC_SEARCH` | Search by status, category, assignee, and title; open or create a case |
| `CSC_CASE` | Workflow-focused case screen |
| `CSC_CASE_TABS` | Small comparison screen using the same database API |
| `CSC_MENU` | Search, Save Record, section navigation, Show everything, Exit |
| `csc_common.pld` | Theme, startup, navigation, action visibility, messages, resizing, tracing |

A Python generator produces Forms XML into `$OFW_WORK_DIR/csc/`. Source belongs in `examples/csc/`; generated XML and binaries do not go into `samples/`.

**Layout**

```text
AppHeader: Civic Service Cases                         User / office
Case summary: ID • title • status • priority • assignee
ProcessBar: Capture > Triage > Assigned > Resolve > Review > Closed

Section navigation      Active stacked canvas              Side panel
Overview                Relevant fields                    Latest event
Capture                 Missing requirements                Notes
Triage                  Rule explanation                   History
Assignment
Resolution
Decision

Status/message line                              Context actions
```

Use a base content canvas, one stacked canvas per section, and a right-hand stacked canvas for related information. Keep the bean areas outside section content so they cannot paint over fields.

One procedure owns navigation:

```text
show_section(section_id, source)
```

It validates the requested section, preserves pending edits, moves focus safely, hides the previous canvas, shows the new one, and sets a meaningful first focus target. Changing sections never saves a record or advances its status.

A separate refresh procedure applies permissions, default section, process state, and available actions after loading or successfully changing a case. Prefer an API-produced read model for permissions and requirements; this is **new application code**, not a claimed existing skill feature.

**Summary and details**

- Always show case identity, status, assignee, and the next required action.
- Collapse secondary metadata under “More details”.
- Show a short latest-event summary beside the record; expand History when requested.
- “Show everything” reveals all authorized sections through a section index. It does not make fields editable or expose another office’s records.

**Reuse existing beans**

- Reuse the `page-header` factory kind for a CSC-specific `AppHeader`.
- Reuse `process-bar` for overall lifecycle status.
- A process-bar click selects a permitted section through `show_section`; it never calls a transition procedure.
- Preserve the existing documented ProcessBar states. Returned cases use Resolve as current and retain the return explanation in history.

**New factory kind: `section-nav`**

This is new implementation work.

| Contract | Proposed definition |
|---|---|
| `SECTIONS` | Delimited stable section IDs |
| `LABELS` | Matching display labels |
| `STATES` | `complete`, `current`, `error`, `not-started` per section |
| `ENABLED` | Matching navigation availability flags |
| `SELECTED` | Current section ID, separate from completion state |
| `FONT_SIZE` | String containing display font size |
| `DESCRIPTION` | Readable summary for diagnostics and tests |
| Event | `SECTION_REQUESTED` with `SECTION_ID` |
| Keyboard | Arrow keys move focus; Enter/Space requests selection |
| Rendering | Text and icons accompany color; visible focus outline |

The factory must define delimiter escaping or explicitly reject delimiters in labels, and reject mismatched property lengths.

The component reports navigation requests. Forms decides whether to show a section; the database decides whether an action is allowed. Disabled navigation is never an authorization mechanism.

Use a plain-AWT painter and preview cases for every state, long labels, disabled entries, focus, and narrow layouts. The VBean adapter remains thin.

Provide menu commands and standard Forms buttons as keyboard alternatives regardless of bean accessibility. Preserve the supplied testbed’s F11, Ctrl+F11, Ctrl+S, and F4 bindings.

---

**6. Legacy comparison and evidence for hiding fields**

Generate `CSC_CASE_TABS` from the same field definitions with eight tabs:

1. General
2. Location
3. Classification
4. Assignment
5. Work
6. Resolution
7. Decision
8. History and notes

All eight tabs remain visible. Field permissions, API calls, messages, and business rules match `CSC_CASE`. Its initial tab is General, demonstrating the extra navigation needed when the task is assignment or review.

Keep this deliberately small: one screen, shared PL/SQL operations, no second business implementation. Execute the same business scenario definitions against separately created records through two screen adapters. Those adapters are **new testing work**.

Compare resulting business fields, status sequence, rule refusals, and audit actions. Record IDs, timestamps, and layout-navigation traces will differ.

An initial field-usage query can profile current records:

```sql
WITH field_presence AS (
    SELECT status,
           CASE WHEN title IS NOT NULL THEN 1 ELSE 0 END AS title,
           CASE WHEN location IS NOT NULL THEN 1 ELSE 0 END AS location,
           CASE WHEN category_code IS NOT NULL THEN 1 ELSE 0 END AS category,
           CASE WHEN assignee IS NOT NULL THEN 1 ELSE 0 END AS assignee,
           CASE WHEN work_summary IS NOT NULL THEN 1 ELSE 0 END AS work_summary,
           CASE WHEN resolution_text IS NOT NULL THEN 1 ELSE 0 END AS resolution,
           CASE WHEN closed_at IS NOT NULL THEN 1 ELSE 0 END AS closure
      FROM csc_case
),
field_rows AS (
    SELECT status, field_name, is_filled
      FROM field_presence
      UNPIVOT (
          is_filled FOR field_name IN (
              title        AS 'TITLE',
              location     AS 'LOCATION',
              category     AS 'CATEGORY',
              assignee     AS 'ASSIGNEE',
              work_summary AS 'WORK_SUMMARY',
              resolution   AS 'RESOLUTION',
              closure      AS 'CLOSURE'
          )
      )
)
SELECT status,
       field_name,
       COUNT(*) AS cases,
       SUM(is_filled) AS filled_cases,
       ROUND(100 * AVG(is_filled), 1) AS filled_pct
  FROM field_rows
 GROUP BY status, field_name
 ORDER BY status, field_name;
```

This identifies candidates for progressive disclosure. It does not prove that a populated field is irrelevant or that an empty field is unnecessary.

Current-state data also cannot establish when a field was populated or which role used it. Historical evidence would need stage snapshots or field-level events. For this example, label seed-data results as illustrative and combine them with the rule catalogue.

---

**7. Tests and rule traceability**

Each scenario carries a proposed `rules` list. Database test cases and Robot tests carry the same IDs. Supporting these fields and aggregating them is part of the new traceability work.

| Scenario | Given / When / Then | Rule tags |
|---|---|---|
| S01 Complete lifecycle | Given a new intake case, when each authorized person completes their stage, then it closes with the expected history. | 002, 004, 006–009, 011–013, 017, 022, 024 |
| S02 Incomplete capture | Given a draft missing location, when submitted, then submission is refused and Capture identifies location. | 004 |
| S03 Another creator’s draft | Given intake B’s draft, when intake A edits or submits it, then the API refuses. | 003 |
| S04 Capture locked | Given a submitted case, when capture text is changed through the API, then it is refused. | 005 |
| S05 Classification failures | Given Triage, when category or priority is invalid, then assignment fails without a partial update. | 006, 007, 022 |
| S06 High priority reason | Given High priority without explanation, when assigned, then Triage shows the rule message. | 008 |
| S07 Invalid assignee | Given a Cedar or inactive officer, when assigned to an Alder case, then assignment is refused. | 009 |
| S08 Reassignment | Given Assigned, when the coordinator reassigns, then only the new assignee can start; once started, reassignment fails. | 010, 011 |
| S09 Wrong role and skipped stage | Given a reviewer or an inappropriate current status, when a transition is called, then the matching role or transition rule refuses it. | 002, 012 |
| S10 Incomplete resolution | Given work in progress, when an incomplete resolution is submitted, then the case remains in Resolve. | 013 |
| S11 Independent review | Given a resolution submitted by the dual-role account, when that account tries to close or return it, then both fail. | 014 |
| S12 Return and resubmit | Given Review, when returned without a reason, then it fails; with a reason, work resumes with text retained and can be resubmitted. | 015, 016 |
| S13 Closure requirements | Given Review, when closing without a comment, then it fails; a valid close records actor and time. | 017 |
| S14 Closed immutability | Given Closed, when any mutation or note addition is attempted, then it fails. | 018 |
| S15 Notes | Given an open case, when an operational user adds text, then it appears; blank notes and reviewer writes fail. | 002, 019, 022 |
| S16 Office isolation | Given Alder and Cedar sessions, when listing or addressing each other’s cases, notes, or history, then no cross-office data is exposed. | 001 |
| S17 Direct SQL protection | Given an application account, when directly changing tables, notes, history, or identity fields, then database privileges refuse it. | 020, 023, 024 |
| S18 Concurrent changes | Given two sessions with the same version, when one saves and the other saves afterward, then the second gets a conflict. | 021 |
| S19 Atomic history | Given successful and refused operations, when examining case versions and events, then every successful mutation has its event and refusals leave no partial writes. | 022 |
| S20 Navigation equivalence | Given paired fresh cases, when the lifecycle and representative refusals run on both screens, then business outcomes match. | Relevant IDs from S01, S02, S06, S11, S12 |

Rule numbers in this table abbreviate the `CSC-BR-` prefix.

**Execution layers**

- **Database suite:** All rule checks, direct SQL bypass attempts, concurrency, and transaction atomicity.
- **Scenario runner:** Lifecycle, missing fields, return, self-review, wrong assignee, and stage-specific default sections.
- **Host Robot:** Keyboard-only navigation, menu alternatives, correct focus after hiding a canvas, side-panel interaction, and visible rule messages.
- **Headless container Robot:** The same core lifecycle and refusal cases at a screen size at least as wide as the design; capture workflow and tabbed screens.
- **Parity checks:** Compare representable artifacts and explicitly inventory native-runtime differences. Do not assume native support for the Java beans or full visual equivalence.

Do not claim that a missing button proves authorization. Negative API tests supply that evidence.

**Proposed test-mode trace contract**

```text
CSC|CASE_LOADED|id=...|status=TRIAGE|version=3
CSC|SECTION_SHOWN|section=TRIAGE|mode=EDIT|source=DEFAULT
CSC|NAV_REQUEST|section=RESOLUTION|allowed=N
CSC|VALIDATION_FAILED|rule=CSC-BR-008|field=PRIORITY_REASON
CSC|ACTION_COMMITTED|action=ASSIGN|from=TRIAGE|to=ASSIGNED|version=4
CSC|CONFLICT|rule=CSC-BR-021|action=SAVE_RESOLUTION
CSC|BEAN_STATE|component=SECTION_NAV|description=...
```

Emit `ACTION_COMMITTED` only after commit succeeds. Traces are off by default and exclude passwords and free-text case content. SQL checks as the test user verify outcomes independently of the trace.

**Rules-to-tests report**

Build the proposed `manage_rules.py` and HTML reporting extensions, or a narrowly scoped first version, rather than assuming B1–B5 already exist.

Each rule card shows:

- Statement and database enforcement.
- UI explanation and relevant section.
- Linked database, scenario, and Robot tests.
- Latest run ID, timestamp, environment, result, and evidence.
- Separate indicators for **mapped coverage** and **executed proof**.

Missing tests and failures are red; mapped but unrun checks are clearly unverified. Unknown rule IDs fail catalogue validation. Steps without assertions say “no error observed (not verified)”. Embed screenshots and include the report’s evidence-source table.

---

**8. Build plan and acceptance checks**

The two-day estimate is approximately 16 focused hours, contingent on the early spikes. Broad repairs to all existing review items A1–A7 would exceed this scope.

| Phase | Budget | Work and skills exercised | Acceptance check |
|---|---:|---|---|
| **0. Feasibility spikes** | 1.5 h | Testbed status; database connection; minimal stacked-canvas switching; bean focus/event test. `setting-up-oracle-testbed`, `connecting-to-oracle-databases`, Java components, compiling/running | Confirm usable environment, canvas behavior, and keyboard fallback. Obtain approval before any required container lifecycle operation. |
| **1. Rules and database** | 3 h | Catalogue, tables, API, VPD, grants, seeds, per-account tests. `working-with-oracle-database-objects` | Rules have IDs; unauthorized SQL fails; transitions and office isolation pass; invalid objects absent. |
| **2. Form and component generation** | 3 h | Theme, two main forms, menu, library, `section-nav` factory kind and previews. Design-system skill, Java components, XML validation | Generated XML validates; Java builds with `--release 17` without warnings; preview covers all states; output paths comply. |
| **3. Conversion and live workflow** | 2 h | XML-to-binary, library conversion, compilation, app-specific archive section, FSAL launch. Conversion and compile/run skills | Lifecycle works in FSAL; jars load; status and role select the correct section; messages include rule IDs. |
| **4. Legacy screen and artifact comparison** | 1.5 h | Generate tabbed screen; export and compare relevant artifacts. `converting-oracle-artifacts`, `testing-forms-parity`, `comparing-forms-features` | Both screens use the same API; selected fields/triggers survive conversion; native feature differences are reported explicitly. |
| **5. Automated evidence** | 3.5 h | Scenarios, host/container Robot, trace checks, catalogue checker, HTML report. `testing-oracle-forms-apps` | Rule coverage distinguishes mapped from run; paired scenarios agree; screenshots and SQL evidence are attributable to the run. |
| **6. Close-out** | 1.5 h | Build guide, setup/reset instructions, skill validation ledger, known gaps | Repeatable build instructions; each skill marked passed, failed, or unverified with evidence; no unsupported parity claims. |

**Important spikes and fallback decisions**

- **Stacked canvases:** Verify focus handling before hiding a canvas. If fragile, reduce nested sections; keep a single navigation procedure.
- **Bean keyboard support:** Standard Forms menu commands and buttons must work even if bean accessibility is incomplete.
- **Layout:** Test the actual FSAL content dimensions. Collapse the side panel at constrained widths; do not shrink text to make everything fit.
- **Pending edits:** Section switching must preserve them. Stage transitions must explicitly save and validate the intended data.
- **Test runner safety:** Verify process ownership and expected-error assertions before unattended execution. Fix only blockers needed for this app and record remaining gaps.
- **Container execution:** Existing configuration is evidence for a starting point, not proof CSC runs. Network changes or restarts require approval.
- **Two-day limit:** If a foundational spike fails, report that failure and revise the estimate. Do not label an unrun skill validated.

The comparison and parity phases should exercise Forms, menu, library, and theme object-library artifacts. CSC has no Reports requirement; report-format conversion remains **not exercised** unless a separate report artifact is deliberately added.

---

**9. What this app should reveal about the skills**

| Hypothesis to check | Evidence CSC should produce |
|---|---|
| The process-bar factory supports display more readily than accessible navigation. | Focus, arrow-key, activation, disabled-state, and event tests for `section-nav` |
| Current Forms guidance needs a reusable stacked-canvas pattern. | A documented `show_section` implementation covering focus, pending edits, and read-only sections |
| Role presentation can drift from database permissions. | Per-account comparisons between available actions and actual API outcomes |
| Rule traceability is presently a planned capability. | Catalogue checker, unknown-ID rejection, coverage gaps, and executed-result linking |
| Scenario runners may mistake absence of an error for proof. | Required checkpoint assertions and deliberately failing expected-error tests |
| Host and container suites may diverge. | A shared business scenario catalogue with separate navigation adapters and comparable outputs |
| Bean descriptions alone may not prove visible rendering. | Trace/property evidence combined with screenshots and keyboard checks |
| Conversion success may conceal feature loss. | Field, trigger, menu, library, and canvas comparisons plus a native-support inventory |
| Screenshot and report provenance need stronger contracts. | Window-scoped captures, run IDs, source timestamps, and embedded evidence |
| Application build guidance is fragmented. | A worked CSC vertical slice linking rules → schema → XML → components → compile → tests |
| Field population is an incomplete redesign signal. | A usage profile accompanied by rule-based reasons for showing or hiding each section |
| Skill validation needs bounded claims. | A ledger distinguishing exercised paths from untested Reports, platforms, runtime features, and deployment modes |

The finished demonstration should let a person follow one case, understand why each section appears, see the rule behind a refusal, and open the evidence showing that the database enforces that rule.
hook: Stop
hook: Stop
hook: Stop
hook: Stop
hook: Stop
hook: Stop
hook: Stop Completed
hook: Stop Completed
hook: Stop Completed
hook: Stop Completed
hook: Stop Completed
hook: Stop Completed
tokens used
