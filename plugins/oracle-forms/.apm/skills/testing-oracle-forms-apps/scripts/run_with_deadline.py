#!/usr/bin/env python3
"""Run a long command with an enforced wall-clock deadline and incremental, timestamped progress.

Usage: run_with_deadline.py --max-seconds N [--stall-seconds M] -- COMMAND [ARGS...]
Every output line is echoed immediately as `[+SSSs] line` (flushed), so a 20-minute headless run shows progress
instead of one log at the end. At the deadline, or when no output arrives for --stall-seconds, the whole process
group is terminated (SIGTERM, then SIGKILL after 5 s) and the exit code is 124 (deadline) or 125 (stalled).
Otherwise the child's exit code is returned. Stdlib only; POSIX process groups.
"""
import argparse
import os
import queue
import signal
import subprocess
import sys
import threading
import time


def run(max_seconds, stall_seconds, cmd, out=sys.stdout):
    t0 = time.time()
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                            stdin=subprocess.DEVNULL, start_new_session=True)
    q = queue.Queue()
    def pump():
        for l in proc.stdout:
            q.put(l)
        q.put(None)

    threading.Thread(target=pump, daemon=True).start()
    last = time.time()
    code = None
    while True:
        try:
            line = q.get(timeout=0.5)
            if line is None:
                break
            last = time.time()
            out.write("[+%03ds] %s" % (time.time() - t0, line if line.endswith("\n") else line + "\n"))
            out.flush()
        except queue.Empty:
            pass
        if time.time() - t0 > max_seconds:
            code = 124
        elif stall_seconds and time.time() - last > stall_seconds:
            code = 125
        if code:
            out.write("[+%03ds] TERMINATING (%s)\n" % (time.time() - t0, "deadline" if code == 124 else "stalled"))
            out.flush()
            for sig in (signal.SIGTERM, signal.SIGKILL):
                try:
                    os.killpg(proc.pid, sig)
                except (ProcessLookupError, PermissionError):  # group already gone (macOS reports EPERM)
                    break
                try:
                    proc.wait(5)
                    break
                except subprocess.TimeoutExpired:
                    continue
            return code
    return proc.wait()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--max-seconds", type=float, required=True)
    ap.add_argument("--stall-seconds", type=float, default=0)
    ap.add_argument("cmd", nargs=argparse.REMAINDER)
    a = ap.parse_args(argv)
    cmd = a.cmd[1:] if a.cmd and a.cmd[0] == "--" else a.cmd
    if not cmd:
        ap.error("command required")
    return run(a.max_seconds, a.stall_seconds, cmd)


if __name__ == "__main__":
    sys.exit(main())
