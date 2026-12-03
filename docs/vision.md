# Vision: agent skills for building and modernizing Oracle Forms 14c apps

Revised 2026-12-03. The earlier vision (a native Rust workbench replacing Forms Builder) is closed; its history
is in [plans/done/](plans/done/README.md) and [plans/cancelled/](plans/cancelled/README.md).

## Purpose

Let a developer, working with a coding agent, build, test, document and modernize Oracle Forms 14c
applications **with Oracle's own toolchain**, without opening Forms Builder, and with every business rule
visibly tied to how it is enforced and to the tests that prove it.

## What that means

1. **Source as text in Git.** Forms, menus, object libraries and PL/SQL libraries live as XML and `.pld`;
   SQL as rerunnable files. Oracle's tools convert them to binaries and compile them (`Forms2XML`,
   `XML2Forms`, `frmcmp_batch`), in a local container testbed.
2. **Skills, not a new IDE.** The `oracle-forms` plugin's skills carry the method: set up the testbed, connect
   to databases, build database objects, convert, compile and run forms, build Java beans for the look, and
   test running apps. Each lesson from real builds goes back into them.
3. **Rules first, owner in the loop.** Rules are written as a catalogue before tables; the database enforces
   them with the rule ID in every refusal; the owner reviews and signs off before anything is built, and
   accepts the result (UAT) after the automated tests pass.
4. **Three test layers.** Database tests prove rules and roles; form tests prove each role's screen guidance;
   the owner's own use proves fitness. Reports in HTML, searchable, line them up per rule.
5. **A modern, task-focused look.** BC design-system theme, a Java-bean header, and chevron sections that show
   only what fits the record's status and the user's role, instead of many tabs.
6. **Repeatable.** An interactive interview turns an idea, a change, or an existing app into an app spec and
   a rules catalogue; a graph plan runs the skills in a known order with owner gates (plan 21).

## Proof so far

- FEL (equipment loans): built with the skills in about 3 hours; database, forms, menu, beans, host and
  container tests.
- CSC (civic service cases): about 1 hour; 24 rules, 35 database tests, 8 form scenarios, chevron sections
  instead of tabs, rules and test reports with owner sign-off.

## Where it goes next

[plans/ROADMAP.md](plans/ROADMAP.md): finish and prove both apps, then make the process repeatable (plan 21),
then modernize a legacy tabbed form with it, then a third app in minutes of owner time.

## Boundaries

- Oracle's runtime is the only runtime: `.fmx` comes from `frmcmp_batch`; forms run in FSAL or the browser on
  WebLogic.
- Everything is generic and synthetic: no external project names, accounts or data in this repository.
- Passwords only in the git-ignored `.env`.
