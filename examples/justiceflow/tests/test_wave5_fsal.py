#!/usr/bin/env python3
"""
test_wave5_fsal.py (CLI)
========================

Purpose:
    Run live headless Oracle Forms 14c FSAL verification and screenshot capture
    for the JusticeFlow Wave 5 modern shell and core workspaces against an
    invisible host Xvfb (:99) so the operator's desktop is never taken over.

    Captures 7 screenshots under $OFW_WORK_DIR/justiceflow/screenshots/wave5/:
      1. 01_crown_a_home.png      (JF_N_CROWN_A,   jf_home.fmx,          1440x900)
      2. 02_crown_a_case.png      (JF_N_CROWN_A,   jf_case.fmx,          1440x900)
      3. 03_crown_a_case_1280.png (JF_N_CROWN_A,   jf_case.fmx,          1280x800)
      4. 04_pol_a_police.png      (JF_N_POL_A,     jf_police_report.fmx, 1440x900)
      5. 05_intake_queue.png      (JF_N_INTAKE,    jf_intake.fmx,        1440x900)
      6. 06_crown_sup_review.png  (JF_N_CROWN_SUP, jf_review.fmx,        1440x900)
      7. 07_coast_crown_home.png  (JF_C_CROWN_A,   jf_home.fmx,          1440x900)

    Writes a manage_rules.py-compatible test results JSON to:
      $OFW_WORK_DIR/justiceflow/test-results/jf-wave5-ui.json

Key Input Dependencies:
    - .env: JFLOW_TEST_PASSWORD, DB_SERVICE, OFW_WORK_DIR, OFW_FORMS_CONTAINER
    - Host: /opt/X11/bin/Xvfb, /opt/X11/bin/xauth
    - Container: oracle-forms-14c with JDK 17 and /oracle_home_14c/forms/java/frmsal.jar

Usage Examples:
    python3 examples/justiceflow/tests/test_wave5_fsal.py
    python3 examples/justiceflow/tests/test_wave5_fsal.py --only crown_a_case,crown_a_home
"""

import argparse
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.parse
from pathlib import Path
from typing import Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "plugins/oracle-forms/.apm/skills/working-with-oracle-database-objects/scripts"))
from oracle_session import load_settings  # noqa: E402

SETTINGS = load_settings()
CONTAINER = SETTINGS.get("OFW_FORMS_CONTAINER") or "oracle-forms-14c"
DB_SERVICE = SETTINGS.get("DB_SERVICE") or "FREEPDB1"
WORK_DIR = Path(SETTINGS["OFW_WORK_DIR"])
JF_WORK = WORK_DIR / "justiceflow"
SHOT_DIR = JF_WORK / "screenshots" / "wave5"
RESULTS_PATH = JF_WORK / "test-results" / "jf-wave5-ui.json"
TRACE_LOG = JF_WORK / "ui-trace.log"
REMOTE_BOX = "/tmp/jf_w5_fsal"
DISPLAY_NUM = ":99"
XVFB_W, XVFB_H = 1480, 960

REQUIRED_JARS = [
    "jf_app_header.jar",
    "jf_side_nav.jar",
    "jf_metric_cards.jar",
    "jf_process_bar.jar",
    "jf_activity_timeline.jar",
]

