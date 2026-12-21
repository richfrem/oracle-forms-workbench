#!/usr/bin/env bash
# JusticeFlow Wave 3 Foundation: install/reset database schemas, security package, smoke seed, and VPD on FREEPDB1.
# Passwords come ONLY from .env (JFLOW_TEST_PASSWORD, JFLOW_BUILD_PASSWORD, JFLOW_VERIFY_PASSWORD) via run_sql_file.py --secret-from-env.
set -euo pipefail
cd "$(dirname "$0")/../.."
set -a; source .env; set +a

S=plugins/oracle-forms/.apm/skills/working-with-oracle-database-objects/scripts
SQL=examples/justiceflow/sql

python3 "$S/run_sql_file.py" "$SQL/00_uninstall.sql"
python3 "$S/run_sql_file.py" \
  --secret-from-env test_pwd=JFLOW_TEST_PASSWORD \
  --secret-from-env build_pwd=JFLOW_BUILD_PASSWORD \
  --secret-from-env verify_pwd=JFLOW_VERIFY_PASSWORD \
  "$SQL/01_accounts_and_roles.sql" \
  "$SQL/02_sec_tables.sql" \
  "$SQL/03_data_tables.sql" \
  "$SQL/04_sec_pkg_and_vpd.sql" \
  "$SQL/05_smoke_seed.sql" \
  "$SQL/06_enable_vpd.sql" \
  "$SQL/07_api_types_and_core.sql" \
  "$SQL/08_api_court_and_ops.sql" \
  "$SQL/09_api_grants.sql" \
  "$SQL/10_api_workspace.sql" \
  "$SQL/11_api_casework.sql" \
  "$SQL/12_api_handoff.sql" \
  "$SQL/13_trusted_handoff_security.sql" \
  "$SQL/14_api_handoff_trusted.sql" \
  "$SQL/15_verify_schema.sql" \
  "$SQL/16_api_gaps.sql" \
  "$SQL/17_nav_targets.sql" \
  "$SQL/18_end_session.sql" \
  "$SQL/19_fix_document_digest_chunk.sql" \
  "$SQL/20_report_datasets.sql" \
  "$SQL/21_demo_reference_data.sql" \
  "$SQL/22_process_bar_api.sql"

for owner in JF_DATA JF_SEC JF_API; do
  echo "=== Checking invalid objects for $owner ==="
  python3 "$S/inspect_db_objects.py" invalid --owner "$owner"
done
