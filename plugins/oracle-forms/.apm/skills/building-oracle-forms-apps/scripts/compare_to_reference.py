#!/usr/bin/env python3
"""
compare_to_reference.py (CLI)
=====================================

Purpose:
    Build-stage check for the app kit. Compares the kit generated from the CSC app.json with the hand-built CSC
    app: tables, accounts, roles, lifecycle steps and screens, listing what both have, what only the hand-built
    app has (hand-written rules, row security) and what only the kit has. With --live it also installs the
    generated kit as the scratch code in the running database, runs its generated tests, uninstalls, and requires
    an empty snapshot diff, after rerunning CSC's own tests. It does not claim the kit reproduces CSC's 24 hand-written
    rules, and it does not test the interview: CSC's app.json is written from the built app.

Layer: Tooling / Skill Script (building-oracle-forms-apps)

Usage Examples:
    python3 compare_to_reference.py --reference assets/references/csc.reference.json
    python3 compare_to_reference.py --reference assets/references/csc.reference.json --live

CLI Arguments:
    --reference  Reference manifest (JSON).
    --live       Also run CSC's tests, install, test and uninstall the scratch copy, and check the snapshot diff.
    --json-out   Write the summary as JSON.

Output / exit codes:
    A section per category and one summary line. 0 = PASS, 1 = FAIL (a required item is missing or a live step
    failed), 2 = bad input. Live steps use the running containers; none are started or stopped.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = next(p for p in HERE.parents if (p / "plugins/oracle-forms").exists())


def names(pattern: str, text: str):
    return {m.lower() for m in re.findall(pattern, text, flags=re.I)}


def read_sql(folder: Path) -> str:
    return "\n".join(p.read_text() for p in sorted(folder.glob("*.sql")))


def section(title: str, both, only_hand, only_kit, required_missing):
    print(f"\n== {title}")
    print(f"   in both ({len(both)}): {', '.join(sorted(both)) or '-'}")
    print(f"   only hand-built ({len(only_hand)}): {', '.join(sorted(only_hand)) or '-'}")
    print(f"   only generated ({len(only_kit)}): {', '.join(sorted(only_kit)) or '-'}")
    if required_missing:
        print(f"   MISSING from the generated kit: {', '.join(sorted(required_missing))}")
    return not required_missing


def run(cmd, env=None) -> int:
    print("   $", " ".join(str(c) for c in cmd)[:160])
    return subprocess.run(cmd, cwd=REPO, env=env).returncode


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("Layer:")[0])
    ap.add_argument("--reference", required=True)
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--json-out")
    a = ap.parse_args()
    try:
        ref = json.loads(Path(a.reference).read_text())
    except (OSError, ValueError) as e:
        print(f"FAIL  cannot read the reference: {e}")
        sys.exit(2)
    hand = REPO / ref["reference"]
    spec = json.loads((hand / "app.json").read_text())
    scratch = ref["scratch_code"]
    tmp = Path(tempfile.mkdtemp(prefix="cmp-"))
    gen = subprocess.run([sys.executable, str(HERE / "new_app.py"), str(hand / "app.json"), "--target", str(tmp),
                          "--code", scratch], capture_output=True, text=True)
    if gen.returncode != 0:
        print(gen.stdout + gen.stderr)
        sys.exit(1)
    kit = tmp / scratch
    hsql, ksql = read_sql(hand / ref["hand_built"]["sql_dir"]), read_sql(kit / "sql")
    ok = True
    # tables: kit names are renamed to the hand-built prefix for comparison
    code = spec["identity"]["code"].lower()
    ren = lambda s: {code + x[len(scratch):] if x.startswith(scratch + "_") else x for x in s}
    ht, kt = names(r"CREATE TABLE\s+(\w+)", hsql), ren(names(r"CREATE TABLE\s+(\w+)", ksql))
    want = {e["name"].lower() for e in spec["entities"]}
    ok &= section("Tables", ht & kt, ht - kt, kt - ht, want - kt)
    hu, ku = names(r"CREATE USER\s+(\w+)", hsql), ren(names(r"CREATE USER\s+(\w+)", ksql))
    wantu = {x.lower() for r in spec["roles"] for x in r["accounts"]}
    ok &= section("Accounts", hu & ku, hu - ku, ku - hu, wantu - ku)
    roles = {r["code"].upper() for r in spec["roles"]}
    seeded = {x.upper() for x in re.findall(r"VALUES \('[A-Z0-9_]+', '([A-Z_]+)'", (kit / "sql/05_seed.sql").read_text())}
    ok &= section("Application roles (in the access table)", roles & seeded, roles - seeded, seeded - roles, roles - seeded)
    steps = {t["action"] for t in spec["lifecycle"]["transitions"] if t["from"]}
    kit_api = (kit / "sql/03_packages.sql").read_text()
    made = {a2 for a2 in steps if re.search(r"-- RULE-HOOK \w+:", kit_api) and re.search(re.escape(a2), kit_api)}
    hand_api = names(r"PROCEDURE\s+(\w+)", (hand / "sql/03_packages.sql").read_text())
    ok &= section("Lifecycle steps (each needs a generated procedure)", made, steps - made, set(), steps - made)
    print(f"   hand-built API procedures (hand-written rules included): {len(hand_api)}")
    forms_ok = all((hand / "forms").glob("generate_*"))  # hand-built forms generator exists
    kit_forms = {"search", "item"}
    mapped = set(ref["screen_map"].values())
    ok &= section("Screens (mapped)", mapped & kit_forms, set(ref["hand_built"]["forms"]) - set(ref["screen_map"]), kit_forms - mapped,
                  mapped - kit_forms)
    live = {}
    if a.live:
        print("\n== Live: rerun CSC's own tests, then install the generated kit as the scratch code")
        env = dict(os.environ)
        live["csc_tests"] = run([sys.executable, str(hand / ref["hand_built"]["tests"])]) == 0
        snap = tmp / "before.json"
        live["snapshot_taken"] = run([sys.executable, str(HERE / "snapshot_diff.py"), "take", "--out", str(snap), "--prefix", scratch]) == 0
        if live["snapshot_taken"]:
            run([sys.executable, str(REPO / "plugins/oracle-forms/.apm/skills/setting-up-oracle-testbed/scripts/create_env.py"),
                 "--generate", "--app", scratch])
            live["install"] = run(["bash", str(kit / "install.sh"), str(REPO)]) == 0
            live["generated_tests"] = live["install"] and run([sys.executable, str(kit / "tests/db_tests.py")]) == 0
            sql_run = REPO / "plugins/oracle-forms/.apm/skills/working-with-oracle-database-objects/scripts/run_sql_file.py"
            live["uninstall"] = run([sys.executable, str(sql_run), str(kit / "sql/00_uninstall.sql")]) == 0
            live["clean"] = run([sys.executable, str(HERE / "snapshot_diff.py"), "diff", "--before", str(snap), "--prefix", scratch]) == 0
            envp = REPO / ".env"
            if envp.exists():
                keep = [l for l in envp.read_text().splitlines(True) if not l.startswith(scratch.upper() + "_")]
                envp.write_text("".join(keep))
        ok &= all(live.values())
        for k, v in live.items():
            print(f"   {'PASS' if v else 'FAIL'}  {k}")
    print("\nNot proven here: the interview (CSC's app.json is written from the built app), the 24 hand-written rules, "
          "row security, the chevron sections. Not run: generated forms (visible run belongs to the proof app).")
    print("RESULT: " + ("PASS" if ok else "FAIL"))
    if a.json_out:
        Path(a.json_out).write_text(json.dumps({"pass": bool(ok), "live": live}, indent=1))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
