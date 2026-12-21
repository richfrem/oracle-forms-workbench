#!/usr/bin/env python3
"""
test_spike_fsal.py (CLI)
========================

Purpose:
    Run live Oracle Forms 14c FSAL verification for the JusticeFlow Wave 2 spike (`jf_spike.fmx`)
    against an invisible host Xvfb (:99) so the operator's desktop is never taken over.
    Executes `frmsal.jar` inside `oracle-forms-14c` using JDK 17 for three named database personas:
      - JF_N_CROWN_A (NORTH assigned -> sees JF-SPIKE-N1, interacts with ProcessBar/Timeline/Forged Action)
      - JF_C_CROWN_A (COAST assigned -> sees JF-SPIKE-C1 only)
      - JF_N_CROWN_B (NORTH unassigned -> sees 0 cases, empty timeline, unknown chevron state)

Key Input Dependencies:
    - .env: JFLOW_TEST_PASSWORD, DB_SERVICE, OFW_WORK_DIR, OFW_FORMS_CONTAINER
    - Host: /opt/X11/bin/Xvfb, /opt/X11/bin/xauth
    - Container: oracle-forms-14c with JDK 17 and /oracle_home_14c/forms/java/frmsal.jar

Usage Examples:
    python3 examples/justiceflow/spike/test_spike_fsal.py
    python3 examples/justiceflow/spike/test_spike_fsal.py --click-bar 250,145 --click-timeline 1050,435 --click-forged 1165,145

Output:
    - PNG screenshots under $OFW_WORK_DIR/justiceflow/spike/screenshots/
    - Password-redacted FSAL logs and trace excerpts under the same folder
    - Exit 0 on success (zero password leaks, all expected jar/trace checks green), 1 otherwise
"""

import argparse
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
from typing import List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "plugins/oracle-forms/.apm/skills/working-with-oracle-database-objects/scripts"))
from oracle_session import load_settings  # noqa: E402

SETTINGS = load_settings()
CONTAINER = SETTINGS.get("OFW_FORMS_CONTAINER") or "oracle-forms-14c"
DB_SERVICE = SETTINGS.get("DB_SERVICE") or "FREEPDB1"
WORK_DIR = Path(SETTINGS["OFW_WORK_DIR"])
SPIKE_DIR = WORK_DIR / "justiceflow" / "spike"
SHOT_DIR = SPIKE_DIR / "screenshots"
TRACE_LOG = SPIKE_DIR / "ui-trace.log"
REMOTE_BOX = "/tmp/jf_fsal"
DISPLAY_NUM = ":99"
SCREEN_W, SCREEN_H = 1440, 920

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
            BufferedImage img = r.createScreenCapture(new Rectangle(0, 0, 1440, 920));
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
            r.delay(200);
            System.out.println("CLICK " + x + "," + y);
        } else {
            throw new IllegalArgumentException("Unknown command: " + cmd);
        }
    }
}
"""


def parse_xy(val: str) -> Tuple[int, int]:
    """Parse an 'x,y' coordinate pair."""
    x_s, y_s = val.split(",", 1)
    return int(x_s.strip()), int(y_s.strip())


def wait_tcp(host: str, port: int, timeout: float = 10.0) -> bool:
    """Wait until a TCP listener accepts connections."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection((host, port), timeout=1.0):
                return True
        except OSError:
            time.sleep(0.2)
    return False


