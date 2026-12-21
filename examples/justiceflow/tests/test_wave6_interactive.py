#!/usr/bin/env python3
"""
test_wave6_interactive.py (CLI)
===============================

Purpose:
    REAL runtime interaction with the shared JfSideNav (JF-UI-003 / JF-UI-001 navigation): a Java Robot
    clicks, wheels and types in a live headless FSAL window (host Xvfb :99, container JDK17 frmsal.jar) and
    the assertions come from the FORM trace (ui-trace.log: FORM_START / NAV_SWITCH / ERROR FRM-), not from
    pixels. Reuses the Wave 5 harness (Xvfb, xauth, container setup, trace file, secret redaction).

    Tests:
      A nav_click_calendar  JF_N_REGISTRY on jf_registry.fmx clicks 'Calendar'; expects NAV_SWITCH
                            target=jf_calendar and a second FORM_START nav=SCHEDULER, no FRM- errors.
      B nav_keyboard        same start; focuses the rail and uses Tab/Down/Enter; expects a navigation.
                            JfSideNav has no key bindings today, so this FAILS until the bean gains them.
      C nav_capacity_480    480-px-high window; no role has more than 7 entries (capacity 12 at the form's
                            632-px rail), so scroll cannot be reached by data: wheels the rail (must be a
                            safe no-op) and clicks the LAST entry 'Reports'; expects NAV_SWITCH jf_reports.

Usage Examples:
    python3 examples/justiceflow/tests/test_wave6_interactive.py [--only nav_click_calendar,nav_keyboard]

Output:
    Screenshots/logs in $OFW_WORK_DIR/justiceflow/screenshots/wave6-interactive/, results JSON
    $OFW_WORK_DIR/justiceflow/test-results/jf-wave6-interactive.json
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_wave5_fsal as base  # noqa: E402
import wave6_session_tests as ws  # noqa: E402  (DB helpers: SESSION_ENDED count, session context)

SHOT_DIR = base.JF_WORK / "screenshots" / "wave6-interactive"
RESULTS_PATH = base.JF_WORK / "test-results" / "jf-wave6-interactive.json"
RAIL_BG = 0x25374B  # JfSideNavPainter.BG
NAV_PITCH, NAV_FIRST_Y, NAV_ROW_H = 46, 18, 40  # roomy pitch, no brand header (TITLE/SUBTITLE empty)

DRIVER = r"""
import java.awt.Rectangle;
import java.awt.Robot;
import java.awt.event.InputEvent;
import java.awt.image.BufferedImage;
import java.io.File;
import javax.imageio.ImageIO;

