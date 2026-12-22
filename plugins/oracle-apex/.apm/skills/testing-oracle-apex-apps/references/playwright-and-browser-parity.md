# Playwright & `/browser` Screenshot Parity Loop

Choose the browser runner supported by your active AI CLI tool — both follow the same parity discipline.

| Runner | Best For | Rules |
|---|---|---|
| **Playwright + Chromium** | Repeatable headless CI regressions, DOM/geometry assertions | Pin default viewport (`1280x720`), assert zero unintended horizontal scroll/clipping, capture screenshots without secrets |
| **`/browser` subagent** | Interactive CLI visual checks & layout/asset inspection | Never pass `.env` passwords to `/browser` prompts; verify login page, CSS/JS/fonts/icons, console errors, and HTTP status codes |

## Iterative Parity Loop (Forms Screenshot vs. APEX Screenshot)

1. **Capture baseline:** Reference the Forms 14c screenshot (`examples/<app>/screenshots/`) for the same persona and screen state.
2. **Capture APEX target:** Open the live APEX URL in a clean end-user session (no admin builder cookie leaking the Developer Toolbar).
3. **Compare across 4 categories** (record in `parity-report.json` and validate with `scripts/check_parity_report.py`):
   - `security` — exact row count / office isolation / zero cross-office leakage (hard gate)
   - `functional` — `Open`, `New`, edit, lines, submit, approve, reject wired to `*_API`
   - `filtering` — status dropdown, date range, `Search`/`Clear`, sort order, row count
   - `ux` — status color badges, ISO date format (`YYYY-MM-DD`), header/footer branding, table density
4. **Fix highest-priority gap first** (`security` → `functional` → `filtering` → `ux`), re-import (avoiding duplicate app IDs), and re-compare screenshots until matched or explicitly accepted by the owner.
