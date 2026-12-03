#!/usr/bin/env bash
# FEL example app: (re)install the database part on the local testbed (FREEPDB1), as DB_USER from .env.
# Passwords for the test accounts come from .env (FEL_TEST_PASSWORD, FEL_BUILD_PASSWORD); nothing is prompted.
# Generated load scripts and logs go to $OFW_WORK_DIR/fel/, never into the repository.
set -euo pipefail
cd "$(dirname "$0")/../.."
set -a; source .env; set +a
S=plugins/oracle-forms/.apm/skills/working-with-oracle-database-objects/scripts
OUT="$OFW_WORK_DIR/fel/sql"; mkdir -p "$OUT"
SQL=examples/fel/sql; DATA=examples/fel/data

python3 $S/csv_to_inserts.py $DATA/fel_office.csv --table FEL_OWNER.FEL_OFFICE --number OFFICE_ID --out "$OUT/load_office.sql"
python3 $S/csv_to_inserts.py $DATA/fel_user_access.csv --table FEL_OWNER.FEL_USER_ACCESS --number OFFICE_ID --out "$OUT/load_user_access.sql"
python3 $S/csv_to_inserts.py $DATA/fel_equipment.csv --table FEL_OWNER.FEL_EQUIPMENT --number EQUIPMENT_ID --number MAX_REQUEST_QTY --out "$OUT/load_equipment.sql"

python3 $S/run_sql_file.py $SQL/00_uninstall.sql
python3 $S/run_sql_file.py --secret-from-env test_pwd=FEL_TEST_PASSWORD --secret-from-env build_pwd=FEL_BUILD_PASSWORD \
  $SQL/01_accounts.sql $SQL/02_tables.sql $SQL/03_views_function_trigger.sql $SQL/04_packages.sql $SQL/05_grants.sql
python3 $S/run_sql_file.py --no-define "$OUT/load_office.sql" "$OUT/load_user_access.sql" "$OUT/load_equipment.sql"
python3 $S/run_sql_file.py $SQL/06_seed_requests.sql $SQL/07_vpd.sql $SQL/08_audit.sql
python3 $S/inspect_db_objects.py invalid --owner FEL_OWNER
