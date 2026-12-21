#!/usr/bin/env python3
"""
run_spike_report.py (CLI)
=========================

Purpose:
    End-to-end live proof for the JusticeFlow Wave 2 native Oracle Report (`jf_spike_report.pdf`):
      1. Create a scoped report job as JF_N_CROWN_A (CREATE_JOB + COMMIT).
      2. Claim the job as JF_REPORT_SVC (CLAIM_JOB + COMMIT).
      3. Copy jf_spike_report.xml into the Forms/Reports 14c container, compile XML -> RDF -> REP
         and render PDF using rwconverter + rwrun with userid, P_JOB_ID, and P_CLAIM_TOKEN passed
         ONLY inside a temporary 0600 cmdfile deleted immediately after each invocation.
      4. Copy jf_spike_report.pdf to $OFW_WORK_DIR/justiceflow/reports/jf_spike_report.pdf.
      5. Extract PDF text and assert JF-SPIKE-N1 is PRESENT and JF-SPIKE-C1 is ABSENT.
      6. Complete the job as JF_REPORT_SVC (COMPLETE_JOB + COMMIT) with SHA-256 hash of PDF bytes.
      7. Verify negatives:
         - Claim token reuse returns 0 rows.
         - JF_N_CROWN_A GET_OUTPUT_META succeeds (COMPLETED, row_count=1, matching hash).
         - JF_C_CROWN_A GET_OUTPUT_META is denied with ORA-20100.

Security:
    Never prints passwords, claim tokens, or cmdfile contents.
"""

import hashlib
import os
import platform
import re
import shutil
import subprocess
import sys
import zlib
from pathlib import Path
from typing import Tuple

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "plugins/oracle-forms/.apm/skills/working-with-oracle-database-objects/scripts"))
from oracle_session import Target, exec_sqlplus, load_settings  # noqa: E402

SETTINGS = load_settings()
DB_CONTAINER = "oracle23ai-lite"
DB_SERVICE = SETTINGS.get("DB_SERVICE") or "FREEPDB1"
CONNECT = f"localhost/{DB_SERVICE}"
FORMS_CONTAINER = SETTINGS.get("OFW_FORMS_CONTAINER") or "oracle-forms-14c"
WORK_DIR = Path(SETTINGS["OFW_WORK_DIR"])
REPORT_XML = Path(__file__).resolve().parent / "jf_spike_report.xml"
REPORT_NAME = "jf_spike_report"
OUT_DIR = WORK_DIR / "justiceflow" / "reports"
BOX = "/tmp/jf_reports"

HEAD = "SET HEADING OFF FEEDBACK OFF PAGESIZE 0 LINESIZE 400 SERVEROUTPUT ON\nWHENEVER SQLERROR EXIT FAILURE\n"


def db_target(user: str) -> Target:
    pwd = SETTINGS["JFLOW_TEST_PASSWORD"]
    return Target(DB_CONTAINER, "exec sqlplus -s -L /nolog\n", CONNECT, user, pwd)


def run_sql(user: str, body: str, secrets=()) -> Tuple[int, str]:
    all_secrets = [SETTINGS["JFLOW_TEST_PASSWORD"], *secrets]
    return exec_sqlplus(db_target(user), HEAD + body, all_secrets, timeout=60)


def extract_pdf_text(pdf_path: Path) -> Tuple[str, str]:
    """Extract PDF text using pdftotext if available, else Python zlib stream decompression."""
    if shutil.which("pdftotext"):
        res = subprocess.run(["pdftotext", str(pdf_path), "-"], capture_output=True, text=True, check=False)
        if res.returncode == 0 and res.stdout.strip():
            return "pdftotext", res.stdout

    raw = pdf_path.read_bytes()
    chunks = []
    for match in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", raw, re.DOTALL):
        data = match.group(1)
        try:
            decomp = zlib.decompress(data)
        except zlib.error:
            decomp = data
        txt = decomp.decode("latin-1", errors="ignore")
        # Extract literal strings (...) and hex strings inside TJ/Tj operators
        for s in re.findall(r"\(([^()\\]*(?:\\.[^()\\]*)*)\)", txt):
            s = s.replace(r"\(", "(").replace(r"\)", ")").replace(r"\\", "\\")
            if s:
                chunks.append(s)
        for h in re.findall(r"<([0-9A-Fa-f]+)>", txt):
            if len(h) % 2 == 0:
                try:
                    decoded = bytes.fromhex(h).decode("latin-1", errors="ignore")
                    if decoded.strip():
                        chunks.append(decoded)
                except ValueError:
                    pass
    return "python-zlib", "\n".join(chunks)


