#!/usr/bin/env bash
# Build the JusticeFlow Wave 2 spike Form (`jf_spike.fmx`) and library (`jf_spike_common.plx`):
#   theme -> XML -> lint -> schema check -> dependency manifest/binaries -> compile as JF_BUILD -> publish.
# All generated outputs go to $OFW_WORK_DIR/justiceflow/spike (outside the repository).
#
#   bash examples/justiceflow/spike/forms/build_spike_forms.sh
set -euo pipefail

REPO="$(cd "$(dirname "$0")/../../../.." && pwd)"
set -a; source "$REPO/.env"; set +a
: "${OFW_WORK_DIR:?set OFW_WORK_DIR in .env}" "${JFLOW_BUILD_PASSWORD:?set JFLOW_BUILD_PASSWORD in .env}"

SKILLS="$REPO/plugins/oracle-forms/.apm/skills"
FORMS="$REPO/examples/justiceflow/spike/forms"
W="$OFW_WORK_DIR/justiceflow/spike"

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
[ -n "$THEME_GEN" ] || { echo "FAIL  generate_oracle_forms_theme.py not found (set BCDS_SKILL_DIR)"; exit 1; }

rm -rf "$W/src" "$W/build" "$W/theme"
mkdir -p "$W/src" "$W/build" "$W/theme"

echo "== 1. Theme (applying-bc-design-system, oracle-forms mode)"
if [ -n "$THEME_GEN" ] && python3 "$THEME_GEN" --out "$W/theme" --base-size 10; then
  echo "OK    Generated fresh theme in $W/theme"
elif [ -f "$OFW_WORK_DIR/csc/theme/bcds_theme_olb.xml" ]; then
  echo "INFO  Reusing existing generated theme from $OFW_WORK_DIR/csc/theme/bcds_theme_olb.xml"
  cp "$OFW_WORK_DIR/csc/theme/bcds_theme_olb.xml" "$W/theme/bcds_theme_olb.xml"
elif [ -f "$OFW_WORK_DIR/fel/theme/bcds_theme_olb.xml" ]; then
  echo "INFO  Reusing existing generated theme from $OFW_WORK_DIR/fel/theme/bcds_theme_olb.xml"
  cp "$OFW_WORK_DIR/fel/theme/bcds_theme_olb.xml" "$W/theme/bcds_theme_olb.xml"
else
  echo "FAIL  Could not generate theme and no pre-generated bcds_theme_olb.xml found under \$OFW_WORK_DIR"
  exit 1
fi
cp "$FORMS/jf_spike_common.pld" "$W/src/"

echo "== 2. Spike Form XML"
python3 "$FORMS/generate_spike_form.py" --theme "$W/theme/bcds_theme_olb.xml" --out "$W/src"

LINT="$SKILLS/building-oracle-forms-apps/scripts/lint_forms.py"
if [ -f "$LINT" ]; then
  echo "== 3. Static Form Lint"
  python3 "$LINT" "$W"/src/*.xml
fi

echo "== 4. Schema check (forms-14c.xsd)"
python3 "$SKILLS/compiling-and-running-oracle-forms/scripts/validate_forms_xml.py" "$W"/src/*.xml

echo "== 5. Dependency order and binaries (XML2Forms, PLD -> PLL)"
python3 "$SKILLS/converting-oracle-artifacts/scripts/build_dependency_manifest.py" \
  --source-dir "$W/src" --build-dir "$W/build"

echo "== 6. Compile as JF_BUILD and publish to forms_apps/justiceflow"
OFW_PREVIEW_DB_LOGON="jf_build/${JFLOW_BUILD_PASSWORD}@${DB_SERVICE:-FREEPDB1}" \
  python3 "$SKILLS/compiling-and-running-oracle-forms/scripts/compile_from_manifest.py" \
  --build-dir "$W/build" --compile-from-env --app-name justiceflow --rebuild-all

echo "OK    Spike build complete. Artifacts under $W"
