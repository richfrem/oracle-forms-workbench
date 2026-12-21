# JusticeFlow — Reporting & Testing Strategy

> **Scope:** Documents the 6 planned operational reports, the verified Wave 2 job-claim PDF proof, the `WE8ISO8859P1` ASCII punctuation rule, the test ladder, and the invisible host-Xvfb + container-FSAL test technique.

## 1. Six Planned Reports (`JF-RPT-001`)

| # | Report Name | Audience | Scope Model | Status |
|---:|---|---|---|---|
| 1 | RCC Submission Summary | Police / Intake | Unit/region scoped | `PROPOSED` |
| 2 | Crown Assessment Queue & SLA Aging | Crown / Supervisor | Assigned / regional P2 metadata | `PROPOSED` |
| 3 | Approved Charging Release Summary | Crown / Registry | Approved allegations only (no declined) | `PROPOSED` |
| 4 | Court Hearing Schedule & Room Utilization | Scheduler / Registry | Assigned venue | `PROPOSED` |
| 5 | Case Disposition & Closure Eligibility | Court / Records | Venue / records scope (dry-run only) | `PROPOSED` |
| 6 | Redacted Access & Business Audit Extract | Auditor | Scoped redacted metadata only | `PROPOSED` |

## 2. Verified Wave 2 Job-Claim PDF Proof (`VERIFIED (Wave 2 Spike)`)

- **Command:** `python3 examples/justiceflow/spike/reports/run_spike_report.py` -> exit `0`
- **Artifact:** `jf_spike_report.pdf` (**1542 bytes**, `sha256=d00f6191c9761a2d...`)
- **Engine:** Native Oracle Reports `rwconverter` + `rwrun` using `umask 077` (`0600`) cmdfiles deleted via `rm -f` + `trap EXIT` (zero credentials left on disk).
- **Isolation flow:** `CREATE_JOB -> CLAIM_JOB -> GET_CLAIMED_ROWS -> COMPLETE_JOB -> GET_OUTPUT_META` with single-use `SYS_GUID()` + `STANDARD_HASH(..., 'SHA256')` token and trusted `jf_rpt_ctx` (`ACCESSIBLE BY (PACKAGE jf_api.jf_report_api)`).
- **Verified assertions:**
  - `pdftotext` confirms `JF-SPIKE-N1` present and `JF-SPIKE-C1` absent.
  - Token reuse returns `0` rows.
  - `JF_N_CROWN_A` `GET_OUTPUT_META` returns `COMPLETED`, `row_count=1`.
  - `JF_C_CROWN_A` denied with uniform `ORA-20100`.

## 3. Character Set & Punctuation Rule (`WE8ISO8859P1`)

The Forms/Reports runtime renders under `WE8ISO8859P1`. UTF-8 em-dashes (`—`) render as `¿` in Reports PDFs and `?` in Forms headers. **Always use ASCII `-` or `--` in report titles, labels, and Forms prompts.**

## 4. Test Ladder

| Layer | Suite | Verified Result |
|---|---|---|
| Wave 3 DB Foundation | `examples/justiceflow/tests/test_wave3_foundation.py` | **18/18 PASS** |
| Wave 4 DB API & Rules | `examples/justiceflow/tests/db_tests.py` (`$OFW_WORK_DIR/justiceflow/test-results/jf-db.json`) | **31/31 PASS** |
| Wave 4 Policy Oracle (`AO-001`..`044` + `JF-SEC-016`) | `examples/justiceflow/tests/policy_oracle_tests.py` (`$OFW_WORK_DIR/justiceflow/test-results/jf-oracle.json`) | **45/45 PASS** (deliberate mutation detected & restored) |
| Wave 4 Concurrency & Races | `examples/justiceflow/tests/concurrency_tests.py` (`$OFW_WORK_DIR/justiceflow/test-results/jf-concurrency.json`) | **4/4 PASS** (10/10 scheduler races, stale `ORA-20135`, 2.15s revoke lock wait `ORA-20100`, idempotency `outbox_events=1`) |
| **Total Wave 3 + 4 DB Suites** | All 4 independent suites | **98/98 PASS, 0 FAIL** |
| PJC Unit Verification | `JfMetricCardsCheck` / `JfActivityTimelineCheck` / `JfSchedulerCalendarCheck` | **23/23**, **31/31**, **15/15 PASS** |
| Wave 2 Spike Forms Compile | `examples/justiceflow/spike/forms/build_spike_forms.sh` | Exit `0`, 0 lint findings, 14c XSD `PASS`, `2 compiled, 0 skipped, 0 failed` |
| Wave 2 Spike Oracle Reports PDF | `examples/justiceflow/spike/reports/run_spike_report.py` | Exit `0`, `jf_spike_report.pdf` (1542 B) |
| Wave 2 Spike Live Headless FSAL | `examples/justiceflow/spike/test_spike_fsal.py` | **Pass 1 & Pass 2 exit `0`**, zero password leaks |
| Wave 5 Forms XML Lint / XSD / Compile | `examples/justiceflow/forms/build_forms.sh` | `LINT OK  8 file(s), 0 finding(s)`, XSD `8 passed, 0 failed`, `frmcmp_batch`: `9 compiled, 0 skipped, 0 failed (of 9)` |
| Wave 5 Live Headless FSAL | `examples/justiceflow/tests/test_wave5_fsal.py` (task-511) | **7/7 PASS, zero secret leaks, 0 `FRM-40105`** |