RUNS = [
    {
        "tag": "crown_a_home",
        "user": "JF_N_CROWN_A",
        "form": "jf_home.fmx",
        "width": 1440,
        "height": 900,
        "shot": "01_crown_a_home.png",
        "rules": ["JF-UI-001", "JF-UI-002"],
    },
    {
        "tag": "crown_a_case",
        "user": "JF_N_CROWN_A",
        "form": "jf_case.fmx",
        "width": 1440,
        "height": 900,
        "shot": "02_crown_a_case.png",
        "rules": ["JF-UI-001", "JF-UI-002", "JF-UI-003", "JF-XCTX-008"],
    },
    {
        "tag": "crown_a_case_1280",
        "user": "JF_N_CROWN_A",
        "form": "jf_case.fmx",
        "width": 1280,
        "height": 800,
        "shot": "03_crown_a_case_1280.png",
        "rules": ["JF-UI-003"],
    },
    {
        "tag": "pol_a_police",
        "user": "JF_N_POL_A",
        "form": "jf_police_report.fmx",
        "width": 1440,
        "height": 900,
        "shot": "04_pol_a_police.png",
        "rules": ["JF-UI-001", "JF-UI-002"],
    },
    {
        "tag": "intake_queue",
        "user": "JF_N_INTAKE",
        "form": "jf_intake.fmx",
        "width": 1440,
        "height": 900,
        "shot": "05_intake_queue.png",
        "rules": ["JF-UI-001", "JF-UI-002"],
    },
    {
        "tag": "crown_sup_review",
        "user": "JF_N_CROWN_SUP",
        "form": "jf_review.fmx",
        "width": 1440,
        "height": 900,
        "shot": "06_crown_sup_review.png",
        "rules": ["JF-UI-001", "JF-UI-002"],
    },
    {
        "tag": "coast_crown_home",
        "user": "JF_C_CROWN_A",
        "form": "jf_home.fmx",
        "width": 1440,
        "height": 900,
        "shot": "07_coast_crown_home.png",
        "rules": ["JF-UI-001", "JF-UI-002"],
    },
]

ROBOT_JAVA = r"""
import java.awt.Rectangle;
import java.awt.Robot;
import java.awt.event.InputEvent;
import java.awt.image.BufferedImage;
import java.io.File;
import javax.imageio.ImageIO;

public class RobotDriver {
    public static void main(String[] args) throws Exception {
        Robot r = new Robot();
        r.setAutoDelay(60);
        String cmd = args[0];
        if ("snap".equals(cmd)) {
            int w = Integer.parseInt(args[2]);
            int h = Integer.parseInt(args[3]);
            BufferedImage img = r.createScreenCapture(new Rectangle(0, 0, w, h));
            ImageIO.write(img, "png", new File(args[1]));
            System.out.println("SNAP " + args[1] + " " + img.getWidth() + "x" + img.getHeight());
        } else if ("click".equals(cmd)) {
            int x = Integer.parseInt(args[1]);
            int y = Integer.parseInt(args[2]);
            r.mouseMove(x, y);
            r.delay(150);
            r.mousePress(InputEvent.BUTTON1_DOWN_MASK);
            r.delay(80);
            r.mouseRelease(InputEvent.BUTTON1_DOWN_MASK);
            r.delay(250);
            System.out.println("CLICK " + x + "," + y);
        } else {
            throw new IllegalArgumentException("Unknown command: " + cmd);
        }
    }
}
"""


