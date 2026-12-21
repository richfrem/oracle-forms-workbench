#!/usr/bin/env python3
"""
wave7_report_dataset_tests.py (CLI)
=====================================

Purpose:
    Wave 7 (WO-7G) tests for the richer, requester-scoped report datasets produced by
    sql/20_report_datasets.sql (PACKAGE BODY jf_api.jf_report_api). Run AFTER the orchestrator has deployed sql/20.
    Every report job is created as a persona, claimed as JF_REPORT_SVC through the existing API and read with
    get_claimed_rows; the tests assert the fixed 10 column contract (docs/REPORT_CONTRACTS.md), region/location
    isolation (North versus Coast), zero rows for a requester without the entitlement, ISS-034 scope for
    CASE_AUDIT_HISTORY and RECORDS_RETENTION, and the unchanged claim/token/single-use denials (ORA-20100).
    Reuses the helpers of db_tests.py (imported lazily so --list needs no database or .env).

Usage Examples:
    python3 examples/justiceflow/tests/wave7_report_dataset_tests.py --list
    python3 examples/justiceflow/tests/wave7_report_dataset_tests.py
    python3 examples/justiceflow/tests/wave7_report_dataset_tests.py -k audit
    python3 examples/justiceflow/tests/wave7_report_dataset_tests.py --json "$OFW_WORK_DIR/justiceflow/test-results/wave7/jf-wave7-report-datasets.json"

Output / exit codes:
    One PASS/FAIL line per test and a summary. 0 = all passed, 1 = any failed. --list prints test names and exits 0.

State handling (re-runnable):
    Jobs created by a test are removed again (job rows then jobs) by the admin account in a finally block.
"""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Callable, Dict, List, Optional, Set, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))

SQL_FILE = Path(__file__).resolve().parents[1] / "sql" / "20_report_datasets.sql"
COLS = 10
ROW_TYPES: Dict[str, Set[str]] = {
    "QUEUE_AGING": {"DETAIL", "BAND", "TOTAL"},
    "CROWN_PIPELINE": {"STAGE", "DETAIL", "TOTAL"},
    "DAILY_DOCKET": {"DETAIL", "DAY", "TOTAL"},
    "ROOM_UTILIZATION": {"DETAIL", "ROOM"},
    "CASE_AUDIT_HISTORY": {"DETAIL", "OUTCOME", "TOTAL"},
    "RECORDS_RETENTION": {"HOLD", "REVIEW", "TOTAL"},
}
PERSONA = {
    "QUEUE_AGING": ("JF_N_CROWN_A", "JF_C_CROWN_A"),
    "CROWN_PIPELINE": ("JF_N_CROWN_A", "JF_C_CROWN_A"),
    "DAILY_DOCKET": ("JF_N_SCHED_A", "JF_C_SCHED_A"),
    "ROOM_UTILIZATION": ("JF_N_SCHED_A", "JF_C_SCHED_A"),
    "CASE_AUDIT_HISTORY": ("JF_N_AUDITOR", None),
    "RECORDS_RETENTION": ("JF_N_RECORDS", None),
}

TESTS: List[Tuple[str, List[str], Callable[[], Tuple[bool, str]]]] = []
_BASE = None


def test(name: str, rules: List[str]):
    def wrap(fn: Callable[[], Tuple[bool, str]]):
        TESTS.append((name, rules, fn))
        return fn
    return wrap


def B():
    """Lazy import of db_tests so that --list works without .env or a database."""
    global _BASE
    if _BASE is None:
        import db_tests as base  # noqa: WPS433
        _BASE = base
    return _BASE


