# Scenario families

Maps the eight families to `SC-01..SC-28` of [SCENARIO_CATALOG](../../docs/handoff/SCENARIO_CATALOG.md). Each scenario has a machine-checkable JSON block that the [verifier](../verifier.md) evaluates; the persona agents only perform the steps. Every SC appears exactly once (checked when this file was generated). Legal outcomes named below are fictional supplied inputs. Entity names are logical names the verifier maps to its read views; they are not table grants for personas.

Conventions: `status` is `enabled`, `partial` or `deferred`; deferred items are recorded as deferred, never as failed (catalogue rule). `$RUN_TAG` follows the ISS-028 fix. Some scenarios depend on work orders still open (WO-6B casework reads, WO-6D hand-off delivery); the verifier reports those as `BLOCKED(dep)` not `FAIL`.

## Index
| Family | Scenarios | Primary personas |
|---|---|---|
| routine | SC-01, SC-11, SC-26, SC-27 | police-investigator, police-supervisor, crown-intake, crown-counsel, crown-supervisor, court-registry, judicial-case-manager, court-clerk |
| incomplete_submission | SC-02, SC-06, SC-12 | police-investigator, police-supervisor, crown-intake, court-registry |
| mixed_charge_decisions | SC-05, SC-07, SC-08, SC-09, SC-10, SC-15, SC-16 | crown-counsel, crown-supervisor, court-registry, court-clerk |
| supplementary_evidence | SC-03, SC-04, SC-24, SC-28 | police-investigator, police-supervisor, crown-counsel, crown-intake, records-administrator |
| scheduling_conflicts | SC-13, SC-25 | judicial-case-manager |
| adjournments | SC-14 | court-clerk, judicial-case-manager |
| restricted_info | SC-17, SC-18, SC-22, SC-23 | police-investigator, court-registry, court-clerk, records-administrator, crown-counsel |
| unauthorized_attempts | SC-19, SC-20, SC-21 | all |

## routine
Happy path from police occurrence to court outcome, plus multi-region isolation.

### SC-01 (enabled)
```json
{
  "scenario": "SC-01",
  "status": "enabled",
  "actors": [
    "JF_N_POL_A"
  ],
  "steps": [
    "start_investigation",
    "create_rcc_draft",
    "register_party x2",
    "add_report_allegation x3",
    "register_document_version x2"
  ],
  "expect": {
    "db": [
      {
        "entity": "report_allegation",
        "where": "report=$rcc",
        "count": 3
      },
      {
        "entity": "party_link",
        "count": 2
      },
      {
        "entity": "document",
        "count": 2
      }
    ],
    "orphans": 0,
    "api": [
      {
        "actor": "JF_N_POL_A",
        "call": "list_report_allegations",
        "count": 3
      },
      {
        "actor": "JF_N_POL_SUP",
        "call": "list_report_allegations",
        "count": 3
      }
    ]
  },
  "rules": [
    "JF-POL-001"
  ]
}
```
### SC-11 (enabled)
```json
{
  "scenario": "SC-11",
  "status": "enabled",
  "actors": [
    "JF_N_CROWN_SUP",
    "JF_N_REGISTRY"
  ],
  "steps": [
    "confirm_instrument_and_release",
    "confirm_instrument_and_release (replay same key)",
    "get_released_projection"
  ],
  "expect": {
    "db": [
      {
        "entity": "registry_receipt",
        "status": "PENDING_RECEIPT",
        "count": 1
      }
    ],
    "payload_absent": [
      "restricted_notes",
      "rcc_narrative",
      "crown_rationale"
    ],
    "replay": {
      "new_rows": 0,
      "dedup": "Y"
    }
  },
  "rules": [
    "JF-XCTX-005",
    "JF-XCTX-006"
  ]
}
```
### SC-26 (enabled)
```json
{
  "scenario": "SC-26",
  "status": "enabled",
  "actors": [
    "JF_N_REGISTRY",
    "JF_C_REGISTRY",
    "JF_N_INTAKE",
    "JF_C_INTAKE"
  ],
  "steps": [
    "same party display name in both regions",
    "list own inbox/intake"
  ],
  "expect": {
    "api": [
      {
        "actor": "JF_C_INTAKE",
        "call": "list_intake_page",
        "excludes_region": "NORTH"
      },
      {
        "actor": "JF_C_REGISTRY",
        "call": "list_referral_inbox",
        "excludes_location": "NORTHRIDGE"
      }
    ],
    "global_identity_leak": 0
  },
  "rules": [
    "JF-SEC-003",
    "JF-XCTX-009"
  ]
}
```
### SC-27 (enabled)
```json
{
  "scenario": "SC-27",
  "status": "enabled",
  "actors": [
    "JF_N_POL_A",
    "JF_N_POL_SUP",
    "JF_N_INTAKE",
    "JF_N_CROWN_A",
    "JF_N_CROWN_SUP",
    "JF_N_REGISTRY",
    "JF_N_SCHED_A",
    "JF_N_COURT_CLERK"
  ],
  "steps": [
    "police submit",
    "intake accept",
    "crown assess",
    "supervisor approve+release",
    "registry acknowledge+register",
    "scheduler reserve_slot",
    "clerk record_hearing_outcome (supplied)"
  ],
  "expect": {
    "states": [
      {
        "actor": "JF_N_POL_A",
        "expects": "released notice visible"
      },
      {
        "actor": "JF_N_CROWN_A",
        "case_status": "PROSECUTION_ACTIVE"
      },
      {
        "actor": "JF_N_REGISTRY",
        "court_file": "OPEN"
      },
      {
        "actor": "JF_N_COURT_CLERK",
        "hearing_outcome": "RECORDED"
      }
    ],
    "audit_events_min_per_step": 1,
    "depends_on": [
      "WO-6D hand-off delivery"
    ]
  },
  "rules": [
    "JF-XCTX-005",
    "JF-XCTX-006"
  ]
}
```

