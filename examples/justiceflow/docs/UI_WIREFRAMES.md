# JusticeFlow — UI Workspaces & Reusable Component Contracts

> **Status:** Wave 4J Design Baseline (owner-approved mockup palette). Targets real Oracle Forms 14c FSAL with native canvases, menus, and 6 display-only PJCs.
> **Locked Palette:** `#1F3448` top header | `#25374B` dark left rail (`#4E7D80` active pill) | `#F4F7FA` surface | `#4E7E78` sage-teal (`done`) / `#436B9B` steel-blue (`current`) chevrons | crisp white rounded KPI cards | underline section tabs over stacked canvases | `#3B6E6C` teal primary CTA.
> **Native-First Rule:** Verify what can be achieved with native Forms controls (frames/boxes, highlighted current row, inline metadata, clean status strip, stacked canvases) **before** adding any new Java component.

## 0. Bounded Screenshot-Driven Visual Refinement Loop (Waves 5–6)

Cap iterations at **2–3 passes** per screen:

```mermaid
flowchart LR
  G["Generate Forms XML"] --> C["Compile & Launch (FSAL)"]
  C --> S["Capture Headless Screenshot"]
  S --> R["Review Visual Quality"]
  R --> A["Adjust Layout / Tokens"]
  A --> G
  R --> D["Approve Screen"]
```

### Wave 5 Build & 3-Pass Visual Refinement Summary (`VERIFIED (Wave 5 Live FSAL)`)

- **Compiled artifacts:** `jf_common.plx`, `jf_menu.mmx`, and 7 zero-database-block workspace forms (`jf_home.fmx`, `jf_queue.fmx`, `jf_case.fmx`, `jf_police_report.fmx`, `jf_intake.fmx`, `jf_assessment.fmx`, `jf_review.fmx`).
- **Gates:** `lint_forms.py` (`LINT OK  8 file(s), 0 finding(s)`), `validate_forms_xml.py` (`8 passed, 0 failed`), `frmcmp_batch` (`9 compiled, 0 skipped, 0 failed (of 9)`, `ROLES=0`, `OBJECTS=52376`).
- **Live FSAL (`test_wave5_fsal.py`, task-511):** `7/7 Wave 5 FSAL checks passed, zero secret leaks`, `0 FRM-40105` errors.
- **Key visual fixes applied across 3 passes** (see [ISSUE_LOG.md](ISSUE_LOG.md) `ISS-019`..`ISS-027`): explicit `ForegroundColor` on solid `Rectangle` graphics, XML `0-100` vs runtime `0-255` `rRgGbB`, `GO_BLOCK(...)` before `try_item_colors()`, `ID_NULL(FIND_ITEM(...))` guards in `jf_common`, ASCII button labels without bare `&`, `JfMetricCards` pipe-formatting in `jf_case.fmx`, and `Bevel="Lowered"` on `jf_review.fmx` `SNAPSHOT_HASH`.
- **Desktop review:** Live desktop `jf_case.fmx` FSAL window launched (`--config justiceflow --width 1420 --height 760 --param otherparams=UI_TRACE=Y`) as `JF_N_CROWN_A` (pending owner visual review).

## 1. Viewport Sizing & Accessibility Baseline

- **Primary layout:** `1440 x 900` (desktop FSAL window).
- **Compact layout:** `1280 x 800` (zero clipping; horizontal scroll avoided on primary queues).
- **High-DPI check:** Verified in live FSAL run (fonts sized in hundredths of a point via `SET_ITEM_PROPERTY(..., FONT_SIZE, n)` where `1000` = 10 pt).
- **Accessibility:** Keyboard-accessible global menu (`JF_MENU`), clear tab order, text labels on every status/icon, dashed border + text for `waiting`/`unknown` states (never color alone), and dirty-state Save/Discard/Cancel prompt (`JF-UI-004`).

## 2. Common Shell Structure

```text
+------------------------------------------------------------------------------+
| JusticeFlow  |  Role: Crown Counsel (NORTH)  |  [Search ID...]  |  Sign Out  |
+------------------------------------------------------------------------------+
| Home | Work Queue | Cases | Calendar | Reports | Admin (as permitted)        |
+------------------------------------------------------------------------------+
| Contextual Case / Matter Header: Ref | Sensitivity Badge | Owner | Next Act  |
| [ProcessBar Chevron — OWNED DOMAIN ONLY (derived, non-clickable status)]     |
+--------------------+-------------------------------------+-------------------+
| Left Section Nav   | Main Workspace Canvas               | Right Panel       |
| (native or list)   | (stacked canvases / control blocks) | (ActivityTimeline |
| - Overview         |                                     |  PJC + Tasks)     |
| - Parties          |                                     |                   |
| - Documents        |                                     |                   |
| - Decisions/Items  |                                     |                   |
+--------------------+-------------------------------------+-------------------+
| Status bar: Committed / Unsaved / Error code (e.g. JF-CWN-003) | TZ: PST/PDT |
+------------------------------------------------------------------------------+
```

---

## 3. Contextual Workspaces

### 3.1 Police Workspace (`JF_POLICE_REPORT` + `JF_QUEUE`)
- **Nav:** My investigations | Reports to Crown | Returned reports | Information requests | Documents | Released acknowledgements.
- **Queue columns:** Police Ref | RCC Ver | Investigation Status | Submission Status | Updated | Request Due | Assignee.
- **Inspector:** Separate `ProcessBar` chevron for `police_investigation` and status badge for `rcc_submission` revision history. Crown milestones appear **only** as released notices.

