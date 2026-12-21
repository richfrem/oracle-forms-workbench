#!/usr/bin/env python3
"""
wave7_slice.py (CLI)
=====================================

Purpose:
    Wave 7 early vertical slice (SC-W7-SLICE-01): one small, real, API-driven business journey through the
    three independent contexts, each step by a separate named persona account (never admin, never JF_VERIFY):
    police investigation -> parties -> allegations -> synthetic PDF documents -> RCC certified by the
    supervisor -> Crown intake record created by the trusted handoff -> triage and assignment -> counsel
    assessment and per-allegation decisions -> independent review and release -> court registry receipt and
    court file -> hearing request and booking -> supplied fictional outcome. It then verifies state
    transitions, audit events, that receiving-domain records exist (read through JF_VERIFY), and that
    sending-domain accounts cannot reach receiving-domain data. API-driven only: the UI layer is a later
    visible step. All legal facts are fictional; outcome text is supplied, never derived.

    State is COMMITTED (the demonstration dataset) and carries a DEMO-SLICE-<tag> reference; certified
    versions cannot be deleted (ISS-040), so nothing is cleaned up. Baseline fixtures are not touched.

Usage Examples:
    python3 examples/justiceflow/tests/wave7_slice.py
    python3 examples/justiceflow/tests/wave7_slice.py --json "$OFW_WORK_DIR/justiceflow/test-results/wave7/slice.json"

Output / exit codes:
    One PASS/FAIL line per stage and a summary. 0 = all stages passed, 1 = a stage failed (stops there), 2 = setup.
"""
import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import w7_lib as w  # noqa: E402
import synthetic_docs as sd  # noqa: E402

TAG = str(int(time.time()) % 10**6)
REF = f"DEMO-SLICE-{TAG}"
S = {}          # state passed between stages
RESULTS = []


def stage(name, rules):
    def deco(fn):
        fn._name, fn._rules = name, rules
        STAGES.append(fn)
        return fn
    return deco


STAGES = []


def _n(x):
    try:
        return int(x.split(":")[0])
    except ValueError:
        return -1


def case_state(user):
    """Current case row_version, assessment/prosecution status and release status as the persona sees it."""
    return w.must(user, f"""DECLARE a VARCHAR2(60); b VARCHAR2(60); c VARCHAR2(60); d NUMBER; e VARCHAR2(60); f NUMBER; g NUMBER; h NUMBER; i NUMBER;
  j VARCHAR2(200); k NUMBER; l NUMBER; m VARCHAR2(60); t VARCHAR2(10);
BEGIN jf_api.jf_casework_api.get_case_overview({S['case']}, a, b, c, t, d, e, f, g, h, i, j, k, l, m);
  DBMS_OUTPUT.PUT_LINE('OUT:ver='||d); DBMS_OUTPUT.PUT_LINE('OUT:ast='||b); DBMS_OUTPUT.PUT_LINE('OUT:pst='||c); DBMS_OUTPUT.PUT_LINE('OUT:rst='||m); END;""", "ver", "ast")


def blob_plsql(data: bytes) -> str:
    """PL/SQL that builds a BLOB 'v_blob' from bytes (hex chunks; no line over 2000 chars)."""
    hexs = data.hex().upper()
    lines = ["DBMS_LOB.CREATETEMPORARY(v_blob, TRUE);"]
    for i in range(0, len(hexs), 1800):
        lines.append(f"DBMS_LOB.APPEND(v_blob, TO_BLOB(HEXTORAW('{hexs[i:i+1800]}')));")
    return "\n".join(lines)


