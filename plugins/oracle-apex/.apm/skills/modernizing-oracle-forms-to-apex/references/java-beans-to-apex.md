# Replacing Oracle Forms Java Beans (PJCs) in Oracle APEX

Oracle APEX runs in the browser with no JVM applet runtime. **Never port Java `VBean` code to APEX.** Treat every Forms Java Bean / PJC as a **functional requirement** re-engineered with modern web standards.

## Oracle-Recommended 4-Step Replacement Strategy
1. **Audit & categorize the PJC:** Is it purely visual (indicator, header, chevron bar, calendar) or interactive/system-facing?
2. **Use native APEX features first:** Interactive Reports/Grids, Cards, Calendar, JET charts/Gantt, Side Navigation, Wizard Progress List, Dynamic Actions, and `t-Timeline`.
3. **Choose Template Components vs. Custom Plug-ins** only when native regions fall short:
   - **Template Components** — reusable, declarative HTML/CSS/substitution-string UI components directly in Page Designer (ideal for workflow chevrons, status badges, headers, summary cards).
   - **Custom Plug-ins** (Region, Item, Dynamic Action, or Process) — wrap bespoke JS/CSS/Web Components with server-side PL/SQL when rich client interaction is required.
4. **Keep business rules in PL/SQL database packages:** Any rule trapped in Java or Forms triggers moves to the DB API (`*_API`); client events represent untrusted intent only.

## Mapping Reference (Forms Java Bean → APEX `26.2`)

| Forms Java Bean / PJC | Preferred Native APEX 26.2 Replacement | Notes |
|---|---|---|
| `process_bar.jar` (workflow chevrons) | **Template Component** (`clip-path` chevrons + `✓`) or **Wizard Progress List** / **Dynamic Content Region** | Server owns `STATUS`; clicks only navigate, never mutate state |
| `app_header.jar` (agency header + gold bar + user/office/role) | **Universal Theme Header + CSS** (`#APP_FILES#` static CSS) + **Navigation Bar List** | Bind office/role from server session/context (`FEL_ACCESS`) |
| `side_nav.jar` (left dark rail) | **Universal Theme Side Navigation Menu** | Apply server-side Authorization Schemes per entry |
| `activity_timeline.jar` (event history) | **Native Universal Theme Timeline (`t-Timeline`)** | Driven by audit/event table filtered by VPD |
| `scheduler_calendar.jar` (interactive schedule/grid) | **Native APEX Calendar Region** or **Oracle JET Gantt** + Dynamic Actions | Keep conflict detection & authorization in DB API |
| `metric_cards.jar` (KPI summary cards) | **Native APEX Cards Region** | Responsive out of the box |
| Custom widget with no native equivalent | **APEX Plug-in** (Template Component, Region, or Item Plug-in) using HTML/CSS/JS + `apex.server.process` | Last resort only; never Java |

## Side-by-Side Parity Checklist (Java Bean → APEX)
1. **Shape & state semantics:** Match pointed chevron geometry (`clip-path: polygon(...)`), completed checkmarks (`✓`), current/pending/rejected colors, and `role="status"` / `aria-label`.
2. **Sizing & clipping:** Apply `t-Form--stretchInputs` / `width: 100%` so text inputs (`Purpose`, notes) never clip at `1280×720`.
3. **Above-the-fold layout:** Place related fields side by side (`Purpose` + `Decision note`, `Days` next to `End date`) so child lines remain visible without unnecessary scrolling.
4. **Role/state visibility:** Hide or disable action buttons (`Approve`, `Reject`) that the current role/status cannot invoke — while keeping database enforcement (`*_API`) mandatory.

## Sources
- Oracle APEX Template Components & Plug-ins documentation (`https://docs.oracle.com/en/database/oracle/apex/26.2/`).
- Oracle Forms Java Bean / PJC architecture documentation (`https://docs.oracle.com/en/middleware/developer-tools/forms/`).
