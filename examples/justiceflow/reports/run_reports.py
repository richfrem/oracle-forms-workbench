#!/usr/bin/env python3
"""
run_reports.py (CLI)
====================

Purpose:
    Live proof for the six JusticeFlow Oracle Reports. For each report code: create a job as a named persona, claim it as
    JF_REPORT_SVC, read the claimed rows, compile the XML with rwconverter, render a PDF with rwrun, extract the PDF text and check
      * every DETAIL reference (col 3) of the claimed rows is printed in the PDF (content),
      * no reference that belongs only to the other region (an out-of-scope persona's rows) is printed (scope),
      * complete_job stores the PDF sha256 and get_output_meta (requester) returns it; another region is denied (authorization),
      * token reuse after completion returns zero rows.
    Reuses the render and extraction helpers of spike/reports/run_spike_report.py. Never prints passwords or tokens.

Usage:
    python3 run_reports.py [--only CODE ...]
"""
import argparse
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("spike", HERE.parent / "spike" / "reports" / "run_spike_report.py")
spike = importlib.util.module_from_spec(spec)
spec.loader.exec_module(spike)

# code -> (requester persona, other-region persona that is entitled for the code or None, denied meta persona)
PERSONAS = {
    "QUEUE_AGING": ("JF_N_CROWN_A", "JF_C_CROWN_A", "JF_C_CROWN_A"),
    "CROWN_PIPELINE": ("JF_N_CROWN_A", "JF_C_CROWN_A", "JF_C_CROWN_A"),
    "DAILY_DOCKET": ("JF_N_SCHED_A", "JF_C_SCHED_A", "JF_C_SCHED_A"),
    "ROOM_UTILIZATION": ("JF_N_SCHED_A", "JF_C_SCHED_A", "JF_C_SCHED_A"),
    "CASE_AUDIT_HISTORY": ("JF_N_AUDITOR", None, "JF_C_INTAKE"),
    "RECORDS_RETENTION": ("JF_N_RECORDS", None, "JF_C_INTAKE"),
}
HEADER_ONLY_TYPES = {"BAND", "STAGE", "DAY", "ROOM", "OUTCOME", "TOTAL"}


def create_and_claim(persona: str, code: str):
    rc, out = spike.run_sql(persona, f"""DECLARE v NUMBER; BEGIN jf_api.jf_report_api.create_job('{code}', 900, v); COMMIT;
DBMS_OUTPUT.PUT_LINE('JOB_ID|' || v); END;
/""")
    m = re.search(r"JOB_ID\|(\d+)", out)
    if rc != 0 or not m:
        raise RuntimeError(f"create_job failed for {persona}/{code}: {out[:200]}")
    job = int(m.group(1))
    rc, out = spike.run_sql("JF_REPORT_SVC", f"""DECLARE t VARCHAR2(200); BEGIN jf_api.jf_report_api.claim_job({job}, t); COMMIT;
DBMS_OUTPUT.PUT_LINE('TOKEN|' || t); END;
/""")
    mt = re.search(r"TOKEN\|(\S+)", out)
    if rc != 0 or not mt:
        raise RuntimeError(f"claim_job failed: {out[:200]}")
    return job, mt.group(1)


def read_rows(job: int, tok: str):
    rc, out = spike.run_sql("JF_REPORT_SVC", f"""BEGIN FOR r IN (SELECT summary_text FROM TABLE(jf_api.jf_report_api.get_claimed_rows({job}, '{tok}')) ORDER BY seq_no) LOOP
DBMS_OUTPUT.PUT_LINE('ROW:' || r.summary_text); END LOOP; END;
/""", secrets=[tok])
    return [l[4:].rstrip("\r").split("~") for l in out.splitlines() if l.startswith("ROW:")]


def refs(rows):
    return {c[2] for c in rows if c[0] not in HEADER_ONLY_TYPES and len(c) > 2 and c[2] not in ("-", "ALL")}


