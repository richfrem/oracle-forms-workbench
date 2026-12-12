#!/usr/bin/env python3
"""
app_ready.py (CLI)
=====================================

Purpose:
    Read-only readiness check for running an example app (csc, fel) on THIS machine. It walks four
    scenarios in order, stops at the first one that fails, and prints the exact next step:

      1. No Podman (or Podman not responding)
      2. Podman works, but the Oracle Database or Forms 14c container / Oracle Home is not installed
      3. Both are installed, but not running (containers stopped, port 1521 or the Forms servlet down)
      4. All running, but the app is not built here (schema, accounts, generated XML, compiled forms,
         formsweb.cfg section)
      READY. Everything is in place; prints the launch command.

    Compiled output is per machine: a build done on a Mac does not exist in WSL, and the reverse.
    Nothing is started, installed, or changed. Passwords are read from .env and never printed.

Layer: Tooling / Skill Script (setting-up-oracle-testbed)

Usage Examples:
    python3 plugins/oracle-forms/.apm/skills/setting-up-oracle-testbed/scripts/app_ready.py csc
    python3 plugins/oracle-forms/.apm/skills/setting-up-oracle-testbed/scripts/app_ready.py fel

Run it in the Ubuntu WSL shell on Windows, or a normal terminal on macOS and Linux.

Exit code: 0 READY, otherwise the scenario number (1 to 4).
"""
import argparse
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional

REPO = Path(__file__).resolve().parents[6]
DB_CONTAINER = "oracle23ai-lite"
SKILL = "plugins/oracle-forms/.apm/skills/setting-up-oracle-testbed"
FSAL = "plugins/oracle-forms/.apm/skills/compiling-and-running-oracle-forms/scripts/launch_fsal.py"


def read_dotenv() -> Dict[str, str]:
    values: Dict[str, str] = {}
    path = REPO / ".env"
    if path.is_file():
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                values[key.strip()] = value.strip().strip('"').strip("'")
    return values


ENV = {**read_dotenv(), **{k: v for k, v in os.environ.items() if k.startswith(("OFW_", "ORACLE_", "DB_"))}}
FORMS_CONTAINER = ENV.get("OFW_FORMS_CONTAINER") or "forms-server-14c"
HOME = Path(os.path.expanduser(ENV["OFW_ORACLE_HOME"])) if ENV.get("OFW_ORACLE_HOME") else None


def run(cmd: List[str], stdin: Optional[str] = None, timeout: int = 60) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, input=stdin, capture_output=True, text=True, timeout=timeout)


def tcp_open(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=2):
            return True
    except OSError:
        return False


def servlet_up() -> bool:
    try:
        with urllib.request.urlopen("http://127.0.0.1:7001/forms/frmservlet", timeout=4) as r:
            return r.status in (200, 301, 302)
    except urllib.error.HTTPError as error:
        return error.code in (200, 301, 302)
    except Exception:
        return False


def stop(scenario: int, title: str, steps: List[str]) -> int:
    print(f"\nSCENARIO {scenario}: {title}\n")
    print("Next steps:")
    for number, step in enumerate(steps, 1):
        print(f"  {number}. {step}")
    return scenario


def ok(message: str) -> None:
    print(f"  OK       {message}")


def missing(message: str) -> None:
    print(f"  MISSING  {message}")


def sql(query: str) -> Optional[str]:
    """Run one query as DB_USER inside the database container (from .env). The password goes in on stdin, never the
    command line. Returns the output, or None when the login or query failed."""
    user, password = ENV.get("DB_USER", ""), ENV.get("DB_PASSWORD", "")
    if not user or not password:
        return None
    script = f"CONNECT {user}/{password}@localhost:1521/{ENV.get('DB_SERVICE') or 'FREEPDB1'}\nSET HEADING OFF FEEDBACK OFF PAGESIZE 0\n{query}\nEXIT\n"
    result = run(["podman", "exec", "-i", DB_CONTAINER, "sqlplus", "-s", "/nolog"], stdin=script)
    text = result.stdout or ""
    return None if result.returncode != 0 or "ORA-" in text or "SP2-" in text else text


def formsweb_text() -> Optional[str]:
    """formsweb.cfg of the Forms domain. The folder is owned by the container's user, so fall back to reading
    it inside the Forms container (the Oracle Home is mounted there as /oracle_home_14c)."""
    rel = ("user_projects/domains/base_domain/config/fmwconfig/servers/AdminServer/applications/"
           "formsapp_14.1.2/config/formsweb.cfg")
    if HOME:
        try:
            return (HOME / rel).read_text(encoding="utf-8", errors="ignore")
        except OSError:
            pass
    result = run(["podman", "exec", FORMS_CONTAINER, "cat", f"/oracle_home_14c/{rel}"])
    return result.stdout if result.returncode == 0 else None


