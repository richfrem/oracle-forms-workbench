# Owner guide: rules sign-off and user acceptance (UAT)

For the app's owner (a person, not an agent). Two sign-offs, in this order: the **rules** before anything is
built or changed, and **UAT** after the automated tests pass and you have used the app yourself. The agent
prepares everything and applies your edits; only you run the two sign-off commands. App checklists live
with each app (CSC: `examples/csc/UAT.md`).

## Contents

- [Interactive by default](#interactive-by-default)
- [Before you start](#before-you-start)
- [Part 1: review and sign off the rules](#part-1-review-and-sign-off-the-rules)
- [Part 2: user acceptance (UAT)](#part-2-user-acceptance-uat)
- [How to reply to the agent](#how-to-reply-to-the-agent)
- [What the agent does with your reply](#what-the-agent-does-with-your-reply)
- [When to sign off again](#when-to-sign-off-again)

## Interactive by default

The agent leads; the owner answers **one question at a time**. No big document to read and no form to fill in.

**For the agent.** Both reviews (the rules, before anything is built or changed: a new app, a new form, an
app or form refactor; and UAT, after the automated tests pass) follow the same shape:

- **Start: ask how to review.** "Accept the whole set after reading the HTML report" (open the report first;
  then `review --all --decision approve` or `uat --all --result pass`), or "one by one, interactively"
  (below). The owner can switch to "accept the rest as a set" at any point.
- **One by one:** the steps below.
- **Close: the completeness question.** "Do you approve all the rules and controls (database enforcement,
  screen guidance, roles, security findings)? Is anything missing?" A missing rule or control becomes a new
  rule with its acceptance criteria (back to review for that rule); for UAT, a missing behaviour becomes an
  issue or a new rule.
- **Last: the continuous-improvement question.** "Anything to improve in this process, the reports or the
  app?" Each answer becomes a task: a new plan in `docs/plans/backlog/` or a task in an existing plan, placed
  in the roadmap (`.agent/rules/working-with-plans.md`), not started now unless the owner asks. Then the
  owner runs the sign-off command.

1. Ask with the question tool (Claude Code: `AskUserQuestion`), one rule or one acceptance criterion per
   question, never a batch. A rule question must stand on its own: rule ID and title, the statement, its
   acceptance criteria (as, given, when, then), where the database enforces it (and the error), how the screen
   supports it, and the tests that prove it with their result. Approving a rule approves its criteria.
2. Rule options: **Approve**; **Change the wording** (the owner types the new statement); **Question or
   concern** (the owner types it; answer it, then ask the same rule again); **Remove**. Offer **Approve the
   rest of this stage** only after the owner has seen at least one rule of that stage.
3. Record every answer as it comes in the catalogue itself:
   `manage_rules.py review <catalogue> --id <rule> --decision approve|change|question|remove --note ... --by <owner>`
   (the rule's `review` field), so the review can stop and resume and one JSON holds everything.
   Apply nothing until the owner has answered all the rules; then make the edits (catalogue, database, screen,
   tests), rerun the tests, regenerate the report, and ask again only about the changed rules.
4. At the end, show a short summary (approved, changed, removed, open) and give the owner the sign-off
   command to run themselves. Never run it for them.
5. UAT works the same way: one checklist line per question. Say which account to sign in as and what to try;
   options **Works as expected**, **Issue** (the owner describes it; ask for a screenshot path if it helps),
   **Skip for now**; and **Accept for now** for a known issue. Record each in the catalogue:
   `manage_rules.py uat <catalogue> --ac <criterion> --result pass|issue|accepted|skip --note ...`. UAT asks
   about the **same acceptance criteria the owner approved with the rules**, in the order of the generated
   checklist (`manage_rules.py checklist`), one criterion at a time.

The reply formats below remain for owners who prefer to review on their own and paste one answer.

## Before you start

- The agent has built the two reports outside the repository (paths in its message):
  `$OFW_WORK_DIR/test-report/<app>-rules.html` and `<app>-tests.html`. Open them in a browser.
- In Claude Code, prefix a command with `!` to run it in the session (for example `! open <file>`).
- Test passwords are in your git-ignored `.env` (for CSC `CSC_TEST_PASSWORD`). Read it there; never paste
  it into the chat.

## Part 1: review and sign off the rules

Open the rules report. One card per rule: the statement, where the database enforces it and its error, how
the screen supports it, and the tests that prove it. Use the search box and the result and stage filters to
work through it one stage or one form at a time, or rule by rule.

For each rule ask:

1. **Is the statement right?** Would the business say it this way? Is anything missing or too strict?
2. **Is it enforced in the right place?** Every rule must be enforced by the database (the screen only
   guides). A rule shown only on the screen is a gap.
3. **Is it proven?** Every card should show at least one passing test (green). Red or "untested" is a gap.
4. **Is a rule missing?** Think of what the business would refuse or require that no card says.

Then reply (format below). If there are changes, the agent applies them, regenerates the report, and you
review again. When you are satisfied, sign off:

```bash
! set -a; source .env; set +a; python3 plugins/oracle-forms/.apm/skills/testing-oracle-forms-apps/scripts/manage_rules.py signoff examples/<app>/rules/<app>-rules.json --by "<your name>" --note "<optional note>"
```

The report then shows a green "Signed off by" banner. Any later change to the rules turns it red ("changed
since sign-off") until you sign off again.

## Part 2: user acceptance (UAT)

After the database and form tests pass, use the app yourself as each kind of user, with the app's
checklist (CSC: `examples/csc/UAT.md`). Launch with the logon dialog and sign in as a test account:

```bash
! set -a; source .env; set +a; python3 plugins/oracle-forms/.apm/skills/compiling-and-running-oracle-forms/scripts/launch_fsal.py <app>_search.fmx --config <app> --interactive --width 1400 --height 900
```

Look for what scripts cannot judge: Is the screen clear? Does each user see only what they need? Is the
next step obvious? Are messages understandable? Is anything slow, confusing or missing? Note each issue with
what you did, what you saw and what you expected; a screenshot helps (save it and give the path).

When every checklist line is OK (or the remaining issues are accepted), sign off UAT:

```bash
! set -a; source .env; set +a; python3 plugins/oracle-forms/.apm/skills/testing-oracle-forms-apps/scripts/manage_rules.py signoff examples/<app>/rules/<app>-rules.json --stage uat --by "<your name>" --results "$OFW_WORK_DIR/test-results/<app>-db.json" --results "$OFW_WORK_DIR/test-results/<app>-ui"
```

It is refused unless the rules are signed off, every rule has a test and every test passes.

## How to reply to the agent

Copy a block, fill it in, paste it into the chat. Keep one line per item; plain words are fine.

**Rules review**

```text
RULES: approve
```

or

```text
RULES: changes
<RULE-ID>: edit: <the statement as you want it>
<RULE-ID>: remove: <why>
<RULE-ID>: question: <what you are unsure about>
NEW: <statement> | stage: <stage> | who: <roles>
```

**UAT**

```text
UAT: pass
```

or

```text
UAT: issues
<checklist no. or screen>: <what you did> | saw: <what happened> | expected: <what should happen> | screenshot: <path, optional>
ACCEPT: <issue you accept for now>
```

**Screenshots for the app's README** (optional): `SCREENSHOTS: <file path> = <checklist no. or name>`.

## What the agent does with your reply

- **Rule edits:** changes the catalogue JSON (`manage_rules.py`), then the database code, the screen
  guidance and the tests for that rule; reruns the tests; regenerates both reports; asks you to review again.
  The agent never signs off for you.
- **UAT issues:** each one becomes a fix (with a test that would have caught it), a rule edit (back to
  Part 1), or a backlog item if you accept it for now; then the tests rerun and you check the fixed items.
- **Both sign-offs done:** the agent records the lessons (retrospective) and asks whether to commit.

## When to sign off again

- The rules changed (the banner turns red): Part 1 again.
- A form or the app changed after UAT, or UAT shows "stale": the tests rerun, then Part 2 again for the
  changed part.
- A release gate can require both: `manage_rules.py check <catalogue> --require-uat --results ...`.