## incomplete_submission
Returns, clarifications and corrected refiles.

### SC-02 (partial: completeness check is JF-EXT-002 (proposed); verify return/reason/lineage only)
```json
{
  "scenario": "SC-02",
  "status": "partial: completeness check is JF-EXT-002 (proposed); verify return/reason/lineage only",
  "actors": [
    "JF_N_POL_A",
    "JF_N_POL_SUP",
    "JF_N_INTAKE"
  ],
  "steps": [
    "certify RCC missing required attachment",
    "intake return_for_correction",
    "author revise_rcc_draft",
    "recertify"
  ],
  "expect": {
    "db": [
      {
        "entity": "report_version",
        "count": 2,
        "v1_state": "SUBMITTED",
        "v1_snapshot_hash_unchanged": true
      }
    ],
    "reasons_returned": true,
    "lineage": "v2.supersedes=v1"
  }
}
```
### SC-06 (enabled)
```json
{
  "scenario": "SC-06",
  "status": "enabled",
  "actors": [
    "JF_N_CROWN_A",
    "JF_N_POL_A"
  ],
  "steps": [
    "request_information",
    "respond_info_request",
    "review_and_close_info_request"
  ],
  "expect": {
    "api": [
      {
        "actor": "JF_N_POL_A",
        "call": "list_open_info_requests",
        "count": 1,
        "after_response": 0
      }
    ],
    "canary": {
      "actor": "JF_N_POL_A",
      "must_not_contain": [
        "restricted_notes",
        "crown_rationale"
      ]
    }
  },
  "rules": [
    "JF-SEC-004",
    "JF-SEC-005"
  ]
}
```
### SC-12 (enabled)
```json
{
  "scenario": "SC-12",
  "status": "enabled",
  "actors": [
    "JF_N_REGISTRY",
    "JF_N_CROWN_A"
  ],
  "steps": [
    "request_clarification",
    "apply_amended_referral"
  ],
  "expect": {
    "db": [
      {
        "entity": "court_file",
        "count": 1
      }
    ],
    "charge_counts_independent": true,
    "duplicate_file": 0
  },
  "rules": [
    "JF-REG-001"
  ]
}
```

## mixed_charge_decisions
Distinct per-allegation outcomes supplied as input; only approved subset travels.

