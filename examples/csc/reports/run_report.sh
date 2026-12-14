#!/usr/bin/env bash
# Build csc_case_list.rdf from its Reports XML with rwconverter and render a PDF with rwrun, inside the running
# Forms 14c container. Outputs go to $OFW_WORK_DIR/csc/reports/. Reads .env; does not change the database.
# Usage: run_report.sh [db_user] [status]   (default: csc_officer_a ALL)
set -euo pipefail
cd "$(dirname "$0")"
set -a; source ../../../.env; set +a
export REPORT_USER="${1:-csc_officer_a}" REPORT_STATUS="${2:-ALL}"
C="${OFW_FORMS_CONTAINER:-oracle-forms-14c}"
OUT="$OFW_WORK_DIR/csc/reports"; mkdir -p "$OUT"
BOX=/tmp/csc_reports
podman exec "$C" sh -c "rm -rf $BOX && mkdir -p $BOX"
podman cp csc_case_list.xml "$C:$BOX/"

# The Reports toolkit needs an X display even in batch mode. On macOS that is XQuartz: start it, then hand its
# auth cookie to the container (no xhost access-control changes). Elsewhere the container's DISPLAY is used.
if [ "$(uname)" = Darwin ]; then
  open -a XQuartz
  for _ in $(seq 1 30); do nc -z 127.0.0.1 6000 2>/dev/null && break; perl -e 'sleep 1'; done
  DISPLAY=:0 /opt/X11/bin/xauth nlist :0 | sed 's/^..../ffff/' | podman exec -i "$C" xauth -f "$BOX/.Xauthority" nmerge -
fi

podman exec -e CSC_TEST_PASSWORD -e REPORT_USER -e REPORT_STATUS "$C" bash -c '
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
login="$REPORT_USER/$CSC_TEST_PASSWORD@FREEPDB1"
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
$H/bin/rwconverter stype=xmlfile source=csc_case_list.xml dtype=rdffile dest=csc_case_list.rdf userid="$login" batch=yes overwrite=yes
$H/bin/rwconverter stype=rdffile source=csc_case_list.rdf dtype=repfile dest=csc_case_list.rep userid="$login" batch=yes overwrite=yes compile_all=yes
timeout 90 $RWRUN report=csc_case_list.rep userid="$login" destype=file desformat=pdf desname=csc_case_list.pdf \
  P_STATUS="$REPORT_STATUS" batch=yes errfile=rwrun.err || { cat rwrun.err; exit 1; }
'
for f in csc_case_list.rdf csc_case_list.rep csc_case_list.pdf; do podman cp "$C:$BOX/$f" "$OUT/"; done
ls -l "$OUT"
