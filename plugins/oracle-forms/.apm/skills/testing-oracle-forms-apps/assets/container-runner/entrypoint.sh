#!/usr/bin/env bash
# Start a fixed virtual screen, make sure frmsal.jar is present, then run Robot Framework.
# Arguments are passed to robot (default: tests/suites). Results go to /work/results.
set -euo pipefail

: "${FORMS_HOST:?FORMS_HOST is required}"
FORMS_PORT="${FORMS_PORT:-7001}"
FSAL_JAR="${FSAL_JAR:-/opt/fsal/frmsal.jar}"

# 1. frmsal.jar from the Forms server, if missing. 14c serves it under /forms/java/; /forms/frmsal.jar is tried
#    second for servers that publish it there.
if [ ! -s "$FSAL_JAR" ]; then
  for path in /forms/java/frmsal.jar /forms/frmsal.jar; do
    url="http://${FORMS_HOST}:${FORMS_PORT}${path}"
    if curl -fsS --retry 5 --retry-delay 3 --retry-connrefused "$url" -o "$FSAL_JAR.part"; then
      mv "$FSAL_JAR.part" "$FSAL_JAR"; echo "fetched $url"; break
    fi
  done
  [ -s "$FSAL_JAR" ] || { echo "FAIL  could not fetch frmsal.jar from ${FORMS_HOST}:${FORMS_PORT}"; exit 2; }
fi

# 2. Xvfb on :99 at XVFB_SCREEN (default 1280x1024x24; must be at least the form's design width), unless DISPLAY points elsewhere (WSLg live-debugging override).
if [ "${DISPLAY:-:99}" = ":99" ]; then
  export DISPLAY=:99
  Xvfb :99 -screen 0 "${XVFB_SCREEN:-1280x1024x24}" -nolisten tcp >/tmp/xvfb.log 2>&1 &
  for _ in $(seq 1 50); do xdpyinfo >/dev/null 2>&1 && break; sleep 0.2; done
  xdpyinfo >/dev/null 2>&1 || { echo "FAIL  Xvfb did not start"; cat /tmp/xvfb.log; exit 2; }
fi

# 3. Robot Framework. Exit code = number of failed tests (0 = all passed).
rc=0
robot --outputdir /work/results --variable FSAL_JAR:"$FSAL_JAR" "${@:-tests/suites}" || rc=$?

# 4. Guard: the test password must not appear in any result file (logs, reports, output.xml).
if [ -n "${TEST_DB_PASSWORD:-}" ] && grep -rlF -- "$TEST_DB_PASSWORD" /work/results >/tmp/leaks 2>/dev/null; then
  echo "FAIL  the test password appears in result files: $(tr '\n' ' ' </tmp/leaks)"; exit 3
fi
exit "$rc"