def wait_tcp(host: str, port: int, timeout: float = 10.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection((host, port), timeout=1.0):
                return True
        except OSError:
            time.sleep(0.2)
    return False


def start_xvfb(xauth_file: Path) -> subprocess.Popen:
    xauth_bin = shutil.which("xauth") or "/opt/X11/bin/xauth"
    xvfb_bin = shutil.which("Xvfb") or "/opt/X11/bin/Xvfb"
    cookie = secrets.token_hex(16)
    xauth_file.write_bytes(b"")
    subprocess.run([xauth_bin, "-f", str(xauth_file), "add", DISPLAY_NUM, ".", cookie], check=True)
    proc = subprocess.Popen(
        [xvfb_bin, DISPLAY_NUM, "-screen", "0", f"{XVFB_W}x{XVFB_H}x24", "-listen", "tcp", "-auth", str(xauth_file)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    if not wait_tcp("127.0.0.1", 6099, timeout=10.0):
        err = (proc.stderr.read() or b"").decode(errors="replace")
        proc.terminate()
        raise RuntimeError(f"Xvfb :99 did not open port 6099: {err}")
    return proc


def setup_container(xauth_file: Path) -> None:
    xauth_bin = shutil.which("xauth") or "/opt/X11/bin/xauth"
    subprocess.run(["podman", "exec", CONTAINER, "sh", "-c", f"rm -rf {REMOTE_BOX} && mkdir -p {REMOTE_BOX}"], check=True)
    nlist = subprocess.check_output([xauth_bin, "-f", str(xauth_file), "nlist", DISPLAY_NUM])
    wild = b"\n".join(b"ffff" + line[4:] for line in nlist.splitlines() if len(line) >= 4) + b"\n"
    subprocess.run(
        ["podman", "exec", "-i", CONTAINER, "sh", "-c", f"xauth -f {REMOTE_BOX}/.Xauthority nmerge -"],
        input=wild,
        check=True,
    )
    subprocess.run(
        ["podman", "exec", "-i", CONTAINER, "sh", "-c", f"cat > {REMOTE_BOX}/RobotDriver.java && javac {REMOTE_BOX}/RobotDriver.java"],
        input=ROBOT_JAVA.encode("utf-8"),
        check=True,
    )


def redact(text: str, secret: str) -> str:
    return text.replace(secret, "<REDACTED>") if secret else text


def run_robot(args: List[str]) -> str:
    cmd = [
        "podman", "exec",
        "-e", "DISPLAY=host.containers.internal:99",
        "-e", f"XAUTHORITY={REMOTE_BOX}/.Xauthority",
        CONTAINER,
        "java", "-cp", REMOTE_BOX, "RobotDriver", *args,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return res.stdout.strip()


def run_single(spec: Dict) -> Tuple[str, str, int, List[str]]:
    pwd = SETTINGS["JFLOW_TEST_PASSWORD"]
    tag = spec["tag"]
    user = spec["user"]
    form = spec["form"]
    w = int(spec["width"])
    h = int(spec["height"])
    shot_name = spec["shot"]

    JF_WORK.mkdir(parents=True, exist_ok=True)
    TRACE_LOG.write_text("", encoding="utf-8")

    # Add a small window-chrome margin for Xvfb capture while sizing FSAL to target.
    cap_w = min(XVFB_W, w + 16)
    cap_h = min(XVFB_H, h + 44)

    logon = urllib.parse.quote(f"{user}/{pwd}@{DB_SERVICE}", safe="@/:")
    fsal_url = (
        f"http://127.0.0.1:7001/forms/frmservlet?config=justiceflow&form={form}"
        f"&width={w}&height={h}&otherparams=UI_TRACE%3DY&userid={logon}"
    )

    env = os.environ.copy()
    env["JF_FSAL_URL"] = fsal_url
    launcher = (
        "set -euo pipefail; "
        f"export DISPLAY=host.containers.internal:99 XAUTHORITY={REMOTE_BOX}/.Xauthority; "
        f"java -jar /oracle_home_14c/forms/java/frmsal.jar -url \"$JF_FSAL_URL\" -t 30000 > {REMOTE_BOX}/{tag}.log 2>&1"
    )
    proc = subprocess.Popen(
        ["podman", "exec", "-e", "JF_FSAL_URL", CONTAINER, "bash", "-c", launcher],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        deadline = time.time() + 28.0
        while time.time() < deadline:
            if TRACE_LOG.is_file() and TRACE_LOG.read_text(errors="replace").strip():
                time.sleep(3.0)
                break
            time.sleep(0.5)
        else:
            time.sleep(3.0)

        run_robot(["snap", f"{REMOTE_BOX}/{shot_name}", str(cap_w), str(cap_h)])
        subprocess.run(["podman", "cp", f"{CONTAINER}:{REMOTE_BOX}/{shot_name}", str(SHOT_DIR / shot_name)], check=True)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        subprocess.run(["podman", "exec", CONTAINER, "pkill", "-f", "frmsal.jar"], stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
        time.sleep(1.0)

    raw_log = subprocess.run(
        ["podman", "exec", CONTAINER, "cat", f"{REMOTE_BOX}/{tag}.log"],
        capture_output=True, text=True,
    ).stdout
    log_text = redact(raw_log, pwd)
    (SHOT_DIR / f"{tag}.log").write_text(log_text, encoding="utf-8")

    trace_text = redact(TRACE_LOG.read_text(errors="replace") if TRACE_LOG.is_file() else "", pwd)
    (SHOT_DIR / f"{tag}.trace.log").write_text(trace_text, encoding="utf-8")

    shot_file = SHOT_DIR / shot_name
    shot_bytes = shot_file.stat().st_size if shot_file.is_file() else 0
    missing_jars = [j for j in REQUIRED_JARS if j not in log_text]
    return log_text, trace_text, shot_bytes, missing_jars


def main() -> int:
    ap = argparse.ArgumentParser(description="Live headless Oracle 14c FSAL screenshot & verification runner for Wave 5.")
    ap.add_argument("--only", help="Comma-separated list of run tags to execute (e.g. crown_a_case,crown_a_home)")
    ap.add_argument("--skip-results", action="store_true", help="Do not overwrite jf-wave5-ui.json")
    args = ap.parse_args()

    selected = set(t.strip() for t in args.only.split(",")) if args.only else None
    runs = [r for r in RUNS if not selected or r["tag"] in selected]
    if not runs:
        print("No matching runs selected.", file=sys.stderr)
        return 2

    SHOT_DIR.mkdir(parents=True, exist_ok=True)
    RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    pwd = SETTINGS["JFLOW_TEST_PASSWORD"]

    results: List[Dict] = []
    failures: List[str] = []

    with tempfile.TemporaryDirectory() as tmp:
        xauth_file = Path(tmp) / "Xauthority"
        xvfb = start_xvfb(xauth_file)
        try:
            setup_container(xauth_file)
            print("Xvfb :99 + container RobotDriver ready (invisible, zero desktop takeover)")

            for spec in runs:
                tag = spec["tag"]
                print(f"=== [{tag}] {spec['user']} -> {spec['form']} ({spec['width']}x{spec['height']}) ===")
                log_text, trace_text, shot_bytes, missing_jars = run_single(spec)
                has_start = "FORM_START" in trace_text
                frm_errs = [ln.strip() for ln in trace_text.splitlines() if "ERROR FRM-" in ln]
                passed = (shot_bytes > 10_000) and has_start and (not missing_jars) and (not frm_errs)

                detail_parts = [
                    f"shot={spec['shot']}({shot_bytes}B)",
                    f"form_start={has_start}",
                    f"trace_lines={len(trace_text.splitlines())}",
                ]
                if missing_jars:
                    detail_parts.append(f"missing_jars={missing_jars}")
                if frm_errs:
                    detail_parts.append(f"frm_errs={frm_errs[:3]}")
                detail = " ".join(detail_parts)
                print(f"  {'PASS' if passed else 'FAIL'}: {detail}")
                if trace_text.strip():
                    for ln in trace_text.splitlines()[:8]:
                        print(f"    {ln}")
                else:
                    print(f"  log excerpt:\n{log_text[:600]}")

                if not passed:
                    failures.append(f"{tag}: {detail}")

                results.append({
                    "name": f"fsal_wave5_{tag}",
                    "rules": spec["rules"],
                    "passed": passed,
                    "detail": detail,
                })

            # Scan all written artifacts for secret leaks
            for f in SHOT_DIR.iterdir():
                if f.is_file() and f.suffix in (".log", ".txt", ".json") and pwd in f.read_text(errors="replace"):
                    failures.append(f"SECRET LEAK in {f.name}")

            if not args.skip_results:
                payload = {
                    "suite": "justiceflow-wave5-ui",
                    "results": results,
                }
                RESULTS_PATH.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
                print(f"Wrote {RESULTS_PATH}")

            if failures:
                print("FAILURES:")
                for fl in failures:
                    print(f"  - {fl}")
                return 1
            print(f"OK: {len(results)}/{len(results)} Wave 5 FSAL checks passed, zero secret leaks")
            return 0
        finally:
            xvfb.terminate()
            try:
                xvfb.wait(timeout=5)
            except subprocess.TimeoutExpired:
                xvfb.kill()


if __name__ == "__main__":
    sys.exit(main())