def run_job(actor: str, code: str) -> Tuple[Optional[int], List[str], str]:
    """Create as actor, claim and read as JF_REPORT_SVC, complete. Returns (job_id, summary rows, raw output)."""
    b = B()
    out_c = b.run(actor, f"""DECLARE v_jid NUMBER;
        BEGIN jf_api.jf_report_api.create_job('{code}', 900, v_jid); COMMIT;
        DBMS_OUTPUT.PUT_LINE('JID=' || v_jid); END; /""")
    m = re.search(r"JID=(\d+)", out_c)
    if not m:
        return None, [], out_c
    jid = int(m.group(1))
    out = b.run("JF_REPORT_SVC", f"""DECLARE v_tok VARCHAR2(64); v_h VARCHAR2(64);
        BEGIN
          jf_api.jf_report_api.claim_job({jid}, v_tok);
          FOR r IN (SELECT summary_text, scope_code, ref_id, ref_code, status_code, metric_num
                      FROM TABLE(jf_api.jf_report_api.get_claimed_rows({jid}, v_tok)) ORDER BY seq_no) LOOP
            DBMS_OUTPUT.PUT_LINE('ROW:' || r.summary_text);
            DBMS_OUTPUT.PUT_LINE('MAP:' || r.scope_code || '|' || r.ref_id || '|' || r.ref_code || '|' || r.status_code || '|' || r.metric_num);
          END LOOP;
            SELECT LOWER(STANDARD_HASH('{code}:' || {jid}, 'SHA256')) INTO v_h FROM dual;
          jf_api.jf_report_api.complete_job({jid}, v_tok, v_h);
          COMMIT;
          DBMS_OUTPUT.PUT_LINE('DONE');
        END; /""")
    rows = [ln[4:].rstrip("\r") for ln in out.splitlines() if ln.startswith("ROW:")]
    return jid, rows, out


def cleanup(job_ids: List[int]) -> None:
    ids = [str(j) for j in job_ids if j]
    if ids:
        lst = ",".join(ids)
        B().run("ADMIN", f"""DELETE FROM jf_data.jf_report_job_row WHERE job_id IN ({lst});
            DELETE FROM jf_data.jf_report_job WHERE job_id IN ({lst});
            COMMIT;""")


def split(rows: List[str]) -> List[List[str]]:
    return [r.split("~") for r in rows]


def detail_refs(rows: List[str], types=("DETAIL", "HOLD", "REVIEW")) -> Set[str]:
    return {c[2] for c in split(rows) if c[0] in types}


# ---------------------------------------------------------------------------
@test("w7_sql20_source_invariants", ["JF-SEC-011", "JF-RPT-001"])
def _t_source() -> Tuple[bool, str]:
    text = SQL_FILE.read_text(encoding="utf-8")
    try:
        text.encode("ascii")
    except UnicodeEncodeError:
        return False, "non-ASCII character in sql/20"
    stmts = re.findall(r"^CREATE\s+(?:OR\s+REPLACE\s+)?(\w+(?:\s+BODY)?)\s+(\S+)", text, flags=re.M | re.I)
    if [(a.upper(), b.lower()) for a, b in stmts] != [("PACKAGE BODY", "jf_api.jf_report_api")]:
        return False, f"sql/20 must own only the package body, found {stmts}"
    for bad in ("exempt access policy", "grant ", "dbms_rls", "to public"):
        hits = [ln for ln in text.splitlines() if bad in ln.lower() and not ln.lstrip().startswith("--")]
        if hits:
            return False, f"forbidden construct {bad!r}: {hits[0].strip()[:80]}"
    for needed in ("raise_public_denial(v_user, 'JF-SEC-011', 'NON_WORKER_CLAIM'",
                   "JOB_NOT_PENDING_OR_EXPIRED", "INVALID_CLAIM_TOKEN", "WORKER_CANNOT_CREATE_JOB",
                   "set_claim_context", "clear_claim_context"):
        if needed not in text:
            return False, f"missing preserved control {needed}"
    return True, "owns only jf_report_api body; ASCII; no grants/EXEMPT; claim controls present"


@test("w7_columns_contract_all_codes", ["JF-RPT-001"])
def _t_columns() -> Tuple[bool, str]:
    jobs: List[int] = []
    notes = []
    try:
        for code, (north, _coast) in PERSONA.items():
            jid, rows, out = run_job(north, code)
            if jid:
                jobs.append(jid)
            if "DONE" not in out:
                return False, f"{code}: job did not complete: {out.strip()[:200]}"
            for r in rows:
                cols = r.split("~")
                if len(cols) != COLS:
                    return False, f"{code}: expected {COLS} columns, got {len(cols)}: {r[:120]}"
                if cols[0] not in ROW_TYPES[code]:
                    return False, f"{code}: unexpected ROW_TYPE {cols[0]}"
                if not re.match(r"^-?\d+$", cols[1]):
                    return False, f"{code}: REF_ID not numeric: {r[:80]}"
                if not re.match(r"^-?\d+(\.\d+)?$", cols[4]):
                    return False, f"{code}: METRIC not numeric: {r[:80]}"
                try:
                    r.encode("ascii")
                except UnicodeEncodeError:
                    return False, f"{code}: non-ASCII in row"
            notes.append(f"{code}={len(rows)}")
        return True, "10 columns, row types, numeric ref/metric, ASCII; rows " + " ".join(notes)
    finally:
        cleanup(jobs)


