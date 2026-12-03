# The Forms side: Bean Area, properties and events

`new_component.py` writes these snippets for each component into `FORMS-USAGE.md`.

## Bean Area item (Forms XML)

```xml
<Item Name="PROCESS_BAR" ItemType="Bean Area" ImplementationClass="fel.components.ProcessBar"
      CanvasName="CV" XPosition="600" YPosition="62" Width="776" Height="40" KeyboardNavigable="false"
      Hint="Where this request is: Draft, Submitted, then the decision"/>
```

- Put it in a **control block** (non-database, one record). `ImplementationClass` is the full class name.
- Leave room: a Bean Area draws over anything under it. FEL narrowed the page title (`header_block(form, title_width=560)`).
- Validates against the 14c schema (`ItemType="Bean Area"`, attribute `ImplementationClass`); converts with XML2Forms and compiles with `frmcmp_batch` like any item.

## Setting properties

```sql
SET_CUSTOM_PROPERTY('CTL.PROCESS_BAR', 1, 'STAGES', 'Draft|Submitted|Decision');
SET_CUSTOM_PROPERTY('CTL.PROCESS_BAR', 1, 'STATES', 'done|current|todo');
SET_CUSTOM_PROPERTY('CTL.PROCESS_BAR', 1, 'SELECTED', '2');   -- optional: the stage whose section is shown
```

- Call it from where the state changes (FEL: `SHOW_STAGES`, called by `SET_MODE` after every query, save, submit and decision).
- Not in PRE-FORM: the client has not created the bean yet.
- Trace what you set in test mode (`fel_common.trace('STAGES ...')`) so tests can check it without pixels.

## Receiving events

```sql
-- WHEN-CUSTOM-ITEM-EVENT on CTL.PROCESS_BAR
DECLARE
  v_params ParamList := GET_PARAMETER_LIST(:SYSTEM.CUSTOM_ITEM_EVENT_PARAMETERS);
  v_type   NUMBER;
  v_stage  VARCHAR2(10);
BEGIN
  IF :SYSTEM.CUSTOM_ITEM_EVENT = 'STAGE_CLICKED' THEN
    GET_PARAMETER_ATTR(v_params, 'STAGE', v_type, v_stage);
    fel_common.show_info('...explain stage ' || v_stage || '...');
  END IF;
END;
```

## Rules stay in the database

The FEL bar only mirrors `FEL_REQUEST.STATUS`; `FEL_API` decides every transition (submit needs a line,
`ORA-20008`; a supervisor cannot decide their own request, `ORA-20009`). The bar never enables an action.

## The chevrons as navigation (stage sections)

Verified on the CSC example app (2026-12-03, macOS FSAL). Each stage has a stacked canvas over one shared
area; `WHEN-CUSTOM-ITEM-EVENT` on `STAGE_CLICKED` calls one `show_section(n)` program unit, which:

1. refuses stages the record has not reached (message, no change);
2. moves the cursor to an item on the content canvas first (a stacked canvas that holds the cursor cannot
   be hidden), then `HIDE_VIEW` the others and `SHOW_VIEW` the one asked for;
3. sets `SELECTED` so the bar underlines the section shown, separate from the record's current stage;
4. focuses the first editable item when it is the user's step. The click never changes the status: the
   section's buttons call the database API.

A Go to menu with one item per stage gives the same navigation from the keyboard (the bean is not keyboard
navigable). Source: `examples/csc/forms/generate_csc_forms.py` (`SHOW_SECTION`).
