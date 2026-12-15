# Reports in an app build

Ask in the interview whether the app needs reports. If it does, they go through the same gates as screens: rules
with acceptance criteria, sign-off, database enforcement, tests, UAT.

**State:** the toolchain is proven on the testbed (macOS, 2026-12-14). The app kit (`new_app.py`) does **not** yet
generate reports, menus or report tests, and launching a report from a form has not been tried.

## Questions to settle before building

| Question | Default |
|---|---|
| Which reports? | A register (list), a single-record summary with its history, and a workload summary |
| Who may run each one? | Everyone with access; management figures only for supervisor-type roles |
| What rows may they see? | The same as on screen |
| How is it opened? | From the app's Reports menu, as the signed-in user |

## Security: reuse the app's

- **Identity** is the user's own database account. No shared report account.
- **Rows:** the report selects from the app's views, so VPD and grants apply however it is run.
- **Which reports:** enforce by role **in the database** (a report view filtered by the app's `has_role` function).
  A disabled menu item is presentation only.
- **No password in a URL and no saved login key** for application users. `cgicmd.dat` keys with a stored `userid=`
  let anyone who knows the key run as that account.
- Reports Server security is a second layer; production needs it (full-JRF domain, single sign-on). The testbed runs
  with it off.
- Tests: each report as two tenants or offices, as an allowed role and as a refused role.

## Steps and who owns the how-to

| Step | Where |
|---|---|
| Write the report XML | `converting-oracle-artifacts`: `reports-authoring.md`, the `sample-tabular-report.xml` asset |
| Build, compile, render a PDF | `compiling-and-running-oracle-forms`: `scripts/run_report.sh` |
| Set up `rwservlet`, publish, call by URL, per-user sign-in | `setting-up-oracle-testbed`: `reports-server-setup.md`, `reports-deploy-and-publish.md` |
| Diagnose failures | `converting-oracle-artifacts`: `reports-debugging-playbook.md` |
| Open from a form | `RUN_REPORT_OBJECT`, then `WEB.SHOW_DOCUMENT` of the job (to be proven) |