@stage("police: investigation, parties, allegations, synthetic documents", ["JF-POL-001", "JF-DOC-001"])
def s1():
    v = w.must("JF_N_POL_A", f"""DECLARE v_inv NUMBER; v_corr VARCHAR2(60); v_rep NUMBER; v_rvid NUMBER; v_p1 NUMBER; v_p2 NUMBER;
  v_a1 NUMBER; v_a2 NUMBER;
BEGIN
  jf_api.jf_police_api.start_investigation('{REF}','Fictional disturbance investigation (slice)','P2',v_inv,v_corr);
  jf_api.jf_police_api.create_rcc_draft(v_inv,'RCC-{REF}','Fictional narrative: officers attended a reported disturbance at a fictional address.',v_rep,v_rvid);
  jf_api.jf_casework_api.register_party('Fictional Suspect Alder Quill',v_p1);
  jf_api.jf_casework_api.register_party('Fictional Complainant Maple Reed',v_p2);
  jf_api.jf_police_api.add_report_allegation(v_rvid,v_p1,'STAT-01','Fictional allegation one',v_a1);
  jf_api.jf_police_api.add_report_allegation(v_rvid,v_p1,'STAT-02','Fictional allegation two',v_a2);
  DBMS_OUTPUT.PUT_LINE('OUT:inv='||v_inv); DBMS_OUTPUT.PUT_LINE('OUT:corr='||v_corr);
  DBMS_OUTPUT.PUT_LINE('OUT:rep='||v_rep); DBMS_OUTPUT.PUT_LINE('OUT:rvid='||v_rvid);
END;""", "inv", "corr", "rep", "rvid")
    S.update(v)
    S["docs"] = []
    for n, kind in enumerate(("police_report", "witness_statement"), 1):
        d = sd.make_document(kind, int(TAG), n)
        got = w.must("JF_N_POL_A", f"""DECLARE v_doc NUMBER; v_dv NUMBER; v_sha VARCHAR2(64); v_blob BLOB;
BEGIN
  jf_api.jf_workspace_api.create_document('{S['corr']}','POLICE_MATERIAL','{kind}-{TAG}.pdf','application/pdf','synthetic',v_doc,v_dv);
  {blob_plsql(d['bytes'])}
  jf_api.jf_document_api.register_document_version(v_doc,'{kind}-{TAG}-v2.pdf','application/pdf',v_blob,v_dv,v_sha);
  DBMS_OUTPUT.PUT_LINE('OUT:doc='||v_doc); DBMS_OUTPUT.PUT_LINE('OUT:sha='||v_sha);
END;""", "doc", "sha")
        ok = got["sha"].lower() == w.chain_digest(d["bytes"]) and sd.verify_document(d["bytes"], d["sha256"], d["length"])
        S["docs"].append({"doc": got["doc"], "kind": kind, "len": d["length"], "hash_match": ok})
        if not ok:
            return False, f"stored digest {got['sha'][:12]} differs from independent {w.chain_digest(d['bytes'])[:12]}"
    return True, f"inv={S['inv']} rep={S['rep']} corr={S['corr']} docs={[x['doc'] for x in S['docs']]} (hash matched independently)"


@stage("police: unit review and supervisor certification (trusted handoff to Crown)", ["JF-POL-002", "JF-XCTX-001", "JF-SEC-010"])
def s2():
    r = w.must("JF_N_POL_A", f"""DECLARE v_nv NUMBER; BEGIN
  jf_api.jf_police_api.submit_unit_review({S['rep']}, 1, v_nv); DBMS_OUTPUT.PUT_LINE('OUT:nv='||v_nv); END;""", "nv")
    v = w.must("JF_N_POL_SUP", f"""DECLARE v_ev NUMBER; v_nv NUMBER; BEGIN
  jf_api.jf_police_api.certify_submit({S['rep']}, {r['nv']}, 'KEY-{REF}', v_ev, v_nv);
  DBMS_OUTPUT.PUT_LINE('OUT:ev='||v_ev); DBMS_OUTPUT.PUT_LINE('OUT:nv='||v_nv); END;""", "ev")
    S["cert_ev"] = v["ev"]
    return True, f"certified; event={v['ev']}"