def setup_xauth() -> None:
    if platform.system() != "Darwin":
        return
    subprocess.run(["open", "-a", "XQuartz"], check=False)
    for _ in range(30):
        chk = subprocess.run(["nc", "-z", "127.0.0.1", "6000"], capture_output=True, check=False)
        if chk.returncode == 0:
            break
        subprocess.run(["perl", "-e", "sleep 1"], check=False)
    xauth_bin = shutil.which("xauth") or "/opt/X11/bin/xauth"
    if not Path(xauth_bin).is_file():
        return
    nlist = subprocess.run([xauth_bin, "nlist", ":0"], env={**os.environ, "DISPLAY": ":0"}, capture_output=True, check=False)
    if nlist.returncode == 0 and nlist.stdout:
        fixed = re.sub(rb"^....", b"ffff", nlist.stdout, flags=re.MULTILINE)
        subprocess.run(
            ["podman", "exec", "-i", FORMS_CONTAINER, "xauth", "-f", f"{BOX}/.Xauthority", "nmerge", "-"],
            input=fixed,
            check=False,
        )


def render_report_in_container(job_id: int, claim_token: str) -> None:
    """Compile XML->RDF->REP and render PDF using 0600 cmdfiles deleted immediately."""
    subprocess.run(["podman", "exec", FORMS_CONTAINER, "sh", "-c", f"rm -rf {BOX} && mkdir -p {BOX}"], check=True)
    subprocess.run(["podman", "cp", str(REPORT_XML), f"{FORMS_CONTAINER}:{BOX}/{REPORT_NAME}.xml"], check=True)
    setup_xauth()

    pwd = SETTINGS["JFLOW_TEST_PASSWORD"]
    # Build cmdfiles in memory and stream via stdin into 0600 files inside container (never on CLI/stdout).
    conv_rdf_cmd = (
        f"stype=xmlfile\n"
        f"source={REPORT_NAME}.xml\n"
        f"dtype=rdffile\n"
        f"dest={REPORT_NAME}.rdf\n"
        f"userid=jf_report_svc/{pwd}@{DB_SERVICE}\n"
        f"batch=yes\n"
        f"overwrite=yes\n"
    )
    conv_rep_cmd = (
        f"stype=rdffile\n"
        f"source={REPORT_NAME}.rdf\n"
        f"dtype=repfile\n"
        f"dest={REPORT_NAME}.rep\n"
        f"userid=jf_report_svc/{pwd}@{DB_SERVICE}\n"
        f"batch=yes\n"
        f"overwrite=yes\n"
        f"compile_all=yes\n"
    )
    run_pdf_cmd = (
        f"report={REPORT_NAME}.rep\n"
        f"userid=jf_report_svc/{pwd}@{DB_SERVICE}\n"
        f"destype=file\n"
        f"desformat=pdf\n"
        f"desname={REPORT_NAME}.pdf\n"
        f"P_JOB_ID={job_id}\n"
        f"P_CLAIM_TOKEN={claim_token}\n"
        f"batch=yes\n"
        f"errfile=rwrun.err\n"
    )

    for fname, content in [
        ("conv_rdf.cmd", conv_rdf_cmd),
        ("conv_rep.cmd", conv_rep_cmd),
        ("run_pdf.cmd", run_pdf_cmd),
    ]:
        subprocess.run(
            ["podman", "exec", "-i", FORMS_CONTAINER, "sh", "-c", f"umask 077 && cat > {BOX}/{fname}"],
            input=content.encode("utf-8"),
            check=True,
        )

    script = f"""
set -e
cleanup() {{
  rm -f {BOX}/conv_rdf.cmd {BOX}/conv_rep.cmd {BOX}/run_pdf.cmd
}}
trap cleanup EXIT

H=/oracle_home_14c
cd {BOX}
mkdir -p /tmp/US
touch /tmp/prefs.ora
[ -f {BOX}/.Xauthority ] && export XAUTHORITY={BOX}/.Xauthority
export HOME=/tmp ORACLE_HOME=$H DOMAIN_HOME=$H/user_projects/domains/base_domain RW=$H/reports \\
  REPORTS_TMP=/tmp REPORTS_NO_DUMMY_PRINTER=TRUE REPORTS_DEFAULT_DISPLAY=NO TK_PRINT_STATUS=echo \\
  NLS_LANG=AMERICAN_AMERICA.WE8ISO8859P1 TK_ICON=$H/reports/plugins/resource \\
  TNS_ADMIN=$H/user_projects/domains/base_domain/config/fmwconfig \\
  REPORTS_CLASSPATH=$H/jdbc/lib/ojdbc11dms.jar:$H/reports/jlib/rwbuilder.jar:$H/reports/jlib/rwrun.jar:$H/jlib/zrclient.jar \\
  LD_LIBRARY_PATH=$H/lib:$H/oracle_common/lib:/usr/lib/jvm/jdk-17.0.12/lib:/usr/lib/jvm/jdk-17.0.12/lib/server \\
  REPORTS_PATH={BOX}:$H/reports/templates:$H/reports/printers

export COMPONENT_NAME=reptools1
export COMPONENT_CONFIG_PATH={BOX}/domain/config/fmwconfig/components/ReportsToolsComponent/$COMPONENT_NAME
export REPORTS_INSTANCE=$COMPONENT_CONFIG_PATH
mkdir -p $COMPONENT_CONFIG_PATH {BOX}/domain/servers/$COMPONENT_NAME/logs
sed "s/[\\$][\\$]component_name[\\$][\\$]/$COMPONENT_NAME/g" $H/reports/conf/ReportsTools/tools-logging.xml > $COMPONENT_CONFIG_PATH/logging.xml
for f in $H/reports/conf/*; do if [ -f "$f" ]; then cp "$f" $COMPONENT_CONFIG_PATH/; fi; done
export DOMAIN_HOME={BOX}/domain
for d in "" /reports /$COMPONENT_NAME; do
  mkdir -p $DOMAIN_HOME/servers/$COMPONENT_NAME$d/cache $DOMAIN_HOME/reports/cache $COMPONENT_CONFIG_PATH/cache
done
mkdir -p $DOMAIN_HOME/servers/$COMPONENT_NAME/reports/cache

if [ -x $H/bin/rwrun ]; then
  RWRUN=$H/bin/rwrun
else
  cp $H/bin/rwrun ./rwrun && chmod +x ./rwrun
  RWRUN=./rwrun
fi

$H/bin/rwconverter cmdfile=conv_rdf.cmd
rm -f conv_rdf.cmd
$H/bin/rwconverter cmdfile=conv_rep.cmd
rm -f conv_rep.cmd
timeout 90 $RWRUN cmdfile=run_pdf.cmd || {{ [ -f rwrun.err ] && cat rwrun.err; exit 1; }}
rm -f run_pdf.cmd
ls -l {REPORT_NAME}.rdf {REPORT_NAME}.rep {REPORT_NAME}.pdf
"""
    res = subprocess.run(["podman", "exec", FORMS_CONTAINER, "bash", "-c", script], capture_output=True, text=True, check=False)
    # Redact secrets from output defensively
    out = res.stdout.replace(pwd, "<REDACTED>").replace(claim_token, "<REDACTED>")
    err = res.stderr.replace(pwd, "<REDACTED>").replace(claim_token, "<REDACTED>")
    if out.strip():
        print(out.strip())
    if res.returncode != 0:
        if err.strip():
            print(err.strip(), file=sys.stderr)
        raise RuntimeError(f"Reports build/run exited with {res.returncode}")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for ext in ("rdf", "rep", "pdf"):
        subprocess.run(["podman", "cp", f"{FORMS_CONTAINER}:{BOX}/{REPORT_NAME}.{ext}", str(OUT_DIR / f"{REPORT_NAME}.{ext}")], check=True)