def run_one(code: str) -> dict:
    req, other, meta_denied = PERSONAS[code]
    res = {"code": code, "requester": req, "checks": {}}
    job, tok = create_and_claim(req, code)
    rows = read_rows(job, tok)
    res["job_id"], res["rows"] = job, len(rows)
    detail = refs(rows)
    res["detail_refs"] = len(detail)
    other_refs = set()
    if other:
        oj, otok = create_and_claim(other, code)
        other_rows = read_rows(oj, otok)
        other_refs = refs(other_rows) - detail
        res["other_region_rows"] = len(other_rows)
        res["other_region_only_refs"] = len(other_refs)
    xml = HERE / "xml" / f"jf_rpt_{code.lower()}.xml"
    spike.REPORT_XML, spike.REPORT_NAME = xml, f"JF_RPT_{code}"
    spike.render_report_in_container(job, tok)
    pdf = spike.OUT_DIR / f"JF_RPT_{code}.pdf"
    raw = pdf.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    method, text = spike.extract_pdf_text(pdf)
    squeeze = re.sub(r"\s+", "", text)
    res.update(pdf=str(pdf), pdf_bytes=len(raw), pdf_sha256=sha, extraction=method)
    res["checks"]["pdf_header"] = raw[:5] == b"%PDF-"
    res["checks"]["has_rows"] = len(rows) > 0
    missing = [r for r in detail if re.sub(r"\s+", "", r) not in squeeze]
    res["checks"]["all_detail_refs_in_pdf"] = not missing
    if missing:
        res["missing_sample"] = sorted(missing)[:5]
    leaked = [r for r in other_refs if re.sub(r"\s+", "", r) in squeeze]
    res["checks"]["no_other_region_refs_in_pdf"] = not leaked
    types = {c[0] for c in rows}
    printed = sum(1 for ln in text.splitlines() if ln.split(" ")[0] in types)
    res["rows_printed_in_pdf"] = printed
    res["checks"]["every_row_printed"] = printed == len(rows)
    res["checks"]["title_in_pdf"] = "SYNTHETIC" in text
    rc, out = spike.run_sql("JF_REPORT_SVC", f"BEGIN jf_api.jf_report_api.complete_job({job}, '{tok}', '{sha}'); COMMIT; DBMS_OUTPUT.PUT_LINE('OK'); END;\n/", secrets=[tok])
    res["checks"]["complete_job"] = rc == 0 and "OK" in out
    rc, out = spike.run_sql(req, f"""DECLARE s VARCHAR2(40); c NUMBER; h VARCHAR2(128); BEGIN jf_api.jf_report_api.get_output_meta({job}, s, c, h);
DBMS_OUTPUT.PUT_LINE('META|' || s || '|' || c || '|' || h); END;
/""")
    res["checks"]["meta_hash_matches"] = f"META|COMPLETED|{len(rows)}|{sha}" in out
    rc, out = spike.run_sql(meta_denied, f"""WHENEVER SQLERROR CONTINUE
DECLARE s VARCHAR2(40); c NUMBER; h VARCHAR2(128); BEGIN jf_api.jf_report_api.get_output_meta({job}, s, c, h); DBMS_OUTPUT.PUT_LINE('GRANTED' || '_OK'); END;
/""")
    res["checks"]["other_persona_meta_denied"] = "ORA-20100" in out and "\nGRANTED_OK" not in out
    res["checks"]["token_reuse_zero_rows"] = len(read_rows(job, tok)) == 0
    res["ok"] = all(res["checks"].values())
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", default=list(PERSONAS))
    a = ap.parse_args()
    results = []
    for code in a.only:
        try:
            r = run_one(code)
        except Exception as e:  # report and continue with the next code
            r = {"code": code, "ok": False, "error": str(e)[:400]}
        results.append(r)
        print(("PASS " if r["ok"] else "FAIL ") + code, json.dumps({k: v for k, v in r.items() if k not in ("code",)})[:900])
    out = spike.WORK_DIR / "justiceflow" / "test-results" / "wave7" / "reports-result.json"
    out.write_text(json.dumps(results, indent=1))
    print(f"REPORTS: {sum(1 for r in results if r['ok'])}/{len(results)} passed")
    return 0 if all(r["ok"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
