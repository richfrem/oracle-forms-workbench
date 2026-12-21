# UX wave backlog (found during Wave 7B)

Cosmetic and usability items deliberately NOT fixed in 7B. Source: owner screenshots on the Mac Retina FSAL client (1280x800 launch) and headless screenshots. The layout lint is geometric (estimated text widths) and does not measure real client clipping.

| # | Where | Finding | Note |
|---|---|---|---|
| 1 | All forms | Forms points render larger than Java bean points; labels, buttons and column headers clip ("Previous w...", "Unschedule..ge 1 of 6"). | `JF_FONT_SCALE` (default 1.0) exists; 0.75 trial not yet approved. Need a measured text-clipping check. |
| 2 | All forms | Empty peach box top right where the old "Ready" pill was; text removed but the item still draws. | Hide the item when blank or remove it. |
| 3 | Calendar | Prompts overlap ("Hearing selected in Unscheduled hearings" over "Reason"); toolbar buttons truncated; hearing/status columns clipped. | Wider layout or shorter labels. |
| 4 | Registry | Referral inbox header and prompt overlaps ("Referral number/Version", "Selected referral/Status", "Reply to this referral"). | |
| 5 | Lists | Stock Forms lists have no sort, filter or column resize. | Candidate: custom grid bean (Wave 10 skill backlog). |
| 6 | Lists | Selected-row highlight can override the status colour (unverified on the desktop). | |
| 7 | Process bar | No `skipped` state in the bean: skipped stages draw as `unknown` (grey dashed) or `todo`. | Backward-compatible bean extension proposed. |
| 8 | Calendar | Grid rows are about 14 px per 30 minutes; booking text is small. | Day/week toggle, larger rows, scroll. |
| 9 | Calendar | Hearing row status stays SCHEDULED after a booking is cancelled (ISS-036); the unscheduled list keys on active bookings. | Domain fix, not cosmetic. |
