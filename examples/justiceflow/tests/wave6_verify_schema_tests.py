#!/usr/bin/env python3
"""
wave6_verify_schema_tests.py (CLI)
=====================================

Purpose:
    Proves the JF_VERIFY verification account (sql/15_verify_schema.sql, ADR-013) is test-only and read-only on live
    Oracle AI Database 26ai Free (oracle23ai-lite, FREEPDB1):
      * SELECT works on every allowed JF_VERIFY_V view.
      * INSERT / UPDATE / DELETE on views and base tables, and EXECUTE on API / security packages, are denied.
      * Restricted tables and restricted columns (narrative, assessment notes, comment text, contacts, documents,
        report scope and output) are not readable.
      * No EXEMPT ACCESS POLICY, no admin or system privileges, no roles, no grants to PUBLIC or any JFR_ role,
        the view owner cannot log in, VPD policies stay enabled and VPD-protected tables have no view.
    Writes nothing. The password comes from .env (JFLOW_VERIFY_PASSWORD) and is never printed.

Usage Examples:
    python3 examples/justiceflow/tests/wave6_verify_schema_tests.py
    python3 examples/justiceflow/tests/wave6_verify_schema_tests.py -k privileges
    python3 examples/justiceflow/tests/wave6_verify_schema_tests.py --json "$OFW_WORK_DIR/justiceflow/test-results/wave6/jf-wave6-verify.json"

Output / exit codes:
    One PASS/FAIL line per test with its rule IDs and a summary.
    0 = all passed, 1 = any test failed.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Callable, List, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))

import db_tests as base  # noqa: E402
from db_tests import ADMIN_PWD, errors, run, scalar  # noqa: E402
from oracle_session import Target  # noqa: E402

VERIFY_PWD = base.SETTINGS.get("JFLOW_VERIFY_PASSWORD") or ""
SQL_FILE = Path(__file__).resolve().parents[1] / "sql" / "15_verify_schema.sql"
VERIFY = "JF_VERIFY"

_orig_target = base.target


def _target(user: str) -> Target:
    if user.upper() == VERIFY:
        return Target(base.CONTAINER, "exec sqlplus -s -L /nolog\n", base.CONNECT, VERIFY, VERIFY_PWD)
    return _orig_target(user)


base.target = _target
if VERIFY_PWD:
    base.SECRETS.append(VERIFY_PWD)

TESTS: List[Tuple[str, List[str], Callable[[], Tuple[bool, str]]]] = []


def test(name: str, rules: List[str]):
    def wrap(fn: Callable[[], Tuple[bool, str]]):
        TESTS.append((name, rules, fn))
        return fn
    return wrap


def views() -> List[str]:
    out = run("ADMIN", "SELECT view_name FROM dba_views WHERE owner = 'JF_VERIFY_V' ORDER BY view_name;")
    return [ln.strip() for ln in out.splitlines() if ln.strip().startswith("JFV_")]


def denied(sql: str, codes: str) -> Tuple[bool, str]:
    """Run one statement as JF_VERIFY and require one of the Oracle error codes (| separated)."""
    block = sql.startswith(("BEGIN", "DECLARE"))
    out = run(VERIFY, sql + ("\n/" if block else "") + "\nROLLBACK;")
    found = errors(out)
    return any(c in found for c in codes.split("|")), (found[0] if found else "NO ERROR")


def admin_n(query: str) -> int:
    try:
        return int(scalar("ADMIN", query))
    except ValueError:
        return -1


@test("vf_views_selectable", ["JF-SEC-014", "JF-SEC-001"])
def _t_views() -> Tuple[bool, str]:
    vs = views()
    sel = "\n".join(f"SELECT '{v}=' || COUNT(*) FROM jf_verify_v.{v};" for v in vs)
    out = run(VERIFY, sel)
    found = errors(out)
    counts = {ln.split("=")[0]: ln.split("=")[1] for ln in out.splitlines() if ln.startswith("JFV_") and "=" in ln}
    ok = len(vs) >= 20 and not found and len(counts) == len(vs)
    return ok, f"views={len(vs)} selectable={len(counts)} errors={found} rows: " + ", ".join(
        f"{k[4:]}={v}" for k, v in sorted(counts.items()) if k in ("JFV_OUTBOX_EVENT", "JFV_WORKFLOW_EVENT", "JFV_MEMBERSHIP_COUNT", "JFV_HEARING"))


@test("vf_dml_and_execute_denied", ["JF-SEC-001", "JF-SEC-002"])
def _t_dml() -> Tuple[bool, str]:
    cases = {
        "insert view": ("INSERT INTO jf_verify_v.jfv_outbox_event (event_id) VALUES (1);", "ORA-01031|ORA-41900"),
        "update view": ("UPDATE jf_verify_v.jfv_hearing SET status = 'X';", "ORA-01031|ORA-41900"),
        "delete view": ("DELETE FROM jf_verify_v.jfv_workflow_event;", "ORA-01031|ORA-41900"),
        "insert base": ("INSERT INTO jf_data.jf_region (region_id) VALUES (999);", "ORA-00942|ORA-01031"),
        "update base": ("UPDATE jf_data.jf_hearing SET status = 'X';", "ORA-00942|ORA-01031"),
        "delete base": ("DELETE FROM jf_sec.jf_membership;", "ORA-00942|ORA-01031"),
        "truncate": ("TRUNCATE TABLE jf_data.jf_outbox_event;", "ORA-00942|ORA-01031"),
        "create table": ("CREATE TABLE jfv_probe (c NUMBER);", "ORA-01031|ORA-01950"),
        "execute police api": ("DECLARE v1 NUMBER; v2 VARCHAR2(60); BEGIN jf_api.jf_police_api.start_investigation('x', 'y', 'P2', v1, v2); END;", "PLS-00201|ORA-06550|ORA-01031|ORA-00905"),
        "execute review api": ("DECLARE v NUMBER; BEGIN jf_api.jf_review_api.confirm_instrument_and_release(1, 'I', 'K', v); END;", "PLS-00201|ORA-06550"),
        "execute handoff internal": ("DECLARE v NUMBER; BEGIN jf_api.jf_handoff_internal.deliver_rcc_to_crown(1, v); END;", "PLS-00201|ORA-06550"),
        "execute setter": ("BEGIN jf_sec.jf_handoff_pkg.begin_insert_case(1); END;", "PLS-00201|ORA-06550"),
        "execute sec pkg": ("BEGIN jf_sec.jf_sec_pkg.clear_context; END;", "PLS-00201|ORA-06550|PLS-00302"),
        "set context": ("BEGIN DBMS_SESSION.SET_CONTEXT('JF_HANDOFF_CTX', 'OP', 'INSERT_CASE'); END;", "ORA-01031"),
    }
    res = {k: denied(sql, codes) for k, (sql, codes) in cases.items()}
    ok = all(v[0] for v in res.values())
    return ok, "; ".join(f"{k}={v[1]}" for k, v in res.items())


@test("vf_restricted_tables_unreadable", ["JF-SEC-003", "JF-SEC-005", "JF-SEC-014"])
def _t_tables() -> Tuple[bool, str]:
    restricted = [
        "jf_data.jf_party_contacts_restricted", "jf_data.jf_party", "jf_data.jf_assessment_version",
        "jf_data.jf_police_report_version", "jf_data.jf_police_report", "jf_data.jf_police_investigation",
        "jf_data.jf_prosecution_case", "jf_data.jf_court_file", "jf_data.jf_document", "jf_data.jf_document_version",
        "jf_data.jf_supervisory_review", "jf_data.jf_information_response", "jf_data.jf_information_request",
        "jf_data.jf_report_job", "jf_data.jf_report_job_row", "jf_data.jf_report_allegation",
        "jf_data.jf_registry_receipt", "jf_data.jf_outbox_event", "jf_data.jf_hearing_outcome", "jf_sec.jf_app_principal",
        "jf_sec.jf_workflow_event", "jf_sec.jf_business_audit_event",
    ]
    res = {t: denied(f"SELECT COUNT(*) FROM {t};", "ORA-00942") for t in restricted}
    ok = all(v[0] for v in res.values())
    bad = [t for t, v in res.items() if not v[0]]
    return ok, f"{len(restricted)} base tables all ORA-00942 (no direct SELECT)" if ok else f"readable or odd: {bad}"


@test("vf_restricted_columns_absent_from_views", ["JF-SEC-005", "JF-SEC-014"])
def _t_columns() -> Tuple[bool, str]:
    probes = {
        "jfv_assessment_status.restricted_notes": "SELECT restricted_notes FROM jf_verify_v.jfv_assessment_status;",
        "jfv_supervisory_review.review_comment": "SELECT review_comment FROM jf_verify_v.jfv_supervisory_review;",
        "jfv_allegation_decision.reason_text": "SELECT reason_text FROM jf_verify_v.jfv_allegation_decision;",
        "jfv_allegation_status.summary_text": "SELECT summary_text FROM jf_verify_v.jfv_allegation_status;",
        "jfv_allegation_status.party_id": "SELECT party_id FROM jf_verify_v.jfv_allegation_status;",
        "jfv_crown_intake.reason_text": "SELECT reason_text FROM jf_verify_v.jfv_crown_intake;",
        "jfv_registry_receipt.clarification_note": "SELECT clarification_note FROM jf_verify_v.jfv_registry_receipt;",
        "jfv_report_job.scope_snapshot": "SELECT scope_snapshot FROM jf_verify_v.jfv_report_job;",
        "jfv_report_job.output_blob": "SELECT output_blob FROM jf_verify_v.jfv_report_job;",
        "jfv_business_audit.safe_detail": "SELECT safe_detail FROM jf_verify_v.jfv_business_audit;",
        "jfv_role_change.safe_detail": "SELECT safe_detail FROM jf_verify_v.jfv_role_change;",
        "jfv_hearing_outcome.reason_text": "SELECT reason_text FROM jf_verify_v.jfv_hearing_outcome;",
        "jfv_case_task.title_summary": "SELECT title_summary FROM jf_verify_v.jfv_case_task;",
        "jfv_access_request.reason_text": "SELECT reason_text FROM jf_verify_v.jfv_access_request;",
    }
    res = {k: denied(sql, "ORA-00904") for k, sql in probes.items()}
    forbidden = ("NARRATIVE", "RESTRICTED_NOTES", "CONTACT", "ADDRESS", "EMAIL", "BLOB", "REASON_TEXT", "REVIEW_COMMENT",
                 "SAFE_DETAIL", "SAFE_SUMMARY", "RESPONSE_TEXT", "PROMPT_TEXT", "SCOPE_SNAPSHOT", "DISPLAY_NAME", "TITLE_SUMMARY",
                 "SUMMARY_TEXT", "DESCRIPTION_TEXT", "CLARIFICATION_NOTE", "CONTENT_")
    pred = " OR ".join(f"column_name LIKE '%{w}%'" for w in forbidden)
    leaked = admin_n(f"SELECT COUNT(*) FROM dba_tab_columns WHERE owner = 'JF_VERIFY_V' AND ({pred})")
    ok = all(v[0] for v in res.values()) and leaked == 0
    return ok, f"{len(probes)} restricted columns give ORA-00904; view columns matching restricted name patterns={leaked}"


@test("vf_privileges_catalog_read_only", ["JF-SEC-001", "JF-SEC-002", "JF-SEC-010"])
def _t_privs() -> Tuple[bool, str]:
    sysp = scalar("ADMIN", "SELECT LISTAGG(privilege, ',') WITHIN GROUP (ORDER BY privilege) FROM dba_sys_privs WHERE grantee = 'JF_VERIFY'")
    owner_sys = admin_n("SELECT COUNT(*) FROM dba_sys_privs WHERE grantee = 'JF_VERIFY_V'")
    roles = admin_n("SELECT COUNT(*) FROM dba_role_privs WHERE grantee IN ('JF_VERIFY', 'JF_VERIFY_V')")
    exempt = admin_n("SELECT COUNT(*) FROM dba_sys_privs WHERE privilege = 'EXEMPT ACCESS POLICY' AND grantee IN ('JF_VERIFY', 'JF_VERIFY_V', 'PUBLIC')")
    exempt_roles = admin_n(
        "SELECT COUNT(*) FROM dba_sys_privs WHERE privilege IN ('EXEMPT ACCESS POLICY', 'EXEMPT REDACTION POLICY') "
        "AND grantee IN (SELECT granted_role FROM dba_role_privs WHERE grantee = 'JF_VERIFY')")
    anyp = admin_n("SELECT COUNT(*) FROM dba_sys_privs WHERE grantee IN ('JF_VERIFY', 'JF_VERIFY_V') AND (privilege LIKE '%ANY%' OR privilege LIKE '%DBA%' OR privilege LIKE 'ALTER SYSTEM')")
    non_select = admin_n("SELECT COUNT(*) FROM dba_tab_privs WHERE grantee = 'JF_VERIFY' AND (privilege != 'SELECT' OR owner != 'JF_VERIFY_V')")
    selects = admin_n("SELECT COUNT(*) FROM dba_tab_privs WHERE grantee = 'JF_VERIFY' AND privilege = 'SELECT' AND owner = 'JF_VERIFY_V'")
    view_cnt = admin_n("SELECT COUNT(*) FROM dba_views WHERE owner = 'JF_VERIFY_V'")
    col_privs = admin_n("SELECT COUNT(*) FROM dba_col_privs WHERE grantee = 'JF_VERIFY'")
    session_roles = scalar("JF_VERIFY", "SELECT NVL(LISTAGG(role, ',') WITHIN GROUP (ORDER BY role), 'NONE') FROM session_roles")
    session_privs = scalar("JF_VERIFY", "SELECT LISTAGG(privilege, ',') WITHIN GROUP (ORDER BY privilege) FROM session_privs")
    auth = scalar("ADMIN", "SELECT authentication_type FROM dba_users WHERE username = 'JF_VERIFY_V'")
    is_dba = admin_n("SELECT COUNT(*) FROM dba_role_privs WHERE granted_role = 'DBA' AND grantee IN ('JF_VERIFY', 'JF_VERIFY_V')")
    ok = (sysp == "CREATE SESSION" and owner_sys == 0 and roles == 0 and exempt == 0 and exempt_roles == 0 and anyp == 0
          and non_select == 0 and selects == view_cnt and col_privs == 0 and session_roles == "NONE"
          and session_privs == "CREATE SESSION" and auth == "NONE" and is_dba == 0)
    return ok, (f"sys_privs={sysp} owner_sys_privs={owner_sys} roles={roles} exempt={exempt}/{exempt_roles} any_or_dba_privs={anyp} "
                f"non_select_or_foreign_object_grants={non_select} view_selects={selects}/{view_cnt} column_grants={col_privs} "
                f"session_roles={session_roles} session_privs={session_privs} view_owner_authentication={auth}")


@test("vf_not_reachable_from_runtime", ["JF-SEC-001", "JF-SEC-002"])
def _t_runtime() -> Tuple[bool, str]:
    to_public = admin_n("SELECT COUNT(*) FROM dba_tab_privs WHERE owner = 'JF_VERIFY_V' AND grantee = 'PUBLIC'")
    to_others = scalar("ADMIN", "SELECT NVL(LISTAGG(DISTINCT grantee, ',') WITHIN GROUP (ORDER BY grantee), 'NONE') FROM dba_tab_privs "
                                "WHERE owner = 'JF_VERIFY_V' AND grantee NOT IN ('JF_VERIFY', 'JF_VERIFY_V')")
    to_roles = admin_n("SELECT COUNT(*) FROM dba_tab_privs p WHERE p.owner = 'JF_VERIFY_V' AND p.grantee IN (SELECT role FROM dba_roles)")
    verify_in_roles = admin_n("SELECT COUNT(*) FROM dba_role_privs WHERE grantee = 'JF_VERIFY'")
    base_to_verify = admin_n("SELECT COUNT(*) FROM dba_tab_privs WHERE grantee = 'JF_VERIFY' AND owner IN ('JF_DATA', 'JF_SEC', 'JF_API')")
    persona = base.run("JF_N_POL_A", "SELECT COUNT(*) FROM jf_verify_v.jfv_outbox_event;")
    persona_denied = "ORA-00942" in persona
    forms_usage = 0
    for p in (Path(__file__).resolve().parents[1] / "forms", Path(__file__).resolve().parents[1] / "components"):
        if p.exists():
            for f in p.rglob("*"):
                if f.is_file() and f.suffix.lower() in (".xml", ".sql", ".pls", ".java", ".json", ".txt", ".pll", ".tmpl"):
                    try:
                        if "JF_VERIFY" in f.read_text(encoding="utf-8", errors="ignore").upper():
                            forms_usage += 1
                    except OSError:
                        pass
    api_src = sum(1 for n in ("07_api_types_and_core.sql", "08_api_court_and_ops.sql", "09_api_grants.sql", "10_api_workspace.sql",
                              "11_api_casework.sql", "12_api_handoff.sql", "14_api_handoff_trusted.sql")
                  if "JF_VERIFY" in (SQL_FILE.parent / n).read_text(encoding="utf-8").upper())
    ok = (to_public == 0 and to_others == "NONE" and to_roles == 0 and verify_in_roles == 0 and base_to_verify == 0
          and persona_denied and forms_usage == 0 and api_src == 0)
    return ok, (f"grants_to_public={to_public} grants_to_other_grantees={to_others} grants_to_roles={to_roles} verify_roles={verify_in_roles} "
                f"base_or_api_grants_to_verify={base_to_verify} persona_JF_N_POL_A_select={'ORA-00942' if persona_denied else 'ALLOWED'} "
                f"forms_or_components_mentioning_JF_VERIFY={forms_usage} api_sources_mentioning_JF_VERIFY={api_src}")


@test("vf_vpd_still_applies_no_view_on_protected_tables", ["JF-SEC-003", "JF-SEC-010"])
def _t_vpd() -> Tuple[bool, str]:
    pol = scalar("ADMIN", "SELECT COUNT(*) || '/' || SUM(CASE WHEN enable = 'YES' THEN 1 ELSE 0 END) FROM dba_policies WHERE object_owner = 'JF_DATA'")
    protected = ["JF_COURT_FILE", "JF_DOCUMENT", "JF_PARTY_CONTACTS_RESTRICTED", "JF_POLICE_INVESTIGATION", "JF_POLICE_REPORT", "JF_PROSECUTION_CASE"]
    names = ",".join(f"'{p}'" for p in protected)
    on_protected = admin_n(f"SELECT COUNT(*) FROM dba_dependencies WHERE owner = 'JF_VERIFY_V' AND referenced_owner = 'JF_DATA' AND referenced_name IN ({names})")
    exempt_any = admin_n("SELECT COUNT(*) FROM dba_sys_privs WHERE privilege = 'EXEMPT ACCESS POLICY' AND (grantee LIKE 'JF%' OR grantee = 'PUBLIC')")
    total, enabled = pol.split("/") if "/" in pol else ("-1", "-2")
    ok = total == enabled and int(total) >= 7 and on_protected == 0 and exempt_any == 0
    return ok, f"policies on JF_DATA enabled={enabled}/{total} views_depending_on_VPD_tables={on_protected} EXEMPT ACCESS POLICY grants to JF%/PUBLIC={exempt_any}"


@test("vf_source_invariants", ["JF-SEC-001", "JF-SEC-002"])
def _t_source() -> Tuple[bool, str]:
    text = SQL_FILE.read_text(encoding="utf-8")
    non_ascii = sum(1 for ch in text if ord(ch) > 127)
    up = text.upper()
    bad = [w for w in ("EXEMPT ACCESS POLICY", "GRANT DBA", "TO PUBLIC", "GRANT INSERT", "GRANT UPDATE", "GRANT DELETE", "GRANT EXECUTE",
                       "ANY TABLE", "GRANT CREATE TABLE", "GRANT CONNECT", "TO JFR_") if w in up]
    # exempt mentions in comments are allowed; strip comment lines before checking that one
    code = "\n".join(ln for ln in up.splitlines() if not ln.strip().startswith("--"))
    bad_code = [w for w in bad if w in code]
    no_pwd = "&VERIFY_PWD" in up and "IDENTIFIED BY \"&VERIFY_PWD\"" in up
    env_ignored = scalar("ADMIN", "SELECT 'x' FROM dual") != ""  # session sanity
    import subprocess
    ign = subprocess.run(["git", "check-ignore", "-q", ".env"], cwd=str(Path(__file__).resolve().parents[3])).returncode == 0
    ok = non_ascii == 0 and not bad_code and no_pwd and ign and bool(VERIFY_PWD) and env_ignored
    return ok, f"non_ascii={non_ascii} forbidden_tokens_in_code={bad_code} password_via_substitution_only={no_pwd} env_git_ignored={ign} verify_password_present={bool(VERIFY_PWD)}"


def main() -> int:
    ap = argparse.ArgumentParser(description="JusticeFlow JF_VERIFY read-only verification schema tests (ADR-013)")
    ap.add_argument("-k", dest="pattern", default="", help="run only tests matching substring")
    ap.add_argument("--json", dest="json_path", default="", help="write JSON results compatible with manage_rules.py")
    args = ap.parse_args()

    if not ADMIN_PWD or not VERIFY_PWD:
        print("FAIL: missing DB_PASSWORD/ORACLE_PWD or JFLOW_VERIFY_PASSWORD in .env", file=sys.stderr)
        return 1

    results = []
    passed = failed = 0
    for name, rules, fn in TESTS:
        if args.pattern and args.pattern.lower() not in name.lower():
            continue
        try:
            good, detail = fn()
        except Exception as exc:  # a crashing test is a failing test
            good, detail = False, f"exception {type(exc).__name__}: {exc}"
        if good:
            passed += 1
        else:
            failed += 1
        print(f"[{'PASS' if good else 'FAIL'}] {name} ({','.join(rules)}): {detail}")
        results.append({"name": name, "rules": rules, "passed": good, "detail": detail})

    print(f"\nSUMMARY: {passed}/{passed + failed} passed, {failed} failed")

    if args.json_path:
        out_path = Path(args.json_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps({"suite": "justiceflow-wave6-verify", "results": results}, indent=2))
        print(f"JSON written: {out_path}")

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
