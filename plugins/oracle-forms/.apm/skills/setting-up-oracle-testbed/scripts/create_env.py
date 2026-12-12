"""
create_env.py: create the git-ignored .env file for the Oracle testbed.

Purpose:
    Copies example.env (repo root) to .env, then prompts for each value that is
    still empty. Passwords are read with hidden input and are never printed or
    written anywhere except .env. Optional settings (OFW_ORACLE_HOME, the Oracle
    Home folder) show a hint, and pressing Enter keeps the default.

Usage:
    python3 scripts/create_env.py            # create .env, prompt for empty values
    python3 scripts/create_env.py --force    # overwrite an existing .env (asks first)
    python3 scripts/create_env.py --generate # also generate the local test-account passwords that are empty
    python3 scripts/create_env.py --generate --app demo   # also <DEMO>_TEST_PASSWORD and <DEMO>_BUILD_PASSWORD for a new app

    --generate fills only GENERATED_KEYS (fictional test accounts the testbed creates itself, such as the FEL
    and CSC example apps'; a key missing from an older .env is added) and only when they are empty; it never shows the values. Administrator passwords stay the
    owner's to enter. Without a terminal (an agent's shell) nothing is prompted: empty values are listed instead.

Notes:
    - Never commit .env. The repo's .gitignore lists it; this script checks that.
    - Local development only. Use throwaway-container passwords.
    - Load the file in bash before running the skill commands:
        set -a; source .env; set +a
    - Podman can read the same file for containers: --env-file .env
"""

import argparse
import getpass
import re
import secrets
import shutil
import string
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

PASSWORD_KEYS = {"ORACLE_PWD", "DB_PASSWORD", "OFW_DB_PASSWORD", "WLS_ADMIN_PASSWORD",
                 "FEL_TEST_PASSWORD", "FEL_BUILD_PASSWORD", "CSC_TEST_PASSWORD", "CSC_BUILD_PASSWORD"}

# Local test-account passwords that --generate may create (never the owner's administrator passwords).
GENERATED_KEYS = {"FEL_TEST_PASSWORD", "FEL_BUILD_PASSWORD", "CSC_TEST_PASSWORD", "CSC_BUILD_PASSWORD"}


def generate_password(length: int = 24) -> str:
    """Random password for a local test account: starts with a letter; has upper, lower, digit and '_'
    (Oracle's ora12c_verify_function needs a letter, a digit and a special character; '_' is safe in URLs,
    SQL*Plus and shells). Letters, digits and '_' only."""
    alphabet = string.ascii_letters + string.digits
    while True:
        body = [secrets.choice(alphabet) for _ in range(length - 2)]
        body.insert(secrets.randbelow(len(body) - 1) + 1, "_")
        candidate = secrets.choice(string.ascii_letters) + "".join(body)
        if (any(c.isupper() for c in candidate) and any(c.islower() for c in candidate)
                and any(c.isdigit() for c in candidate)):
            return candidate

# Optional settings: shown with a hint, and an empty answer is valid (the default is used).
OPTIONAL_HINTS = {
    "OFW_ORACLE_HOME": (
        "Optional: host folder holding the Forms 14c Oracle Home. Press Enter to use the default "
        "(oracle-reference-stack/oracle_home_14c). Windows: after provision_oracle_home.sh has copied and "
        "verified the Oracle Home onto Ubuntu's disk, enter an absolute path such as /home/<you>/oracle_home_14c. "
        "Do not set it before that folder exists."
    ),
    "OFW_FORMS_PATH_EXTRA": (
        "Optional: extra host/WSL folder(s) (colon-separated) with Forms dependencies (.pll, .plx, .olb, .mmb, .mmx, "
        ".fmb, .fmx) to append to FORMS_PATH (for example /mnt/c/forms on Windows WSL). Press Enter to skip."
    ),
    "OFW_WORK_DIR": (
        "Optional: folder for staged, compiled and converted files, never inside the repository. Press Enter to use "
        "<OFW_ORACLE_HOME>/ofw-work. It must be inside the Oracle Home for compiles, because the Forms container "
        "mounts only the repository and the Oracle Home."
    ),
}


def find_repo_root(start: Path) -> Path:
    """Walk up from start until a folder containing example.env is found."""
    for folder in [start, *start.parents]:
        if (folder / "example.env").is_file():
            return folder
    raise SystemExit("example.env not found above this script. Run from the repository.")


def parse_env(path: Path) -> List[Tuple[Optional[str], str]]:
    """Return (key, raw_line) pairs, keeping comments and blank lines so the file keeps its layout."""
    rows: List[Tuple[Optional[str], str]] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        stripped = raw.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            key, value = stripped.split("=", 1)
            rows.append((key.strip(), value.strip()))
        else:
            rows.append((None, raw))
    return rows


