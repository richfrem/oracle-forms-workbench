#!/usr/bin/env bash
# Enable Oracle's rwservlet (/reports/rwservlet on port 7001) in the Forms development domain, or refresh it.
#   enable_reports_servlet.sh            deploy (stops the Forms container, backs up the domain once, restarts it)
#   enable_reports_servlet.sh --security-off     turn Reports authorization off (local testbed only) and restart
#   enable_reports_servlet.sh --display  refresh only the XQuartz cookie (after XQuartz restarts), no restart
#   enable_reports_servlet.sh --key NAME DB_USER PASSWORD_ENV_VAR   add a cgicmd.dat key so URLs carry no password
# Reads .env from the current directory's repository root. Reports to run go in <Oracle Home>/reports_apps/.
set -euo pipefail
ROOT="$(git rev-parse --show-toplevel)"; SKILL="$(cd "$(dirname "$0")/.." && pwd)"
set -a; source "$ROOT/.env"; set +a
OH="${OFW_ORACLE_HOME:-$ROOT/oracle-reference-stack/oracle_home_14c}"
C="${OFW_FORMS_CONTAINER:-oracle-forms-14c}"
DOMAIN="$OH/user_projects/domains/base_domain"
APPCONF="$DOMAIN/config/fmwconfig/servers/AdminServer/applications/reports_14.1.2/configuration"

refresh_display() {
  [ "$(uname)" = Darwin ] || return 0
  open -a XQuartz
  for _ in $(seq 1 30); do nc -z 127.0.0.1 6000 2>/dev/null && break; perl -e 'sleep 1'; done
  mkdir -p "$OH/reports_apps"
  DISPLAY=:0 /opt/X11/bin/xauth nlist :0 | sed 's/^..../ffff/' |
    podman exec -i "$C" sh -c 'rm -f /oracle_home_14c/reports_apps/.Xauthority; xauth -f /oracle_home_14c/reports_apps/.Xauthority nmerge -'
}

if [ "${1:-}" = "--display" ]; then refresh_display; echo "Display cookie refreshed."; exit 0; fi

if [ "${1:-}" = "--security-off" ]; then
  # Local testbed only: Reports authorization off, so anyone who can reach port 7001 can run published reports.
  F="$APPCONF/rwserver.conf"; [ -e "$F.secured" ] || cp "$F" "$F.secured"
  sed -e 's|<security id="rwJaznSec" class="oracle.reports.server.RWJAZNSecurity"/>|<!-- security off (local testbed): & -->|' \
      -e 's| securityId="rwJaznSec"||' "$F.secured" > "$F"
  podman restart -t 90 "$C" >/dev/null
  echo "Report security is OFF. Undo: cp '$F.secured' '$F' and restart $C."; exit 0
fi

if [ "${1:-}" = "--key" ]; then
  name="$2"; user="$3"; var="$4"
  [ -n "${!var:-}" ] || { echo "$var is not set in .env"; exit 1; }
  touch "$APPCONF/cgicmd.dat"
  grep -v "^$name:" "$APPCONF/cgicmd.dat" > "$APPCONF/cgicmd.dat.new" || true
  printf '\n%s: userid=%s/%s@FREEPDB1 %%*\n' "$name" "$user" "${!var}" >> "$APPCONF/cgicmd.dat.new"
  mv "$APPCONF/cgicmd.dat.new" "$APPCONF/cgicmd.dat"
  echo "Key '$name' saved (runs as $user)."; exit 0
fi

podman stop -t 90 "$C" >/dev/null
BACKUP="$DOMAIN.bak-before-reports"
[ -e "$BACKUP" ] || { cp -Rp "$DOMAIN" "$BACKUP"; echo "Domain backed up to $BACKUP"; }

# Forms/printer files rwrun and the toolkit need (same as apply_forms14c_config.sh step 5b).
P="$OH/guicommon/tk/admin"
[ -f "$P/uiprint.txt" ] || printf 'dummy:PostScript:2:Dummy PostScript Printer:a_pnt518.ppd:\n' > "$P/uiprint.txt"
[ -f "$P/uiscreenprint.txt" ] || printf 'screenprinter:PostScript:2:ScreenPrinter:a_pnt518.ppd:\n' > "$P/uiscreenprint.txt"

podman run --rm --platform linux/amd64 -v "$OH:/oracle_home_14c:Z" -v "$SKILL:/skill:Z" oracle-forms-14c:latest \
  /oracle_home_14c/oracle_common/common/bin/wlst.sh /skill/scripts/deploy_reports_app.py

python3 "$SKILL/scripts/merge_reports_policy.py" "$OH" "${WLS_ADMIN_USER:-weblogic}"

# Application configuration: the defaults shipped inside reports.ear, never overwriting local edits.
mkdir -p "$APPCONF" "$OH/reports_apps" "$DOMAIN/reports/cache" "$DOMAIN/servers/AdminServer/reports/cache" "$DOMAIN/reports/server"   # else REP-54005, REP-50141
unzip -q -n "$OH/reports/j2ee/reports.ear" 'configuration/*' -d "$(dirname "$APPCONF")"

# The in-process server launches its engine through <domain>/reports/bin/rwengine.sh: fill Oracle's templates.
mkdir -p "$DOMAIN/reports/bin"
for f in reports.sh rwengine.sh; do
  sed -e 's|\$\$mw_home\$\$|/oracle_home_14c|g' -e 's|\$\$domain_home\$\$|/oracle_home_14c/user_projects/domains/base_domain|g' \
      -e 's|\$\$component_name\$\$|reptools1|g' -e 's|\$ORACLE_HOME/oracle_common/jdk/bin/java|${JAVA_HOME:-/usr/lib/jvm/jdk-17.0.12}/bin/java|' \
      "$OH/bin/$f" > "$DOMAIN/reports/bin/$f"
  chmod 750 "$DOMAIN/reports/bin/$f"
done

O="$DOMAIN/bin/setUserOverrides.sh"
sed '/^# >>> ofw-reports/,/^# <<< ofw-reports/d' "$O" > "$O.new"
cat "$SKILL/assets/reports-env.sh" >> "$O.new"
cat "$O.new" > "$O"; rm "$O.new"

podman start "$C" >/dev/null
refresh_display
echo "Forms container restarted. rwservlet: http://localhost:7001/reports/rwservlet (first boot takes several minutes)"
