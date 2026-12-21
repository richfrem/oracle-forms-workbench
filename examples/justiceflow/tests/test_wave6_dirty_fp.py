#!/usr/bin/env python3
"""
test_wave6_dirty_fp.py (CLI)
============================

Purpose:
    False-positive check for the JF-UI-004 dirty detection in jf_common.confirm_unsaved. For a representative
    form per role: open the form, change nothing, click the first rail entry that differs from the current
    screen, and assert NAV_SWITCH happens with NO NAV_PROMPT (and no FRM- error). Also hosts the
    documents_check_content live check (jf_documents 'Check content'). Reuses the interactive Robot harness.

Usage Examples:
    python3 examples/justiceflow/tests/test_wave6_dirty_fp.py [--only nav_fp_jf_home,documents_check_content]

Output:
    Screenshots/traces in $OFW_WORK_DIR/justiceflow/screenshots/wave6-dirty-fp/, results JSON
    $OFW_WORK_DIR/justiceflow/test-results/jf-wave6-dirty-fp.json
"""
import argparse
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_wave6_interactive as it  # noqa: E402

base = it.base
SHOT_DIR = base.JF_WORK / "screenshots" / "wave6-dirty-fp"
RESULTS_PATH = base.JF_WORK / "test-results" / "jf-wave6-dirty-fp.json"
it.SHOT_DIR = SHOT_DIR

FORMS = [("jf_home", "JF_N_CROWN_A"), ("jf_queue", "JF_N_CROWN_A"), ("jf_police_report", "JF_N_POL_A"),
         ("jf_intake", "JF_N_INTAKE"), ("jf_assessment", "JF_N_CROWN_A"), ("jf_review", "JF_N_CROWN_SUP"),
         ("jf_registry", "JF_N_REGISTRY"), ("jf_calendar", "JF_N_SCHED_A"), ("jf_hearing", "JF_N_COURT_CLERK"),
         ("jf_documents", "JF_N_CROWN_A"), ("jf_records", "JF_N_RECORDS"),
         ("jf_access_admin", "JF_N_ACCESS_ADMIN_A"), ("jf_audit", "JF_N_AUDITOR"), ("jf_reports", "JF_N_CROWN_A")]
RUNS = [{"tag": f"nav_fp_{f}", "user": u, "form": f + ".fmx", "h": 900, "w": 1440, "rules": ["JF-UI-004"],
         "entry": 1 if f == "jf_home" else 0} for f, u in FORMS]
RUNS.append({"tag": "documents_check_content", "user": "JF_N_CROWN_A", "form": "jf_documents.fmx", "h": 900,
             "w": 1440, "rules": ["JF-DOC-001"], "entry": 0})
# Documents screen coordinates as offsets from the rail origin (set after screenshot inspection).
DOC_ROW_DX, DOC_ROW_DY = 297, 232
DOC_BTN_DX, DOC_BTN_DY = 994, 418
try:
    from dirty_fp_coords import *  # noqa: F401,F403  (optional local override, not shipped)
except ImportError:
    pass


def drive(spec, minx, miny, cap_w, cap_h, pre, notes):
    if spec["tag"] == "documents_check_content":
        snap = it.snap
        robot = it.robot
        robot(["click", str(minx + DOC_ROW_DX), str(miny + DOC_ROW_DY)])
        time.sleep(1.5)
        snap(f"{pre}_selected.png", cap_w, cap_h)
        notes.append(robot(["click", str(minx + DOC_BTN_DX), str(miny + DOC_BTN_DY)]))
        time.sleep(6.0)
        snap(f"{pre}_after.png", cap_w, cap_h)
        return
    x, y = it.nav_xy(spec["entry"], minx, miny)
    notes.append(it.robot(["click", str(x), str(y)]))
    it.wait_for(lambda t: t.count("FORM_START") > 1 or "NAV_" in t, 20)
    time.sleep(3.0)