### Wave 5 Live Headless FSAL Screenshots (`$OFW_WORK_DIR/justiceflow/screenshots/wave5/`)

- `01_crown_a_home.png` (`JF_N_CROWN_A`, `jf_home.fmx`, `1440x900`, `DASHBOARD_LOAD q=16 cnt=7`, 82,096 B)
- `02_crown_a_case.png` (`JF_N_CROWN_A`, `jf_case.fmx`, `1440x900`, `WORKSPACE_OK corr=JF-DEMO-020 ctx=CROWN`, `CASE_SECTION sec=1`, 74,806 B)
- `03_crown_a_case_1280.png` (`JF_N_CROWN_A`, `jf_case.fmx`, `1280x800`, horizontal scrollbar visible on `1440`-wide canvas, zero vertical clipping, 57,993 B)
- `04_pol_a_police.png` (`JF_N_POL_A`, `jf_police_report.fmx`, `1440x900`, 78,753 B)
- `05_intake_queue.png` (`JF_N_INTAKE`, `jf_intake.fmx`, `1440x900`, 65,577 B)
- `06_crown_sup_review.png` (`JF_N_CROWN_SUP`, `jf_review.fmx`, `1440x900`, clean status bar, framed `Snapshot Hash (SHA-256)`, 75,701 B)
- `07_coast_crown_home.png` (`JF_C_CROWN_A`, `jf_home.fmx`, `1440x900`, `DASHBOARD_LOAD q=1 cnt=1`, 69,115 B)

### Regenerated HTML Rules Report

- **Path:** `/Users/richardfremmerlid/oracle_home_14c/ofw-work/justiceflow/reports/justiceflow-rules.html`
- **Inputs:** `jf-db.json`, `jf-oracle.json`, `jf-concurrency.json`, `jf-wave5-ui.json`
- **Summary:** `54 rules, 51 proven, 0 failing, 3 untested; sign-off: signed`
- **Remaining 3 untested rules:** `JF-UI-004`, `JF-OPS-001`, `JF-OPS-002` (note: `JF-UI-003` is **PARTIAL in Wave 5** — `JfSchedulerCalendar` + native fallback + click/keyboard scenario tests remain for Wave 6).

## 5. Invisible Host-Xvfb + Container-FSAL Technique

Because `forms-ui-runner` hits a Podman overlayfs `input/output error` on this host and visible macOS runs take over the desktop, Wave 2 runs FSAL headlessly via:
- Host `/opt/X11/bin/Xvfb :99` (using `/opt/X11/bin/xauth` — not on default `PATH`)
- Container JDK 17 `frmsal.jar` (Oracle Linux 8 slim `oracle-forms-14c` lacks `python3`, so the FSAL URL is built on the host)
- Captures screenshots under `$OFW_WORK_DIR/justiceflow/spike/screenshots/` (`01_n_crown_a_initial.png`, `02_n_crown_a_after_events.png`, `03_c_crown_a_initial.png`, `04_n_crown_b_unassigned.png`).