@stage("crown intake: receive via trusted handoff, triage, assign counsel", ["JF-INT-001", "JF-XCTX-001", "JF-XCTX-005"])
def s3():
    # sending domain must not see the receiving record through the police account
    case_q = f"""DECLARE v_tot NUMBER; v_cnt NUMBER; v_ids jf_api.jf_types.t_num_tab; v_corr jf_api.jf_types.t_vc2_tab;
  v_st jf_api.jf_types.t_vc2_tab; v_tier jf_api.jf_types.t_vc2_tab; v_rv jf_api.jf_types.t_num_tab; v_rc jf_api.jf_types.t_vc2_tab;
  v_ac jf_api.jf_types.t_num_tab; v_hit NUMBER := 0;
BEGIN
  jf_api.jf_casework_api.list_intake_page(1, 200, v_tot, v_cnt, v_ids, v_corr, v_st, v_tier, v_rv, v_rc, v_ac);
  FOR i IN 1..v_cnt LOOP IF v_corr(i) = '{S['corr']}' THEN v_hit := v_ids(i);
     DBMS_OUTPUT.PUT_LINE('OUT:case='||v_ids(i)); DBMS_OUTPUT.PUT_LINE('OUT:cver='||v_rv(i)); DBMS_OUTPUT.PUT_LINE('OUT:cst='||v_st(i)); END IF; END LOOP;
  DBMS_OUTPUT.PUT_LINE('OUT:total='||v_tot);
END;"""
    v = w.must("JF_N_INTAKE", case_q, "total")
    if "case" not in v:
        return False, f"intake sees no case for {S['corr']} (total={v['total']}): handoff delivery not visible to intake"
    S["case"], S["cver"] = v["case"], v["cver"]
    nv = w.must("JF_N_INTAKE", f"""DECLARE v_nv NUMBER; BEGIN jf_api.jf_crown_api.begin_triage({S['case']}, {S['cver']}, v_nv);
  DBMS_OUTPUT.PUT_LINE('OUT:nv='||v_nv); END;""", "nv")["nv"]
    cp = w.must("JF_N_INTAKE", """DECLARE v_cnt NUMBER; v_pid jf_api.jf_types.t_num_tab; v_nm jf_api.jf_types.t_vc2_tab;
BEGIN jf_api.jf_casework_api.list_counsel_choices(v_cnt, v_pid, v_nm);
  FOR i IN 1..v_cnt LOOP IF v_nm(i) LIKE '%Counsel A' THEN DBMS_OUTPUT.PUT_LINE('OUT:pid='||v_pid(i)); END IF; END LOOP;
  DBMS_OUTPUT.PUT_LINE('OUT:n='||v_cnt);
END;""", "n")
    if "pid" not in cp:
        return False, f"counsel JF_N_CROWN_A not in choices (n={cp['n']})"
    a = w.must("JF_N_INTAKE", f"""DECLARE v_as NUMBER; v_nv NUMBER; BEGIN
  jf_api.jf_crown_api.accept_and_route({S['case']}, {nv}, {cp['pid']}, 'Fictional demonstration routing', v_as, v_nv);
  DBMS_OUTPUT.PUT_LINE('OUT:nv='||v_nv); END;""", "nv")
    S["cver"] = a["nv"]
    # sending-domain boundary: police account cannot use the Crown API on the receiving record
    blocked = w.denied("JF_N_POL_A", f"DECLARE v NUMBER; BEGIN jf_api.jf_crown_api.begin_triage({S['case']}, {S['cver']}, v); END;")
    return blocked, f"case={S['case']} routed; police begin_triage on receiving record denied={blocked}"


