#!/usr/bin/env bash
# CSC case list report: build, compile and render it. Usage: run_report.sh [db_user] [status]
set -euo pipefail
cd "$(dirname "$0")"
exec "$(git rev-parse --show-toplevel)/plugins/oracle-forms/.apm/skills/compiling-and-running-oracle-forms/scripts/run_report.sh" \
  csc_case_list.xml "${1:-csc_officer_a}" CSC_TEST_PASSWORD "P_STATUS=${2:-ALL}"