def interact(spec, pre):
    import os
    import urllib.parse
    pwd = base.SETTINGS["JFLOW_TEST_PASSWORD"]
    w, h, tag = spec["w"], spec["h"], spec["tag"]
    base.TRACE_LOG.write_text("", encoding="utf-8")
    cap_w, cap_h = min(base.XVFB_W, w + 16), min(base.XVFB_H, h + 44)
    logon = urllib.parse.quote(f"{spec['user']}/{pwd}@{base.DB_SERVICE}", safe="@/:")
    url = (f"http://127.0.0.1:7001/forms/frmservlet?config=justiceflow&form={spec['form']}"
           f"&width={w}&height={h}&otherparams=UI_TRACE%3DY&userid={logon}")
    env = os.environ.copy()
    env["JF_FSAL_URL"] = url
    launcher = ("set -euo pipefail; "
                f"export DISPLAY=host.containers.internal:99 XAUTHORITY={base.REMOTE_BOX}/.Xauthority; "
                f"java -jar /oracle_home_14c/forms/java/frmsal.jar -url \"$JF_FSAL_URL\" -t 30000 > {base.REMOTE_BOX}/{tag}.log 2>&1")
    proc = subprocess.Popen(["podman", "exec", "-e", "JF_FSAL_URL", base.CONTAINER, "bash", "-c", launcher],
                            env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    notes = []
    try:
        if not it.wait_for(lambda t: "FORM_START" in t, 40):
            notes.append("no initial FORM_START")
            return it.trace(), notes
        time.sleep(3.0)
        rail = it.robot(["rail", str(cap_w), str(cap_h)]).split()
        minx, miny, maxy, cnt = (int(v) for v in rail[1:5])
        notes.append(f"rail_origin=({minx},{miny}) px={cnt}")
        if cnt < 1000:
            notes.append("rail not found")
            return it.trace(), notes
        it.snap(f"{pre}_before.png", cap_w, cap_h)
        drive(spec, minx, miny, cap_w, cap_h, pre, notes)
        it.snap(f"{pre}_end.png", cap_w, cap_h)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        subprocess.run(["podman", "exec", base.CONTAINER, "pkill", "-f", "frmsal.jar"],
                       stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
        time.sleep(1.0)
    return it.trace(), notes


def judge(tag, t):
    errs = [ln.strip() for ln in t.splitlines() if "ERROR FRM-" in ln or "ORA-" in ln]
    if tag == "documents_check_content":
        return "CHECK_CONTENT doc=" in t and "bytes=" in t and not errs, errs  # screenshot shows Bytes read + Hash Matches
    return "NAV_SWITCH" in t and "NAV_PROMPT" not in t and not errs, errs


def main():
    ap = argparse.ArgumentParser(description="Dirty-detection false-positive checks (live FSAL, Robot).")
    ap.add_argument("--only")
    args = ap.parse_args()
    sel = {s.strip() for s in args.only.split(",")} if args.only else None
    runs = [r for r in RUNS if not sel or r["tag"] in sel]
    SHOT_DIR.mkdir(parents=True, exist_ok=True)
    RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    pwd = base.SETTINGS["JFLOW_TEST_PASSWORD"]
    results, failures = [], []
    with tempfile.TemporaryDirectory() as tmp:
        xauth = Path(tmp) / "Xauthority"
        xvfb = base.start_xvfb(xauth)
        try:
            base.setup_container(xauth)
            subprocess.run(["podman", "exec", "-i", base.CONTAINER, "sh", "-c",
                            f"cat > {base.REMOTE_BOX}/RobotDriver2.java && javac {base.REMOTE_BOX}/RobotDriver2.java"],
                           input=it.DRIVER.encode(), check=True)
            for spec in runs:
                tag = spec["tag"]
                print(f"=== [{tag}] {spec['user']} {spec['form']} ===", flush=True)
                t, notes = interact(spec, tag)
                t = base.redact(t, pwd)
                (SHOT_DIR / f"{tag}.trace.log").write_text(t, encoding="utf-8")
                passed, errs = judge(tag, t)
                ev = [ln.split("|", 2)[-1].strip() for ln in t.splitlines() if "FORM_START" in ln or "NAV_" in ln or "DIRTY" in ln]
                detail = f"evidence={ev[:6]} notes={notes[:4]} errs={errs[:2]}"
                print(f"  {'PASS' if passed else 'FAIL'}: {detail}", flush=True)
                if not passed:
                    failures.append(f"{tag}: {detail}")
                results.append({"name": f"fsal_wave6_dirty_fp_{tag}", "rules": spec["rules"], "passed": passed, "detail": detail})
            RESULTS_PATH.write_text(json.dumps({"suite": "justiceflow-wave6-dirty-fp", "results": results}, indent=2) + "\n")
        finally:
            xvfb.terminate()
            try:
                xvfb.wait(timeout=5)
            except subprocess.TimeoutExpired:
                xvfb.kill()
    for f in failures:
        print("FAIL -", f)
    print(f"{len(results) - len(failures)}/{len(results)} passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
