#!/usr/bin/env python3
"""
check_client_env.py (CLI)
=====================================

Purpose:
    Read-only report of the Oracle client environment on the machine it runs on (the macOS host, Ubuntu
    WSL, or Linux): Oracle environment variables, Oracle Instant Client folders and their libraries,
    which sqlplus is on PATH and its version, the Linux libaio dependency (libaio.so.1 vs libaio.so.1t64
    on Ubuntu 24.04+), and whether TNS_ADMIN holds a tnsnames.ora. Prints the fix for each problem.
    Never logs in, changes nothing, prints no secrets.

Layer: Tooling / Skill Script (connecting-to-oracle-databases)

Usage Examples:
    python3 plugins/oracle-forms/.apm/skills/connecting-to-oracle-databases/scripts/check_client_env.py
    python3 .../check_client_env.py --client-dir ~/Downloads/instantclient_23_26
    python3 .../check_client_env.py --json

CLI Arguments:
    --client-dir DIR   Instant Client folder to check (default: search PATH, ORACLE_HOME and usual places)
    --json             Machine-readable output

Key Input Dependencies:
    - Environment: ORACLE_HOME, TNS_ADMIN, LD_LIBRARY_PATH, DYLD_LIBRARY_PATH, PATH, NLS_LANG
    - Optional Oracle Instant Client (Basic or Basic Light, optional SQL*Plus package)

Output / exit codes:
    One line per check (OK, INFO, WARN, FAIL). 0 = no FAIL, 1 = at least one FAIL.

Key Functions:
    - candidate_client_dirs(explicit: Optional[str]) -> List[Path]
    - check_variables() -> List[Check]
    - check_client_dir(folder: Path) -> List[Check]
    - check_sqlplus() -> List[Check]
    - check_libaio() -> List[Check]
    - check_tns_admin() -> List[Check]
    - main(argv: Optional[List[str]]) -> int
"""

import argparse
import glob
import json
import os
import platform
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import List, Optional

IS_MAC = platform.system() == "Darwin"
CLIENT_LIB = "libclntsh.dylib" if IS_MAC else "libclntsh.so"
USUAL_DIRS = ["~/Downloads/instantclient_*", "~/instantclient_*", "/opt/oracle/instantclient*",
              "/usr/lib/oracle/*/client64/lib", "/usr/local/lib/instantclient*"]


@dataclass
class Check:
    """One result line."""

    status: str
    item: str
    detail: str


def candidate_client_dirs(explicit: Optional[str]) -> List[Path]:
    """Instant Client folders: the explicit one, else those found on PATH, ORACLE_HOME and usual places."""
    if explicit:
        return [Path(explicit).expanduser()]
    found: List[Path] = []
    for entry in os.environ.get("PATH", "").split(os.pathsep):
        if entry and (Path(entry) / CLIENT_LIB).exists():
            found.append(Path(entry))
    home = os.environ.get("ORACLE_HOME")
    if home:
        for sub in ("", "lib"):
            if (Path(home) / sub / CLIENT_LIB).exists():
                found.append(Path(home) / sub)
    for pattern in USUAL_DIRS:
        found += [Path(p) for p in sorted(glob.glob(os.path.expanduser(pattern))) if (Path(p) / CLIENT_LIB).exists()]
    unique: List[Path] = []
    for folder in found:
        if folder.resolve() not in [u.resolve() for u in unique]:
            unique.append(folder)
    return unique


def check_variables() -> List[Check]:
    """Report the Oracle-related variables; flag the common mistakes."""
    checks: List[Check] = []
    for name in ("ORACLE_HOME", "TNS_ADMIN", "LD_LIBRARY_PATH", "DYLD_LIBRARY_PATH", "NLS_LANG"):
        value = os.environ.get(name)
        checks.append(Check("INFO", name, value if value else "(not set)"))
    home = os.environ.get("ORACLE_HOME")
    if home and not Path(home).is_dir():
        checks.append(Check("FAIL", "ORACLE_HOME", f"points at a missing folder: {home}"))
    if home and Path(home).is_dir() and not any((Path(home) / sub / CLIENT_LIB).exists() for sub in ("", "lib")) \
            and not (Path(home) / "bin" / "sqlplus").exists():
        dmgs = sorted(p.name for p in Path(home).parent.glob("instantclient-*.dmg")) + \
            sorted(p.name for p in Path(home).parent.glob("instantclient-*.zip"))
        hint = f"; installers next to it, not installed: {', '.join(dmgs)}" if dmgs else ""
        checks.append(Check("FAIL", "ORACLE_HOME", f"{home} holds no Oracle client library ({CLIENT_LIB}) "
                                                   f"and no bin/sqlplus: an incomplete install{hint}"))
    if home and (Path(home) / CLIENT_LIB).exists() and not (Path(home) / "bin").is_dir():
        checks.append(Check("WARN", "ORACLE_HOME", "set to an Instant Client folder; Instant Client needs no "
                                                    "ORACLE_HOME and some tools misbehave with it. Unset it"))
    if IS_MAC and os.environ.get("DYLD_LIBRARY_PATH"):
        checks.append(Check("WARN", "DYLD_LIBRARY_PATH", "macOS strips it from protected programs; Instant Client "
                                                         "on macOS does not need it (put the folder on PATH)"))
    return checks


