#!/usr/bin/env python3
"""Whitelisted CLI skeleton for persona agents (stdlib only).

Give the persona agent THIS script as its only way to touch the system, and
withhold general shell access. Copy it, fill in the COMMANDS callables, run it.

Guarantees the skeleton provides:
  * Only names in COMMANDS run; anything else is refused (exit 2) and logged.
  * Arguments are validated (count and a conservative character set).
  * A per-run call budget (env var named by BUDGET_ENV, default 40 calls).
    The counter lives in the log directory, so it survives separate processes.
  * Every call (allowed, refused, over budget) is one JSON line in
    <LOG_DIR_ENV directory>/persona_actions.jsonl.
  * Credentials come from get_credentials(), read inside the process from
    environment variables by key NAME. Values are never printed or logged;
    command output is also scrubbed of any credential value.

Environment (names, not values):
  PERSONA_LOG_DIR      directory for the JSONL log and counter (required)
  PERSONA_CALL_BUDGET  integer budget override (default 40)
  PERSONA_CRED_KEYS    comma list of env var names holding secrets
"""
import argparse
import json
import os
import re
import sys
import time

LOG_DIR_ENV = "PERSONA_LOG_DIR"
BUDGET_ENV = "PERSONA_CALL_BUDGET"
CRED_KEYS_ENV = "PERSONA_CRED_KEYS"
DEFAULT_BUDGET = 40
LOG_NAME = "persona_actions.jsonl"
COUNT_NAME = "persona_calls.count"
ARG_RE = re.compile(r"^[A-Za-z0-9_.:@/\- ]{0,200}$")


def get_credentials():
    """Return {key: value} read from the environment by key name. Never print."""
    keys = [k for k in os.environ.get(CRED_KEYS_ENV, "").split(",") if k]
    return {k: os.environ[k] for k in keys if k in os.environ}


# --- command implementations (replace the placeholders) ------------------
def cmd_list_records(args):
    raise NotImplementedError("list_records: query the API and return text")


def cmd_show_record(args):
    raise NotImplementedError("show_record <key>")


def cmd_screenshot(args):
    raise NotImplementedError("screenshot: capture the screen to a file, return its path")


# name -> (callable, min_args, max_args)
COMMANDS = {
    "list_records": (cmd_list_records, 0, 0),
    "show_record": (cmd_show_record, 1, 1),
    "screenshot": (cmd_screenshot, 0, 0),
}


# Approved account-role-operation map. EMPTY = single-persona mode. When filled, `--persona NAME` is required
# and a command runs only if it is listed for that persona. Fill it from the owner-approved persona definitions
# (persona_check.py), never from what happens to work; `account_key` is the NAME of an environment key.
# PERSONA_OPERATIONS = {"police": {"account_key": "TEST_POLICE_USER", "roles": ["POLICE"], "operations": ["list_records"]}}
PERSONA_OPERATIONS = {}


def _log_dir():
    d = os.environ.get(LOG_DIR_ENV)
    if not d:
        raise SystemExit("error: %s is not set" % LOG_DIR_ENV)
    os.makedirs(d, exist_ok=True)
    return d


def _budget():
    try:
        return int(os.environ.get(BUDGET_ENV, DEFAULT_BUDGET))
    except ValueError:
        return DEFAULT_BUDGET


def _scrub(text):
    for value in get_credentials().values():
        if value:
            text = text.replace(value, "***")
    return text


def _log(log_dir, **fields):
    fields["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    line = _scrub(json.dumps(fields, sort_keys=True))
    with open(os.path.join(log_dir, LOG_NAME), "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def _bump(log_dir):
    path = os.path.join(log_dir, COUNT_NAME)
    try:
        with open(path) as fh:
            n = int(fh.read().strip() or 0)
    except (OSError, ValueError):
        n = 0
    n += 1
    with open(path, "w") as fh:
        fh.write(str(n))
    return n


def run(argv):
    parser = argparse.ArgumentParser(
        description="Whitelisted persona command runner. Commands: %s"
        % ", ".join(sorted(COMMANDS)))
    parser.add_argument("--persona", default="", help="persona name from PERSONA_OPERATIONS")
    parser.add_argument("command", help="whitelisted command name")
    parser.add_argument("args", nargs="*", help="command arguments")
    ns = parser.parse_args(argv)
    log_dir = _log_dir()

    if ns.command not in COMMANDS:
        _log(log_dir, command=ns.command, status="refused", reason="not whitelisted")
        print("refused: %r is not an allowed command" % _scrub(ns.command), file=sys.stderr)
        return 2
    if PERSONA_OPERATIONS:
        allowed = PERSONA_OPERATIONS.get(ns.persona, {}).get("operations", [])
        if ns.command not in allowed:
            _log(log_dir, command=ns.command, persona=ns.persona, status="refused", reason="operation not approved for persona")
            print("refused: operation not approved for this persona", file=sys.stderr)
            return 2
    func, lo, hi = COMMANDS[ns.command]
    if not lo <= len(ns.args) <= hi or not all(ARG_RE.match(a) for a in ns.args):
        _log(log_dir, command=ns.command, status="refused", reason="bad arguments")
        print("refused: invalid arguments", file=sys.stderr)
        return 2
    used = _bump(log_dir)
    if used > _budget():
        _log(log_dir, command=ns.command, status="over_budget", used=used)
        print("refused: call budget of %d exhausted" % _budget(), file=sys.stderr)
        return 3
    try:
        out = func(ns.args)
        status, code = "ok", 0
    except NotImplementedError as exc:
        out, status, code = "not implemented: %s" % exc, "not_implemented", 4
    except Exception as exc:  # report, never leak a traceback with secrets
        out, status, code = "error: %s" % type(exc).__name__, "error", 5
    out = _scrub(str(out if out is not None else ""))
    _log(log_dir, command=ns.command, args=ns.args, status=status, used=used,
         output_chars=len(out))
    print(out)
    return code


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))