public class RobotDriver2 {
    public static void main(String[] a) throws Exception {
        Robot r = new Robot();
        r.setAutoDelay(60);
        String c = a[0];
        if ("snap".equals(c)) {
            BufferedImage img = r.createScreenCapture(new Rectangle(0, 0, Integer.parseInt(a[2]), Integer.parseInt(a[3])));
            ImageIO.write(img, "png", new File(a[1]));
            System.out.println("SNAP " + img.getWidth() + "x" + img.getHeight());
        } else if ("rail".equals(c)) {
            BufferedImage img = r.createScreenCapture(new Rectangle(0, 0, Integer.parseInt(a[1]), Integer.parseInt(a[2])));
            int minX = 9999, minY = 9999, maxY = -1, n = 0;
            for (int y = 0; y < img.getHeight(); y++) for (int x = 0; x < img.getWidth(); x++)
                if ((img.getRGB(x, y) & 0xFFFFFF) == 0x25374B) { n++; minX = Math.min(minX, x); minY = Math.min(minY, y); maxY = Math.max(maxY, y); }
            System.out.println("RAIL " + minX + " " + minY + " " + maxY + " " + n);
        } else if ("ink".equals(c)) {
            BufferedImage img = r.createScreenCapture(new Rectangle(Integer.parseInt(a[1]), Integer.parseInt(a[2]), Integer.parseInt(a[3]), Integer.parseInt(a[4])));
            int n = 0;
            for (int y = 0; y < img.getHeight(); y++) for (int x = 0; x < img.getWidth(); x++) {
                int p = img.getRGB(x, y); int lum = (((p >> 16) & 255) + ((p >> 8) & 255) + (p & 255)) / 3;
                if (lum < 110) n++;
            }
            System.out.println("INK " + n);
        } else if ("click".equals(c)) {
            r.mouseMove(Integer.parseInt(a[1]), Integer.parseInt(a[2])); r.delay(200);
            r.mousePress(InputEvent.BUTTON1_DOWN_MASK); r.delay(80); r.mouseRelease(InputEvent.BUTTON1_DOWN_MASK); r.delay(300);
            System.out.println("CLICK " + a[1] + "," + a[2]);
        } else if ("wheel".equals(c)) {
            r.mouseMove(Integer.parseInt(a[1]), Integer.parseInt(a[2])); r.delay(200);
            r.mouseWheel(Integer.parseInt(a[3])); r.delay(300);
            System.out.println("WHEEL " + a[3]);
        } else if ("key".equals(c)) {
            for (int i = 1; i < a.length; i++) {
                int k = (Integer) java.awt.event.KeyEvent.class.getField(a[i]).get(null);
                r.keyPress(k); r.delay(50); r.keyRelease(k); r.delay(250);
            }
            System.out.println("KEY " + String.join(",", java.util.Arrays.copyOfRange(a, 1, a.length)));
        } else if ("chord".equals(c)) {
            for (int i = 1; i < a.length; i++) { int k = (Integer) java.awt.event.KeyEvent.class.getField(a[i]).get(null); r.keyPress(k); r.delay(80); }
            for (int i = a.length - 1; i >= 1; i--) { int k = (Integer) java.awt.event.KeyEvent.class.getField(a[i]).get(null); r.keyRelease(k); r.delay(80); }
            r.delay(500);
            System.out.println("CHORD " + String.join("+", java.util.Arrays.copyOfRange(a, 1, a.length)));
        } else throw new IllegalArgumentException(c);
    }
}
"""

RUNS = [
    {"tag": "nav_click_calendar", "user": "JF_N_REGISTRY", "form": "jf_registry.fmx", "h": 900, "w": 1440,
     "rules": ["JF-UI-003", "JF-UI-001"]},
    {"tag": "calendar_cycle", "user": "JF_N_SCHED_A", "form": "jf_calendar.fmx", "h": 900, "w": 1440,
     "rules": ["JF-UI-003"]},   # book -> move -> cancel through real clicks; restores state
    {"tag": "calendar_view_only", "user": "JF_N_REGISTRY", "form": "jf_calendar.fmx", "h": 900, "w": 1440,
     "rules": ["JF-UI-003", "JF-SEC-003"]},
    {"tag": "bar_police", "user": "JF_N_POL_A", "form": "jf_police_report.fmx", "h": 900, "w": 1440, "rules": ["JF-UI-003"]},
    {"tag": "bar_inbox", "user": "JF_N_REGISTRY", "form": "jf_registry.fmx", "h": 900, "w": 1440, "rules": ["JF-UI-003"]},
    {"tag": "bar_files", "user": "JF_N_REGISTRY", "form": "jf_registry.fmx", "h": 900, "w": 1440, "rules": ["JF-UI-003"]},
    {"tag": "nav_keyboard", "user": "JF_N_REGISTRY", "form": "jf_registry.fmx", "h": 900, "w": 1440,
     "rules": ["JF-UI-003"]},
    {"tag": "nav_capacity_480", "user": "JF_N_REGISTRY", "form": "jf_registry.fmx", "h": 480, "w": 1440,
     "rules": ["JF-UI-003"]},
    {"tag": "dirty_cancel", "user": "JF_N_REGISTRY", "form": "jf_registry.fmx", "h": 900, "w": 1440,
     "rules": ["JF-UI-004"]},
    {"tag": "dirty_typed_no_tab", "user": "JF_N_REGISTRY", "form": "jf_registry.fmx", "h": 900, "w": 1440,
     "rules": ["JF-UI-004"]},
    {"tag": "dirty_discard", "user": "JF_N_REGISTRY", "form": "jf_registry.fmx", "h": 900, "w": 1440,
     "rules": ["JF-UI-004"]},
    {"tag": "signout_clears", "user": "JF_N_REGISTRY", "form": "jf_registry.fmx", "h": 900, "w": 1440,
     "rules": ["JF-UI-004"]},
    {"tag": "signout_dirty", "user": "JF_N_REGISTRY", "form": "jf_registry.fmx", "h": 900, "w": 1440,
     "rules": ["JF-UI-004"]},
]
DIRTY_TAGS = {"dirty_typed_no_tab", "dirty_cancel", "dirty_discard", "signout_clears", "signout_dirty"}
TYPED = ["VK_J", "VK_F", "VK_U", "VK_I", "VK_4", "VK_0", "VK_4"]  # "jfui404"
# Offsets from the rail's top-left pixel (the rail is the one fixed landmark): 'Court file reference' entry and the
# Forms alert buttons (Save / Discard / Cancel), measured on the 1440x900 screenshot.
COURT_REF_DX, COURT_REF_DY = 800 - 3, 607 - 99
ALERT_BTN = {"discard": (717 - 3, 497 - 99), "cancel": (812 - 3, 497 - 99)}  # alert buttons, from rail origin
CAL_CELL_DX, CAL_CELL_DY = 567, 387     # empty 13:00 cell in the Day calendar bean
CAL_BOOK_DX, CAL_BOOK_DY = 794, 567    # "Book selected time" button
CAL_MOVE_DX, CAL_CANCEL_DX = 985, 1168
CAL_REASON_DX, CAL_REASON_DY = 1047, 529
TODAY_PREFIX = ""   # chosen-time trace is "YYYY-MM-DD HH:MM PST"; matched by time-of-day only
EXTRA = {}  # per-tag side evidence for judge()


def robot(args):
    cmd = ["podman", "exec", "-e", "DISPLAY=host.containers.internal:99",
           "-e", f"XAUTHORITY={base.REMOTE_BOX}/.Xauthority", base.CONTAINER,
           "java", "-cp", base.REMOTE_BOX, "RobotDriver2", *args]
    return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout.strip()


def trace():
    return base.TRACE_LOG.read_text(errors="replace") if base.TRACE_LOG.is_file() else ""


def wait_for(pred, timeout):
    end = time.time() + timeout
    while time.time() < end:
        if pred(trace()):
            return True
        time.sleep(0.5)
    return False


def nav_xy(entry_idx, minx, miny):
    return minx + 90, miny + NAV_FIRST_Y + entry_idx * NAV_PITCH + NAV_ROW_H // 2


def wait_exit(proc, timeout):
    end = time.time() + timeout
    while time.time() < end:
        if proc.poll() is not None:
            return True
        time.sleep(0.5)
    return False


def snap(name, cap_w, cap_h):
    robot(["snap", f"{base.REMOTE_BOX}/{name}", str(cap_w), str(cap_h)])
    subprocess.run(["podman", "cp", f"{base.CONTAINER}:{base.REMOTE_BOX}/{name}", str(SHOT_DIR / name)], check=True)


def ink_court_ref(minx, miny):
    return int(robot(["ink", str(minx + COURT_REF_DX - 160), str(miny + COURT_REF_DY - 6), "300", "12"]).split()[1])


def drive_dirty(tag, minx, miny, cap_w, cap_h, pre, notes, proc):
    """JF-UI-004 flows. dirty_*: type into 'Court file reference' then click the Calendar rail entry."""
    if tag in ("dirty_typed_no_tab", "dirty_cancel", "dirty_discard", "signout_dirty"):
        robot(["click", str(minx + COURT_REF_DX), str(miny + COURT_REF_DY)])
        # Tab leaves the item so WHEN-VALIDATE-ITEM (mark_dirty) fires. Finding: without it a click on the rail
        # bean never validates the item, GLOBAL.JF_DIRTY stays N and the form navigates with no prompt.
        notes.append(robot(["key", *TYPED] + ([] if tag == "dirty_typed_no_tab" else ["VK_TAB"])))
        time.sleep(1.0)
        snap(f"{pre}_typed.png", cap_w, cap_h)
        EXTRA[tag] = {"ink_typed": ink_court_ref(minx, miny)}
    if tag.startswith("dirty_"):
        x, y = nav_xy(3, minx, miny)
        notes.append(robot(["click", str(x), str(y)]))
    else:
        notes.append(robot(["chord", "VK_ALT", "VK_A"]))
        snap(f"{pre}_menu.png", cap_w, cap_h)
        notes.append(robot(["key", "VK_O"]))
    if tag in ("dirty_typed_no_tab", "dirty_cancel", "dirty_discard", "signout_dirty"):
        if not wait_for(lambda t: "NAV_PROMPT" in t, 15):
            notes.append("no NAV_PROMPT")
            snap(f"{pre}_noprompt.png", cap_w, cap_h)
            return
        time.sleep(1.5)
        snap(f"{pre}_alert.png", cap_w, cap_h)
        btn = "discard" if tag == "dirty_discard" else "cancel"
        if btn in ALERT_BTN:
            dx, dy = ALERT_BTN[btn]
            notes.append(robot(["click", str(minx + dx), str(miny + dy)]))
        wait_for(lambda t: "NAV_CANCEL" in t or "NAV_DISCARD" in t, 10)
        time.sleep(4.0)
        snap(f"{pre}_after.png", cap_w, cap_h)
        if tag in ("dirty_cancel", "dirty_typed_no_tab"):
            EXTRA[tag]["ink_after"] = ink_court_ref(minx, miny)
    else:
        wait_for(lambda t: "SIGNOUT_CLEARED" in t, 15)
        EXTRA.setdefault(tag, {})["exited"] = wait_exit(proc, 20)
        snap(f"{pre}_after.png", cap_w, cap_h)


def interact(spec, shot_prefix):
    """Launch FSAL, drive the rail per tag, return (trace_text, notes list)."""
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
        if not wait_for(lambda t: "FORM_START" in t, 40):
            notes.append("no initial FORM_START")
            return trace(), notes
        time.sleep(3.0)
        rail = robot(["rail", str(cap_w), str(cap_h)]).split()
        minx, miny, maxy, cnt = (int(v) for v in rail[1:5])
        notes.append(f"rail_origin=({minx},{miny}) rows_to_{maxy} px={cnt}")
        if cnt < 1000:
            notes.append("rail not found")
            return trace(), notes
        shot = f"{shot_prefix}_before.png"
        robot(["snap", f"{base.REMOTE_BOX}/{shot}", str(cap_w), str(cap_h)])
        subprocess.run(["podman", "cp", f"{base.CONTAINER}:{base.REMOTE_BOX}/{shot}", str(SHOT_DIR / shot)], check=True)

        starts0 = trace().count("FORM_START")
        if tag in DIRTY_TAGS:
            drive_dirty(tag, minx, miny, cap_w, cap_h, shot_prefix, notes, proc)
            return trace(), notes
        if tag == "nav_click_calendar":
            x, y = nav_xy(3, minx, miny)  # Dashboard, Work queue, Registry, Calendar
            notes.append(robot(["click", str(x), str(y)]))
        elif tag.startswith("bar_"):
            time.sleep(3.0)
            if tag == "bar_files":
                notes.append(robot(["click", str(minx + 447), str(miny + 102)]))   # Court files tab
                time.sleep(3.0)
            for dx, dy, what in ((267, 265, "select row 2"), (1119, 197, "next page"), (267, 265, "select row 2 on page 2"),
                                 (1028, 197, "previous page"), (1213, 197, "refresh")):
                notes.append(what + ": " + robot(["click", str(minx + dx), str(miny + dy)]))
                time.sleep(2.5)
        elif tag in ("calendar_cycle", "calendar_view_only"):
            try:
                drive_calendar(tag, minx, miny, notes)
            except RuntimeError as exc:   # safety abort: the judge fails the run because the cycle is incomplete
                notes.append(str(exc))
        elif tag == "nav_keyboard":
            notes.append("focus: keyboard only (Alt+W, N = Workspaces > Navigation rail, then Down/Enter)")
            notes.append(robot(["chord", "VK_ALT", "VK_W"]))
            notes.append(robot(["key", "VK_N", "VK_DOWN", "VK_DOWN", "VK_DOWN", "VK_ENTER"]))
        elif tag == "nav_capacity_480":
            x, y = nav_xy(2, minx, miny)
            notes.append(robot(["wheel", str(x), str(y), "3"]))
            notes.append(robot(["wheel", str(x), str(y), "-3"]))
            x, y = nav_xy(5, minx, miny)  # last entry: Reports
            notes.append(robot(["click", str(x), str(y)]))
        wait_for(lambda t: t.count("FORM_START") > starts0 or "NAV_" in t, 20)
        time.sleep(3.0)
        shot = f"{shot_prefix}_after.png"
        robot(["snap", f"{base.REMOTE_BOX}/{shot}", str(cap_w), str(cap_h)])
        subprocess.run(["podman", "cp", f"{base.CONTAINER}:{base.REMOTE_BOX}/{shot}", str(SHOT_DIR / shot)], check=True)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        subprocess.run(["podman", "exec", base.CONTAINER, "pkill", "-f", "frmsal.jar"],
                       stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
        time.sleep(1.0)
    return trace(), notes


def open_slots_local():
    """Two open 30-minute local start minutes (first and last) for today in the scheduler's first room, from the API."""
    import w7_lib as w
    v = w.must("JF_N_SCHED_A", """SET SERVEROUTPUT ON
DECLARE v_c NUMBER; v_ids jf_api.jf_types.t_num_tab; v_codes jf_api.jf_types.t_vc2_tab; v_names jf_api.jf_types.t_vc2_tab;
 v_types jf_api.jf_types.t_vc2_tab; v_oc NUMBER; v_su jf_api.jf_types.t_vc2_tab; v_sl jf_api.jf_types.t_vc2_tab; v_lo NUMBER; v_hi NUMBER;
BEGIN
  jf_api.jf_workspace_api.list_location_rooms(v_c, v_ids, v_codes, v_names, v_types);
  jf_api.jf_workspace_api.list_open_slots(v_ids(1), TRUNC(SYSDATE), 30, v_oc, v_su, v_sl);
  FOR i IN 1 .. v_oc LOOP
    v_hi := TO_NUMBER(SUBSTR(v_sl(i), 12, 2)) * 60 + TO_NUMBER(SUBSTR(v_sl(i), 15, 2));
    IF v_hi BETWEEN 540 AND 960 THEN
      IF v_lo IS NULL THEN DBMS_OUTPUT.PUT_LINE('OUT:a=' || v_hi); v_lo := v_hi; END IF;
      DBMS_OUTPUT.PUT_LINE('OUT:b=' || v_hi);
    END IF;
  END LOOP;
END;""", "a", "b")
    a, b = int(v["a"]), int(v["b"])
    if b - a < 60:
        raise RuntimeError(f"not enough open time today for a move test: {a}..{b}")
    return a, b