@stage("crown counsel: assessment and mixed per-allegation decisions (supplied fictional)", ["JF-CWN-001", "JF-CWN-003", "JF-CWN-004"])
def s4():
    S["cver"] = case_state("JF_N_CROWN_A")["ver"]
    n = w.must("JF_N_CROWN_A", f"""DECLARE v_nv NUMBER; BEGIN jf_api.jf_crown_api.start_assessment({S['case']}, {S['cver']}, v_nv);
  DBMS_OUTPUT.PUT_LINE('OUT:nv='||v_nv); END;""", "nv")["nv"]
    sv = w.must("JF_N_CROWN_A", f"""DECLARE v_aver NUMBER; v_nv NUMBER; BEGIN
  jf_api.jf_crown_api.save_assessment_version({S['case']}, {n}, 'Fictional restricted assessment notes (demonstration only).', v_aver, v_nv);
  DBMS_OUTPUT.PUT_LINE('OUT:aver='||v_aver); DBMS_OUTPUT.PUT_LINE('OUT:nv='||v_nv); END;""", "aver", "nv")
    S["aver"] = sv["aver"]
    al = w.must("JF_N_CROWN_A", f"""DECLARE v_cnt NUMBER; v_ids jf_api.jf_types.t_num_tab; v_seq jf_api.jf_types.t_num_tab; v_pn jf_api.jf_types.t_vc2_tab;
  v_cd jf_api.jf_types.t_vc2_tab; v_tx jf_api.jf_types.t_vc2_tab; v_did jf_api.jf_types.t_num_tab; v_ds jf_api.jf_types.t_vc2_tab; v_rc jf_api.jf_types.t_vc2_tab;
  v_rt jf_api.jf_types.t_vc2_tab; v_rr jf_api.jf_types.t_vc2_tab; v_dv jf_api.jf_types.t_num_tab;
BEGIN jf_api.jf_casework_api.list_case_allegations({S['case']}, v_cnt, v_ids, v_seq, v_pn, v_cd, v_tx, v_did, v_ds, v_rc, v_rt, v_rr, v_dv);
  FOR i IN 1..v_cnt LOOP DBMS_OUTPUT.PUT_LINE('OUT:al'||i||'='||v_ids(i)); END LOOP; DBMS_OUTPUT.PUT_LINE('OUT:n='||v_cnt); END;""", "n")
    if int(al["n"]) != 2:
        return False, f"expected 2 allegations at Crown, got {al['n']}"
    d1 = w.must("JF_N_CROWN_A", f"""DECLARE v_d NUMBER; BEGIN jf_api.jf_crown_api.propose_allegation_decision({al['al1']}, {S['aver']}, 'PROPOSED_APPROVE', 'EVID_SUFF', 'Fictional: evidence meets the standard (demonstration).', 'N', v_d);
  DBMS_OUTPUT.PUT_LINE('OUT:d='||v_d); END;""", "d")
    d2 = w.must("JF_N_CROWN_A", f"""DECLARE v_d NUMBER; BEGIN jf_api.jf_crown_api.propose_allegation_decision({al['al2']}, {S['aver']}, 'PROPOSED_DECLINE', 'EVID_INSUFF', 'Fictional: evidence insufficient (demonstration).', 'Y', v_d);
  DBMS_OUTPUT.PUT_LINE('OUT:d='||v_d); END;""", "d")
    sr = w.must("JF_N_CROWN_A", f"""DECLARE v_nv NUMBER; BEGIN jf_api.jf_crown_api.submit_for_review({S['case']}, {sv['nv']}, v_nv);
  DBMS_OUTPUT.PUT_LINE('OUT:nv='||v_nv); END;""", "nv")
    S["cver"] = sr["nv"]
    self_ok = w.denied("JF_N_CROWN_A", f"DECLARE v_r NUMBER; v_h VARCHAR2(64); BEGIN jf_api.jf_review_api.approve_exact_snapshot({S['case']}, {S['aver']}, NULL, v_r, v_h); END;")
    return self_ok, f"aver={S['aver']} decisions={d1['d']},{d2['d']} submitted for review; counsel self-approval denied={self_ok}"


@stage("crown supervisor: independent approval and authorised release to the registry", ["JF-SEC-009", "JF-CWN-003", "JF-XCTX-003"])
def s5():
    ap = w.must("JF_N_CROWN_SUP", f"""DECLARE v_r NUMBER; v_h VARCHAR2(64); BEGIN
  jf_api.jf_review_api.approve_exact_snapshot({S['case']}, {S['aver']}, NULL, v_r, v_h);
  DBMS_OUTPUT.PUT_LINE('OUT:rel='||v_r); DBMS_OUTPUT.PUT_LINE('OUT:hash='||v_h); END;""", "rel", "hash")
    S["rel"] = ap["rel"]
    rl = w.must("JF_N_CROWN_SUP", f"""DECLARE v_ev NUMBER; BEGIN
  jf_api.jf_review_api.confirm_instrument_and_release({S['rel']}, 'INST-{REF}', 'KEY-REL-{REF}', v_ev);
  DBMS_OUTPUT.PUT_LINE('OUT:ev='||v_ev); END;""", "ev")
    return True, f"release={S['rel']} event={rl['ev']}"