def check_client_dir(folder: Path) -> List[Check]:
    """Check one Instant Client folder for the libraries and tools it should hold."""
    checks: List[Check] = []
    if not folder.is_dir():
        return [Check("FAIL", str(folder), "folder does not exist")]
    libs = sorted(p.name for p in folder.glob("libclntsh*"))
    checks.append(Check("OK" if libs else "FAIL", f"client {folder.name}",
                        f"{folder}: {', '.join(libs) if libs else 'no libclntsh (install the Basic or Basic Light package)'}"))
    for lib in ("libnnz", "libociei", "libociicus"):
        if not list(folder.glob(f"{lib}*")) and lib != "libociicus":
            checks.append(Check("WARN", f"client {folder.name}", f"{lib}* missing (incomplete Basic package)"))
    if (folder / "sqlplus").exists():
        checks.append(Check("OK", f"client {folder.name}", "SQL*Plus package present"))
    else:
        checks.append(Check("INFO", f"client {folder.name}", "no sqlplus here (optional SQL*Plus package)"))
    on_path = str(folder) in os.environ.get("PATH", "").split(os.pathsep)
    lib_var = "PATH" if IS_MAC else "LD_LIBRARY_PATH"
    in_lib_var = str(folder) in os.environ.get(lib_var, "").split(os.pathsep)
    if not IS_MAC and not in_lib_var and not _in_ldconfig(folder):
        checks.append(Check("WARN", f"client {folder.name}", "not in LD_LIBRARY_PATH or ldconfig: programs get "
                                                              "DPI-1047 / cannot open libclntsh.so"))
    if not on_path:
        checks.append(Check("INFO", f"client {folder.name}", f"not on PATH (add it to run its sqlplus): "
                                                              f"export PATH=\"{folder}:$PATH\""))
    return checks


def _in_ldconfig(folder: Path) -> bool:
    """True when the Linux loader cache lists a libclntsh from folder."""
    try:
        out = subprocess.run(["ldconfig", "-p"], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.TimeoutExpired):
        return False
    return str(folder) in out


def check_sqlplus() -> List[Check]:
    """Which sqlplus PATH finds, and whether it starts."""
    path = shutil.which("sqlplus")
    if not path:
        return [Check("INFO", "sqlplus", "not on PATH (use the containers' sqlplus, or install the SQL*Plus package)")]
    try:
        res = subprocess.run([path, "-V"], capture_output=True, text=True, timeout=20)
        out = (res.stdout + res.stderr).strip().splitlines()
        text = next((ln for ln in out if "Release" in ln or "Version" in ln), " ".join(out)[:200])
    except (OSError, subprocess.TimeoutExpired) as exc:
        return [Check("FAIL", "sqlplus", f"{path}: {exc}")]
    if res.returncode != 0 or "error" in text.lower():
        return [Check("FAIL", "sqlplus", f"{path} does not start: {text}")]
    return [Check("OK", "sqlplus", f"{path}: {text}")]


def check_libaio() -> List[Check]:
    """Linux only: Instant Client links libaio.so.1; Ubuntu 24.04+ ships only libaio.so.1t64."""
    if IS_MAC or platform.system() != "Linux":
        return []
    libdirs = ["/usr/lib/x86_64-linux-gnu", "/usr/lib/aarch64-linux-gnu", "/usr/lib64", "/lib64", "/usr/lib"]
    has_1 = any(Path(d, "libaio.so.1").exists() for d in libdirs)
    t64 = [str(Path(d, "libaio.so.1t64")) for d in libdirs if Path(d, "libaio.so.1t64").exists()]
    if has_1:
        return [Check("OK", "libaio", "libaio.so.1 present")]
    if t64:
        return [Check("FAIL", "libaio", f"only {t64[0]} (Ubuntu 24.04+): sudo ln -s {t64[0]} "
                                        f"{Path(t64[0]).parent}/libaio.so.1")]
    return [Check("FAIL", "libaio", "libaio missing: sudo apt-get install -y libaio1t64 (Ubuntu 24.04+) or libaio1")]


def check_tns_admin() -> List[Check]:
    """Does TNS_ADMIN (or the client's network/admin) hold a tnsnames.ora?"""
    folder = os.environ.get("TNS_ADMIN")
    if not folder:
        return [Check("INFO", "tnsnames.ora", "TNS_ADMIN not set: aliases come from <client>/network/admin; "
                                              "Easy Connect (host:port/service) needs no file")]
    tns = Path(folder) / "tnsnames.ora"
    if tns.is_file():
        return [Check("OK", "tnsnames.ora", f"{tns} (check it: check_tns.py --file {tns})")]
    return [Check("WARN", "tnsnames.ora", f"TNS_ADMIN={folder} has no tnsnames.ora (aliases give ORA-12154); "
                                          f"create one: manage_tns.py init --dir {folder} --apply")]


def main(argv: Optional[List[str]] = None) -> int:
    """Run every check and print the report."""
    ap = argparse.ArgumentParser(description="Report the Oracle client environment on this machine (read-only).")
    ap.add_argument("--client-dir", help="Instant Client folder to check")
    ap.add_argument("--json", action="store_true", help="JSON output")
    args = ap.parse_args(argv)
    checks = [Check("INFO", "platform", f"{platform.system()} {platform.machine()}")]
    checks += check_variables()
    dirs = candidate_client_dirs(args.client_dir)
    if not dirs:
        checks.append(Check("INFO", "instant client", "none found (optional: the testbed uses the containers' clients; "
                                                      "see references/instant-client-and-environment.md)"))
    for folder in dirs:
        checks += check_client_dir(folder)
    checks += check_sqlplus() + check_libaio() + check_tns_admin()
    if args.json:
        print(json.dumps([asdict(c) for c in checks], indent=2))
    else:
        for c in checks:
            print(f"{c.status:<5} {c.item:<22} {c.detail}")
    return 1 if any(c.status == "FAIL" for c in checks) else 0


if __name__ == "__main__":
    sys.exit(main())
