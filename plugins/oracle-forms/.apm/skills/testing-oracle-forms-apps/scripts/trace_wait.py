#!/usr/bin/env python3
"""Fresh-boundary trace waiting for UI tests (stdlib only).

Problem: a test helper that waits on an accumulated trace file lets an OLD
marker satisfy a LATER wait. This module makes every wait start from a mark
taken just before the action, so only lines written after the mark count.

Library usage::

    from trace_wait import TraceCursor, TraceTimeout, assert_identity

    cur = TraceCursor("/path/to/forms.trace")
    cur.mark()
    click_save_button()
    m = cur.wait_for(r"SAVED id=(\\d+)", timeout=10)
    assert_identity(m, expected_key="1042")

    # or in one call (marks, runs action, waits, returns the groups):
    groups = cur.expect("save", r"SAVED id=(\\d+)", timeout=10, action=click_save_button)

Behaviour:
  * wait_for() looks ONLY at lines after the last mark() (since_mark=True).
  * Timeout raises TraceTimeout unless raise_on_timeout=False (returns None).
  * A missing file counts as empty. If the file shrinks or its inode changes
    (rotation/truncation) the cursor resets to offset 0, sets .rotated and
    appends a note to .events, so no line is silently skipped.
  * Only complete (newline terminated) lines are consumed.

CLI::

    python3 trace_wait.py FILE PATTERN [--timeout 10] [--mark-now]
    # Marks at the current end of FILE (--mark-now) and waits for a NEW match;
    # without --mark-now it marks at start of file (matches any line).
    # Exit 0 match (groups printed), 1 timeout.
"""
import argparse
import os
import re
import sys
import time


class TraceTimeout(Exception):
    """No new matching trace line appeared before the timeout."""


class IdentityMismatch(AssertionError):
    """The trace line names a different record than the test expected."""


class TraceCursor:
    def __init__(self, path, poll=0.05):
        self.path = str(path)
        self.poll = poll
        self.offset = 0
        self.line_count = 0
        self._inode = None
        self.rotated = False
        self.events = []
        self.mark()

    # -- file helpers -----------------------------------------------------
    def _stat(self):
        try:
            return os.stat(self.path)
        except OSError:
            return None

    def _check_rotation(self):
        st = self._stat()
        if st is None:
            return None
        if st.st_size < self.offset or (
            self._inode is not None and st.st_ino != self._inode
        ):
            self.events.append(
                "rotated: offset %d reset to 0 (size %d)" % (self.offset, st.st_size)
            )
            self.rotated = True
            self.offset = 0
            self.line_count = 0
        self._inode = st.st_ino
        return st

    def _read_from(self, offset):
        try:
            with open(self.path, "rb") as fh:
                fh.seek(offset)
                data = fh.read()
        except OSError:
            return []
        end = data.rfind(b"\n")
        if end < 0:
            return []
        text = data[: end + 1].decode("utf-8", "replace")
        return text.splitlines()

    # -- public API -------------------------------------------------------
    def mark(self):
        """Record the current end of the file; later waits ignore earlier lines."""
        st = self._stat()
        self.rotated = False
        if st is None:
            self.offset, self.line_count, self._inode = 0, 0, None
            return 0
        self._inode = st.st_ino
        with open(self.path, "rb") as fh:
            data = fh.read()
        end = data.rfind(b"\n")
        self.offset = end + 1 if end >= 0 else 0
        self.line_count = data[: self.offset].count(b"\n")
        return self.offset

    def new_lines(self, since_mark=True):
        """Complete lines written after the last mark (or all lines)."""
        self._check_rotation()
        return self._read_from(self.offset if since_mark else 0)

    def wait_for(self, pattern_or_predicate, timeout=10.0, since_mark=True,
                 raise_on_timeout=True):
        """Wait for a NEW line matching a regex (returns re.Match) or a predicate
        (returns the matching line). Raises TraceTimeout on timeout."""
        if callable(pattern_or_predicate):
            test = lambda line: line if pattern_or_predicate(line) else None
        else:
            rx = re.compile(pattern_or_predicate)
            test = rx.search
        deadline = time.monotonic() + timeout
        while True:
            for line in self.new_lines(since_mark):
                hit = test(line)
                if hit:
                    return hit
            if time.monotonic() >= deadline:
                if raise_on_timeout:
                    raise TraceTimeout(
                        "no new line matching %r within %.1fs after mark (offset %d)"
                        % (pattern_or_predicate, timeout, self.offset)
                    )
                return None
            time.sleep(self.poll)

    def expect(self, action_label, pattern, timeout=10.0, action=None):
        """Mark, run action(), wait for a new matching line, return its groups."""
        self.mark()
        if action is not None:
            action()
        try:
            hit = self.wait_for(pattern, timeout)
        except TraceTimeout as exc:
            raise TraceTimeout("%s: %s" % (action_label, exc)) from None
        return hit.groups() if hasattr(hit, "groups") else (hit,)


def assert_identity(match, expected_key, group=1):
    """Check that the record key captured from a trace line is the expected one."""
    got = match.group(group) if hasattr(match, "group") else match
    if str(got) != str(expected_key):
        raise IdentityMismatch("trace names record %r, expected %r" % (got, expected_key))
    return got


def main(argv=None):
    ap = argparse.ArgumentParser(description="Wait for a NEW trace line matching a regex.")
    ap.add_argument("file")
    ap.add_argument("pattern")
    ap.add_argument("--timeout", type=float, default=10.0)
    ap.add_argument("--mark-now", action="store_true",
                    help="ignore existing lines; wait for a line written after now")
    args = ap.parse_args(argv)
    cur = TraceCursor(args.file)
    if not args.mark_now:
        cur.offset = 0
    try:
        hit = cur.wait_for(args.pattern, args.timeout)
    except TraceTimeout as exc:
        print("TIMEOUT: %s" % exc, file=sys.stderr)
        return 1
    print(hit.group(0) if hasattr(hit, "group") else hit)
    return 0


if __name__ == "__main__":
    sys.exit(main())
