#!/usr/bin/env bash
# CSC example app: (re)install the database part on the local testbed (FREEPDB1), as DB_USER from .env.
# Passwords for the test accounts come from .env (CSC_TEST_PASSWORD, CSC_BUILD_PASSWORD); nothing is prompted.
# Generated load scripts and logs go to $OFW_WORK_DIR/csc/, never into the repository.
set -euo pipefail
cd "$(dirname "$0")/../.."
set -a; source .env; set +a
S=plugins/oracle-forms/.apm/skills/working-with-oracle-database-objects/scripts
OUT="$OFW_WORK_DIR/csc/sql"; mkdir -p "$OUT"
SQL=examples/csc/sql; DATA=examples/csc/data

python3 $S/csv_to_inserts.py $DATA/csc_office.csv --table CSC_OWNER.CSC_OFFICE --number OFFICE_ID --out "$OUT/load_office.sql"
python3 $S/csv_to_inserts.py $DATA/csc_user_access.csv --table CSC_OWNER.CSC_USER_ACCESS --number OFFICE_ID --out "$OUT/load_user_access.sql"
python3 $S/csv_to_inserts.py $DATA/csc_category.csv --table CSC_OWNER.CSC_CATEGORY --out "$OUT/load_category.sql"

python3 $S/run_sql_file.py $SQL/00_uninstall.sql
python3 $S/run_sql_file.py --secret-from-env test_pwd=CSC_TEST_PASSWORD --secret-from-env build_pwd=CSC_BUILD_PASSWORD \
  $SQL/01_accounts.sql $SQL/02_tables.sql $SQL/03_packages.sql $SQL/04_views.sql $SQL/05_grants.sql
python3 $S/run_sql_file.py --no-define "$OUT/load_office.sql" "$OUT/load_user_access.sql" "$OUT/load_category.sql"
python3 $S/run_sql_file.py $SQL/06_seed_cases.sql $SQL/07_vpd.sql $SQL/08_audit.sql
python3 $S/inspect_db_objects.py invalid --owner CSC_OWNER