@stage("court registry: receipt from the release, independent court file registered", ["JF-REG-001", "JF-REG-002", "JF-XCTX-003", "JF-XCTX-006"])
def s6():
    v = w.must("JF_N_REGISTRY", f"""DECLARE v_tot NUMBER; v_cnt NUMBER; v_rid jf_api.jf_types.t_num_tab; v_rel jf_api.jf_types.t_num_tab; v_ver jf_api.jf_types.t_num_tab;
  v_st jf_api.jf_types.t_vc2_tab; v_at jf_api.jf_types.t_vc2_tab; v_cc jf_api.jf_types.t_num_tab; v_nt jf_api.jf_types.t_vc2_tab; v_rv jf_api.jf_types.t_num_tab;
BEGIN
  jf_api.jf_workspace_api.list_referral_inbox(1, 200, v_tot, v_cnt, v_rid, v_rel, v_ver, v_st, v_at, v_cc, v_nt, v_rv);
  FOR i IN 1..v_cnt LOOP IF v_rel(i) = {S['rel']} THEN DBMS_OUTPUT.PUT_LINE('OUT:rcpt='||v_rid(i)); DBMS_OUTPUT.PUT_LINE('OUT:charges='||v_cc(i));
     DBMS_OUTPUT.PUT_LINE('OUT:rst='||v_st(i)); END IF; END LOOP;
  DBMS_OUTPUT.PUT_LINE('OUT:total='||v_tot);
END;""", "total")
    if "rcpt" not in v:
        return False, f"registry inbox has no receipt for release {S['rel']}"
    S["rcpt"], S["charges"] = v["rcpt"], v["charges"]
    r = w.must("JF_N_REGISTRY", f"""DECLARE v_cf NUMBER; v_dd VARCHAR2(10); BEGIN
  jf_api.jf_registry_api.register_court_file({S['rcpt']}, 'CF-{REF}', 'KEY-CF-{REF}', v_cf, v_dd);
  DBMS_OUTPUT.PUT_LINE('OUT:cf='||v_cf); DBMS_OUTPUT.PUT_LINE('OUT:dedup='||v_dd); END;""", "cf", "dedup")
    S["cf"] = r["cf"]
    r2 = w.must("JF_N_REGISTRY", f"""DECLARE v_cf NUMBER; v_dd VARCHAR2(10); BEGIN
  jf_api.jf_registry_api.register_court_file({S['rcpt']}, 'CF-{REF}', 'KEY-CF-{REF}', v_cf, v_dd);
  DBMS_OUTPUT.PUT_LINE('OUT:cf='||v_cf); DBMS_OUTPUT.PUT_LINE('OUT:dedup='||v_dd); END;""", "cf", "dedup")
    same = r2["cf"] == r["cf"]
    return same, f"receipt={S['rcpt']} charges={S['charges']} court_file={S['cf']} replay returns same file={same} (dedup={r2['dedup']})"


@stage("court: hearing request, booking by scheduler, supplied fictional outcome by clerk", ["JF-SCH-001", "JF-CRT-001", "JF-XCTX-007"])
def s7():
    h = w.must("JF_N_REGISTRY", f"""DECLARE v_h NUMBER; BEGIN jf_api.jf_workspace_api.request_hearing({S['cf']}, 'FIRST_APP', 30, 'Fictional first appearance (demonstration)', v_h);
  DBMS_OUTPUT.PUT_LINE('OUT:h='||v_h); END;""", "h")
    S["hearing"] = h["h"]
    bk = w.must("JF_N_SCHED_A", f"""DECLARE n NUMBER; su jf_api.jf_types.t_vc2_tab; sl jf_api.jf_types.t_vc2_tab; v_b NUMBER; v_start TIMESTAMP;
BEGIN
  jf_api.jf_workspace_api.list_open_slots(1, DATE '2026-12-23', 30, n, su, sl);
  v_start := TO_TIMESTAMP(su(LEAST(25, n)), 'YYYY-MM-DD HH24:MI');
  jf_api.jf_schedule_api.reserve_slot({S['hearing']}, 1, v_start, v_start + INTERVAL '30' MINUTE, 'America/Vancouver', v_b);
  DBMS_OUTPUT.PUT_LINE('OUT:b='||v_b); DBMS_OUTPUT.PUT_LINE('OUT:start='||su(LEAST(25, n))); END;""", "b", "start")
    S["booking"] = bk["b"]
    o = w.must("JF_N_COURT_CLERK", f"""DECLARE v_o NUMBER; BEGIN
  jf_api.jf_hearing_api.record_hearing_outcome({S['hearing']}, 'DEMO_OUTCOME_SUPPLIED', 'DEMO-SOURCE-{REF}', 'Fictional supplied outcome note (demonstration only)', v_o);
  DBMS_OUTPUT.PUT_LINE('OUT:o='||v_o); END;""", "o")
    S["outcome"] = o["o"]
    return True, f"hearing={S['hearing']} booking={S['booking']} at {bk['start']} UTC outcome_id={S['outcome']}"