def cal_y(miny, start_min):
    """Screen y of a time cell (calibrated: 13:00 -> rail_y + 387, 85 px per 180 minutes)."""
    return miny + CAL_CELL_DY + round((start_min - 780) * 85 / 180)


def hhmm(m):
    return f"{m // 60:02d}:{m % 60:02d}"


def drive_calendar(tag, minx, miny, notes):
    a_min, b_min = open_slots_local()
    notes.append(f"open slots chosen dynamically: {hhmm(a_min)} and {hhmm(b_min)}")
    time.sleep(2.0)
    cx = minx + CAL_CELL_DX

    def click_time(m, expect):
        notes.append(robot(["click", str(cx), str(cal_y(miny, m))]))
        wait_for(lambda t: expect in t, 12)

    def last_id(marker, after):
        """Last number following `marker` (and `after`) in the form trace, or None."""
        import re as _re
        hits = _re.findall(_re.escape(marker) + r".*?" + _re.escape(after) + r"(\d+)", trace())
        return hits[-1] if hits else None

    def type_reason():
        notes.append(robot(["click", str(minx + CAL_REASON_DX), str(miny + CAL_REASON_DY)]))
        notes.append(robot(["key", "VK_T", "VK_E", "VK_S", "VK_T"]))

    def press(dx, dy, expect):
        notes.append(robot(["click", str(minx + dx), str(miny + dy)]))
        wait_for(lambda t: expect in t, 15)

    if tag == "calendar_view_only":
        click_time(a_min, "CALENDAR_VIEW_ONLY")
        press(CAL_BOOK_DX, CAL_BOOK_DY, "CALENDAR_BOOK")   # disabled button: expected to do nothing
        time.sleep(2.0)
        return
    click_time(a_min, f"CALENDAR_TIME_CHOSEN {TODAY_PREFIX}")
    press(CAL_BOOK_DX, CAL_BOOK_DY, "CALENDAR_BOOK hearing=")
    time.sleep(2.0)
    made = last_id("CALENDAR_BOOK hearing=", "booking=")
    notes.append(f"booking created by the test: {made}")
    click_time(a_min, "CALENDAR_BOOKING_PICKED")
    if last_id("CALENDAR_BOOKING_PICKED ", "") != made:
        # safety: never move or cancel anything but the booking this test created (a misclick can land on a seed booking)
        notes.append(f"ABORT: click picked booking {last_id('CALENDAR_BOOKING_PICKED ', '')}, not {made}; nothing moved")
        raise RuntimeError("calendar_cycle clicked the wrong booking; aborted before move/cancel")
    click_time(b_min, f"CALENDAR_TIME_CHOSEN {TODAY_PREFIX}{hhmm(b_min)}")
    type_reason()
    press(CAL_MOVE_DX, CAL_BOOK_DY, "CALENDAR_MOVE booking=")
    time.sleep(2.0)
    moved_to = last_id("CALENDAR_MOVE booking=", "new=")
    click_time(b_min, "CALENDAR_BOOKING_PICKED")
    if last_id("CALENDAR_BOOKING_PICKED ", "") != moved_to:
        notes.append(f"ABORT: click picked booking {last_id('CALENDAR_BOOKING_PICKED ', '')}, not {moved_to}; nothing cancelled")
        raise RuntimeError("calendar_cycle clicked the wrong booking; aborted before cancel")
    type_reason()
    press(CAL_CANCEL_DX, CAL_BOOK_DY, "CALENDAR_CANCEL booking=")
    time.sleep(2.0)


