#!/usr/bin/env bash
# Build the CSC Forms modules: theme -> XML -> schema check -> binaries -> compile as CSC_BUILD -> publish,
# then the Java components: header and process bar (jars in forms/java, formsweb.cfg section [csc]).
# Everything generated goes to $OFW_WORK_DIR/csc (outside the repository); the compiled .fmx/.mmx/.plx go to
# <OFW_ORACLE_HOME>/forms_apps/csc. Run from the repository root after examples/csc/install.sh.
#
#   bash examples/csc/forms/build_forms.sh
#
# Needs: the testbed running, .env with DB_SERVICE and CSC_BUILD_PASSWORD, and the bc-gov-design-system
# skill installed (its oracle-forms mode generates the theme). The password never appears on a command line
# of this script: compile_from_manifest.py reads it from OFW_PREVIEW_DB_LOGON and removes it from its environment.
set -euo pipefail

REPO="$(cd "$(dirname "$0")/../../.." && pwd)"
set -a; source "$REPO/.env"; set +a
: "${OFW_WORK_DIR:?set OFW_WORK_DIR in .env}" "${CSC_BUILD_PASSWORD:?set CSC_BUILD_PASSWORD in .env}"
SKILLS="$REPO/plugins/oracle-forms/.apm/skills"
FORMS="$REPO/examples/csc/forms"
W="$OFW_WORK_DIR/csc"

THEME_GEN=""
for dir in "${BCDS_SKILL_DIR:-}" "$HOME/.claude/skills/bc-gov-design-system" "$HOME/.agents/skills/bc-gov-design-system"; do
  if [ -n "$dir" ] && [ -f "$dir/scripts/generate_oracle_forms_theme.py" ]; then THEME_GEN="$dir/scripts/generate_oracle_forms_theme.py"; break; fi
done
[ -n "$THEME_GEN" ] || { echo "FAIL  bc-gov-design-system skill not found (set BCDS_SKILL_DIR)"; exit 1; }

rm -rf "$W/src" "$W/build" "$W/theme"
mkdir -p "$W/src" "$W/theme"

echo "== 1. Theme (bc-gov-design-system, oracle-forms mode)"
python3 "$THEME_GEN" --out "$W/theme" --base-size 10   # desktop type scale: 10 pt body
cp "$W/theme/bcds_theme.pld" "$FORMS/csc_common.pld" "$W/src/"

echo "== 2. Forms and menu XML"
python3 "$FORMS/generate_csc_forms.py" --theme "$W/theme/bcds_theme_olb.xml" --out "$W/src"

echo "== 3. Schema check"
python3 "$SKILLS/compiling-and-running-oracle-forms/scripts/validate_forms_xml.py" "$W"/src/*.xml

echo "== 4. Dependency order and binaries (XML2Forms, PLD -> PLL)"
python3 "$SKILLS/converting-oracle-artifacts/scripts/build_dependency_manifest.py" --source-dir "$W/src" --build-dir "$W/build"

echo "== 5. Compile as CSC_BUILD and publish to forms_apps/csc"
OFW_PREVIEW_DB_LOGON="csc_build/${CSC_BUILD_PASSWORD}@${DB_SERVICE:-FREEPDB1}" \
  python3 "$SKILLS/compiling-and-running-oracle-forms/scripts/compile_from_manifest.py" \
  --build-dir "$W/build" --compile-from-env --app-name csc --rebuild-all

echo "== 6. Java components (building-forms-java-components): build, then deploy to forms/java and the [csc] section"
JC="$SKILLS/building-forms-java-components/scripts"
for comp in "$REPO"/examples/csc/components/*/; do
  python3 "$JC/build_component.py" "$comp"
  python3 "$JC/deploy_component.py" "$comp" --config csc
done
echo "Run the forms with the [csc] section, e.g. launch_fsal.py csc_search.fmx --config csc"