@stage("verification: states, audit events and receiving-domain records read through JF_VERIFY", ["JF-XCTX-001", "JF-XCTX-004", "JF-XCTX-006", "JF-SEC-014"])
def s8():
    q = w.verify_sql
    corr = S["corr"]
    found = {
        "crown_intake": q(f"SELECT COUNT(*) || ':' || MAX(status) || ':' || MAX(agency_ref) FROM jfv_crown_intake WHERE case_id = {S['case']}"),
        "release": q(f"SELECT COUNT(*) || ':' || MAX(status) || ':' || MAX(instrument_ref) FROM jfv_charging_release WHERE release_id = {S['rel']}"),
        "receipt": q(f"SELECT COUNT(*) || ':' || MAX(status) FROM jfv_registry_receipt WHERE release_id = {S['rel']} AND case_correlation_id = '{corr}'"),
        "checksum_equal": q(f"SELECT COUNT(*) FROM jfv_registry_receipt r JOIN jfv_charging_release c ON c.release_id = r.release_id WHERE r.release_id = {S['rel']} AND r.payload_checksum = c.snapshot_hash"),
        "hearing": q(f"SELECT COUNT(*) || ':' || MAX(status) FROM jfv_hearing WHERE hearing_id = {S['hearing']} AND court_file_id = {S['cf']}"),
        "booking": q(f"SELECT COUNT(*) || ':' || MAX(booking_status) FROM jfv_hearing_booking WHERE hearing_id = {S['hearing']}"),
        "outcome": q(f"SELECT COUNT(*) || ':' || MAX(source_ref) FROM jfv_hearing_outcome WHERE hearing_id = {S['hearing']}"),
        "workflow_events": q(f"SELECT COUNT(*) || ':' || COUNT(DISTINCT aggregate_name) FROM jfv_workflow_event WHERE correlation_id = '{corr}'"),
        "audit_events": q(f"SELECT COUNT(*) || ':' || COUNT(DISTINCT operation_code) FROM jfv_business_audit WHERE correlation_id = '{corr}'"),
        "wf_commands": q(f"SELECT LISTAGG(DISTINCT command_code, ',') WITHIN GROUP (ORDER BY command_code) FROM jfv_workflow_event WHERE correlation_id = '{corr}'"),
        "outbox": q(f"SELECT COUNT(*) || ':' || LISTAGG(DISTINCT event_type, ',') WITHIN GROUP (ORDER BY event_type) FROM jfv_outbox_event WHERE correlation_id = '{corr}'"),
    }
    S["verify"] = found
    problems = []
    if not found["crown_intake"].startswith("1:"):
        problems.append("Crown intake record missing for the case")
    if not found["release"].startswith("1:"):
        problems.append("release missing")
    if not found["receipt"].startswith("1:"):
        problems.append("registry receipt missing")
    if found["checksum_equal"] != "1":
        problems.append("receipt checksum differs from release snapshot hash")
    for k in ("hearing", "booking", "outcome"):
        if not found[k].startswith("1:"):
            problems.append(f"{k} missing")
    cmds = set(found["wf_commands"].split(","))
    required = {"start_investigation", "submit_unit_review", "certify_submit", "apply_validated_receipt", "begin_triage",
                "accept_and_route", "start_assessment", "submit_for_review"}
    if not required <= cmds:
        problems.append(f"workflow events missing commands {sorted(required - cmds)}")
    expected_later = {"approve_exact_snapshot", "confirm_instrument_and_release", "register_court_file", "reserve_slot", "record_hearing_outcome"}
    S["audit_gaps"] = sorted(expected_later - cmds)   # recorded as finding ISS-044, not a failure of the journey
    if _n(found["audit_events"]) < 3:
        problems.append("business audit events missing for the correlation id")
    return not problems, f"{found} audit_gaps(no workflow/business-audit event)={S['audit_gaps']}" + (f" PROBLEMS: {problems}" if problems else "")