@test("w7_object_mapping_matches_row", ["JF-RPT-001"])
def _t_mapping() -> Tuple[bool, str]:
    jid, rows, out = run_job("JF_N_CROWN_A", "QUEUE_AGING")
    try:
        maps = [ln[4:] for ln in out.splitlines() if ln.startswith("MAP:")]
        if len(maps) != len(rows):
            return False, f"row/map count mismatch {len(rows)}/{len(maps)}"
        for r, m in zip(rows, maps):
            c = r.split("~")
            scope, ref_id, ref_code, status, _metric = m.split("|", 4)
            if scope != "NORTH" or ref_id != c[1] or ref_code != c[2] or status != c[3]:
                return False, f"mapping mismatch: {r[:80]} vs {m[:80]}"
        return True, f"{len(rows)} rows mapped (scope NORTH, ref_id=col2, ref_code=col3, status=col4)"
    finally:
        cleanup([jid] if jid else [])


@test("w7_queue_aging_north_vs_coast_isolation", ["JF-SEC-003", "JF-SEC-004"])
def _t_queue_scope() -> Tuple[bool, str]:
    jn, rn, _ = run_job("JF_N_CROWN_A", "QUEUE_AGING")
    jc, rc, _ = run_job("JF_C_CROWN_A", "QUEUE_AGING")
    try:
        north_refs, coast_refs = detail_refs(rn), detail_refs(rc)
        if north_refs & coast_refs:
            return False, f"overlap North/Coast: {sorted(north_refs & coast_refs)[:3]}"
        # every returned case must belong to the requester's region (admin check)
        for refs, region in ((north_refs, "NORTH"), (coast_refs, "COAST")):
            if not refs:
                continue
            lst = ",".join("'" + r + "'" for r in refs)
            bad = B().scalar("ADMIN", f"""SELECT COUNT(*) FROM jf_data.jf_prosecution_case c
                JOIN jf_data.jf_region g ON g.region_id = c.region_id
                WHERE c.correlation_id IN ({lst}) AND g.region_code != '{region}'""")
            if bad != "0":
                return False, f"{region} job returned {bad} cases outside the region"
        for c in split(rn):
            if c[0] == "DETAIL" and c[5] not in ("0-7", "8-14", "15-30", "31+"):
                return False, f"bad AGE_BAND {c[5]}"
        return True, f"North {len(north_refs)} cases, Coast {len(coast_refs)} cases, no overlap, bands valid"
    finally:
        cleanup([x for x in (jn, jc) if x])


@test("w7_docket_and_rooms_location_isolation", ["JF-SEC-003", "JF-SEC-010"])
def _t_docket_scope() -> Tuple[bool, str]:
    jobs: List[int] = []
    try:
        jn, rn, _ = run_job("JF_N_SCHED_A", "DAILY_DOCKET")
        jc, rc, _ = run_job("JF_C_SCHED_A", "DAILY_DOCKET")
        jobs += [x for x in (jn, jc) if x]
        n_refs, c_refs = detail_refs(rn), detail_refs(rc)
        if n_refs & c_refs:
            return False, f"docket overlap {sorted(n_refs & c_refs)[:3]}"
        for refs, loc in ((n_refs, "N_CRT_NORTHRIDGE"), (c_refs, "C_CRT_HARBOUR")):
            if refs:
                lst = ",".join("'" + r + "'" for r in refs)
                bad = B().scalar("ADMIN", f"""SELECT COUNT(*) FROM jf_data.jf_court_file f
                    JOIN jf_data.jf_court_location l ON l.location_id = f.location_id
                    WHERE f.court_file_ref IN ({lst}) AND l.location_code != '{loc}'""")
                if bad != "0":
                    return False, f"{loc} docket has {bad} files from another location"
        for c in split(rn):
            if c[0] == "DETAIL" and not (re.match(r"^\d{4}-\d{2}-\d{2}$", c[5]) and re.match(r"^\d{2}:\d{2}$", c[6])):
                return False, f"bad local date/time {c[5]} {c[6]}"
        ju, ru, _ = run_job("JF_N_SCHED_A", "ROOM_UTILIZATION")
        jv, rv, _ = run_job("JF_C_SCHED_A", "ROOM_UTILIZATION")
        jobs += [x for x in (ju, jv) if x]
        n_rooms = {c[2] for c in split(ru) if c[0] == "DETAIL"}
        c_rooms = {c[2] for c in split(rv) if c[0] == "DETAIL"}
        if n_rooms & c_rooms or not all(r.startswith("NR-") for r in n_rooms):
            return False, f"room isolation failed N={sorted(n_rooms)} C={sorted(c_rooms)}"
        for c in split(ru):
            if c[0] == "DETAIL":
                booked, avail, pct = int(c[6]), int(c[7]), int(c[4])
                if avail not in (0, 360) or (avail and pct != round(booked * 100 / avail)):
                    return False, f"utilization arithmetic wrong: {c}"
        return True, f"docket N={len(n_refs)} C={len(c_refs)}; rooms N={sorted(n_rooms)} C={sorted(c_rooms)}"
    finally:
        cleanup(jobs)