BAR_USER = {"bar_police": "JF_N_POL_A", "bar_inbox": "JF_N_REGISTRY", "bar_files": "JF_N_REGISTRY"}


def judge_bars(tag, t):
    """Every bar the form drew must equal the authoritative API answer, selection/paging/refresh must change or repeat the
    key as expected, and no row may be drawn from a stale previous selection."""
    import re as _re
    import wave7_process_bar_tests as bt
    rows = []
    for ln in t.splitlines():
        m = _re.search(r"PROCESS_BAR ctx=(\w+) key=(\d+) states=(\S+)", ln)
        if m and (not rows or rows[-1] != m.groups()):   # the form draws twice on load: collapse immediate repeats
            rows.append(m.groups())
    if len(rows) < 4:
        return False, f"only {len(rows)} bar draws"
    user = BAR_USER[tag]
    bad = []
    for ctx, key, states in rows:
        out = bt.bar(user, ctx, key)[1]
        parsed = bt.parse(out)
        if not parsed or ",".join(parsed[1]).replace(",", "|") != states:
            bad.append((ctx, key, states, parsed and parsed[1]))
    keys = [k for _c, k, _s in rows]
    changed = len(set(keys)) >= 3          # row 1, row 2 and page-2 rows are different records
    why = f"{len(rows)} draws, keys={keys}, mismatches={bad}"
    return (not bad) and changed, why


