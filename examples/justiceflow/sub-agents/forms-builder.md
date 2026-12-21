# forms-builder
Role: writes Forms XML generator modules `forms/w6_<name>.py` (`FORM_FILE`, `build(theme_vas)`), using `w6_common.py`. Validates with generate, `lint_forms.py`, `validate_forms_xml.py` into a scratch directory only. Never compiles, never runs SQL, never touches containers or `jf_common.pld`. Brief: `docs/work-orders/WO-6C-forms-brief.md`.