@test("w7_audit_history_scoped_to_requester_region", ["JF-SEC-014", "ISS-034"])
def _t_audit_scope() -> Tuple[bool, str]:
    jid, rows, _ = run_job("JF_N_AUDITOR", "CASE_AUDIT_HISTORY")
    try:
        ids = [c[1] for c in split(rows) if c[0] == "DETAIL"]
        if ids:
            lst = ",".join(ids)
            bad = B().scalar("ADMIN", f"""SELECT COUNT(*) FROM jf_sec.jf_business_audit_event a
                WHERE a.audit_id IN ({lst})
                  AND NOT EXISTS (SELECT 1 FROM jf_sec.jf_membership m
                                   WHERE m.principal_id = a.actor_principal_id AND m.active_flag = 'Y'
                                     AND m.region_code = 'NORTH')""")
            if bad != "0":
                return False, f"{bad} audit rows have an actor outside NORTH"
        total = [c for c in split(rows) if c[0] == "TOTAL"]
        if not total or int(total[0][4]) != len(ids):
            return False, f"TOTAL row does not match detail count {len(ids)}"
        # a police persona holds EXECUTE on the API but no audit entitlement: zero rows
        jp, rp, _ = run_job("JF_N_POL_A", "CASE_AUDIT_HISTORY")
        cleanup([jp] if jp else [])
        if jp is None or rp:
            return False, f"non-auditor expected job with zero rows, got {len(rp)} (job {jp})"
        return True, f"{len(ids)} in-region audit rows; police persona got 0 rows"
    finally:
        cleanup([jid] if jid else [])


@test("w7_records_retention_scoped_and_entitled", ["JF-REC-001", "ISS-034"])
def _t_records_scope() -> Tuple[bool, str]:
    jid, rows, _ = run_job("JF_N_RECORDS", "RECORDS_RETENTION")
    try:
        holds = [c[1] for c in split(rows) if c[0] == "HOLD"]
        if holds:
            lst = ",".join(holds)
            bad = B().scalar("ADMIN", f"""SELECT COUNT(*) FROM jf_data.jf_record_hold h
                WHERE h.hold_id IN ({lst})
                  AND NOT EXISTS (SELECT 1 FROM jf_sec.jf_membership m
                                   WHERE m.principal_id = h.requested_by_principal_id AND m.active_flag = 'Y'
                                     AND m.region_code = 'NORTH')""")
            if bad != "0":
                return False, f"{bad} holds requested outside NORTH"
        for c in split(rows):
            if c[0] in ("HOLD", "REVIEW") and c[6] not in ("Y", "N"):
                return False, f"HOLD_BLOCKS must be Y/N: {c}"
        # Coast crown intake is not a records role: zero rows
        jx, rx, _ = run_job("JF_C_INTAKE", "RECORDS_RETENTION")
        cleanup([jx] if jx else [])
        if jx is None or rx:
            return False, f"non-records persona expected zero rows, got {len(rx)}"
        return True, f"{len(holds)} holds, all North-requested; Coast intake got 0 rows"
    finally:
        cleanup([jid] if jid else [])