def start_xvfb(xauth_file: Path) -> subprocess.Popen:
    """Start invisible host Xvfb on :99 with a random MIT-MAGIC-COOKIE-1."""
    xauth_bin = shutil.which("xauth") or "/opt/X11/bin/xauth"
    xvfb_bin = shutil.which("Xvfb") or "/opt/X11/bin/Xvfb"
    cookie = secrets.token_hex(16)
    xauth_file.write_bytes(b"")
    subprocess.run([xauth_bin, "-f", str(xauth_file), "add", DISPLAY_NUM, ".", cookie], check=True)
    proc = subprocess.Popen(
        [xvfb_bin, DISPLAY_NUM, "-screen", "0", f"{SCREEN_W}x{SCREEN_H}x24", "-listen", "tcp", "-auth", str(xauth_file)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    if not wait_tcp("127.0.0.1", 6099, timeout=10.0):
        err = (proc.stderr.read() or b"").decode(errors="replace")
        proc.terminate()
        raise RuntimeError(f"Xvfb :99 did not open port 6099: {err}")
    return proc


def setup_container(xauth_file: Path) -> None:
    """Copy X11 cookie and compile RobotDriver.java inside oracle-forms-14c."""
    xauth_bin = shutil.which("xauth") or "/opt/X11/bin/xauth"
    subprocess.run(["podman", "exec", CONTAINER, "sh", "-c", f"rm -rf {REMOTE_BOX} && mkdir -p {REMOTE_BOX}"], check=True)
    nlist = subprocess.check_output([xauth_bin, "-f", str(xauth_file), "nlist", DISPLAY_NUM])
    # Rewrite address family to FamilyWild (ffff) so host.containers.internal matches inside the container.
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
    """Remove any occurrence of the test password from logs/output."""
    return text.replace(secret, "<REDACTED>") if secret else text


def run_robot(args: List[str]) -> str:
    """Run RobotDriver inside oracle-forms-14c against the invisible Xvfb display."""
    cmd = [
        "podman", "exec",
        "-e", "DISPLAY=host.containers.internal:99",
        "-e", f"XAUTHORITY={REMOTE_BOX}/.Xauthority",
        CONTAINER,
        "java", "-cp", REMOTE_BOX, "RobotDriver", *args,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return res.stdout.strip()


def run_persona(
    username: str,
    tag: str,
    shot_name: str,
    clicks: List[Tuple[str, Tuple[int, int]]],
    after_shot: Optional[str],
) -> Tuple[str, str]:
    """Launch jf_spike.fmx in real FSAL for one persona, capture screenshot(s), click events, return (log, trace)."""
    pwd = SETTINGS["JFLOW_TEST_PASSWORD"]
    SPIKE_DIR.mkdir(parents=True, exist_ok=True)
    TRACE_LOG.write_text("", encoding="utf-8")

    logon = urllib.parse.quote(f"{username}/{pwd}@{DB_SERVICE}", safe="@/:")
    fsal_url = (
        f"http://127.0.0.1:7001/forms/frmservlet?config=justiceflow&form=jf_spike.fmx"
        f"&width=1400&height=860&otherparams=UI_TRACE%3DY&userid={logon}"
    )

    env = os.environ.copy()
    env["JF_FSAL_URL"] = fsal_url

    launcher = (
        "set -euo pipefail; "
        f"export DISPLAY=host.containers.internal:99 XAUTHORITY={REMOTE_BOX}/.Xauthority; "
        f"java -jar /oracle_home_14c/forms/java/frmsal.jar -url \"$JF_FSAL_URL\" -t 30000 > {REMOTE_BOX}/{tag}.log 2>&1"
    )
    proc = subprocess.Popen(
        [
            "podman", "exec",
            "-e", "JF_FSAL_URL",
            CONTAINER, "bash", "-c", launcher,
        ],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        # Wait for UI trace load line (up to 25s), then settle briefly for Java beans to paint.
        deadline = time.time() + 25.0
        while time.time() < deadline:
            if TRACE_LOG.is_file() and TRACE_LOG.read_text(errors="replace").strip():
                time.sleep(2.5)
                break
            time.sleep(0.5)
        else:
            time.sleep(3.0)

        run_robot(["snap", f"{REMOTE_BOX}/{shot_name}"])
        subprocess.run(["podman", "cp", f"{CONTAINER}:{REMOTE_BOX}/{shot_name}", str(SHOT_DIR / shot_name)], check=True)

        if clicks and after_shot:
            for label, (cx, cy) in clicks:
                out = run_robot(["click", str(cx), str(cy)])
                print(f"  [{tag}] {label}: {out}")
                time.sleep(1.5)
            run_robot(["snap", f"{REMOTE_BOX}/{after_shot}"])
            subprocess.run(["podman", "cp", f"{CONTAINER}:{REMOTE_BOX}/{after_shot}", str(SHOT_DIR / after_shot)], check=True)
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
    return log_text, trace_text


def main() -> int:
    ap = argparse.ArgumentParser(description="Live headless Oracle 14c FSAL verification for JusticeFlow Wave 2 spike.")
    ap.add_argument("--click-bar", help="x,y coordinates for JfProcessBar chevron click")
    ap.add_argument("--click-timeline", help="x,y coordinates for JfActivityTimeline first event click")
    ap.add_argument("--click-forged", help="x,y coordinates for Test Forged Action button click")
    args = ap.parse_args()

    SHOT_DIR.mkdir(parents=True, exist_ok=True)
    pwd = SETTINGS["JFLOW_TEST_PASSWORD"]
    clicks: List[Tuple[str, Tuple[int, int]]] = []
    if args.click_bar:
        clicks.append(("bar", parse_xy(args.click_bar)))
    if args.click_timeline:
        clicks.append(("timeline", parse_xy(args.click_timeline)))
    if args.click_forged:
        clicks.append(("forged", parse_xy(args.click_forged)))

    with tempfile.TemporaryDirectory() as tmp:
        xauth_file = Path(tmp) / "Xauthority"
        xvfb = start_xvfb(xauth_file)
        try:
            setup_container(xauth_file)
            print("Xvfb :99 + container RobotDriver ready (invisible, zero desktop takeover)")

            runs = [
                ("JF_N_CROWN_A", "n_crown_a", "01_n_crown_a_initial.png", clicks, "02_n_crown_a_after_events.png" if clicks else None),
                ("JF_C_CROWN_A", "c_crown_a", "03_c_crown_a_initial.png", [], None),
                ("JF_N_CROWN_B", "n_crown_b", "04_n_crown_b_unassigned.png", [], None),
            ]
            failures: List[str] = []
            for user, tag, shot, c_list, after in runs:
                print(f"=== Running live FSAL: {user} ===")
                log_text, trace_text = run_persona(user, tag, shot, c_list, after)
                jar_bar = "jf_process_bar.jar" in log_text
                jar_tl = "jf_activity_timeline.jar" in log_text
                print(f"  jars: process_bar={jar_bar} activity_timeline={jar_tl}")
                if not (jar_bar and jar_tl):
                    failures.append(f"{tag}: missing jar download line in FSAL log")
                print(f"  trace lines ({len(trace_text.splitlines())}):")
                for line in trace_text.splitlines()[:20]:
                    print(f"    {line}")
                if not trace_text.strip():
                    print(f"  log excerpt:\n{log_text[:800]}")

            # Scan outputs for secret leaks
            for f in SHOT_DIR.iterdir():
                if f.is_file() and f.suffix in (".log", ".txt") and pwd in f.read_text(errors="replace"):
                    failures.append(f"SECRET LEAK in {f.name}")

            if failures:
                print("FAILURES:")
                for fl in failures:
                    print(f"  - {fl}")
                return 1
            print("OK: live headless FSAL runs complete, zero secret leaks")
            return 0
        finally:
            xvfb.terminate()
            try:
                xvfb.wait(timeout=5)
            except subprocess.TimeoutExpired:
                xvfb.kill()


if __name__ == "__main__":
    sys.exit(main())
