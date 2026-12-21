# JfSchedulerCalendar — Oracle Forms Usage

Reusable, unbranded plain-AWT day/week scheduler grid Java bean (`jf.components.JfSchedulerCalendar`) packaged in `jf_scheduler_calendar.jar`.

Display only: the database enforces all authorization, conflict, and booking rules and supplies only permitted lanes and bookings. The bean performs no JDBC, network, shell, or HTML rendering.

## 1. Bean Area XML

```xml
<Item Name="SCHEDULER_CALENDAR"
      ItemType="Bean Area"
      ImplementationClass="jf.components.JfSchedulerCalendar"
      CanvasName="CV_SCHEDULE"
      XPosition="24"
      YPosition="90"
      Width="960"
      Height="420"
      Enabled="true"
      Visible="true" />
```

## 2. Setting Properties from PL/SQL

Set properties in `WHEN-NEW-FORM-INSTANCE` or after a query/navigation refresh. Every property is a string.

```plsql
SET_CUSTOM_PROPERTY('CTRL.SCHEDULER_CALENDAR', 1, 'TITLE', 'Courtroom Schedule');
SET_CUSTOM_PROPERTY('CTRL.SCHEDULER_CALENDAR', 1, 'DATE_RANGE', 'Mon 2026-12-21');
SET_CUSTOM_PROPERTY('CTRL.SCHEDULER_CALENDAR', 1, 'TIMEZONE', 'PST');
SET_CUSTOM_PROPERTY('CTRL.SCHEDULER_CALENDAR', 1, 'FONT_SIZE', '12');

-- Lanes separated by |
SET_CUSTOM_PROPERTY('CTRL.SCHEDULER_CALENDAR', 1, 'LANES', 'Room 101|Room 102|Room 204|Virtual A');

-- Up to 100 bookings: booking_id~lane_idx~start_min~end_min~status~label separated by |
-- start_min / end_min are minutes since midnight (08:30 = 510, 16:30 = 990)
SET_CUSTOM_PROPERTY(
  'CTRL.SCHEDULER_CALENDAR',
  1,
  'BOOKINGS',
  'BK-101~0~540~630~confirmed~File 2026-00412 First Appearance|' ||
  'BK-103~1~570~660~conflict~File 2026-00420 Double-booked|' ||
  'BK-104~2~600~720~blocked~Maintenance Block'
);

-- Highlight a selected booking
SET_CUSTOM_PROPERTY('CTRL.SCHEDULER_CALENDAR', 1, 'SELECTED_ID', 'BK-101');

-- Clear on session/record switch
SET_CUSTOM_PROPERTY('CTRL.SCHEDULER_CALENDAR', 1, 'BOOKINGS', '');
```

Read accessible state for automated tests or assistive technology:

```plsql
v_desc := GET_CUSTOM_PROPERTY('CTRL.SCHEDULER_CALENDAR', 1, 'DESCRIPTION');
```

## 3. Handling Click Events (`WHEN-CUSTOM-ITEM-EVENT`)

```plsql
DECLARE
  v_event   VARCHAR2(64)  := :SYSTEM.CUSTOM_ITEM_EVENT;
  v_params  PARAMLIST     := GET_PARAMETER_LIST(:SYSTEM.CUSTOM_ITEM_EVENT_PARAMETERS);
  v_id      VARCHAR2(128);
  v_lane    VARCHAR2(128);
  v_start   VARCHAR2(32);
  v_end     VARCHAR2(32);
  v_action  VARCHAR2(64);
  v_type    NUMBER;
BEGIN
  IF v_event = 'BOOKING_SELECTED' THEN
    GET_PARAMETER_ATTR(v_params, 'BOOKING_ID', v_type, v_id);
    GET_PARAMETER_ATTR(v_params, 'ACTION_CODE', v_type, v_action);
    -- Re-validate authorization in the database before fetching booking details
    NULL;
  ELSIF v_event = 'SLOT_SELECTED' THEN
    GET_PARAMETER_ATTR(v_params, 'LANE', v_type, v_lane);
    GET_PARAMETER_ATTR(v_params, 'START_MIN', v_type, v_start);
    GET_PARAMETER_ATTR(v_params, 'END_MIN', v_type, v_end);
    GET_PARAMETER_ATTR(v_params, 'ACTION_CODE', v_type, v_action);
    -- Open booking creation / request flow; database validates slot conflicts
    NULL;
  END IF;
END;
```

## 4. `formsweb.cfg` Deployment & Allowlist Note

Deploy via `deploy_component.py`:

```bash
python3 plugins/oracle-forms/.apm/skills/building-forms-java-components/scripts/deploy_component.py \
  examples/justiceflow/components/scheduler_calendar --config justiceflow
```

This copies `jf_scheduler_calendar.jar` to `$OFW_ORACLE_HOME/forms/java/` and adds it to `archive=` under `[justiceflow]`. Never add untrusted or unapproved jars to `archive=`; keep the jar list strictly allowlisted per application section. On the database side, every `BOOKING_ID`, `LANE`, `START_MIN`, and `END_MIN` received from `WHEN-CUSTOM-ITEM-EVENT` must be treated as untrusted client input and validated against server-side permissions and scheduling constraints.

## 5. Native Fallback Tabular Slot-Selector List Guidance

If a target client, accessibility mode, or screen cannot host the Bean Area, provide a native Forms tabular slot-selector list:

- A read-only multi-record block queried from an authorized database view with columns: `LANE_NAME`, `START_TIME` (HH24:MI), `END_TIME` (HH24:MI), `STATUS_CODE` (`OPEN`, `CONFIRMED`, `ADJOURNED`, `BLOCKED`, `CONFLICT`, `CANCELLED`), and `BOOKING_LABEL`.
- A keyboard-navigable `Select Slot` / `Open Booking` button firing the same PL/SQL database API procedure as `SLOT_SELECTED` / `BOOKING_SELECTED`.
- Non-color status indicators in the tabular list (explicit text tags such as `[CONFLICT]` and `[BLOCKED]`) matching the visual grid.