### 3.2 Crown Workspace (`JF_INTAKE`, `JF_ASSESSMENT`, `JF_REVIEW`)
- **Nav:** Intake | My assessments | Requests awaiting response | Supervisor review | Active prosecutions | Release history | Reports.
- **Queue columns:** RCC Ref | Assessment State | Version | Allegations Pending | Due Date (5-bus-day SLA) | Owner | Restriction Marker.
- **Workspace:** **Separate** chevrons for `crown_assessment` and `crown_prosecution`; per-allegation decision table (mandatory reason code + text + approval provenance); side-by-side version comparison in `JF_REVIEW`; synthetic charging instrument confirmation before release.

### 3.3 Court Administration Workspace (`JF_REGISTRY`, `JF_CALENDAR`, `JF_HEARING`, `JF_RECORDS`)
- **Nav:** Registry inbox | Court files | Scheduling | Hearings | Daily docket | Dispositions | Records.
- **Court file header:** Registry/administrative status, filing/reference version, individual charge states (`FILED` / `ACTIVE` / `DISPOSITION_RECORDED`).
- **Calendar:** Day/week venue lanes, explicit display time zone, conflict indicators (presentation only), click selects slot for native validated form. Zero Crown draft assessments or police narratives appear in calendar/docket.

### 3.4 Shared Case Journey Widget (Authorized Projection Only)
```text
Shared Case Journey (Derived — Released Milestones Only)
---------------------------------------------------------
[Police]   RCC v2 Acknowledged      (released notice)
[Crown]    Referral v1 Released     (released notice)
[Court]    Unknown / Not Authorized (dashed border — distinct from Not Started)
---------------------------------------------------------
Last sync: 2026-12-20 14:30 PST  |  Next authorized task: Review info response
```
- Unknown / no access renders with a **dashed non-color border** and explicit `"Unknown / Not Authorized"` text so users never confuse denial with `"Not Started"` (`JF-XCTX-008`).

---

## 4. Reusable Java Component (PJC) Contracts

All PJCs are **display-only**, generic (unbranded), compiled with `--release 17` against `frmall.jar`, deployed under `/forms/java/` + `archive=` in `formsweb.cfg`, with **zero** JDBC/credentials/network I/O.

### 4.1 `ProcessBar` (Reused Generic Chevron)
- **States:** `complete`, `current`, `pending`, `exception`, **`waiting`** (dashed border), **`unknown`** (dashed border, distinct from `not started` / `pending`).
- **Properties:** `PHASES` (bounded delimited list: `key|label|state|tooltip`), `SELECTED` (underlines active section).
- **Behavior:** Clicking a chevron switches stacked canvas section only; **never** mutates domain status.

### 4.2 `ActivityTimeline` (New Generic PJC)
- **Properties:** `EVENTS` (bounded JSON/delimited list: `event_id|timestamp_display|category|label|safe_actor`).
- **Features:** Scrollable chronological list, keyboard focus traversal, empty state message, truncation with accessible tooltip, full clear on logout/session change.
- **Safety:** Upstream SQL projects authorized redacted metadata only; no HTML rendering.

### 4.3 `SchedulerCalendar` (New Generic PJC + Native Fallback)
- **Properties:** `TIME_ZONE`, `DATE_RANGE`, `LANES` (room/resource IDs & labels), `BOOKINGS` (bounded list: `booking_id|lane_id|start_iso|end_iso|label|status`).
- **Features:** Day/week grid, visual half-open interval blocks `[start, end)`, overlap indicator (presentation only), keyboard-accessible slot/booking selection.
- **Native Fallback:** Equivalent native multi-record Forms list slot selector usable whenever Java PJC rendering is unavailable or for keyboard-only workflows (`JF-UI-003`).

### 4.4 Allowlisted Java -> Forms Events (`WHEN-CUSTOM-ITEM-EVENT`)

| Event Name | Payload Shape | Server Validation |
|---|---|---|
| `PHASE_SELECTED` | `phase_key` (allowlisted enum) | Verify user may view section; never changes DB status |
| `TIMELINE_EVENT_SELECTED` | `event_id` (numeric ID) | Re-query event via `JF_AUDIT_QUERY_API` / `JF_QUEUE_API` with caller scope |
| `CALENDAR_SLOT_SELECTED` | `lane_id|start_utc|end_utc` | Pre-fill native scheduling form; actual reserve validates under lock in `JF_SCHEDULE_API` |
| `CALENDAR_BOOKING_SELECTED` | `booking_id` (numeric ID) | Re-query booking via `JF_SCHEDULE_API` with caller venue scope |

Any unknown event name, malformed payload, oversized string, or unauthorized ID fails closed with `JF-SEC-013` and logs a safe denial event.

## 5. Wave 6 Forms, Navigation and Layout (WO-6K)

Status: **unverified** for Wave 6 live FSAL runs. Only the sources and the generator listing are checked here.

- **Generator:** `forms/generate_wave6_forms.py` lists 12 Wave 6 modules: `w6_registry`, `w6_calendar`, `w6_hearing`, `w6_documents`, `w6_records`, `w6_access_admin`, `w6_audit`, `w6_reports`, `w6_police`, `w6_intake`, `w6_assessment`, `w6_review`. Form names (`jf_registry` and so on) are inferred from module names; the 17-form total is not confirmed against a build.
- **Side nav:** `components/side_nav/component.json` allows up to 64 entries separated by `|`; entries scroll past the visible height.
- **Scheduler calendar:** lane fix applied in `components/scheduler_calendar` (detail of the fix unverified here).
- **Layout finalizer:** `forms/w6_finalize.py`. Lint: `tests/lint_layout.py`.
- **Status and history:** `docs/F3_STATUS.md` (forms builder rework, Wave 6 layout and casework).
