# WO-6E Small API gap fixes (budget: 10 minutes; progress file every 5)
Owner: one SQL agent (sole SQL writer). Orchestrator runs build/regression; you do NOT run build_forms.sh or FSAL.
Isolation + safe-scratch + pipefail rules apply (see sub-agents/README.md). No signed-rules edits.

## Contracts to change (new numbered patch sql/16_api_gaps.sql, mirrored per convention; run only that file)
1. `jf_workspace_api.list_document_versions` (sql/10, package spec+body): ADD `o_doc_ver_ids OUT jf_api.jf_types.t_num_tab` (the jf_doc_version primary keys, same order as o_ver_nos). Place it directly after `o_ver_nos`. Same authorization as today.
2. `jf_workspace_api.get_hearing_detail`: ADD `o_court_file_id OUT NUMBER` (hearing's court file id). Same authorization.
3. Callers: update the only form callers in forms/w6_documents.py (VERSION_IDS_AVAILABLE flag -> True, wire Release this version to the id) and forms/w6_hearing.py if needed. Edit sources only; do not build.
## Acceptance
- tests/wave6_api_tests.py extended: ids returned, ordered, match jf_doc_version rows visible to the caller; court file id equals the hearing's file; unauthorized caller still gets uniform ORA-20100.
- orchestrator `db` passes all suites (the orchestrator runs it, not you); you run only wave6_api_tests.py once.
## Report (max 10 lines): files, test counts, deviations.
