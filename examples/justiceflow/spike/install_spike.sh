#!/usr/bin/env bash
# JusticeFlow Wave 2 spike: install/reset database schemas, packages, grants, seed, and VPD on FREEPDB1.
# Passwords come ONLY from .env (JFLOW_TEST_PASSWORD, JFLOW_BUILD_PASSWORD) via run_sql_file.py --secret-from-env.
set -euo pipefail
cd "$(dirname "$0")/../../.."
set -a; source .env; set +a

S=plugins/oracle-forms/.apm/skills/working-with-oracle-database-objects/scripts
SQL=examples/justiceflow/spike/sql

python3 "$S/run_sql_file.py" "$SQL/00_uninstall_spike.sql"
python3 "$S/run_sql_file.py" \
  --secret-from-env test_pwd=JFLOW_TEST_PASSWORD \
  --secret-from-env build_pwd=JFLOW_BUILD_PASSWORD \
  "$SQL/01_accounts.sql" \
  "$SQL/02_tables.sql" \
  "$SQL/03_sec_packages.sql" \
  "$SQL/04_api_packages.sql" \
  "$SQL/05_grants.sql" \
  "$SQL/06_vpd_and_seed.sql"

for owner in JF_DATA JF_SEC JF_API; do
  echo "=== Checking invalid objects for $owner ==="
  python3 "$S/inspect_db_objects.py" invalid --owner "$owner"
done
