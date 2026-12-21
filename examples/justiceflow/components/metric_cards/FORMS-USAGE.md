# JfMetricCards

Reusable Oracle Forms Java bean (`jf.components.JfMetricCards`) rendering up to 6 plain-text KPI/metric cards in a horizontal row.

## Deployment

- Jar: `jf_metric_cards.jar` (placed in `<Oracle Home>/forms/java/`).
- `formsweb.cfg` `[<section>]`: include `jf_metric_cards.jar` in `archive=`.

## Bean Area XML

```xml
<Item Name="METRIC_CARDS"
      ItemType="Bean Area"
      ImplementationClass="jf.components.JfMetricCards"
      Width="900"
      Height="100"/>
```

## PL/SQL Usage

```plsql
-- Properties (all strings, plain text only, zero HTML)
SET_CUSTOM_PROPERTY('HDR.METRIC_CARDS', 1, 'CARDS',
  '3~Allegations~ALLEGATIONS|12~Documents~DOCUMENTS|2~Open tasks~TASKS');
SET_CUSTOM_PROPERTY('HDR.METRIC_CARDS', 1, 'SELECTED_KEY', 'ALLEGATIONS');
SET_CUSTOM_PROPERTY('HDR.METRIC_CARDS', 1, 'FONT_SIZE', '13');

-- Clear on session reset / logout
SET_CUSTOM_PROPERTY('HDR.METRIC_CARDS', 1, 'CARDS', '');
SET_CUSTOM_PROPERTY('HDR.METRIC_CARDS', 1, 'SELECTED_KEY', '');

-- Read description for tests / accessibility
v_desc := GET_CUSTOM_PROPERTY('HDR.METRIC_CARDS', 1, 'DESCRIPTION');
```

## Events (`WHEN-CUSTOM-ITEM-EVENT`)

- Event name: `CARD_CLICKED`
- Parameters:
  - `CARD_KEY`: key of the clicked card (e.g. `ALLEGATIONS`)
  - `ACTION_CODE`: `OPEN_CARD`

Display only: clicking a card notifies the form; the database remains the authority for all access and data queries.