def main() -> int:
    print("== 1. Create report job as JF_N_CROWN_A")
    rc, out = run_sql(
        "JF_N_CROWN_A",
        """
DECLARE
  v_job_id NUMBER;
BEGIN
  jf_api.jf_report_api.create_job('JF_SPIKE_CASES', 900, v_job_id);
  COMMIT;
  DBMS_OUTPUT.PUT_LINE('JOB_ID|' || v_job_id);
END;
/
""",
    )
    if rc != 0:
        print(f"FAIL  CREATE_JOB: {out}")
        return 1
    m = re.search(r"JOB_ID\|(\d+)", out)
    if not m:
        print(f"FAIL  CREATE_JOB missing JOB_ID: {out}")
        return 1
    job_id = int(m.group(1))
    print(f"PASS  Created job_id={job_id}")

    print("== 2. Claim job as JF_REPORT_SVC")
    rc, out = run_sql(
        "JF_REPORT_SVC",
        f"""
DECLARE
  v_tok VARCHAR2(200);
BEGIN
  jf_api.jf_report_api.claim_job({job_id}, v_tok);
  COMMIT;
  DBMS_OUTPUT.PUT_LINE('TOKEN|' || v_tok);
END;
/
""",
    )
    if rc != 0:
        print(f"FAIL  CLAIM_JOB: {out}")
        return 1
    mt = re.search(r"TOKEN\|(\S+)", out)
    if not mt:
        print("FAIL  CLAIM_JOB missing token")
        return 1
    claim_token = mt.group(1)
    print(f"PASS  Claimed job_id={job_id} (token length={len(claim_token)}, redacted)")

    print("== 3. Compile XML -> RDF -> REP and render PDF via rwconverter + rwrun")
    render_report_in_container(job_id, claim_token)
    pdf_path = OUT_DIR / f"{REPORT_NAME}.pdf"
    if not pdf_path.is_file() or pdf_path.stat().st_size == 0:
        print(f"FAIL  PDF missing or empty: {pdf_path}")
        return 1
    pdf_bytes = pdf_path.read_bytes()
    pdf_sha256 = hashlib.sha256(pdf_bytes).hexdigest()
    print(f"PASS  PDF generated: {pdf_path} ({len(pdf_bytes)} bytes, sha256={pdf_sha256[:16]}...)")

    print("== 4. Extract PDF text and assert scoped rows")
    method, text = extract_pdf_text(pdf_path)
    has_n1 = "JF-SPIKE-N1" in text
    has_c1 = "JF-SPIKE-C1" in text
    print(f"INFO  PDF text extraction method={method}, chars={len(text)}")
    if not has_n1 or has_c1:
        print(f"FAIL  PDF scope assertion failed: JF-SPIKE-N1={has_n1}, JF-SPIKE-C1={has_c1}")
        return 1
    print("PASS  PDF contains JF-SPIKE-N1 and excludes JF-SPIKE-C1")

    print("== 5. Complete job as JF_REPORT_SVC with SHA-256 hash")
    rc, out = run_sql(
        "JF_REPORT_SVC",
        f"""
BEGIN
  jf_api.jf_report_api.complete_job({job_id}, '{claim_token}', '{pdf_sha256}');
  COMMIT;
  DBMS_OUTPUT.PUT_LINE('COMPLETE_OK');
END;
/
""",
        secrets=[claim_token],
    )
    if rc != 0 or "COMPLETE_OK" not in out:
        print(f"FAIL  COMPLETE_JOB: {out}")
        return 1
    print(f"PASS  COMPLETE_JOB succeeded for job_id={job_id}")

    print("== 6. Negative tests")
    # 6a. Token reuse returns 0 rows
    rc, out = run_sql(
        "JF_REPORT_SVC",
        f"""
DECLARE
  v_cnt NUMBER;
BEGIN
  SELECT COUNT(*) INTO v_cnt
    FROM TABLE(jf_api.jf_report_api.get_claimed_rows({job_id}, '{claim_token}'));
  DBMS_OUTPUT.PUT_LINE('REUSE_COUNT|' || v_cnt);
END;
/
""",
        secrets=[claim_token],
    )
    mc = re.search(r"REUSE_COUNT\|(\d+)", out)
    if rc != 0 or not mc or int(mc.group(1)) != 0:
        print(f"FAIL  Token reuse check failed: {out}")
        return 1
    print("PASS  Token reuse returned 0 rows")

    # 6b. JF_N_CROWN_A GET_OUTPUT_META succeeds
    rc, out = run_sql(
        "JF_N_CROWN_A",
        f"""
DECLARE
  v_status VARCHAR2(40);
  v_cnt    NUMBER;
  v_hash   VARCHAR2(128);
BEGIN
  jf_api.jf_report_api.get_output_meta({job_id}, v_status, v_cnt, v_hash);
  DBMS_OUTPUT.PUT_LINE('META|' || v_status || '|' || v_cnt || '|' || v_hash);
END;
/
""",
    )
    if rc != 0 or f"META|COMPLETED|1|{pdf_sha256}" not in out:
        print(f"FAIL  JF_N_CROWN_A GET_OUTPUT_META unexpected: {out}")
        return 1
    print("PASS  JF_N_CROWN_A GET_OUTPUT_META -> COMPLETED, row_count=1, hash matched")

    # 6c. JF_C_CROWN_A GET_OUTPUT_META denied with ORA-20100
    rc, out = run_sql(
        "JF_C_CROWN_A",
        f"""
WHENEVER SQLERROR CONTINUE
DECLARE
  v_status VARCHAR2(40);
  v_cnt    NUMBER;
  v_hash   VARCHAR2(128);
BEGIN
  jf_api.jf_report_api.get_output_meta({job_id}, v_status, v_cnt, v_hash);
  DBMS_OUTPUT.PUT_LINE('UNEXPECTED_ALLOW');
END;
/
""",
    )
    if "ORA-20100" not in out or "UNEXPECTED_ALLOW" in out:
        print(f"FAIL  JF_C_CROWN_A GET_OUTPUT_META not denied with ORA-20100: {out}")
        return 1
    print("PASS  JF_C_CROWN_A GET_OUTPUT_META denied with ORA-20100")

    print("ALL SPIKE REPORT CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
