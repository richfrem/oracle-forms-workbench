# Hybrid Persona-Based Business Process Testing (HPBPT)

Status: **emerging methodology, documentation only.** Based on the JusticeFlow experiment and related published work. It extends [hybrid-agentic-testing-methodology.md](hybrid-agentic-testing-methodology.md); it is not a separate skill. No new experiment was run for this document. The approach is **not claimed to be novel** (section 1).

The core (sections 1-6) is technology-independent. Oracle Forms execution guidance is a separate adaptation (section 8).

## 1. Related work (references checked 2026-12-21)
Peer-reviewed status is stated from what each page itself says; verify before citing formally.

| Work | Kind | What it contributes | Verified |
|---|---|---|---|
| [τ-bench, Yao, Shinn, Razavi, Narasimhan, 2024](https://arxiv.org/abs/2406.12045) | arXiv preprint | An LLM-simulated **user** converses with an agent that has domain tools and policies; success is judged by comparing the final **database state** with an annotated goal state; `pass^k` measures reliability over repeated trials. Even strong agents succeeded on fewer than half of tasks and were inconsistent. | page read |
| [PathFinder, IEEE 2025](https://ieeexplore.ieee.org/abstract/document/10989038) | listed by the owner as an IEEE paper | not read | **not verified**: the IEEE page was not retrievable (HTTP 418). Do not cite its findings until read. |
| [ScenGen, Yu et al., 2025](https://arxiv.org/abs/2506.05079) (title on the page: *Scenario-Guided LLM-based Mobile App GUI Testing*) | arXiv preprint; page states it is accepted by ACM TOSEM (no final citation given) | Five cooperating agents (Observer, Decider, Executor, Supervisor, Recorder) test **business-logic scenarios** on **mobile** app GUIs rather than free exploration. No results were stated on the abstract page. | page read |
| [PersonaTester, Yu et al., 2026](https://arxiv.org/abs/2603.24160) | arXiv preprint; page states FSE 2026 acceptance | Personas defined by testing mindset, exploration strategy and interaction habit make agents behave consistently within a persona and differently across personas; reported gains over a baseline and more crashes and functional bugs found. The personas are **tester** personas. | page read |
| [GUITester, Gao et al., 2026](https://arxiv.org/abs/2601.04500) | arXiv preprint | Separates navigation from verification; a reflection module distinguishes system defects from agent errors; F1 48.90% (Pass@3) against 33.35% for the best baselines on the authors' own benchmark. | page read |
| [CloudZoom OAQA, Scott, June 2026](https://www.cloudzoom.dev/blog/role-based-ai-qa-agents-cleaning-platform.html) | **industry blog**, not peer reviewed | An orchestrator coordinates personas for sales manager, operations manager, customer and cleaner on a cross-role quote-to-cash flow, with bounded roles, isolated browser sessions, controlled test identities and required observable evidence. Benefits are claimed without metrics, sample sizes or baselines, so they are **anecdotal**. | page read |

What this shows: LLM-simulated users with state-based judging (τ-bench), scenario-driven GUI agents (ScenGen), persona-conditioned **testers** (PersonaTester), defect discovery with verification separated from navigation (GUITester) and an industry role-based, cross-role system (OAQA) already exist. HPBPT combines them for **business participants with real authorization boundaries and a deterministic, independently verified acceptance contract**, in a government line-of-business setting. The combination and the evidence so far are small; novelty is **not** claimed.

## 2. Definitions
| Approach | What drives the test | Who the agent is | Typical limit |
|---|---|---|---|
| Deterministic automated testing | scripted steps and fixed assertions | none | covers only what someone listed |
| AI-assisted test generation | an LLM writes tests or data; execution is deterministic | an author | generated tests inherit the author's blind spots |
| Generative exploratory testing | an agent explores freely and flags oddities | a generic tester | hard to reproduce; many false positives |
| Persona-based usability testing | agents or people with a trait profile | a type of **tester** (novice, careless) | does not know the business or its permissions |
| Independent business persona simulation | each agent acts as one business role within its own authorization | a **business participant** | each role seen alone |
| **Coordinated multi-role business process simulation** (HPBPT core) | several role agents act **in sequence on one case**, through authorized hand-offs, against an independent acceptance contract | **business participants** collaborating | needs coordinator, verifier and per-role tooling |

The distinguishing feature is that each agent represents an actual business participant with its own: business responsibilities; **named test identity**; authorization boundaries; available operations; information visibility; business objectives; decision-making autonomy (it chooses actions from observed state); **call and resource budgets**.

## 3. Lifecycle
```mermaid
flowchart LR
  S[1. Static capability and artifact completeness] --> U[2. Deterministic unit and component tests]
  U --> I[3. Deterministic integration and end-to-end tests<br/>phase A baseline]
  I --> G[4. Non-deterministic generative integration<br/>phase B persona exploration]
  G --> M[5. Coordinated multi-role business simulation<br/>phase C relay]
  M --> V[6. Independent outcome verification and defect adjudication<br/>phase D]
  V --> R[7. Deterministic regression conversion<br/>phase E]
  R -->|joins the deterministic layers| I
  AC[(Shared business acceptance contracts: Given/When/Then)] -.-> I
  AC -.-> G
  AC -.-> M
  AC -.-> V
  V -->|missing requirement or intended behaviour| O[Owner decision / documented limitation]
```

**A. Deterministic baseline.** Static completeness checks (capability register, validator), unit, API and integration tests, and representative business workflow tests. Establishes what is already known to work and prices the cheap checks first.
**B. Generative persona exploration.** Each persona explores from its role, finding unexpected behaviour, usability gaps and missing capabilities nobody scripted. Give objectives, not steps.
**C. Coordinated persona relay.** Several personas take part in one process with a shared correlation id and only authorized hand-offs (for example police creates and submits a referral, Crown assesses and releases it, court registers and schedules it). Agents choose meaningful actions from observed state rather than only following a script. No private information passes between agents except through authorized business interfaces; the coordinator passes ids, never data or secrets.
**D. Independent verification and adjudication.** Verify business state, authorization boundaries, side effects, workflow transitions and capability completion against acceptance contracts defined independently of the code. Classify each finding as: confirmed defect, potential defect, missing requirement, intended behaviour, test-harness issue, data/environment limitation, or false positive ([persona-finding.schema.json](../assets/persona-finding.schema.json), [persona-adjudication-template.md](../assets/persona-adjudication-template.md)).
**E. Deterministic regression conversion.** Convert confirmed defects into reproducible deterministic tests, written failing first. Use generative runs to **discover**, deterministic tests to **prevent recurrence** cheaply.

```mermaid
sequenceDiagram
  participant K as Coordinator (deterministic)
  participant P as Persona: police
  participant W as Persona: Crown
  participant T as Persona: court
  participant V as Independent verifier (read-only)
  K->>K: case, correlation id, expected outcome per stage (acceptance contract)
  K->>P: objective + own tools only
  P->>P: observe state, choose actions, submit referral
  K->>V: verify police outcome and visibility
  P-->>W: correlation id via the authorized hand-off only
  W->>W: observe state, assess, release
  K->>V: verify Crown outcome and visibility
  W-->>T: correlation id via the authorized hand-off only
  T->>T: observe state, register, schedule
  K->>V: verify court outcome and visibility
  K->>K: cross-role consistency, adjudicate findings
```

```mermaid
flowchart TB
  subgraph Police[Police persona sandbox]
    PI[named identity + own credential key]
    PO[whitelisted operations]
    PB[call budget]
  end
  subgraph Crown[Crown persona sandbox]
    CI[named identity + own credential key]
    CO[whitelisted operations]
    CB[call budget]
  end
  subgraph Court[Court persona sandbox]
    TI[named identity + own credential key]
    TO[whitelisted operations]
    TB[call budget]
  end
  APP[(Application: authorization enforced by the application and database)]
  Police -->|only its authorized API| APP
  Crown -->|only its authorized API| APP
  Court -->|only its authorized API| APP
  APP -. authorized hand-off artefact: id only .-> Crown
  APP -. authorized hand-off artefact: id only .-> Court
  Police x--x|no direct channel, no shared memory, no shared secrets| Crown
  Crown x--x|no direct channel, no shared memory, no shared secrets| Court
  COORD[Coordinator: holds the case id, never passes private data] --> Police
  COORD --> Crown
  COORD --> Court
```

```mermaid
flowchart LR
  F[Persona finding<br/>observed, expected, reproduction, confidence] --> ADJ{Adjudicate by an independent route<br/>different code path, read-only view, source, acceptance contract}
  ADJ -->|reproduced, contradicts a rule| CD[Confirmed defect]
  ADJ -->|rule is silent| MR[Missing requirement: owner decision]
  ADJ -->|matches the contract| IB[Intended behaviour]
  ADJ -->|persona or tool error| TH[Test harness issue]
  ADJ -->|data or environment| DE[Data/environment limitation]
  ADJ -->|cannot reproduce| FP[False positive / potential defect, recorded]
  CD --> T1[Write failing deterministic test first]
  T1 --> FIX[Fix]
  FIX --> T2[Test passes, joins regression suite, linked to finding id]
```

Details of the relay protocol and per-role checks: [multi-role-relay-simulation.md](multi-role-relay-simulation.md). Persona tooling (whitelisted runner, approved account-role-operation map, budgets): [persona-modes-and-constrained-runner.md](persona-modes-and-constrained-runner.md). Dataset separation: [test-data-isolation.md](test-data-isolation.md). Evidence in the capability manifest: [capability-traceability-and-change-aware-testing.md](capability-traceability-and-change-aware-testing.md).

### 3.1 Phased hybrid testing
Seven layers; phases A-E above map onto layers 3-7.
| # | Layer | Execution | Acceptance criteria |
|---|---|---|---|
| 1 | Static capability and artifact completeness | deterministic (validator, manifest) | fixed |
| 2 | Unit and component testing | deterministic | fixed |
| 3 | Integration and end-to-end testing | deterministic, scripted path | fixed |
| 4 | Generative integration testing | **non-deterministic** action selection | fixed |
| 5 | Coordinated multi-role business simulation | non-deterministic action selection, shared case | fixed |
| 6 | Independent outcome verification and defect adjudication | deterministic checks plus human or independent judgment | fixed |
| 7 | Deterministic regression conversion | deterministic | fixed |

**One toolchain, two modes.** The headless Java, FSAL, screenshot, interaction and trace tooling (Xvfb harness, Robot clicks, form-trace assertions, `trace_wait.py`, `run_with_deadline.py`) is the same whether a script or an agent chooses the next action; only the chooser changes. Scripts give repeatability; agents give breadth. In both, the pass or fail decision is made by the trace and database evidence, never by the agent's own opinion. **Non-deterministic action selection does not require non-deterministic acceptance criteria**: a different route to the same business outcome is judged by the same expected outcome. (Until a UI-driven persona exists, generative layers 4 and 5 have run only through APIs; see section 4.)

### 3.2 Shared business acceptance contracts
Write each business behaviour once as a structured **Given/When/Then** scenario (Gherkin or an equivalent table) that does not mention screens, tables or code. The same contract is then shared by:
- scripted deterministic tests (bind each step to a fixed action);
- generative persona agents (the contract is the objective and the pass criteria; the agent picks its own route);
- multi-role hand-off simulations (one scenario spans roles, joined by the correlation id);
- independent outcome verifiers (they check the Then steps through a read-only route);
- legacy characterization testing (record what the legacy system does, then write it as a contract);
- replatforming equivalence testing (run the same contract against legacy and modern and compare).

Held constant: actors, authorization boundaries, preconditions, expected outcomes. Free to vary: the legitimate interaction path within the actor's role. A path that needs an operation outside the role is a boundary finding, not a pass. Contracts are derived from signed business rules and requirements, not from the implementation, so the check can disagree with the code.

```mermaid
flowchart TB
  AC[(Business acceptance contract<br/>Given / When / Then, implementation-independent<br/>actors, authorization, preconditions, expected outcomes)]
  AC --> D[Deterministic execution<br/>scripted steps, fixed path]
  AC --> GN[Generative execution<br/>persona chooses any legitimate path within its role]
  AC --> H[Multi-role hand-off simulation<br/>shared correlation id]
  D --> OV[Independent outcome verifier<br/>same contract, read-only route]
  GN --> OV
  H --> OV
  subgraph EQ[Legacy-to-modern equivalence]
    L[Legacy system run] --> CMP{Compare outcomes<br/>against the contract}
    N[Modern system run] --> CMP
  end
  AC --> L
  AC --> N
  CMP -->|equivalent| OK[Recorded equivalent]
  CMP -->|differs| CL[Classify: intended change, legacy defect, modern defect, missing]
  OV -->|new defect| RG[Deterministic regression scenario added to the contract set]
  RG --> AC
```

**Practical example** (generic names; the handoff mirrors the JusticeFlow police to Crown flow):
```gherkin
Feature: Referral hand-off from police to Crown
  Background:
    Given a test case "CASE-A" with correlation id recorded by the coordinator

  @contract @handoff
  Scenario: Submitted referral reaches Crown and is not visible to court early
    Given the police officer "POL-A" has a complete report on "CASE-A"
    When "POL-A" submits the referral
    Then the police process bar shows "Referral" as done
    And the Crown intake account "CROWN-A" can see "CASE-A" in its inbox
    And the court registry account "COURT-A" cannot see "CASE-A"
    And the verifier reading the read-only views confirms exactly one referral row for the correlation id

  @discovered @regression
  Scenario: Report superseded after submission does not change the recorded stage
    Given "CASE-A" has two reports and the second supersedes the first
    When the police process bar is requested for "CASE-A"
    Then the "Report" stage is "done" and not "unknown"
```
How it runs. (1) Deterministic: a script binds each step to a fixed API call or UI click. (2) Generative: a police persona is given only the first scenario's Given and objective and chooses its own legitimate actions; Crown and court personas continue the case through the authorized hand-off. (3) The independent verifier checks every Then step by a different route. (4) Suppose a persona's run exposes a defect that no scenario covers, such as the superseded-report bar. After adjudication confirms it, a new `@discovered` scenario (the second one above) is added to the contract set, a deterministic test is written to fail first, the fix lands, and the test joins the regression suite. The discovery stays generative; the prevention is deterministic. (PSIM-1 in JusticeFlow followed this path with tests rather than Gherkin; Gherkin itself has **not** been used in JusticeFlow, so this example is a proposed format.)

### 3.3 Hypothesis-driven experimentation
Every experiment starts from a **falsifiable hypothesis** written before the run, with:
- predefined **success and failure criteria** (thresholds, not "looks better");
- the **evidence required** (which findings, logs and adjudication records count);
- a **stopping condition** (budget, number of runs, or time), so a run cannot continue until it succeeds.
Example: "Group D finds at least two more adjudicated-confirmed defects than group A on the same seeded application within the same call budget; fails if the difference is under one, or the false-positive rate exceeds 50%."
Separate two claims: **demonstrated feasibility** (it can run, produces adjudicable findings; JusticeFlow supports this, at small scale) and **comparative effectiveness** (it beats the alternatives at acceptable cost; **no evidence yet**). A contradicted hypothesis and an inconclusive result are legitimate findings and are recorded with the same care as a success.

## 4. JusticeFlow case study
Evidence: `examples/justiceflow/docs/PERSONA_SIMULATION_W7B.md`, `E2E_PERSONA_VERIFICATION_W10.md`, `ISSUE_LOG.md`, `SKILL_BACKPORT_CANDIDATES.md`, `docs/wave10/`.

**Demonstrated**
- **Green gates, missing capability.** 98 database tests and a launch-only UI check passed while the police and court workspaces had no workflow bar (ISS-050); found by the owner's eyes. A capability register with per-surface evidence would have flagged it (Wave 10 validator, applied to a reconstruction, not a live run).
- **Persona found defects deterministic suites missed (API-driven).** Police bar chose a superseded report and showed a recorded stage as `unknown` (PSIM-1, ISS-056); `reserve_slot` accepted bookings outside open availability although the offered-slot list refused them (PSIM-2, ISS-057, a read/write contradiction). Both were adjudicated by independent reproduction, converted test-first, then fixed. Two further findings were false positives and two became owner questions (ISS-058, ISS-059).
- **Court workflow-state inconsistency (E1).** A court file with one requested, unscheduled hearing showed both Scheduling and Hearings as current. Confirmed by reading the stage rule; not fixed (outside that work order).
- **Role and operation mapping friction.** A Crown persona was denied on one account and allowed on another; the CLI lacked an approved account-role-operation map. A persona overran its budget (31 of 30) because the budget was an instruction. Addressed in the persona runner template (`PERSONA_OPERATIONS`, file-counted budget).
- **Independent verification.** A scripted slice carried one case police to Crown to court (9/9 stages, 8/8 denials); a read-only consistency check read that case through each context's own account against expectations from the slice plan.
- **Regression conversion.** PSIM-1 and PSIM-2 live in `wave7b_persona_regression_tests.py`.

**Not demonstrated (still proposed)**
- A genuinely **generative relay**: no persona agent carried a case between roles. The Wave 10 personas ran **in parallel on their own lists**, API-only, and the cross-context check was a **scripted consistency check on one case**.
- **Any LLM driving the real Forms client** (UI-driven persona). UI interaction was covered by deterministic Robot tests only.
- Value over baseline: no controlled comparison exists; counts of defects (two confirmed from two personas, one from three more) are anecdotes, not evidence of effectiveness.
- Decision autonomy for hand-offs, experiment groups, cost comparisons.

## 5. Research evaluation framework (proposed; no experiment run)
The design below should be run as hypothesis-driven experiments (section 3.3).
**Question.** Can role-constrained, generative multi-agent business process simulations improve defect discovery and business capability coverage beyond deterministic automated testing, at an acceptable incremental cost?

```mermaid
flowchart TB
  BASE[Equivalent application baselines<br/>same seeded defects and capability gaps, same scenario opportunities, comparable budgets] --> A[A: deterministic testing only]
  BASE --> B[B: deterministic + one generic exploratory agent]
  BASE --> C[C: deterministic + independent role-based personas]
  BASE --> D[D: deterministic + coordinated relay personas on one case]
  A --> M[Blind adjudication of findings against a ground-truth key]
  B --> M
  C --> M
  D --> M
  M --> MET[Metrics: unique confirmed defects, severity, missing capabilities, boundary violations,<br/>cross-role inconsistencies, false positives, reproducibility, time and tokens, interventions, regression conversion]
  MET --> CMP[Compare A vs B vs C vs D; repeat runs for model variability]
```

| Group | Treatment |
|---|---|
| A | deterministic automated testing alone |
| B | A + one generic exploratory AI agent |
| C | A + independent role-based persona agents |
| D | A + coordinated relay personas on the same business case |

Hold constant: equivalent application baselines (for example the same application with the same seeded defects and capability gaps), the same scenario opportunities, comparable time, token and call budgets, the same model family and version per comparison.
**Metrics:** confirmed unique defects; severity and business impact; missing capabilities detected; authorization and information-boundary violations; cross-role workflow inconsistencies; false-positive rate; reproducibility (same finding on repeated runs); time and token consumption; human interventions; deterministic regression conversion rate.
**Confounders and limits:** model and prompt variability (run repeatedly, report `pass^k`-style consistency as τ-bench does); seeded-defect bias if the same author seeds and judges; adjudicator knowledge of the group (blind it); persona brief quality; leakage of the answer key; the benchmark app being synthetic; small samples; cost accounting differences between deterministic and token-based effort.

## 6. Wider applicability (technology-independent core)
Oracle Forms, Oracle APEX, modern web and desktop applications, CRM and ERP, government line-of-business systems (clear roles and authorization boundaries make personas natural), legacy characterization (personas record observed behaviour per role as characterization evidence), and replatforming (the same role scenarios run against old and new systems, differences adjudicated as equivalent, intentionally changed, missing, or legacy defect; see `diagrams/replatforming-equivalence-testing.mmd`). What is required of any platform: named identities per role, an enforceable authorization boundary, a way to read business state independently of the persona, and an observable correlation id.

## 7. Method rules (summary)
Objectives not scripts • each persona only its own tools and credentials • coordinator passes ids only • expected outcomes from rules, not from the implementation • API-driven findings never claim the screen • enforced budgets and deadlines • adjudicate before reporting • convert confirmed defects test-first • label what was not covered.

## 8. Oracle Forms adaptation
API-driven personas call the authorized PL/SQL API packages through a whitelisted runner under named test accounts; UI behaviour is covered by the trace-asserting headless FSAL harness ([ui-interaction-correctness.md](ui-interaction-correctness.md), [driving-and-testing-fsal.md](driving-and-testing-fsal.md)). Row-level security means schema or admin accounts may see zero rows, so verify through the owning role or a read-only verifier view. A UI-driven persona (an LLM driving the real client by pixels) is a future step; until then do not generalize API results to the screen. Execution feedback for long headless runs: `scripts/run_with_deadline.py`.

## 9. Open items
PathFinder not verified; the experiment in section 5 is unrun; UI-driven and relay personas are not yet built; the operation generator is deferred (backlog SIB-044).
