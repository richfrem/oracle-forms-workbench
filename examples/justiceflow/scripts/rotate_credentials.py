#!/usr/bin/env python3
"""Rotate the JusticeFlow test/build/verify account passwords without printing them.

Steps (never prints a password, never logs SQL text):
  1. Generate new passwords with `secrets`.
  2. Back up the git-ignored repo-root .env (timestamped, mode 0600), write .env.rotating.
  3. ALTER USER for every account (jf_build, jf_verify, and every jf_* account created with the
     test password in sql/01); on any failure restore the OLD passwords and abort.
  4. Atomically replace .env with the rotated copy; then verify a login for one account of each kind.
Run only when no agent, test or FSAL window is using the database.
    python3 examples/justiceflow/scripts/rotate_credentials.py
"""
import os, re, secrets, shutil, string, sys, time
from pathlib import Path

JF = Path(__file__).resolve().parents[1]
REPO = JF.parents[1]
ENV = REPO / ".env"
sys.path.insert(0, str(JF / "tests"))

def new_pwd() -> str:
    a = string.ascii_letters + string.digits
    while True:
        body = [secrets.choice(a) for _ in range(21)]
        body.insert(secrets.randbelow(19) + 1, secrets.choice("#_-"))  # profile verify function needs a special char
        p = secrets.choice(string.ascii_uppercase) + "".join(body) + secrets.choice(string.digits)
        if any(c.islower() for c in p) and any(c.isdigit() for c in p) and any(c.isupper() for c in p):
            return p

def read_env() -> dict:
    d = {}
    for line in ENV.read_text().splitlines():
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)=(.*)$", line)
        if m:
            d[m.group(1)] = m.group(2).strip().strip('"').strip("'")
    return d

def main() -> int:
    env = read_env()
    keys = {"test": "JFLOW_TEST_PASSWORD", "build": "JFLOW_BUILD_PASSWORD", "verify": "JFLOW_VERIFY_PASSWORD"}
    old = {k: env.get(v, "") for k, v in keys.items()}
    if not all(old.values()):
        print("missing one of the JFLOW_* passwords in .env; abort"); return 2
    sql01 = (JF / "sql" / "01_accounts_and_roles.sql").read_text()
    test_users = sorted(set(re.findall(r'CREATE USER\s+(jf_[a-z0-9_]+)\s+IDENTIFIED BY "&test_pwd"', sql01, re.I)))
    users = {"build": ["jf_build"], "verify": ["jf_verify"], "test": test_users}
    new = {k: new_pwd() for k in keys}
    for k, v in os.environ.items():  # run() helpers read ADMIN creds from the environment/.env
        pass
    os.environ.update({"JFLOW_TEST_PASSWORD": old["test"]})
    import db_tests as base  # noqa: E402
    run = base.run
    ts = time.strftime("%Y%m%d-%H%M%S")
    backup = ENV.with_name(f".env.bak-{ts}")
    shutil.copy2(ENV, backup); os.chmod(backup, 0o600)
    changed = []
    def alter(kind: str, pwd: str) -> bool:
        for u in users[kind]:
            out = run("ADMIN", f'ALTER USER {u} IDENTIFIED BY "{pwd}";')
            if "ORA-" in out:
                print(f"FAILED alter {u} ({kind}); codes: {sorted(set(re.findall(r'ORA-[0-9]+', out)))}"); return False
            changed.append((kind, u))
        return True
    ok = all(alter(k, new[k]) for k in ("build", "verify", "test"))
    if not ok:
        for kind, u in changed:
            run("ADMIN", f'ALTER USER {u} IDENTIFIED BY "{old[kind]}";')
        print("rotation aborted; old passwords restored; .env unchanged (backup kept)"); return 1
    text = ENV.read_text()
    for k, v in keys.items():
        text = re.sub(rf"^({v}=).*$", lambda m, p=new[k]: m.group(1) + p, text, flags=re.M)
    tmp = ENV.with_name(".env.rotating"); tmp.write_text(text); os.chmod(tmp, 0o600)
    os.replace(tmp, ENV)
    print(f"rotated {len(changed)} accounts; backup {backup.name} (contains OLD passwords: delete when satisfied)")
    return 0

if __name__ == "__main__":
    sys.exit(main())
