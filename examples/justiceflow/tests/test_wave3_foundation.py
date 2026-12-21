#!/usr/bin/env python3
"""JusticeFlow Wave 3 Foundation verification suite.

Checks:
1. 0 invalid objects across JF_DATA, JF_SEC, JF_API
2. 0 direct base-table grants to runtime roles/users, 0 PUBLIC grants, 0 ANY/DBA/EXEMPT ACCESS POLICY privileges
3. All 6 active DBMS_RLS policies confirmed in DBA_POLICIES
4. Direct SELECT/UPDATE/DELETE denied (ORA-00942) across 7 distinct personas
5. Append-only audit triggers block UPDATE/DELETE (rolled back)
6. Smoke-seed counts & invariants: 3 regions, 4 police units, 5 court locations, >=8 courtrooms,
   22 runtime principals, 20 curated fixtures (JF-DEMO-001..020), >=40 allegations, >=30 doc versions,
   JF_N_CROWN_SUP region = NORTH, 0 non-ASCII em-dashes in seeded text.
"""

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPTS_DIR = REPO_ROOT / "plugins/oracle-forms/.apm/skills/working-with-oracle-database-objects/scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from oracle_session import Target, exec_sqlplus, load_settings  # noqa: E402


def make_target(settings: dict, user: str, password: str) -> Target:
    service = settings.get("DB_SERVICE", "FREEPDB1")
    return Target(
        container=settings.get("OFW_DB_CONTAINER", "oracle23ai-lite"),
        shell_prefix="exec sqlplus -s -L /nolog\n",
        connect=f"localhost/{service}",
        user=user,
        password=password,
    )


def run_sql(target: Target, sql: str, secrets: list[str]) -> tuple[int, str]:
    header = (
        "SET HEADING OFF FEEDBACK OFF PAGESIZE 0 LINESIZE 32767 TRIMSPOOL ON TAB OFF ECHO OFF VERIFY OFF\n"
        "WHENEVER SQLERROR EXIT 1\n"
    )
    return exec_sqlplus(target, header + sql + "\nEXIT 0;\n", secrets=secrets, timeout=60)


def query_scalar(target: Target, query: str, secrets: list[str]) -> str:
    rc, out = run_sql(target, query.rstrip(";") + ";", secrets)
    assert rc == 0, f"SQL failed (rc={rc}):\n{out}"
    lines = [ln.strip() for ln in out.splitlines() if ln.strip()]
    return lines[-1] if lines else ""


