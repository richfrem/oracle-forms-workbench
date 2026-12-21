# JusticeFlow — Reusable Java Components (PJCs)

> **Scope:** All **6** display-only Pluggable Java Components (`VBean` subclasses) packaged as standalone JARs for Oracle Forms 14c FSAL and deployed in `formsweb.cfg` `[justiceflow]` `archive=`.
> **Security invariant:** Zero JDBC, zero network calls, zero shell execution, zero HTML rendering. The database enforces all authorization and supplies only rows the current user is permitted to see.

## Status Summary (All 6 PJCs Deployed)

| Component | Class | JAR | Size (bytes) | Unit / Preview / HTTP 200 | Live FSAL Status |
|---|---|---|---:|---|---|
| `JfAppHeader` | `jf.components.JfAppHeader` | `jf_app_header.jar` | 6,800 | `VERIFIED` (build / preview / HTTP 200) | `VERIFIED (Wave 5 Live FSAL)` |
| `JfSideNav` | `jf.components.JfSideNav` | `jf_side_nav.jar` | 10,746 | `VERIFIED` (build / preview / HTTP 200) | `VERIFIED (Wave 5 Live FSAL)` |
| `JfMetricCards` | `jf.components.JfMetricCards` | `jf_metric_cards.jar` | 8,844 | `VERIFIED` (`JfMetricCardsCheck`: **23/23 PASS**) | `VERIFIED (Wave 5 Live FSAL)` |
| `JfProcessBar` | `jf.components.JfProcessBar` | `jf_process_bar.jar` | 8,962 | `VERIFIED` (build / preview / HTTP 200) | `VERIFIED (Wave 5 Live FSAL)` |
| `JfActivityTimeline` | `jf.components.JfActivityTimeline` | `jf_activity_timeline.jar` | 12,091 | `VERIFIED` (`JfActivityTimelineCheck`: **31/31 PASS**) | `VERIFIED (Wave 5 Live FSAL)` |
| `JfSchedulerCalendar` | `jf.components.JfSchedulerCalendar` | `jf_scheduler_calendar.jar` | 16,684 | `VERIFIED` (`JfSchedulerCalendarCheck`: **15/15 PASS**) | `VERIFIED (Wave 4 Headless Preview — Wave 6 Live FSAL pending)` |

---

## 1. `JfAppHeader` (`jf_app_header.jar`, 6,800 B)
- **Visual design:** `#1F3448` slate-navy banner, Java2D scales-of-justice vector icon, bold white `"JusticeFlow"` title, right-aligned role/region badge.
- **Preview:** `$OFW_WORK_DIR/components/jf_app_header/jf_app_header-preview.png`
- **Status:** `VERIFIED` (build / preview / HTTP 200); live FSAL pending Waves 5–6.

## 2. `JfSideNav` (`jf_side_nav.jar`, 10,746 B)
- **Visual design:** `#25374B` dark slate-navy navigation rail, `#4E7D80` rounded active pill, keyword-matched vector icons, optional blank header mode.
- **Preview:** `$OFW_WORK_DIR/components/jf_side_nav/jf_side_nav-preview.png`
- **Status:** `VERIFIED` (build / preview / HTTP 200); live FSAL pending Waves 5–6.

## 3. `JfMetricCards` (`jf_metric_cards.jar`, 8,844 B)
- **Visual design:** Crisp white rounded KPI cards (`max 6`), click event `CARD_CLICKED`.
- **Unit verification:** `JfMetricCardsCheck` — **23/23 checks PASS**.
- **Preview:** `$OFW_WORK_DIR/components/jf_metric_cards/jf_metric_cards-preview.png`
- **Status:** `VERIFIED` (build / unit / preview / HTTP 200); live FSAL pending Waves 5–6.

## 4. `JfProcessBar` (`jf_process_bar.jar`, 8,962 B)
- **Design tokens (app-copy styled):**
  - `done`: `#4E7E78` (sage-teal)
  - `current`: `#436B9B` (steel-blue)
  - `todo`: `#E5E9EF`
  - `waiting`: `#D97706` (amber, dashed border)
  - `danger`: `#CE3E39`
  - `success`: `#3B6E6C`
  - `unknown`: `#E5E7EB` (dashed border, distinct from `todo`)