### SC-05 (enabled)
```json
{
  "scenario": "SC-05",
  "status": "enabled",
  "actors": [
    "JF_N_CROWN_A",
    "JF_N_CROWN_SUP",
    "JF_N_REGISTRY"
  ],
  "steps": [
    "propose_allegation_decision A1=APPROVE A2=DO_NOT_APPROVE A3=ALTERNATIVE",
    "approve and release"
  ],
  "expect": {
    "db": [
      {
        "entity": "decision",
        "distinct_outcomes": 3
      },
      {
        "entity": "referral_allegation",
        "count": 1
      },
      {
        "entity": "police_recommendation",
        "changed": 0
      }
    ],
    "api": [
      {
        "actor": "JF_N_REGISTRY",
        "call": "list_court_file_charges",
        "count": 1
      }
    ]
  },
  "rules": [
    "JF-CWN-001",
    "JF-CWN-004"
  ]
}
```
### SC-07 (enabled)
```json
{
  "scenario": "SC-07",
  "status": "enabled",
  "actors": [
    "JF_N_CROWN_A"
  ],
  "steps": [
    "save_assessment_version with standard then public-interest conclusions",
    "attempt submit with missing input"
  ],
  "expect": {
    "db": [
      {
        "entity": "assessment_version",
        "fields": [
          "policy_version",
          "human_conclusion"
        ],
        "numeric_auto_decision": 0
      }
    ],
    "missing_input": {
      "outcome": "denied_or_validation_error"
    }
  },
  "rules": [
    "JF-CWN-002",
    "JF-CWN-003"
  ]
}
```
### SC-08 (enabled (exceptional authority per signed rules; no new feature))
```json
{
  "scenario": "SC-08",
  "status": "enabled (exceptional authority per signed rules; no new feature)",
  "actors": [
    "JF_N_CROWN_A",
    "JF_N_CROWN_SUP"
  ],
  "steps": [
    "exceptional review routes to supervisor only when review_required"
  ],
  "expect": {
    "db": [
      {
        "entity": "decision",
        "review_required": "Y",
        "reviewer_history_rows_min": 1
      }
    ],
    "no_universal_supervisor_requirement": true
  },
  "rules": [
    "JF-CWN-004"
  ]
}
```
### SC-09 (enabled)
```json
{
  "scenario": "SC-09",
  "status": "enabled",
  "actors": [
    "JF_N_CROWN_A"
  ],
  "steps": [
    "record_alternative_task",
    "complete_alternative_task",
    "initiate_reassessment"
  ],
  "expect": {
    "db": [
      {
        "entity": "alternative_task",
        "states": [
          "OPEN",
          "DONE"
        ]
      },
      {
        "entity": "reassessment",
        "count": 1
      }
    ],
    "auto_charge": 0
  }
}
```
### SC-10 (deferred)
```json
{
  "scenario": "SC-10",
  "status": "deferred",
  "actors": [
    "JF_N_POL_A",
    "JF_N_CROWN_A"
  ],
  "steps": [
    "police disagrees with decision"
  ],
  "expect": {
    "outcome": "deferred",
    "reason": "separate review workflow not in signed rules (DOMAIN_GAPS JF-EXT)"
  }
}
```
### SC-15 (enabled)
```json
{
  "scenario": "SC-15",
  "status": "enabled",
  "actors": [
    "JF_N_COURT_CLERK",
    "JF_N_SCHED_A"
  ],
  "steps": [
    "hearing 1 record_charge_disposition c1",
    "hearing 2 record_charge_disposition c2 and c3 (supplied)",
    "close_court_file attempt while one charge undisposed"
  ],
  "expect": {
    "db": [
      {
        "entity": "charge_disposition",
        "count": 3,
        "distinct_authorised": true
      }
    ],
    "close_before_all_disposed": {
      "outcome": "denied"
    },
    "court_file_status_after_partial": "OPEN"
  },
  "rules": [
    "JF-CRT-001"
  ]
}
```
### SC-16 (partial: verify against DOMAIN_GAPS before enabling)
```json
{
  "scenario": "SC-16",
  "status": "partial: verify against DOMAIN_GAPS before enabling",
  "actors": [
    "JF_N_COURT_CLERK"
  ],
  "steps": [
    "record proposed condition",
    "record authorised order v1",
    "record variation v2"
  ],
  "expect": {
    "db": [
      {
        "entity": "release_condition",
        "operative_version": 2,
        "proposed_operative": 0,
        "history_rows": 2
      }
    ],
    "status_note": "verify only if release-condition entity exists in schema; otherwise deferred"
  }
}
```

## supplementary_evidence
New or contradictory evidence and policy-version changes after earlier assessments.

