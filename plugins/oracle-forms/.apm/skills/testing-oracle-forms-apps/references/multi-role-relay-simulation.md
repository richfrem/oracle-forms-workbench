# Multi-role relay simulation and independent verification

Source: JusticeFlow Wave 10 end-to-end check. Related: [persona-modes-and-constrained-runner.md](persona-modes-and-constrained-runner.md), [capability-traceability-and-change-aware-testing.md](capability-traceability-and-change-aware-testing.md).

## Three different things (do not mix their claims)
| Pattern | What it is | What it can claim |
|---|---|---|
| **Parallel personas** | each persona browses its own context | local consistency and leaks in that view only |
| **Cross-context consistency check** | read-only: one case id read through each context's own account and compared with expectations from the scripted slice plan (`relay_consistency_check.py` in JusticeFlow) | the same case shows coherent, non-leaking state in every context |
| **Relay simulation** | independent persona agents act **in sequence on the same case**, each only with its own authorized tools, passing a correlation id through the authorized hand-off | the business journey works for real roles and every role sees only what it may |

A scripted slice that carries a case through the hand-offs plus a consistency check is **not** a generative relay. Report it as what it is.

## Relay protocol
1. A coordinator (not an LLM persona) creates or selects the case and records its correlation id and the **independent expected outcome per stage** (from rules and the slice plan, not from the implementation).
2. Persona 1 acts with its whitelisted operations, then reports in the finding schema. The coordinator verifies the result through an independent read-only view and records the hand-off artefact (id, never a credential).
3. The correlation id is passed to persona 2 **only if** the authorized hand-off produced it for that role; a persona never receives another role's tools or secrets.
4. Each persona checks: its actions worked, its **visibility** (no foreign vocabulary), its **local workflow state** (decision table, see [process-stage-decision-table](../assets/process-stage-decision-table.template.json)), and the **downstream outcome** the next role depends on.
5. After the last persona the coordinator runs the cross-context consistency check and adjudicates findings ([persona-adjudication-template.md](../assets/persona-adjudication-template.md)).

```mermaid
sequenceDiagram
  participant C as Coordinator (deterministic)
  participant P1 as Persona 1 (police)
  participant P2 as Persona 2 (Crown)
  participant P3 as Persona 3 (court)
  participant V as Independent read-only view
  C->>C: case + expected outcome per stage (rules, not code)
  C->>P1: objective, whitelisted tools
  P1->>P1: act, report findings (schema)
  C->>V: verify stage 1 outcome
  P1-->>P2: correlation id via authorized hand-off
  P2->>P2: act, check visibility and local state
  C->>V: verify stage 2
  P2-->>P3: correlation id via authorized hand-off
  P3->>P3: act, check visibility and local state
  C->>V: verify stage 3
  C->>C: cross-context consistency + adjudicate findings
```

```mermaid
flowchart LR
  R[Business rules / slice plan] --> E[Expected states per stage]
  I[Implementation output] --> O[Observed states]
  E --> CMP{compare}
  O --> CMP
  V[Independent read-only view] --> CMP
  CMP -->|differs| F[Finding: adjudicate by a different path]
  CMP -->|same| OK[Evidence: asserts / independent]
```

## What a relay must verify per role
- **Action:** it succeeded or was refused with the uniform denial.
- **Visibility:** no other context's stage names, statuses or detail text; denial wording identical for unknown and forbidden ids.
- **Local state:** stage states match the decision table for the facts at that moment.
- **Downstream outcome:** the receiving context has the record it needs (read through the independent view), with no extra access granted.