def pos(t, needle):
    i = t.find(needle)
    return i if i >= 0 else 10**9


def judge(tag, t):
    starts = [ln for ln in t.splitlines() if "FORM_START" in ln]
    errs = [ln.strip() for ln in t.splitlines() if "ERROR FRM-" in ln]
    ex = EXTRA.get(tag, {})
    if tag in ("dirty_cancel", "dirty_typed_no_tab"):
        ok = (pos(t, "NAV_PROMPT NAV code=SCHEDULER") < pos(t, "NAV_CANCEL NAV code=SCHEDULER") < 10**9
              and "NAV_SWITCH" not in t and len(starts) == 1
              and ex.get("ink_typed", 0) >= 30 and ex.get("ink_after", 0) >= 0.7 * ex.get("ink_typed", 1))
    elif tag == "dirty_discard":
        ok = (pos(t, "NAV_PROMPT NAV code=SCHEDULER") < pos(t, "NAV_DISCARD NAV code=SCHEDULER")
              < pos(t, "NAV_SWITCH target=jf_calendar") < pos(t, "FORM_START screen=Calendar") < 10**9)
    elif tag == "signout_clears":
        ok = ("SIGNOUT_CLEARED" in t and "NAV_PROMPT" not in t and ex.get("exited") is True
              and ex.get("audit_delta") == 1 and ex.get("stateless") is True)
    elif tag == "signout_dirty":
        ok = (pos(t, "NAV_PROMPT SIGNOUT") < pos(t, "NAV_CANCEL SIGNOUT") < 10**9
              and "SIGNOUT_CLEARED" not in t and ex.get("ink_typed", 0) >= 30)
    elif tag.startswith("bar_"):
        ok, why = judge_bars(tag, t)
        print("   bars:", why)
        ok = ok and not errs
    elif tag == "calendar_cycle":
        i = [pos(t, k) for k in ("CALENDAR_TIME_CHOSEN", "CALENDAR_BOOK hearing=", "CALENDAR_BOOKING_PICKED",
                                 "CALENDAR_MOVE booking=", "CALENDAR_CANCEL booking=")]
        ok = i == sorted(i) and max(i) < 10**9 and not errs
    elif tag == "calendar_view_only":
        ok = "CALENDAR_VIEW_ONLY" in t and "CALENDAR_BOOK" not in t and "CALENDAR_TIME_CHOSEN" not in t and not errs
    elif tag == "nav_click_calendar":
        ok = "NAV_SWITCH target=jf_calendar" in t and any("nav=SCHEDULER" in s for s in starts[1:])
    elif tag == "nav_keyboard":
        ok = "NAV_SWITCH" in t and len(starts) >= 2
    else:
        ok = "NAV_SWITCH target=jf_reports" in t and any("nav=REPORTS" in s for s in starts[1:])
    return ok and not errs, errs


