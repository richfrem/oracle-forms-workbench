# Persona modes and the constrained runner

Persona simulation (a role-playing agent exercising the app) is only as
trustworthy as its access path. Evidence source: JusticeFlow Wave 10, where
persona agents had Bash, so "do not read .env" was an instruction, not a control.

```mermaid
flowchart TD
    G[Usability gate: visual, interaction, outcome] -->|fails| V[Business result INVALID - fix UI first]
    G -->|passes| P[Persona runs via whitelisted runner]
    P --> L[JSONL log of every call]
    L --> F[Finding raised]
    F --> R[Reproduce through a different path]
    R --> C{Classify}
    C -->|confirmed defect| T[Failing test first, then fix, keep as regression]
    C -->|missing-requirement candidate| O[Owner decision]
    C -->|demo-data artifact| D[Fix data or note]
    C -->|false positive| N[Record and close]
```

## 1. Two modes and what each may claim
| Mode | How the persona acts | May claim | May not claim |
|---|---|---|---|
| API-driven | Calls the service or SQL layer directly | Business rules, data outcomes, permissions at the API | That a human can do it on screen |
| UI-driven | Operates the real screen (Robot, FSAL) | Usability, that the workflow is reachable and completes | Rules coverage beyond the paths walked |

State the mode in every persona report. Mixed claims need both runs.

## 2. Usability gate before persona simulation
Run three checks first; all must pass:
1. Visual: the screen renders the data the persona needs, legibly.
2. Interaction: the persona can reach and operate each control it needs.
3. Outcome: the action it takes produces the expected change (verified, see
   `ui-interaction-correctness.md`).

A persona that cannot operate the screen invalidates its business result: a
"cannot approve" finding may be a UI defect, not a rule. Mark such runs
INVALID and fix the usability gap before re-running.

## 3. Tool-bounded runner pattern
Give the persona one command, not a shell. See `assets/persona_runner_template.py`.
- Whitelist: only named commands run; everything else is refused and logged.
- Validate arguments (count and characters); no pass-through to a shell.
- Secrets are read inside the process by key name, never printed, never
  logged; output is scrubbed of credential values.
- Every call is one JSON line in a log directory the persona cannot edit.
- Call budget per run (default 40) stops runaway or probing behaviour.
- The agent's tool list excludes Bash, file read of env files, and network.

## 4. Adjudication by independent reproduction
A persona finding is a claim, not a fact. Before accepting it, reproduce it
through a different path than the one that produced it (persona saw it in
the UI: reproduce by SQL or API; persona saw it by API: reproduce on screen).
Reproduced by both: confirmed. Reproduced by one only: investigate.

## 5. Classify findings
| Class | Meaning | Action |
|---|---|---|
| Confirmed defect | Reproduced independently; contradicts a signed-off rule | Test-first fix |
| Missing-requirement candidate | Behaviour is undefined by the rules | Owner decision before any change |
| Demo-data artifact | Caused by seed data, not logic | Fix the data or annotate |
| False positive | Persona misread or misused the app | Record why; refine persona brief |

## 6. Confirmed defect to regression
1. Write a deterministic failing test (DB, API or UI layer as appropriate).
2. Fix the defect; the test passes.
3. Keep the test in the regression suite; link it to the finding id.
Never fix first and add the test afterwards.

## 7. Persona tooling (extend `assets/persona_runner_template.py`, do not fork it)
- **One runner.** Every project starts from `persona_runner_template.py`; project CLIs add commands to its `COMMANDS` table. It already enforces a call budget (counted in a file, so it survives separate processes), argument validation, credential scrubbing and a JSONL log. Instruction-only budgets are not limits (a police persona ran 31 of 30 calls).
- **Approved account-role-operation map.** Fill `PERSONA_OPERATIONS` from the owner-approved persona definitions (`persona_check.py`), listing per persona the credential key *name*, the roles and the permitted operations. With the map filled, `--persona` is required and an unlisted operation is refused. Do not discover the mapping by trial (a Crown persona was denied intake on one account and allowed on another).
- **Operations from package signatures.** Hand-written PL/SQL with long OUT-parameter lists is slow and error-prone. Read-only operations should be generated from the package specification (parameter names and types) into the `COMMANDS` table. *Deferred (backlog SIB-044): the generator.* Until then copy a working operation and keep read-only ones separate from mutating ones.
- **Input validation:** typed arguments (numeric ids as integers), no traceback to the persona.
- **Credentials:** read inside the process by key name, never printed, never in the log; do not give the agent a shell if the runner can be the only door.

## 8. Structured findings
Personas report with `assets/persona-finding.schema.json` (id, persona, mode api/ui, capability, observed, expected + source, reproduction commands, confidence, classification, adjudication, disposition, regression test) and the coordinator fills `assets/persona-adjudication-template.md`. Free-text reports in different shapes cost a manual pass per run.

## 9. Relay and evidence
For sequential multi-role runs see [multi-role-relay-simulation.md](multi-role-relay-simulation.md). In the capability manifest a link's `mode` records how evidence was produced (`persona_api` never proves a screen surface; `persona_ui` can; owner acceptance is recorded only in `owner_acceptance`).