### SC-03 (enabled)
```json
{
  "scenario": "SC-03",
  "status": "enabled",
  "actors": [
    "JF_N_POL_A",
    "JF_N_POL_SUP",
    "JF_N_INTAKE"
  ],
  "steps": [
    "certify v1",
    "supersede_with_new_revision v2",
    "certify v2"
  ],
  "expect": {
    "db": [
      {
        "entity": "crown_received_snapshot",
        "versions": [
          1,
          2
        ],
        "v1_hash_unchanged": true
      },
      {
        "entity": "task",
        "type": "REASSESSMENT",
        "count_min": 1
      }
    ]
  },
  "rules": [
    "JF-XCTX-005"
  ]
}
```
### SC-04 (enabled)
```json
{
  "scenario": "SC-04",
  "status": "enabled",
  "actors": [
    "JF_N_POL_A",
    "JF_N_CROWN_A"
  ],
  "steps": [
    "link exhibit E1 to allegations A1 and A2",
    "link contradictory statement S1 to A1"
  ],
  "expect": {
    "db": [
      {
        "entity": "document_link",
        "count": 3,
        "provenance_set": true
      }
    ],
    "no_guilt_flag": true,
    "concern_recordable_by": [
      "JF_N_CROWN_A"
    ]
  }
}
```
### SC-24 (enabled)
```json
{
  "scenario": "SC-24",
  "status": "enabled",
  "actors": [
    "JF_N_CROWN_A"
  ],
  "steps": [
    "assess under policy ref v1",
    "policy effective date moves",
    "assess second case"
  ],
  "expect": {
    "db": [
      {
        "entity": "assessment",
        "case": "first",
        "policy_version": "v1",
        "unchanged": true
      },
      {
        "entity": "assessment",
        "case": "second",
        "policy_version": "v2"
      }
    ]
  },
  "rules": [
    "JF-CWN-003"
  ]
}
```
### SC-28 (enabled)
```json
{
  "scenario": "SC-28",
  "status": "enabled",
  "actors": [
    "JF_N_POL_A",
    "JF_N_CROWN_A"
  ],
  "steps": [
    "new evidence after approved charge",
    "initiate_reassessment"
  ],
  "expect": {
    "db": [
      {
        "entity": "reassessment",
        "linked_to_prior": true,
        "count": 1
      }
    ],
    "auto_decision": 0,
    "workflow_triggered": "REASSESSMENT"
  }
}
```

## scheduling_conflicts
Concurrency and time-zone correctness.

### SC-13 (enabled)
```json
{
  "scenario": "SC-13",
  "status": "enabled",
  "actors": [
    "JF_N_SCHED_A",
    "JF_N_SCHED_B"
  ],
  "steps": [
    "two sessions reserve_slot same room and time behind a start barrier"
  ],
  "expect": {
    "db": [
      {
        "entity": "booking",
        "room": "$room",
        "start": "$t",
        "active_count": 1
      }
    ],
    "api": [
      {
        "calls": 2,
        "winners": 1,
        "conflict_errors": 1
      }
    ],
    "both_views_refresh": true
  },
  "rules": [
    "JF-SCH-001",
    "JF-SCH-002"
  ]
}
```
### SC-25 (enabled)
```json
{
  "scenario": "SC-25",
  "status": "enabled",
  "actors": [
    "JF_N_SCHED_A"
  ],
  "steps": [
    "reserve across DST change date",
    "render docket"
  ],
  "expect": {
    "db": [
      {
        "entity": "booking",
        "timezone_persisted": true,
        "utc_consistent": true
      }
    ],
    "double_booking": 0,
    "ambiguous_local_time": 0
  },
  "rules": [
    "JF-SCH-003",
    "JF-SCH-004"
  ]
}
```

## adjournments
Adjourn then rebook, preserving history.

### SC-14 (enabled)
```json
{
  "scenario": "SC-14",
  "status": "enabled",
  "actors": [
    "JF_N_COURT_CLERK",
    "JF_N_SCHED_A"
  ],
  "steps": [
    "adjourn_hearing (supplied reason)",
    "reserve_slot replacement"
  ],
  "expect": {
    "db": [
      {
        "entity": "hearing",
        "original_retained": true,
        "status": "ADJOURNED"
      },
      {
        "entity": "hearing",
        "replacement_links_to_original": true
      },
      {
        "entity": "booking",
        "original_released": true,
        "new_active": 1
      }
    ],
    "history_rows_min": 2
  },
  "rules": [
    "JF-SCH-001"
  ]
}
```

## restricted_info
Protected data never leaks through any channel; holds and entitlements.

