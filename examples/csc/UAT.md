# CSC: user acceptance checklist

For the owner. How to launch, sign off and reply:
`plugins/oracle-forms/.apm/skills/testing-oracle-forms-apps/references/owner-signoff-and-uat-guide.md`.

Launch with the logon dialog (user name below, password `CSC_TEST_PASSWORD` from `.env`, database as in
your `.env`; close FSAL before switching user):

```bash
! set -a; source .env; set +a; python3 plugins/oracle-forms/.apm/skills/compiling-and-running-oracle-forms/scripts/launch_fsal.py csc_search.fmx --config csc --interactive --width 1400 --height 900
```

Start from fresh seed data: ask the agent to run `examples/csc/install.sh` first (the automated tests close
case 1005). Cases: 1001 Draft, 1002 Triage, 1003 Assigned, 1004 In progress (Officer A), 1005 Review,
1006 Closed, 1007 returned to Officer B, 1008 Review resolved by Dana Dual; 2001 is in the Cedar office.

The checklist itself is generated from the rules' acceptance criteria (the same ones approved with the
rules): [UAT-CHECKLIST.md](UAT-CHECKLIST.md). Regenerate it after any rule change:
`manage_rules.py checklist examples/csc/rules/csc-rules.json --out examples/csc/UAT-CHECKLIST.md`.
The agent asks about one criterion at a time and records each result in the catalogue.

Optional screenshots for the README (save them, then reply `SCREENSHOTS: <path> = <name>`):
01 case list, 02 new case (Capture), 03 Triage as coordinator, 04 Resolve as officer, 05 Review as supervisor.
