#!/usr/bin/env bash
# Build <report>.rdf from Reports XML (rwconverter), compile it to <report>.rep and render a PDF (rwrun) inside the
# running Forms 14c container. No Reports Server needed. Outputs go to $OFW_WORK_DIR/reports/. Reads the repo .env.
# Usage: run_report.sh REPORT.xml DB_USER PASSWORD_ENV_VAR [PARAM=VALUE ...]
set -euo pipefail
ROOT="$(git rev-parse --show-toplevel)"
XML="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
export REPORT_NAME="$(basename "$1" .xml)" REPORT_USER="$2" PW_VAR="$3"; shift 3
export REPORT_PARAMS="$*"
set -a; source "$ROOT/.env"; set +a
[ -n "${!PW_VAR:-}" ] || { echo "$PW_VAR is not set in .env"; exit 1; }
export REPORT_PASSWORD="${!PW_VAR}"
C="${OFW_FORMS_CONTAINER:-oracle-forms-14c}"
OUT="$OFW_WORK_DIR/reports"; mkdir -p "$OUT"
BOX=/tmp/ofw_reports
podman exec "$C" sh -c "rm -rf $BOX && mkdir -p $BOX"
podman cp "$XML" "$C:$BOX/"

# The Reports toolkit needs an X display even in batch mode. On macOS that is XQuartz: start it, then hand its
# auth cookie to the container (no xhost access-control changes). Elsewhere the container's DISPLAY is used.
if [ "$(uname)" = Darwin ]; then
  open -a XQuartz
  for _ in $(seq 1 30); do nc -z 127.0.0.1 6000 2>/dev/null && break; perl -e 'sleep 1'; done
  DISPLAY=:0 /opt/X11/bin/xauth nlist :0 | sed 's/^..../ffff/' | podman exec -i "$C" xauth -f "$BOX/.Xauthority" nmerge -
fi

podman exec -e REPORT_PASSWORD -e REPORT_USER -e REPORT_NAME -e REPORT_PARAMS "$C" bash -c '
set -e
H=/oracle_home_14c; cd '"$BOX"'; mkdir -p /tmp/US; touch /tmp/prefs.ora
[ -f '"$BOX"'/.Xauthority ] && export XAUTHORITY='"$BOX"'/.Xauthority
export HOME=/tmp ORACLE_HOME=$H DOMAIN_HOME=$H/user_projects/domains/base_domain RW=$H/reports \
  REPORTS_TMP=/tmp REPORTS_NO_DUMMY_PRINTER=TRUE REPORTS_DEFAULT_DISPLAY=NO TK_PRINT_STATUS=echo \
  NLS_LANG=AMERICAN_AMERICA.WE8ISO8859P1 TK_ICON=$H/reports/plugins/resource \
  TNS_ADMIN=$H/user_projects/domains/base_domain/config/fmwconfig \
  REPORTS_CLASSPATH=$H/reports/jlib/rwbuilder.jar:$H/reports/jlib/rwrun.jar:$H/jlib/zrclient.jar \
  LD_LIBRARY_PATH=$H/lib:$H/oracle_common/lib:/usr/lib/jvm/jdk-17.0.12/lib:/usr/lib/jvm/jdk-17.0.12/lib/server \
  REPORTS_PATH='"$BOX"':$H/reports/templates:$H/reports/printers
login="$REPORT_USER/$REPORT_PASSWORD@FREEPDB1"
# rwrun needs a Reports Tools component config (normally set by rwrun.sh, an unfilled template in this install).
export COMPONENT_NAME=reptools1
export COMPONENT_CONFIG_PATH='"$BOX"'/domain/config/fmwconfig/components/ReportsToolsComponent/$COMPONENT_NAME
export REPORTS_INSTANCE=$COMPONENT_CONFIG_PATH
mkdir -p $COMPONENT_CONFIG_PATH '"$BOX"'/domain/servers/$COMPONENT_NAME/logs
# rwrun reads logging.xml from the component config folder; the install ships the content as tools-logging.xml.
sed "s/[\$][\$]component_name[\$][\$]/$COMPONENT_NAME/g" $H/reports/conf/ReportsTools/tools-logging.xml > $COMPONENT_CONFIG_PATH/logging.xml
for f in $H/reports/conf/*; do if [ -f $f ]; then cp $f $COMPONENT_CONFIG_PATH/; fi; done
# The engine writes its cache and logs under DOMAIN_HOME. This domain has no Reports folders, so rwrun gets a
# temporary one (TNS_ADMIN still points at the real domain).
export DOMAIN_HOME='"$BOX"'/domain
for d in "" /reports /$COMPONENT_NAME; do mkdir -p $DOMAIN_HOME/servers/$COMPONENT_NAME$d/cache $DOMAIN_HOME/reports/cache $COMPONENT_CONFIG_PATH/cache; done
mkdir -p $DOMAIN_HOME/servers/$COMPONENT_NAME/reports/cache
export REPORTS_CLASSPATH=$H/jdbc/lib/ojdbc11dms.jar:$REPORTS_CLASSPATH   # as rwrun.sh does

# The install leaves rwrun without its execute bit; run a temporary copy instead of changing the Oracle Home.
if [ -x $H/bin/rwrun ]; then RWRUN=$H/bin/rwrun; else cp $H/bin/rwrun ./rwrun && chmod +x ./rwrun; RWRUN=./rwrun; fi

# 1) Reports XML -> binary definition (.rdf)   2) compile .rdf -> runtime file (.rep)   3) run .rep -> PDF
$H/bin/rwconverter stype=xmlfile source="$REPORT_NAME".xml dtype=rdffile dest="$REPORT_NAME".rdf userid="$login" batch=yes overwrite=yes
$H/bin/rwconverter stype=rdffile source="$REPORT_NAME".rdf dtype=repfile dest="$REPORT_NAME".rep userid="$login" batch=yes overwrite=yes compile_all=yes
timeout 90 $RWRUN report="$REPORT_NAME".rep userid="$login" destype=file desformat=pdf desname="$REPORT_NAME".pdf \
  $REPORT_PARAMS batch=yes errfile=rwrun.err || { cat rwrun.err; exit 1; }
'
for f in "$REPORT_NAME".rdf "$REPORT_NAME".rep "$REPORT_NAME".pdf; do podman cp "$C:$BOX/$f" "$OUT/"; done
ls -l "$OUT"