def check_gitignored(repo_root: Path) -> bool:
    """True when git reports .env as ignored (or git is unavailable and .gitignore lists it)."""
    try:
        result = subprocess.run(["git", "check-ignore", "-q", ".env"], cwd=repo_root, capture_output=True)
        if result.returncode in (0, 1):
            return result.returncode == 0
    except FileNotFoundError:
        pass
    gitignore = repo_root / ".gitignore"
    return gitignore.is_file() and any(line.strip() == ".env" for line in gitignore.read_text(encoding="utf-8").splitlines())


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Create the git-ignored .env from example.env")
    parser.add_argument("--force", action="store_true", help="Overwrite an existing .env (asks first)")
    parser.add_argument("--generate", action="store_true",
                        help="Generate empty local test-account passwords (" + ", ".join(sorted(GENERATED_KEYS)) + ")")
    parser.add_argument("--app", action="append", default=[],
                        help="With --generate: also generate <CODE>_TEST_PASSWORD and <CODE>_BUILD_PASSWORD for an app "
                             "built with building-oracle-forms-apps (code: 3-8 lowercase letters or digits; repeatable)")
    args = parser.parse_args(argv)
    args.app = [c.lower() for c in args.app]     # the code is lowercase; EQR and eqr mean the same app
    interactive = sys.stdin.isatty()
    generated_keys = set(GENERATED_KEYS)
    for code in args.app:
        if not re.fullmatch(r"[a-z][a-z0-9]{2,7}", code):
            print(f"FAIL  --app {code}: use 3 to 8 lowercase letters or digits, starting with a letter.")
            return 1
        generated_keys |= {f"{code.upper()}_TEST_PASSWORD", f"{code.upper()}_BUILD_PASSWORD"}

    repo_root = find_repo_root(Path(__file__).resolve().parent)
    example = repo_root / "example.env"
    target = repo_root / ".env"

    if args.generate and not check_gitignored(repo_root):
        print("FAIL  .env is not git-ignored: add '.env' to .gitignore before generating passwords.")
        return 1

    if target.exists():
        # Never lose the user's values: keep a timestamped copy before this script writes anything.
        backup = target.with_name(f".env.bak-{datetime.now():%Y%m%d-%H%M%S}")
        shutil.copy2(target, backup)
        print(f"Backed up {target.name} to {backup.name} (git-ignored via .env.bak-*; delete when no longer needed)")

    if target.exists() and not args.force:
        print(f".env already exists at {target}. Edit it, or rerun with --force to recreate it.")
    else:
        if target.exists():
            if not interactive:
                print("FAIL  --force needs a terminal to confirm; .env left unchanged.")
                return 1
            answer = input(".env exists. Overwrite it with a fresh copy of example.env? [y/N] ").strip().lower()
            if answer != "y":
                print("Left .env unchanged.")
                return 0
        target.write_text(example.read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
        print(f"Created {target} from example.env")

    rows = parse_env(target)
    if args.generate:
        # An older .env may predate a generated key (for example the CSC example app's): add it empty.
        present = {key for key, _ in rows if key}
        for key in sorted(generated_keys - present):
            rows.append((key, ""))
    filled = 0
    generated: List[str] = []
    still_empty: List[str] = []
    for index, (key, value) in enumerate(rows):
        if key is None or value:
            continue
        if args.generate and key in generated_keys:
            rows[index] = (key, generate_password())
            generated.append(key)
            continue
        if not interactive:
            still_empty.append(key)
            continue
        if key in OPTIONAL_HINTS:
            print(OPTIONAL_HINTS[key])
        prompt = f"{key}: "
        entered = getpass.getpass(prompt) if key in PASSWORD_KEYS else input(prompt)
        if entered:
            rows[index] = (key, entered)
            filled += 1
        elif key in OPTIONAL_HINTS:
            print(f"  {key} left empty: the default is used.")
        else:
            print(f"  {key} left empty. Set it in .env before using the commands that need it.")

    # Comment and blank rows keep their original text (stored in the value slot with key None).
    text = "\n".join(value if key is None else f"{key}={value}" for key, value in rows)
    target.write_text(text + "\n", encoding="utf-8", newline="\n")
    print(f"Saved {filled} value(s) to {target}")
    for key in generated:
        print(f"  generated {key} (not shown; read it from .env)")
    if still_empty:
        print("  empty (no terminal to ask; set them in .env): " + ", ".join(still_empty))

    if check_gitignored(repo_root):
        print(".env is git-ignored. Do not commit it.")
    else:
        print("WARNING: .env is NOT git-ignored. Add '.env' to .gitignore before committing.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