def main():
    ap = argparse.ArgumentParser(description="Live headless FSAL interactive JfSideNav tests (Robot).")
    ap.add_argument("--only")
    args = ap.parse_args()
    sel = {s.strip() for s in args.only.split(",")} if args.only else None
    runs = [r for r in RUNS if (r["tag"] in sel if sel else not r.get("opt_in"))]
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
                           input=DRIVER.encode(), check=True)
            for spec in runs:
                tag = spec["tag"]
                print(f"=== [{tag}] {spec['user']} {spec['form']} {spec['w']}x{spec['h']} ===")
                if tag == "signout_clears":
                    ws.base.SETTINGS  # session helpers (DB side)
                    before = ws.count("JF_N_REGISTRY")
                    ctx_a0 = ws.ctx("JF_N_SCHED_A")
                t, notes = interact(spec, tag)
                if tag == "signout_clears":
                    ex = EXTRA.setdefault(tag, {})
                    ex["audit_delta"] = ws.count("JF_N_REGISTRY") - before
                    ctx_a1, ctx_r = ws.ctx("JF_N_SCHED_A"), ws.ctx("JF_N_REGISTRY")
                    ex["stateless"] = bool(ctx_a1) and ctx_a1 == ctx_a0 and ctx_a1 != ctx_r
                    notes.append(f"audit_delta={ex['audit_delta']} sched_a_ctx={ctx_a1} registry_ctx={ctx_r}")
                t = base.redact(t, pwd)
                (SHOT_DIR / f"{tag}.trace.log").write_text(t, encoding="utf-8")
                passed, errs = judge(tag, t)
                ev = [ln.strip() for ln in t.splitlines() if "FORM_START" in ln or "NAV_" in ln]
                detail = f"evidence={ev[:6]} extra={EXTRA.get(tag, {})} notes={notes[:7]} frm_errs={errs[:2]}"
                print(f"  {'PASS' if passed else 'FAIL'}: {detail}")
                if not passed:
                    failures.append(f"{tag}: {detail}")
                results.append({"name": f"fsal_wave6_interactive_{tag}", "rules": spec["rules"],
                                "passed": passed, "detail": detail})
            for f in SHOT_DIR.iterdir():
                if f.is_file() and f.suffix in (".log", ".txt", ".json") and pwd in f.read_text(errors="replace"):
                    failures.append(f"SECRET LEAK in {f.name}")
            RESULTS_PATH.write_text(json.dumps({"suite": "justiceflow-wave6-interactive", "results": results}, indent=2) + "\n")
            print(f"Wrote {RESULTS_PATH}")
        finally:
            xvfb.terminate()
            try:
                xvfb.wait(timeout=5)
            except subprocess.TimeoutExpired:
                xvfb.kill()
    if failures:
        print("FAILURES:")
        for f in failures:
            print("  -", f)
        return 1
    print(f"OK: {len(results)}/{len(results)} interactive checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