@test("w7_denials_ora_20100_and_single_use", ["JF-SEC-011"])
def _t_denials() -> Tuple[bool, str]:
    b = B()
    ok, d = b.expect_public_denied("JF_REPORT_SVC", """DECLARE v NUMBER;
        BEGIN jf_api.jf_report_api.create_job('QUEUE_AGING', 900, v); END; /""")
    if not ok:
        return False, f"worker create: {d}"
    jid = None
    jobs: List[int] = []
    try:
        out = b.run("JF_N_CROWN_A", """DECLARE v NUMBER;
            BEGIN jf_api.jf_report_api.create_job('QUEUE_AGING', 900, v); COMMIT; DBMS_OUTPUT.PUT_LINE('JID=' || v); END; /""")
        m = re.search(r"JID=(\d+)", out)
        if not m:
            return False, f"create failed {out.strip()[:150]}"
        jid = int(m.group(1))
        jobs.append(jid)
        ok, d = b.expect_public_denied("JF_N_CROWN_A", f"""DECLARE t VARCHAR2(64);
            BEGIN jf_api.jf_report_api.claim_job({jid}, t); END; /""")
        if not ok:
            return False, f"non-worker claim: {d}"
        ok, d = b.expect_public_denied("JF_N_REGISTRY", f"""DECLARE s VARCHAR2(30); c NUMBER; h VARCHAR2(64);
            BEGIN jf_api.jf_report_api.get_output_meta({jid}, s, c, h); END; /""")
        if not ok:
            return False, f"wrong owner meta: {d}"
        # persona with no EXECUTE grant (access admin): refused by the database
        ok, d = b.expect_error("JF_N_ACCESS_ADMIN_A", """DECLARE v NUMBER;
            BEGIN jf_api.jf_report_api.create_job('QUEUE_AGING', 900, v); END; /""", "ORA-20100|PLS-00201|ORA-06550")
        if not ok:
            return False, f"access admin: {d}"
        # claim, then a second claim and a bad token return nothing / denial
        out2 = b.run("JF_REPORT_SVC", f"""DECLARE t VARCHAR2(64); n NUMBER;
            BEGIN
              jf_api.jf_report_api.claim_job({jid}, t);
              SELECT COUNT(*) INTO n FROM TABLE(jf_api.jf_report_api.get_claimed_rows({jid}, 'BADTOKEN'));
              DBMS_OUTPUT.PUT_LINE('BADTOKEN_ROWS=' || n);
              jf_api.jf_report_api.complete_job({jid}, t, 'hash');
              COMMIT;
              SELECT COUNT(*) INTO n FROM TABLE(jf_api.jf_report_api.get_claimed_rows({jid}, t));
              DBMS_OUTPUT.PUT_LINE('AFTER_COMPLETE_ROWS=' || n);
            END; /""")
        if "BADTOKEN_ROWS=0" not in out2 or "AFTER_COMPLETE_ROWS=0" not in out2:
            return False, f"token/single-use: {out2.strip()[:200]}"
        ok, d = b.expect_public_denied("JF_REPORT_SVC", f"""DECLARE t VARCHAR2(64);
            BEGIN jf_api.jf_report_api.claim_job({jid}, t); END; /""")
        if not ok:
            return False, f"second claim: {d}"
        return True, "worker create, non-worker claim, wrong-owner meta, second claim denied (ORA-20100); bad token and post-complete read empty; access admin refused"
    finally:
        cleanup(jobs)


def main() -> int:
    ap = argparse.ArgumentParser(description="JusticeFlow Wave 7 report dataset tests (WO-7G)")
    ap.add_argument("--list", action="store_true", help="print test names and exit without running")
    ap.add_argument("-k", dest="pattern", default="", help="run only tests matching substring")
    ap.add_argument("--json", dest="json_path", default="", help="write JSON results")
    args = ap.parse_args()

    if args.list:
        for name, rules, _fn in TESTS:
            print(f"{name} ({','.join(rules)})")
        return 0

    b = B()
    if not b.ADMIN_PWD or not b.TEST_PWD or not b.BUILD_PWD:
        print("FAIL: missing DB_PASSWORD/ORACLE_PWD, JFLOW_TEST_PASSWORD, or JFLOW_BUILD_PASSWORD in .env", file=sys.stderr)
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
        passed += 1 if good else 0
        failed += 0 if good else 1
        print(f"[{'PASS' if good else 'FAIL'}] {name} ({','.join(rules)}): {detail}")
        results.append({"name": name, "rules": rules, "passed": good, "detail": detail})
    print(f"\nSUMMARY: {passed}/{passed + failed} passed, {failed} failed")
    if args.json_path:
        out_path = Path(args.json_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps({"suite": "justiceflow-wave7-report-datasets", "results": results}, indent=2))
        print(f"JSON written: {out_path}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