@stage("security boundaries: sending domain cannot reach receiving-domain data; other agencies cannot act", ["JF-SEC-003", "JF-XCTX-005", "JF-SEC-004", "JF-SEC-010"])
def s9():
    checks = {
        "police cannot read Crown assessment": ("JF_N_POL_A", f"DECLARE a VARCHAR2(60); b VARCHAR2(60); c VARCHAR2(60); d VARCHAR2(60); e VARCHAR2(4000); f NUMBER; g VARCHAR2(60); BEGIN jf_api.jf_crown_api.get_assessment_view({S['case']}, a, b, c, d, e, f); END;"),
        "police supervisor cannot read Crown assessment": ("JF_N_POL_SUP", f"DECLARE a VARCHAR2(60); b VARCHAR2(60); c VARCHAR2(60); d VARCHAR2(60); e VARCHAR2(4000); f NUMBER; BEGIN jf_api.jf_crown_api.get_assessment_view({S['case']}, a, b, c, d, e, f); END;"),
        "police cannot read the court file projection": ("JF_N_POL_A", f"DECLARE a VARCHAR2(60); b VARCHAR2(60); c NUMBER; d NUMBER; BEGIN jf_api.jf_registry_api.get_released_projection({S['cf']}, a, b, c, d); END;"),
        "Crown counsel cannot register court files": ("JF_N_CROWN_A", f"DECLARE a NUMBER; b VARCHAR2(10); BEGIN jf_api.jf_registry_api.register_court_file({S['rcpt']}, 'X-{REF}', 'K2-{REF}', a, b); END;"),
        "registry cannot read Crown assessment": ("JF_N_REGISTRY", f"DECLARE a VARCHAR2(60); b VARCHAR2(60); c VARCHAR2(60); d VARCHAR2(60); e VARCHAR2(4000); f NUMBER; BEGIN jf_api.jf_crown_api.get_assessment_view({S['case']}, a, b, c, d, e, f); END;"),
        "Coast registry cannot see the file": ("JF_C_REGISTRY", f"DECLARE a VARCHAR2(60); b VARCHAR2(60); c NUMBER; d NUMBER; BEGIN jf_api.jf_registry_api.get_released_projection({S['cf']}, a, b, c, d); END;"),
        "Coast Crown cannot read the North case": ("JF_C_CROWN_A", f"DECLARE a VARCHAR2(60); b VARCHAR2(60); c VARCHAR2(60); d VARCHAR2(60); e VARCHAR2(4000); f NUMBER; BEGIN jf_api.jf_crown_api.get_assessment_view({S['case']}, a, b, c, d, e, f); END;"),
        "scheduler cannot record outcomes": ("JF_N_SCHED_A", f"DECLARE o NUMBER; BEGIN jf_api.jf_hearing_api.record_hearing_outcome({S['hearing']}, 'X', 'Y', 'Z', o); END;"),
    }
    res = {name: w.denied(u, plsql) for name, (u, plsql) in checks.items()}
    S["boundaries"] = res
    bad = [k for k, v in res.items() if not v]
    return not bad, f"{sum(res.values())}/{len(res)} denied" + (f"; NOT denied: {bad}" if bad else "")


def run_all(only_json):
    for fn in STAGES:
        try:
            ok, detail = fn()
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"{type(e).__name__}: {str(e)[:380]}"
        RESULTS.append({"stage": fn._name, "rules": fn._rules, "passed": ok, "detail": detail})
        print(f"{'PASS' if ok else 'FAIL'}  {fn._name} [{', '.join(fn._rules)}] :: {detail}")
        if not ok:
            break
    n_ok = sum(r["passed"] for r in RESULTS)
    print(f"SUMMARY wave7_slice: {n_ok} passed, {len(RESULTS)-n_ok} failed, {len(STAGES)-len(RESULTS)} not run (ref {REF})")
    if only_json:
        Path(only_json).parent.mkdir(parents=True, exist_ok=True)
        Path(only_json).write_text(json.dumps({"suite": "wave7_slice", "ref": REF, "state": {k: v for k, v in S.items() if k != "docs"},
                                               "docs": S.get("docs"), "results": RESULTS}, indent=2))
    return 0 if n_ok == len(STAGES) else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--json")
    sys.exit(run_all(ap.parse_args().json))
