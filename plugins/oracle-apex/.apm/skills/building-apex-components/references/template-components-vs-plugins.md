# Template Components vs. Custom Plug-ins (APEX `26.2`)

Always pick the **lightest** supported browser-native tier:

| Tier | When to Use | Examples | Maintenance Cost |
|---|---|---|---|
| **1. Native APEX region / item** | Built-in Universal Theme solves the need | Cards, Calendar, JET Gantt, `t-Timeline`, Side Nav, Wizard Progress List | Lowest |
| **2. Template Component** | Reusable visual layout/state display using HTML/CSS + substitution strings | Pointed workflow chevrons (`process_bar.jar` replacement), status pills, structured summary headers | Low |
| **3. Custom Plug-in** | Bespoke interactive widget requiring custom JS + server AJAX (`apex.server.process`) | Specialized drag-and-drop timeline or custom canvas control | Highest |

## Rules for Shared Component Assets
1. **Static application files (`#APP_FILES#`):** Place shared CSS/JS under `shared-components/static-files/` instead of repeating inline CSS on every page.
2. **Server-owned state:** Never let a click inside a chevron bar or badge directly mutate workflow status; clicks only navigate or raise untrusted intent to a `*_API` process.
3. **Accessibility:** Include `role="status"` or `role="navigation"`, `aria-label`, `aria-current="step"`, keyboard focus outline, and WCAG 2.2 AA contrast.
4. **No Java:** Never attempt to reuse or compile `VBean` / `frmall.jar` classes for APEX.

## Universal Theme `26.2` Layout Gotchas (Verified on FEL Page 2)
1. **Never set `.t-Body-title { display: none; }`** when placing a custom header or chevron bar in the `breadcrumbBar` slot — Universal Theme renders `breadcrumbBar` *inside* `.t-Body-title`, so hiding it silently removes the entire component. Use compact padding (`padding: 8px 16px 0 16px; border-bottom: none; background: transparent;`) instead.
2. **Stretch inputs and textareas explicitly:** target `#ITEM_ID` and `#ITEM_ID_CONTAINER .apex-item-textarea` with `width: 100% !important; max-width: 100% !important; box-sizing: border-box;` so labels/values do not clip inside 12-column grids.
3. **Keep detail grids above the fold at `1280×720`:** pair wide text fields (e.g., `Purpose`) beside `textarea` notes (`Decision note`) and put computed display items (`Days`) on the date row.
