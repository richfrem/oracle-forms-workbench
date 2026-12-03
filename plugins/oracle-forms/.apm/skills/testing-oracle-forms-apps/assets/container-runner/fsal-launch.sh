#!/usr/bin/env bash
# Start FSAL for one form as one database user. The password is read from TEST_DB_PASSWORD (or the variable
# named by $3) and the URL is built here, so it never passes through Robot Framework variables or logs.
# Inside this container the java command line still carries it (FSAL only takes -url): use test accounts only.
#   fsal-launch.sh <form.fmx> <db_user> [PASSWORD_ENV_NAME]
set -euo pipefail
form="$1"; user="$2"; pw_var="${3:-TEST_DB_PASSWORD}"; pw="${!pw_var:?$pw_var is empty}"
size="${XVFB_SCREEN:-1280x1024x24}"; w="${size%%x*}"; rest="${size#*x}"; h="${rest%%x*}"
logon=$(python3 -c 'import sys, urllib.parse; print(urllib.parse.quote(sys.argv[1], safe="@/:"))' \
  "$user/$pw@${FORMS_DB_CONNECT:-${DB_SERVICE:-FREEPDB1}}")
exec java -jar "${FSAL_JAR:-/opt/fsal/frmsal.jar}" -url \
  "http://${FORMS_HOST}:${FORMS_PORT:-7001}/forms/frmservlet?config=${FORMS_CONFIG:-standaloneapp}&form=${form}&width=${w}&height=${h}&userid=${logon}"