def app_spec(app: str) -> Dict[str, object]:
    """Screens and accounts from examples/<app>/app.json when it exists (csc); empty otherwise (fel)."""
    path = REPO / "examples" / app / "app.json"
    if not path.is_file():
        return {"screens": [], "accounts": []}
    data = json.loads(path.read_text(encoding="utf-8"))
    accounts = sorted({a.upper() for r in data.get("roles", []) for a in r.get("accounts", [])})
    return {"screens": [s["code"].lower() for s in data.get("screens", [])], "accounts": accounts}


def main() -> int:
    parser = argparse.ArgumentParser(description="Read-only readiness check for running an example app on this machine")
    parser.add_argument("app", help="example app folder under examples/, e.g. csc or fel")
    app = parser.parse_args().app.lower()
    if not (REPO / "examples" / app).is_dir():
        print(f"No such app: examples/{app}")
        return 4
    if platform.system() == "Windows":
        print("Run this in the Ubuntu WSL shell (wsl), from the repo root, not in PowerShell.")
        return 1

    print(f"Readiness for '{app}' on this machine ({platform.system()}), repo {REPO}\n")

    # Scenario 1: Podman.
    print("[1] Podman")
    if not shutil.which("podman"):
        missing("podman is not installed")
        return stop(1, "no Podman", [
            "Windows: follow references/windows-podman-setup.md (WSL2 + Ubuntu, then Podman inside Ubuntu).",
            "macOS: follow references/podman-setup-guide.md (Podman machine with Rosetta 2).",
            f"Create the git-ignored .env once: python3 {SKILL}/scripts/create_env.py --generate",
            f"Then rerun: python3 {SKILL}/scripts/app_ready.py {app}",
        ])
    if run(["podman", "info"]).returncode != 0:
        missing("podman is installed but not responding")
        return stop(1, "Podman is installed but not responding", [
            "Run: python3 start_testbed.py --no-forms   (recreates /run/user/<uid> on WSL, prompts for the WSL sudo password; starts the Podman machine on macOS).",
            "If it still fails: references/troubleshooting.md.",
        ])
    ok("podman responds")

    # Scenario 2: installed?
    print("[2] Installed: database container, Forms container, Oracle Home")
    home = HOME
    gaps: List[str] = []
    if not ENV.get("OFW_ORACLE_HOME"):
        missing("OFW_ORACLE_HOME is not set in .env")
        gaps.append("env")
    for name in (DB_CONTAINER, FORMS_CONTAINER):
        if run(["podman", "container", "exists", name]).returncode == 0:
            ok(f"container {name} exists")
        else:
            missing(f"container {name} does not exist")
            gaps.append(name)
    if home and (home / "user_projects").is_dir():
        ok(f"Oracle Home with a Forms domain: {home}")
    else:
        missing(f"Oracle Home / user_projects not found ({home or 'OFW_ORACLE_HOME unset'})")
        gaps.append("home")
    if gaps:
        return stop(2, "Podman works but the Oracle Database / Forms 14c install is missing", [
            f"Create .env if missing: python3 {SKILL}/scripts/create_env.py --generate  (append-only; backs up first).",
            "Set OFW_ORACLE_HOME and OFW_WORK_DIR to absolute paths on the Linux disk (never the repo folder): references/clean-clone-checklist.md, 'Quick .env path reference'.",
            "Database 23ai container: references/database-23ai.md.",
            "Forms 14c image, container, Oracle Home and WebLogic domain: references/installing-forms-14c.md (a 5.4 GB Oracle Home; the domain takes a long time).",
            "Confirm the pair with: python3 start_testbed.py --status",
            f"Then rerun: python3 {SKILL}/scripts/app_ready.py {app}",
            "Never remove or replace existing containers or images without telling the owner first.",
        ])

    # Scenario 3: running?
    print("[3] Running: containers, database port 1521, Forms servlet 7001")
    down: List[str] = []
    for name in (DB_CONTAINER, FORMS_CONTAINER):
        state = run(["podman", "inspect", "-f", "{{.State.Running}}", name]).stdout.strip()
        if state == "true":
            ok(f"{name} is running")
        else:
            missing(f"{name} is stopped")
            down.append(name)
    for label, good in (("database port 1521", tcp_open(1521)), ("Forms servlet on port 7001", servlet_up())):
        if good:
            ok(label)
        else:
            missing(label)
            down.append(label)
    if down:
        return stop(3, "installed, but not running", [
            "Start everything and confirm each part: python3 start_testbed.py   (add --no-wait-forms to return at once).",
            "WebLogic takes 15 to 45 minutes to reach RUNNING after a cold start; the database about a minute.",
            "Check progress any time: python3 start_testbed.py --status   (done when 'Forms servlet (port 7001): up').",
            f"Then rerun: python3 {SKILL}/scripts/app_ready.py {app}",
        ])

    # Scenario 4: app built on this machine?
    print(f"[4] App '{app}': database objects, generated sources, compiled forms, formsweb.cfg section")
    spec = app_spec(app)
    problems: List[str] = []
    fixes: List[str] = []
    for key in (f"{app.upper()}_TEST_PASSWORD", f"{app.upper()}_BUILD_PASSWORD"):
        if ENV.get(key):
            ok(f".env has {key}")
        else:
            missing(f".env lacks {key}")
            problems.append(key)
            fixes.append(f"python3 {SKILL}/scripts/create_env.py --generate   (adds the app passwords; values are never shown)")
    owner = f"{app.upper()}_OWNER"
    owner_rows = sql(f"SELECT COUNT(*) FROM all_users WHERE username = '{owner}';")
    if owner_rows is None:
        missing("could not query the database (DB_USER / DB_PASSWORD missing from .env or the login failed)")
        problems.append("db-query")
    elif owner_rows.strip().split()[-1:] == ["1"]:
        ok(f"schema owner {owner} exists")
        accounts = spec["accounts"]
        if accounts:
            names = ",".join(f"'{a}'" for a in accounts)
            count = sql(f"SELECT COUNT(*) FROM all_users WHERE username IN ({names});") or ""
            have = count.strip().split()[-1:] or ["0"]
            if have == [str(len(accounts))]:
                ok(f"all {len(accounts)} test accounts exist")
            else:
                missing(f"test accounts: {have[0]} of {len(accounts)} exist")
                problems.append("accounts")
                fixes.append(f"bash examples/{app}/install.sh")
    else:
        missing(f"schema owner {owner} does not exist (the database part was never installed)")
        problems.append("schema")
        fixes.append(f"bash examples/{app}/install.sh")

    work = Path(os.path.expanduser(ENV.get("OFW_WORK_DIR", ""))) / app if ENV.get("OFW_WORK_DIR") else None
    screens: List[str] = spec["screens"]  # type: ignore[assignment]
    xml_names = {s: f"{s}_mmb.xml" if s.endswith("_menu") else f"{s}_fmb.xml" for s in screens}
    if work and (work / "src").is_dir() and (not screens or all((work / "src" / n).is_file() for n in xml_names.values())):
        ok(f"generated XML in {work / 'src'}")
    else:
        missing(f"generated XML not found in {work / 'src' if work else 'OFW_WORK_DIR (unset)'}")
        problems.append("xml")
        fixes.append(f"bash examples/{app}/forms/build_forms.sh")

    apps_dir = home / "forms_apps" / app if home else None
    compiled = sorted(p.name for p in apps_dir.glob("*.fmx")) if apps_dir and apps_dir.is_dir() else []
    wanted = [f"{s}.fmx" for s in screens if not s.endswith("_menu")]
    if compiled and all(w in compiled for w in wanted):
        ok(f"compiled forms in {apps_dir}: {', '.join(compiled)}")
    else:
        missing(f"compiled .fmx not found in {apps_dir} (wanted: {', '.join(wanted) or 'any'}; found: {', '.join(compiled) or 'none'})")
        problems.append("fmx")
        fixes.append(f"bash examples/{app}/forms/build_forms.sh")

    cfg = formsweb_text()
    section = f"[{app}]"
    if cfg is None:
        missing("could not read formsweb.cfg (host folder not readable and the Forms container did not answer)")
        problems.append("cfg-read")
    elif any(line.strip() == section for line in cfg.splitlines()):
        ok(f"formsweb.cfg has the {section} section")
    else:
        missing(f"formsweb.cfg has no {section} section (Java beans not deployed)")
        problems.append("cfg")
        fixes.append(f"bash examples/{app}/forms/build_forms.sh   (step 6 deploys the beans and adds the section)")

    if problems:
        steps = list(dict.fromkeys(fixes)) or ["See the MISSING lines above."]
        steps.append(f"Then rerun: python3 {SKILL}/scripts/app_ready.py {app}")
        return stop(4, f"everything is running, but '{app}' is not built on this machine", steps)

    first = (screens[0] if screens else f"{app}_search") + ".fmx"
    print(f"\nREADY: '{app}' is built and the testbed is running.\n")
    print("Launch (Ubuntu shell; DISPLAY lines are for WSLg on Windows). Leave it running: it stays open while the window is open.")
    print(f"  DISPLAY=:0 WAYLAND_DISPLAY=wayland-0 python3 {FSAL} {first} --config {app} --interactive --width 1400 --height 900")
    print("Logon: a test account from .env (the CSC_USER_* / FEL_USER_* names), password from <APP>_TEST_PASSWORD, database FREEPDB1.")
    print("Only one FSAL window runs at a time; a second launch exits silently. Close the first.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
