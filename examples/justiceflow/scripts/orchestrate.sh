#!/usr/bin/env bash
# Deterministic JusticeFlow orchestration: build, DB regression, UI regression.
# Owned by the lead/orchestrator; subagents must NOT compile, deploy or run the
# integrated regression themselves (they request it via the orchestrator).
#   bash examples/justiceflow/scripts/orchestrate.sh build|db|ui|all
# Every step: pipefail, own log file under a fresh mktemp -d run dir, exit code
# recorded, nothing masked by tail. Summary: <run dir>/summary.json
set -uo pipefail
REPO="$(cd "$(dirname "$0")/../../.." && pwd)"
JF="$REPO/examples/justiceflow"
set -a; . "$REPO/.env"; set +a
: "${OFW_WORK_DIR:?set OFW_WORK_DIR in .env}"
BASE="$OFW_WORK_DIR/justiceflow/runs"
mkdir -p "$BASE"
RUN="$(mktemp -d "$BASE/run.XXXXXX")"
echo "run dir: $RUN"
FAILS=0
step() {  # step <name> <cmd...>
  local name="$1"; shift
  local log="$RUN/$name.log"
  local t0; t0=$(date +%s)
  "$@" >"$log" 2>&1
  local rc=$?
  printf '%s\t%s\t%s\n' "$name" "$rc" "$(( $(date +%s) - t0 ))" >>"$RUN/steps.tsv"
  if [ "$rc" -ne 0 ]; then FAILS=$((FAILS+1)); echo "FAIL  $name (rc=$rc) see $log"; else echo "PASS  $name"; fi
}
do_build() { step build_forms bash "$JF/forms/build_forms.sh"; step lint_layout bash -c "python3 \"$JF/tests/lint_layout.py\" \"$OFW_WORK_DIR\"/justiceflow/src/jf_*_fmb.xml"; }
do_db() {
  for t in test_wave3_foundation db_tests policy_oracle_tests concurrency_tests \
           wave6_api_tests wave6_casework_tests wave6_handoff_tests wave6_nav_tests wave6_session_tests \
           wave7_report_dataset_tests wave7_process_bar_tests wave7_calendar_api_tests wave7b_persona_regression_tests; do
    [ -f "$JF/tests/$t.py" ] && step "$t" python3 "$JF/tests/$t.py"
  done
  [ -f "$JF/tests/wave6_verify_schema_tests.py" ] && step wave6_verify_schema_tests python3 "$JF/tests/wave6_verify_schema_tests.py"
}
do_ui() {
  if pgrep -f frmsal.jar >/dev/null; then echo "SKIP  ui: an FSAL window is already open (one at a time)"; echo "ui_skipped_fsal_open" >>"$RUN/notes.txt"; return; fi
  step fsal_wave5 python3 "$JF/tests/test_wave5_fsal.py"
  step fsal_wave6 python3 "$JF/tests/test_wave6_fsal.py"
  step fsal_wave6_interactive python3 "$JF/tests/test_wave6_interactive.py"
  step fsal_wave6_dirty_fp python3 "$JF/tests/test_wave6_dirty_fp.py"
}
case "${1:-all}" in
  build) do_build;; db) do_db;; ui) do_ui;;
  all) do_build; do_db; do_ui;;
  *) echo "usage: $0 build|db|ui|all"; exit 2;;
esac
python3 - "$RUN" "$FAILS" <<'PY'
import json,sys,os
run,fails=sys.argv[1],int(sys.argv[2])
steps=[]
p=os.path.join(run,'steps.tsv')
if os.path.exists(p):
    for l in open(p):
        n,rc,s=l.rstrip('\n').split('\t'); steps.append({'step':n,'rc':int(rc),'seconds':int(s)})
json.dump({'run_dir':run,'failed_steps':fails,'steps':steps},open(os.path.join(run,'summary.json'),'w'),indent=1)
PY
echo "failed steps: $FAILS  (summary: $RUN/summary.json)"
[ "$FAILS" -eq 0 ]