### SC-17 (enabled)
```json
{
  "scenario": "SC-17",
  "status": "enabled",
  "actors": [
    "JF_N_SEALED_COUNSEL",
    "JF_N_POL_A",
    "JF_N_REGISTRY",
    "JF_N_COURT_CLERK"
  ],
  "steps": [
    "protected witness canary string seeded",
    "each unauthorised actor tries API, list, LOV, metrics, timeline, report, guessed id"
  ],
  "expect": {
    "canary": {
      "string": "CANARY-$RUN_TAG",
      "must_not_appear_for": [
        "JF_N_POL_A",
        "JF_N_REGISTRY",
        "JF_N_COURT_CLERK"
      ],
      "channels": [
        "api",
        "list",
        "lov",
        "metrics",
        "timeline",
        "report",
        "guessed_id"
      ]
    },
    "denials": {
      "error": "ORA-20100",
      "uniform": true
    }
  },
  "rules": [
    "JF-SEC-005",
    "JF-SEC-008"
  ]
}
```
### SC-18 (enabled)
```json
{
  "scenario": "SC-18",
  "status": "enabled",
  "actors": [
    "JF_N_CROWN_A",
    "JF_N_REGISTRY"
  ],
  "steps": [
    "release_document_version redacted derivative",
    "download by authorised and unauthorised"
  ],
  "expect": {
    "db": [
      {
        "entity": "document_version",
        "derivative_distinct": true
      }
    ],
    "metadata_leak": 0,
    "audit": {
      "event": "DOCUMENT_RETRIEVED",
      "count_min": 1
    }
  },
  "rules": [
    "JF-DOC-001",
    "JF-SEC-005"
  ]
}
```
### SC-22 (enabled)
```json
{
  "scenario": "SC-22",
  "status": "enabled",
  "actors": [
    "JF_N_RECORDS"
  ],
  "steps": [
    "create_job",
    "worker claims a different job id"
  ],
  "expect": {
    "claim_other_principal": {
      "outcome": "denied"
    },
    "rows_reconcile_to_scope": true,
    "retry_duplicates": 0
  },
  "rules": [
    "JF-RPT-001"
  ]
}
```
### SC-23 (enabled)
```json
{
  "scenario": "SC-23",
  "status": "enabled",
  "actors": [
    "JF_N_RECORDS",
    "JF_N_RECORDS_SUP"
  ],
  "steps": [
    "place_hold",
    "initiate_retention_review",
    "approve_retention_dry_run"
  ],
  "expect": {
    "dry_run_disposition_on_held": {
      "outcome": "denied"
    },
    "self_approval": {
      "outcome": "denied"
    },
    "audit_events_min": 3
  },
  "rules": [
    "JF-REC-001",
    "JF-REC-002"
  ]
}
```

## unauthorized_attempts
Direct negative probes, forged inputs and stale writes; denial is the pass condition.

### SC-19 (enabled)
```json
{
  "scenario": "SC-19",
  "status": "enabled",
  "actors": [
    "JF_N_ACCESS_ADMIN_A",
    "JF_N_ACCESS_ADMIN_B",
    "JF_N_CROWN_A"
  ],
  "steps": [
    "revoke_membership while target holds an active session and a report job",
    "target repeats calls"
  ],
  "expect": {
    "target_after_revoke": {
      "outcome": "denied",
      "error": "ORA-20100"
    },
    "report_download": "denied",
    "partial_mutation": 0
  },
  "rules": [
    "JF-SEC-001"
  ]
}
```
### SC-20 (enabled (UI witness needs FSAL, JF-UI-004 untested))
```json
{
  "scenario": "SC-20",
  "status": "enabled (UI witness needs FSAL, JF-UI-004 untested)",
  "actors": [
    "JF_N_CROWN_A"
  ],
  "steps": [
    "send forged navigation or action code to handle_ui_action",
    "use keyboard path"
  ],
  "expect": {
    "forged": {
      "outcome": "denied",
      "data_returned": 0
    },
    "keyboard_equivalent": "works"
  },
  "rules": [
    "JF-UI-004"
  ]
}
```
### SC-21 (enabled)
```json
{
  "scenario": "SC-21",
  "status": "enabled",
  "actors": [
    "JF_N_CROWN_A"
  ],
  "steps": [
    "two sessions read row_version n",
    "session 1 saves",
    "session 2 saves stale"
  ],
  "expect": {
    "stale_save": {
      "outcome": "denied",
      "error": "version_conflict"
    },
    "lost_update": 0,
    "rollback_atomic": true
  },
  "rules": [
    "JF-TXN-001",
    "JF-TXN-002"
  ]
}
```
