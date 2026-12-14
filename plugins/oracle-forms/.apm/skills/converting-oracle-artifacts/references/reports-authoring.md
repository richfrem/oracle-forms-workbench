# Writing Reports XML by hand

Sample that builds, compiles and renders: [../assets/sample-tabular-report.xml](../assets/sample-tabular-report.xml)
(a parameterised tabular list over the CSC example's `CSC_CASE_V`; change the query, columns and title).

## Shape

| Element | Holds |
|---|---|
| `report` | `DTDVersion="9.0.4.0.0"` (required by the converter), `unitOfMeasurement="inch"` |
| `data/userParameter` | Parameters, with `initialValue`; used in SQL as `:P_NAME`, in text as `&P_NAME` |
| `data/dataSource/select` | The query, in CDATA |
| `data/dataSource/group/dataItem` | One per selected column, same order, with `datatype` and `width` |
| `layout/section/body` | A `frame` holding the column headings (`text`) and a `repeatingFrame` of `field`s |
| `layout/section/margin` | Page title and anything repeated on every page |

## Lessons

- **Frame height decides rows per page.** A `repeatingFrame` repeats only inside its enclosing frame. A 0.5 inch
  outer frame gave one row per page (52 pages); 7.00 inch gave the whole list on 2.
- **Widths truncate silently.** Office and category names were cut off until the columns were widened. Look at the
  rendered PDF; a successful run says nothing about the layout.
- **Headings are inside the body frame**, so they print on page 1 only. Put them in the margin to repeat them.
- **Schema-qualify objects** (`csc_owner.csc_case_v`) unless the run account has synonyms.
- **Row-level security applies.** The report sees what its database account sees (VPD limited it to one office).
  Choose the account on purpose.
