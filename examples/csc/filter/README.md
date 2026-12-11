# CSC case list filter

On the Cases screen, choose criteria and select **Search**. For example, choose **Waiting for me**, select **Review**, and enter part of a title to find visible cases in Review whose title matches and whose next workflow action is available to you.

| Field | How it matches | How to remove it |
|---|---|---|
| Show | **All cases** includes every case visible to your account. **Waiting for me** includes cases where you can take the next workflow action, as determined by CSC_API. | Select **All cases**. |
| Status | Matches one workflow stage exactly. For example, the **Resolve** label selects cases with status code IN_PROGRESS. | Select **All statuses**. |
| Title contains | Matches anywhere in the title, ignoring letter case. Oracle LIKE treats % as any sequence of characters and _ as one character. Spaces count. | Empty the text field. |

Search applies all active fields together (AND). After removing an individual criterion, select **Search** again. **Clear** resets all three fields and immediately reloads the visible case list. Both actions query the read-only results block. Database row-access policies still apply. Results appear in last-updated order, newest first, with case ID descending to break ties.

## Form design

The non-database CTL block holds the criteria. The [form generator](../forms/generate_csc_forms.py) embeds the [case list predicate](case_list_where.sql) as the WHERE clause on RESULTS when it generates CSC_SEARCH. The predicate references Forms bind items. RUN_SEARCH queries CSC_OWNER.CSC_CASE_V. The SQL file is a build input and contains a predicate fragment.

## Decisions for a future change

- Choose additional fields based on how users find a case. A numeric case ID suits exact lookup. Priority and category suit lists of known values.
- Decide whether title searches should keep wildcard support or treat % and _ literally. Decide whether leading and trailing spaces should be ignored.
- If users need several statuses at once, define the selection as any selected status (OR) combined with the remaining fields (AND). Keep Clear as a single action that restores all defaults.

## Acceptance walkthrough

Use an account with known visible cases. Start with **Clear**, record the baseline, then choose a status and a mixed-case fragment from a known title and select **Search**. Check that the expected case appears and each displayed row meets both criteria. Choose **Waiting for me** and check the next available action on a matching case. Remove the title and search again to verify the status and scope still apply. Try a title with no matches, then choose **Clear** and verify the original list returns with the three default values (assuming the case data has stayed the same).
