#!/usr/bin/env python3
"""
csv_to_inserts.py (CLI)
=====================================

Purpose:
    Turn a CSV file (header row = column names) into a rerunnable SQL load script of INSERT or MERGE
    statements, for run_sql_file.py. The testbed has no working SQL*Loader or Data Pump (0-byte
    placeholders in the Forms home, absent from the lite database image), so this is the file-to-table
    path. Values are quoted safely (single quotes doubled); empty cells become NULL; dates and numbers
    are passed through for Oracle to convert, or wrapped with --date-format / --number columns.

Layer: Tooling / Skill Script (working-with-oracle-database-objects)

Usage Examples:
    S=plugins/oracle-forms/.apm/skills/working-with-oracle-database-objects/scripts
    python3 $S/csv_to_inserts.py data/dept.csv --table DEPT --out /tmp/dept_load.sql
    python3 $S/csv_to_inserts.py data/emp.csv --table EMP --key EMP_ID --merge --date HIRE_DATE=YYYY-MM-DD --number SALARY
    python3 $S/csv_to_inserts.py data/emp.csv --table EMP --truncate                 # DELETE first, then INSERT
    python3 $S/run_sql_file.py --no-define /tmp/dept_load.sql

CLI Arguments:
    csv                     Input CSV (UTF-8; header row required)
    --table NAME            Target table, optionally SCHEMA.TABLE (for loads run by an administrator)
    --out FILE              Output .sql (default: stdout)
    --merge --key COL       MERGE on key column(s) (repeat --key) instead of INSERT: rerunnable upsert
    --truncate              DELETE FROM the table first (inside the same transaction)
    --date COL=FORMAT       Wrap COL in TO_DATE(value, 'FORMAT') (repeatable)
    --number COL            Emit COL unquoted after checking it is numeric (repeatable)
    --commit-every N        COMMIT every N rows (default: one COMMIT at the end)
    --delimiter CHAR        Field separator (default ,)

Key Input Dependencies:
    - A CSV file. No database access; standard library only.

Output / exit codes:
    The SQL script. 0 = written, 2 = bad input (missing column, non-numeric --number value, bad name).

Key Functions:
    - sql_literal(value: str, column: str, dates: Dict[str, str], numbers: Set[str]) -> str
    - insert_stmt(table: str, cols: List[str], values: List[str]) -> str
    - merge_stmt(table: str, cols: List[str], values: List[str], keys: List[str]) -> str
    - main(argv: Optional[List[str]]) -> int
"""

import argparse
import csv
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Set

IDENT = re.compile(r"^[A-Za-z][A-Za-z0-9_$#]{0,127}$")
TABLE = re.compile(r"^([A-Za-z][A-Za-z0-9_$#]{0,127}\.)?[A-Za-z][A-Za-z0-9_$#]{0,127}$")
NUMBER = re.compile(r"^[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?$")


def sql_literal(value: str, column: str, dates: Dict[str, str], numbers: Set[str]) -> str:
    """Return the SQL literal for one cell; empty means NULL."""
    if value == "":
        return "NULL"
    if column in numbers:
        if not NUMBER.match(value.strip()):
            raise ValueError(f"Column {column}: {value!r} is not a number")
        return value.strip()
    quoted = "'" + value.replace("'", "''") + "'"
    if column in dates:
        return f"TO_DATE({quoted}, '{dates[column]}')"
    return quoted


def insert_stmt(table: str, cols: List[str], values: List[str]) -> str:
    """INSERT INTO table (cols) VALUES (values);"""
    return f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join(values)});"


def merge_stmt(table: str, cols: List[str], values: List[str], keys: List[str]) -> str:
    """MERGE one row on the key columns: update the others, or insert."""
    src = ", ".join(f"{v} AS {c}" for c, v in zip(cols, values))
    on = " AND ".join(f"t.{k} = s.{k}" for k in keys)
    others = [c for c in cols if c not in keys]
    update = (f" WHEN MATCHED THEN UPDATE SET {', '.join(f't.{c} = s.{c}' for c in others)}" if others else "")
    return (f"MERGE INTO {table} t USING (SELECT {src} FROM dual) s ON ({on}){update} "
            f"WHEN NOT MATCHED THEN INSERT ({', '.join(cols)}) VALUES ({', '.join('s.' + c for c in cols)});")


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    """Command-line options."""
    ap = argparse.ArgumentParser(description="CSV to a SQL load script (INSERT or MERGE).")
    ap.add_argument("csv")
    ap.add_argument("--table", required=True)
    ap.add_argument("--out")
    ap.add_argument("--merge", action="store_true")
    ap.add_argument("--key", action="append", default=[])
    ap.add_argument("--truncate", action="store_true")
    ap.add_argument("--date", action="append", default=[], metavar="COL=FORMAT")
    ap.add_argument("--number", action="append", default=[], metavar="COL")
    ap.add_argument("--commit-every", type=int, default=0)
    ap.add_argument("--delimiter", default=",")
    return ap.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    """Read the CSV and write the script."""
    a = parse_args(argv)
    try:
        if not TABLE.match(a.table):
            raise ValueError(f"Bad table name {a.table!r}")
        table = a.table.upper()
        with open(a.csv, newline="", encoding="utf-8-sig") as fh:
            rows = list(csv.reader(fh, delimiter=a.delimiter))
        if not rows:
            raise ValueError("Empty CSV")
        cols = [c.strip().upper() for c in rows[0]]
        bad = [c for c in cols if not IDENT.match(c)]
        dates = {k.upper(): v for k, _, v in (d.partition("=") for d in a.date)}
        numbers = {n.upper() for n in a.number}
        keys = [k.upper() for k in a.key]
        missing = [c for c in [*dates, *numbers, *keys] if c not in cols]
        if bad or missing:
            raise ValueError(f"Bad column names {bad} / not in header {missing}")
        if a.merge and not keys:
            raise ValueError("--merge needs at least one --key")
        out = [f"-- Generated by csv_to_inserts.py from {Path(a.csv).name}: {len(rows) - 1} row(s) into {table}",
               "SET DEFINE OFF", "WHENEVER SQLERROR EXIT FAILURE ROLLBACK"]
        if a.truncate:
            out.append(f"DELETE FROM {table};")
        for n, row in enumerate(rows[1:], start=1):
            if len(row) != len(cols):
                raise ValueError(f"Row {n + 1}: {len(row)} fields, header has {len(cols)}")
            vals = [sql_literal(v, c, dates, numbers) for c, v in zip(cols, row)]
            out.append(merge_stmt(table, cols, vals, keys) if a.merge else insert_stmt(table, cols, vals))
            if a.commit_every and n % a.commit_every == 0:
                out.append("COMMIT;")
        out.append("COMMIT;")
    except (ValueError, OSError) as exc:
        print(exc, file=sys.stderr)
        return 2
    text = "\n".join(out) + "\n"
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8")
        print(f"Wrote {len(rows) - 1} statement(s) to {a.out}")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
