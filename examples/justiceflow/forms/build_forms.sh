#!/usr/bin/env bash
# Build the JusticeFlow Forms suite (Waves 5 and 6):
#   jf_common.plx, jf_menu.mmx, the Wave 5 workspaces (jf_home, jf_queue, jf_case,
#   jf_police_report, jf_intake, jf_assessment, jf_review) and the Wave 6 workspaces
#   (jf_registry, jf_calendar, jf_hearing, jf_documents, jf_records, jf_access_admin,
#   jf_audit, jf_reports) when their w6_*.py modules exist.
# All generated outputs go to $OFW_WORK_DIR/justiceflow (outside the repository).
#
#   bash examples/justiceflow/forms/build_forms.sh
set -euo pipefail

REPO="$(cd "$(dirname "$0")/../../.." && pwd)"
set -a; source "$REPO/.env"; set +a
: "${OFW_WORK_DIR:?set OFW_WORK_DIR in .env}" "${JFLOW_BUILD_PASSWORD:?set JFLOW_BUILD_PASSWORD in .env}"

SKILLS="$REPO/plugins/oracle-forms/.apm/skills"
FORMS="$REPO/examples/justiceflow/forms"
W="$OFW_WORK_DIR/justiceflow"

THEME_GEN=""
for dir in \
  "${BCDS_SKILL_DIR:-}" \
  "$HOME/.claude/skills/applying-bc-design-system" \
  "$HOME/.agents/skills/applying-bc-design-system" \
  "$HOME/.claude/skills/bc-gov-design-system"; do
  if [ -n "$dir" ] && [ -f "$dir/scripts/generate_oracle_forms_theme.py" ]; then
    THEME_GEN="$dir/scripts/generate_oracle_forms_theme.py"
    break
  fi
done

mkdir -p "$W/theme_cache"
rm -rf "$W/src" "$W/build" "$W/theme"
mkdir -p "$W/src" "$W/build" "$W/theme"

echo "== 1. Theme (applying-bc-design-system, oracle-forms mode)"
if [ -n "$THEME_GEN" ] && python3 "$THEME_GEN" --out "$W/theme" --base-size 10; then
  echo "OK    Generated fresh theme in $W/theme"
elif [ -f "$W/theme_cache/bcds_theme_olb.xml" ]; then
  echo "INFO  Reusing JusticeFlow's own cached theme $W/theme_cache/bcds_theme_olb.xml (never another app's output)"
  cp "$W/theme_cache/bcds_theme_olb.xml" "$W/theme/bcds_theme_olb.xml"
else
  echo "FAIL  Could not generate theme and no JusticeFlow theme cache found"
  exit 1
fi

if [ -f "$W/theme/bcds_theme_olb.xml" ]; then mkdir -p "$W/theme_cache" && cp "$W/theme/bcds_theme_olb.xml" "$W/theme_cache/bcds_theme_olb.xml"; fi
cp "$FORMS/jf_common.pld" "$W/src/"

echo "== 2. Wave 5 Menu & Forms XML"
python3 "$FORMS/generate_wave5_forms.py" --theme "$W/theme/bcds_theme_olb.xml" --out "$W/src"
echo "== 2b. Wave 6 Forms XML"
python3 "$FORMS/generate_wave6_forms.py" --theme "$W/theme/bcds_theme_olb.xml" --out "$W/src"

echo "== 2c. Layout lint (clipping, buttons, pager, columns; fails the build on findings)"
python3 "$REPO/examples/justiceflow/tests/lint_layout.py" "$W"/src/jf_*_fmb.xml

LINT="$SKILLS/building-oracle-forms-apps/scripts/lint_forms.py"
echo "== 3. Static Form Lint"
python3 "$LINT" "$W"/src/*.xml

echo "== 4. Schema check (forms-14c.xsd)"
python3 "$SKILLS/compiling-and-running-oracle-forms/scripts/validate_forms_xml.py" "$W"/src/*.xml

echo "== 5. Dependency order and binaries (XML2Forms, PLD -> PLL)"
python3 "$SKILLS/converting-oracle-artifacts/scripts/build_dependency_manifest.py" \
  --source-dir "$W/src" --build-dir "$W/build"

echo "== 6. Compile as JF_BUILD and publish to forms_apps/justiceflow"
OFW_PREVIEW_DB_LOGON="jf_build/${JFLOW_BUILD_PASSWORD}@${DB_SERVICE:-FREEPDB1}" \
  python3 "$SKILLS/compiling-and-running-oracle-forms/scripts/compile_from_manifest.py" \
  --build-dir "$W/build" --compile-from-env --app-name justiceflow --rebuild-all

echo "OK    JusticeFlow Forms build complete. Artifacts under $W"