def main() -> int:
    settings = load_settings()
    admin_user = settings.get("DB_USER", "SYSTEM")
    admin_pwd = settings.get("DB_PASSWORD") or settings.get("ORACLE_PWD")
    test_pwd = settings.get("JFLOW_TEST_PASSWORD")
    if not admin_pwd or not test_pwd:
        print("FAIL: missing DB_PASSWORD/ORACLE_PWD or JFLOW_TEST_PASSWORD in .env", file=sys.stderr)
        return 1

    secrets = [admin_pwd, test_pwd]
    admin = make_target(settings, admin_user, admin_pwd)
    checks: list[tuple[str, bool, str]] = []

    def check(name: str, ok: bool, detail: str) -> None:
        checks.append((name, ok, detail))
        status = "PASS" if ok else "FAIL"
        print(f"[{status}] {name}: {detail}")

    # 1. Invalid objects across JF_DATA, JF_SEC, JF_API
    inv_cnt = int(query_scalar(
        admin,
        "SELECT COUNT(*) FROM dba_objects WHERE owner IN ('JF_DATA','JF_SEC','JF_API') AND status != 'VALID'",
        secrets,
    ))
    check("invalid_objects", inv_cnt == 0, f"count={inv_cnt}")

    # 2. Zero direct base-table grants to runtime roles/users (JFR_* or JF_* runtime)
    bad_tab_grants = int(query_scalar(
        admin,
        """SELECT COUNT(*)
             FROM dba_tab_privs
            WHERE owner IN ('JF_DATA','JF_SEC')
              AND (grantee LIKE 'JFR\\_%' ESCAPE '\\'
                   OR (grantee LIKE 'JF\\_%' ESCAPE '\\'
                       AND grantee NOT IN ('JF_DATA','JF_SEC','JF_API','JF_VERIFY_V')))""",
        secrets,
    ))
    check("zero_base_table_grants", bad_tab_grants == 0, f"count={bad_tab_grants}")

    # 3. Zero PUBLIC grants on JF_* schemas
    pub_grants = int(query_scalar(
        admin,
        "SELECT COUNT(*) FROM dba_tab_privs WHERE owner IN ('JF_DATA','JF_SEC','JF_API') AND grantee = 'PUBLIC'",
        secrets,
    ))
    check("zero_public_grants", pub_grants == 0, f"count={pub_grants}")

    # 4. Zero ANY / DBA / EXEMPT ACCESS POLICY privileges on JF_* / JFR_*
    bad_sys = int(query_scalar(
        admin,
        """SELECT COUNT(*)
             FROM dba_sys_privs
            WHERE (grantee LIKE 'JF\\_%' ESCAPE '\\' OR grantee LIKE 'JFR\\_%' ESCAPE '\\')
              AND (privilege LIKE '%ANY%' OR privilege = 'EXEMPT ACCESS POLICY')""",
        secrets,
    ))
    bad_dba = int(query_scalar(
        admin,
        """SELECT COUNT(*)
             FROM dba_role_privs
            WHERE (grantee LIKE 'JF\\_%' ESCAPE '\\' OR grantee LIKE 'JFR\\_%' ESCAPE '\\')
              AND granted_role IN ('DBA','EXP_FULL_DATABASE','IMP_FULL_DATABASE')""",
        secrets,
    ))
    check("zero_dangerous_sys_privs", bad_sys == 0 and bad_dba == 0, f"sys_privs={bad_sys}, dba_roles={bad_dba}")

    # 5. All 6 active DBMS_RLS policies confirmed in DBA_POLICIES
    pol_cnt = int(query_scalar(
        admin,
        """SELECT COUNT(*)
             FROM dba_policies
            WHERE object_owner = 'JF_DATA'
              AND policy_name IN (
                'JF_VPD_POL_INV','JF_VPD_POL_RPT','JF_VPD_PROS_CASE',
                'JF_VPD_COURT_FILE','JF_VPD_DOCUMENT','JF_VPD_PARTY_CONTACT'
              )
              AND enable = 'YES'""",
        secrets,
    ))
    check("vpd_policies_active", pol_cnt == 6, f"active={pol_cnt}/6")

    # 6. Direct SELECT/UPDATE/DELETE denied (ORA-00942) across 7 distinct personas
    personas = [
        "JF_N_POL_A",
        "JF_N_INTAKE",
        "JF_N_CROWN_A",
        "JF_N_CROWN_SUP",
        "JF_N_REGISTRY",
        "JF_N_AUDITOR",
        "JF_REPORT_SVC",
    ]
    denied_ok = 0
    denied_details = []
    for p in personas:
        pt = make_target(settings, p, test_pwd)
        rc_s, out_s = run_sql(pt, "SELECT COUNT(*) FROM jf_data.jf_prosecution_case;", secrets)
        rc_u, out_u = run_sql(pt, "UPDATE jf_data.jf_prosecution_case SET row_version = row_version;", secrets)
        rc_d, out_d = run_sql(pt, "DELETE FROM jf_sec.jf_business_audit_event;", secrets)
        ok_p = (
            rc_s != 0 and "ORA-00942" in out_s
            and rc_u != 0 and "ORA-00942" in out_u
            and rc_d != 0 and "ORA-00942" in out_d
        )
        if ok_p:
            denied_ok += 1
        else:
            denied_details.append(f"{p}(s={rc_s},u={rc_u},d={rc_d})")
    check(
        "direct_dml_denied_7_personas",
        denied_ok == len(personas),
        f"{denied_ok}/{len(personas)} denied with ORA-00942" + (f" failures={denied_details}" if denied_details else ""),
    )

    # 7. Append-only audit triggers block UPDATE and DELETE
    rc_trg, out_trg = run_sql(
        admin,
        """SET SERVEROUTPUT ON
           DECLARE
             v_blocked PLS_INTEGER := 0;
             PROCEDURE try_exec(p_sql VARCHAR2) IS
             BEGIN
               EXECUTE IMMEDIATE p_sql;
             EXCEPTION
               WHEN OTHERS THEN
                 IF SQLCODE = -20914 THEN
                   v_blocked := v_blocked + 1;
                 ELSE
                   RAISE;
                 END IF;
             END;
           BEGIN
             try_exec('UPDATE jf_sec.jf_business_audit_event SET safe_detail = ''X'' WHERE audit_id = 1');
             try_exec('DELETE FROM jf_sec.jf_business_audit_event WHERE audit_id = 1');
             try_exec('UPDATE jf_sec.jf_access_audit_event SET internal_code = ''X'' WHERE access_audit_id = 1');
             try_exec('DELETE FROM jf_sec.jf_access_audit_event WHERE access_audit_id = 1');
             try_exec('UPDATE jf_sec.jf_workflow_event SET command_code = ''X'' WHERE wf_event_id = 1');
             try_exec('DELETE FROM jf_sec.jf_workflow_event WHERE wf_event_id = 1');
             try_exec('UPDATE jf_sec.jf_role_change_event SET safe_detail = ''X'' WHERE role_event_id = 1');
             try_exec('DELETE FROM jf_sec.jf_role_change_event WHERE role_event_id = 1');
             ROLLBACK;
             DBMS_OUTPUT.PUT_LINE(v_blocked);
           END;
           /""",
        secrets,
    )
    blocked_lines = [ln.strip() for ln in out_trg.splitlines() if ln.strip().isdigit()]
    blocked_cnt = int(blocked_lines[-1]) if blocked_lines else -1
    check("append_only_audit_triggers", rc_trg == 0 and blocked_cnt == 8, f"blocked={blocked_cnt}/8")

    # 8. Smoke-seed counts & invariants
    regions = int(query_scalar(admin, "SELECT COUNT(*) FROM jf_data.jf_region", secrets))
    check("seed_regions", regions == 3, f"count={regions}")

    pol_units = int(query_scalar(admin, "SELECT COUNT(*) FROM jf_data.jf_org_unit WHERE unit_type = 'POLICE_DETACHMENT'", secrets))
    check("seed_police_units", pol_units == 4, f"count={pol_units}")

    locs = int(query_scalar(admin, "SELECT COUNT(*) FROM jf_data.jf_court_location", secrets))
    check("seed_court_locations", locs == 5, f"count={locs}")

    rooms = int(query_scalar(admin, "SELECT COUNT(*) FROM jf_data.jf_courtroom", secrets))
    check("seed_courtrooms", rooms >= 8, f"count={rooms}")

    principals = int(query_scalar(admin, "SELECT COUNT(*) FROM jf_sec.jf_app_principal", secrets))
    check("seed_principals", principals == 22, f"count={principals}")

    fixtures = int(query_scalar(
        admin,
        "SELECT COUNT(*) FROM jf_data.jf_crown_intake "
        "WHERE NVL(agency_ref, '-') NOT LIKE 'RCC-DEMO-SLICE-%' AND NVL(agency_ref, '-') NOT LIKE 'RCC-DEMO7-%'",  # Wave 7 demo data is identified, not baseline
        secrets,
    ))
    vpd_forms_user_rows = int(query_scalar(
        admin,
        "SELECT COUNT(*) FROM jf_data.jf_prosecution_case",
        secrets,
    ))
    check("vpd_fail_closed_forms_user", vpd_forms_user_rows == 0, f"visible_rows={vpd_forms_user_rows}")
    check("seed_curated_fixtures", fixtures == 20, f"count={fixtures}")

    allegations = int(query_scalar(admin, "SELECT COUNT(*) FROM jf_data.jf_allegation", secrets))
    check("seed_allegations", allegations >= 40, f"count={allegations}")

    doc_versions = int(query_scalar(admin, "SELECT COUNT(*) FROM jf_data.jf_document_version", secrets))
    check("seed_doc_versions", doc_versions >= 30, f"count={doc_versions}")

    sup_region = query_scalar(
        admin,
        """SELECT m.region_code
             FROM jf_sec.jf_app_principal p
             JOIN jf_sec.jf_membership m ON m.principal_id = p.principal_id
            WHERE p.db_username = 'JF_N_CROWN_SUP'
              AND m.active_flag = 'Y'""",
        secrets,
    )
    check("crown_sup_region_north", sup_region == "NORTH", f"region={sup_region}")

    em_dash_cnt = int(query_scalar(
        admin,
        """SELECT (
             SELECT COUNT(*) FROM jf_data.jf_police_investigation WHERE INSTR(title_summary, UNISTR('\\2014')) > 0
           ) + (
             SELECT COUNT(*) FROM jf_data.jf_allegation WHERE INSTR(summary_text, UNISTR('\\2014')) > 0
           ) + (
             SELECT COUNT(*) FROM jf_sec.jf_app_principal WHERE INSTR(display_name, UNISTR('\\2014')) > 0
           ) FROM dual""",
        secrets,
    ))
    check("seed_zero_em_dashes", em_dash_cnt == 0, f"count={em_dash_cnt}")

    passed = sum(1 for _, ok, _ in checks if ok)
    total = len(checks)
    print(f"\nSummary: {passed}/{total} checks passed.")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
