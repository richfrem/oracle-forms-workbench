# JfActivityTimeline — Oracle Forms Usage

Reusable, unbranded plain-AWT vertical activity timeline Java bean (`jf.components.JfActivityTimeline`) packaged in `jf_activity_timeline.jar`.

Display only: the database enforces authorization and supplies only rows the current user is permitted to see. The bean performs no JDBC, network, shell, or HTML rendering.

## 1. Bean Area XML

```xml
<Item Name="ACTIVITY_TIMELINE"
      ItemType="Bean Area"
      ImplementationClass="jf.components.JfActivityTimeline"
      CanvasName="CV_MAIN"
      XPosition="24"
      YPosition="180"
      Width="520"
      Height="260"
      Enabled="true"
      Visible="true" />
```

## 2. Setting Properties from PL/SQL

Set properties in `WHEN-NEW-FORM-INSTANCE` or after a query/navigation refresh. Every property is a string.

```plsql
-- Optional header title and base font size (points)
SET_CUSTOM_PROPERTY('CTRL.ACTIVITY_TIMELINE', 1, 'TITLE', 'Authorized Activity');
SET_CUSTOM_PROPERTY('CTRL.ACTIVITY_TIMELINE', 1, 'FONT_SIZE', '12');

-- Load up to 50 entries: event_id~timestamp~actor~category~summary separated by |
SET_CUSTOM_PROPERTY(
  'CTRL.ACTIVITY_TIMELINE',
  1,
  'ITEMS',
  'EVT-1~2026-12-20 09:15~j.smith~INTAKE~File opened|' ||
  'EVT-2~2026-12-20 11:40~m.patel~REVIEW~Disclosure verified'
);

-- Highlight an entry
SET_CUSTOM_PROPERTY('CTRL.ACTIVITY_TIMELINE', 1, 'SELECTED_ID', 'EVT-2');

-- Clear on session/record switch (shows "No authorized activity recorded")
SET_CUSTOM_PROPERTY('CTRL.ACTIVITY_TIMELINE', 1, 'ITEMS', '');
```

Read accessible state for automated tests:

```plsql
v_desc := GET_CUSTOM_PROPERTY('CTRL.ACTIVITY_TIMELINE', 1, 'DESCRIPTION');
```

## 3. Handling Click Events (`WHEN-CUSTOM-ITEM-EVENT`)

```plsql
DECLARE
  v_event  VARCHAR2(64)  := :SYSTEM.CUSTOM_ITEM_EVENT;
  v_params PARAMLIST     := GET_PARAMETER_LIST(:SYSTEM.CUSTOM_ITEM_EVENT_PARAMETERS);
  v_id     VARCHAR2(128);
  v_action VARCHAR2(128);
  v_type   NUMBER;
BEGIN
  IF v_event = 'TIMELINE_SELECTED' THEN
    GET_PARAMETER_ATTR(v_params, 'EVENT_ID', v_type, v_id);
    GET_PARAMETER_ATTR(v_params, 'ACTION_CODE', v_type, v_action);
    -- Re-validate authorization in the database before fetching detail
    NULL;
  END IF;
END;
```

## 4. `formsweb.cfg` Deployment

Deploy via `deploy_component.py`:

```bash
python3 plugins/oracle-forms/.apm/skills/building-forms-java-components/scripts/deploy_component.py \
  examples/justiceflow/components/activity_timeline --config justiceflow
```

This copies `jf_activity_timeline.jar` to `$OFW_ORACLE_HOME/forms/java/` and adds it to `archive=` under `[justiceflow]`.

## 5. Native Fallback Guidance

If a target screen or client cannot host the Bean Area, replace it with a read-only multi-record Forms block over an authorized database API view showing `TIMESTAMP`, `ACTOR`, `CATEGORY`, and `SUMMARY` with a single-click `WHEN-NEW-RECORD-INSTANCE` or detail button calling the same database procedure. Both paths display only database-authorized rows and never cache unauthorized history on the client.
