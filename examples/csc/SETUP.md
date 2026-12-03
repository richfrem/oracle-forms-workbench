# Setting up the CSC example app

Same platform steps as FEL: follow [the FEL setup guide](../fel/SETUP.md) for the testbed, Ubuntu packages
(Windows 11: everything inside WSL2), the JDK and BC Sans. Only the CSC-specific commands differ.

**Status (2026-12-03):** run on macOS only. Windows: **not verified** for CSC.

| Step | Command | Done when |
|---|---|---|
| 1. Passwords | `python3 plugins/oracle-forms/.apm/skills/setting-up-oracle-testbed/scripts/create_env.py --generate` | `grep -c '^CSC_.*_PASSWORD=.' .env` prints 2 (never print the values) |
| 2. Database | `bash examples/csc/install.sh` | four `== OK` lines, no invalid objects |
| 3. Database tests | `python3 examples/csc/tests/db_tests.py` | `35/35 passed`, no rules without a test |
| 4. Rules report | `manage_rules.py report ...` (README) | 24 rules proven; owner reviews and signs off |
| 5. Forms and beans | `bash examples/csc/forms/build_forms.sh` | `5 compiled, 0 failed`; both jars served; section `[csc]` added |
| 6. Run | `launch_fsal.py csc_search.fmx --config csc` (README) | header, list; a case shows the chevrons |

Notes:

- `--config csc` is required (the jars are only in the `[csc]` section).
- Close FSAL before reinstalling; the uninstall also ends open CSC sessions (an open session blocks
  `DROP USER`, ORA-01940).
- Form parameters go through `otherparams` (`--param otherparams=UI_TRACE=Y`).
