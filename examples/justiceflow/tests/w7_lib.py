#!/usr/bin/env python3
"""
w7_lib.py
=====================================

Purpose:
    Shared helpers for the Wave 7 vertical slice and persona simulation. Every action runs as ONE named
    persona account through the public JF_API packages (db_tests.run executes it in a fresh sqlplus session,
    one process per action). Outputs are passed between steps as OUT:key=value lines. Reads the persona
    credentials from the git-ignored .env via db_tests (never printed). Verification reads use JF_VERIFY
    only (verify_scalar), never the admin account.

Layer: Test support (JusticeFlow)
"""
import re
import sys
from pathlib import Path
from typing import Dict, List, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import db_tests as base  # noqa: E402

import hashlib


def chain_digest(data: bytes) -> str:
    """Independent re-implementation of JF_DOCUMENT_API.sha256_blob (sql/19): a chain over 1968-byte blocks.
    acc='0'; for each block acc = UPPER(SHA256(acc + UPPER(HEX(block)))); result LOWER(acc)."""
    acc = "0"
    for i in range(0, len(data), 1968):
        acc = hashlib.sha256((acc + data[i:i + 1968].hex().upper()).encode("ascii")).hexdigest().upper()
    return acc.lower()


ERR = re.compile(r"(ORA-\d{5}|PLS-\d{5})")


def act(user: str, plsql: str, commit: bool = True) -> Tuple[Dict[str, str], List[str], str]:
    """Run a PL/SQL block as `user`. Block prints OUT:k=v via DBMS_OUTPUT. Commits unless commit=False."""
    body = plsql.rstrip().rstrip("/").rstrip()
    if body.upper().endswith("END;") and commit:
        body = body[:-4] + "  COMMIT;\nEND;"
    out = base.run(user, body + "\n/")
    vals = {m.group(1): m.group(2).strip() for m in re.finditer(r"OUT:(\w+)=([^\r\n]*)", out)}
    return vals, ERR.findall(out), out


def must(user: str, plsql: str, *keys: str) -> Dict[str, str]:
    vals, errs, out = act(user, plsql)
    if errs:
        raise RuntimeError(f"{user}: {errs} :: {out.strip()[:400]}")
    for k in keys:
        if k not in vals:
            raise RuntimeError(f"{user}: missing OUT:{k} :: {out.strip()[:300]}")
    return vals


def denied(user: str, plsql: str, codes: str = "ORA-20100|PLS-00201|ORA-01031|ORA-00942|ORA-06550") -> bool:
    vals, errs, out = act(user, plsql, commit=False)
    return any(c in errs for c in codes.split("|"))


VERIFY_PWD = base.SETTINGS.get("JFLOW_VERIFY_PASSWORD") or ""


def verify_sql(query: str) -> str:
    """Read-only query as JF_VERIFY (JF_VERIFY_V views only). Returns the last non-empty output line."""
    query = re.sub(r"(?<![\w.])jfv_", "jf_verify_v.jfv_", query, flags=re.I)
    t = base.Target(base.CONTAINER, "exec sqlplus -s -L /nolog\n", base.CONNECT, "JF_VERIFY", VERIFY_PWD)
    _rc, out = base.exec_sqlplus(t, base.HEAD + query.rstrip(";") + ";\nEXIT 0;\n",
                                 secrets=base.SECRETS + ([VERIFY_PWD] if VERIFY_PWD else []), timeout=60)
    lines = [ln.strip() for ln in out.splitlines() if ln.strip()]
    return lines[-1] if lines else ""
