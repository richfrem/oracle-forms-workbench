# Test-data isolation: showcase, simulation, regression

Source: JusticeFlow persona runs listed mostly test-run rows (`WO6D`, `CONC-IDEM`, `DEMO-SLICE`) and certified rows cannot be deleted by design.

| Dataset | Purpose | Rules |
|---|---|---|
| **Showcase** | what a person or persona sees first: believable, stable, small | created once from reviewed seed scripts; tagged; never mutated by tests; personas start here |
| **Simulation** | rows created by journeys and persona runs | tagged per run (`DEMO-<kind>-<tag>`); committed rows are expected to stay; record the tag in the report |
| **Regression fixtures** | rows a test creates and may undo | per-run tag; rollback sessions or tag-scoped cleanup with a separate verification query; never hard-coded keys |

Rules
1. **No destructive cleanup of shared data** and no weakening of immutability constraints (triggers, certified or released versions) to make cleanup possible. If rows cannot be removed, isolate them by tag and by filter instead.
2. Personas and list screens should be **filterable by dataset tag** (or start on the showcase region/agency); a persona reading pages of test debris tests nothing.
3. Tests choose data dynamically from the API (open slots, current rows), never by position or fixed times; assert the record you created before mutating it.
4. Record in each run report which datasets were read and which tags were written.
5. Admin or schema-owner accounts may see zero rows under row-level security; verify with the owning role or a read-only verifier view.

```mermaid
flowchart LR
  S[Showcase: stable, tagged] --> PER[Persona runs start here]
  PER --> SIM[Simulation rows: per-run tag, kept]
  REG[Regression fixtures: per-run tag, rollback or tag cleanup] --> SIM
  SIM -. filter by tag .-> PER
```