- **Properties:** `STAGES`, `STATES`, `SELECTED`, `FONT_SIZE`, `DESCRIPTION`.
- **Event:** `STAGE_CLICKED` (`STAGE`, `STAGE_LABEL`).
- **Preview:** `$OFW_WORK_DIR/components/jf_process_bar/jf_process_bar-preview.png`
- **Live FSAL (Wave 2 Spike):** `STAGE_CLICKED stage=2 msg=OK:OPEN_STAGE`; `JF_N_CROWN_B` renders `unknown` dashed chevrons.
- **Usage reference:** [FORMS-USAGE.md](../components/process_bar/FORMS-USAGE.md) | [component.json](../components/process_bar/component.json)

## 5. `JfActivityTimeline` (`jf_activity_timeline.jar`, 12,091 B)
- **Design:** Unbranded plain-AWT vertical activity timeline, max 50 `|`-delimited `event_id~ts~actor~category~summary` plain-text entries (zero HTML).
- **Properties:** `ITEMS`, `SELECTED_ID`, `TITLE`, `FONT_SIZE`, `DESCRIPTION`.
- **Event:** `TIMELINE_SELECTED` (`EVENT_ID`, `ACTION_CODE`).
- **Unit verification:** `JfActivityTimelineCheck` — **31/31 assertions PASS**.
- **Live FSAL (Wave 2 Spike):** `TIMELINE_SELECTED evt=103 msg=OK:SELECT_EVENT`; `JF_N_CROWN_B` renders empty timeline `"No authorized activity recorded"`.
- **Native fallback:** Read-only multi-record Forms block bound to the same authorized database API view (`JF-UI-003`).
- **Usage reference:** [FORMS-USAGE.md](../components/activity_timeline/FORMS-USAGE.md) | [component.json](../components/activity_timeline/component.json)

## 6. `JfSchedulerCalendar` (`jf_scheduler_calendar.jar`, 16,684 B)
- **Design:** `08:30`–`16:30` day grid with diagonal hatching + `[CONFLICT]`/`[BLOCKED]` tags and dashed `[CANCELLED]` bookings.
- **Events:** `SLOT_SELECTED`, `BOOKING_SELECTED`.
- **Unit verification:** `JfSchedulerCalendarCheck` — **15/15 checks PASS**.
- **Preview:** `$OFW_WORK_DIR/components/jf_scheduler_calendar/jf_scheduler_calendar-preview.png`
- **Status:** `VERIFIED` (build / unit / preview / HTTP 200); live FSAL pending Waves 5–6.

---

## 7. `formsweb.cfg` `[justiceflow]` Archive Reference

All 6 JARs are listed in `archive=` (no secrets or passwords in `formsweb.cfg`):

```ini
[justiceflow]
baseHTML=base.htm
baseHTMLjpi=basejpi.htm
archive=frmall.jar,jf_app_header.jar,jf_side_nav.jar,jf_metric_cards.jar,jf_process_bar.jar,jf_activity_timeline.jar,jf_scheduler_calendar.jar
separateFrame=true
splashScreen=no
width=1280
height=800
```

## 8. Wave 6 Component Changes (WO-6K)

Status: **unverified** in live FSAL for Wave 6. Source-level facts only.

- **`JfSideNav`** (`components/side_nav/component.json`): the entry list now accepts up to 64 `|`-separated labels; the list scrolls past the visible height. Form usage example is in `components/side_nav/FORMS-USAGE.md`.
- **`JfSchedulerCalendar`** (`components/scheduler_calendar`, `component.json`, `FORMS-USAGE.md`, `src/`, `test/`): the Wave 5 pending item. A lane fix was made in Wave 6; the fix is not independently verified here. Click and keyboard scenarios are not confirmed.
- No jar size or byte counts are restated here; rebuild output is not re-read in this pass.
