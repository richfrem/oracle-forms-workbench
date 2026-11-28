//! Single-pass static preflight analyzer for Oracle Forms modules and attached libraries.
//!
//! Eagerly parses every trigger and program unit across a form and its attached libraries,
//! then checks every statement, call, and identifier against `ProgramRegistry`,
//! `builtins::dispatch`, `builtins::is_forms_constant`, and `stdfuncs::call`.

use std::collections::{BTreeMap, BTreeSet, HashSet};

use oracle_forms_core::model::ModuleIndex;
use oracle_forms_plsql::ast::{
    BlockStmt, Declaration, Expr, PlsqlUnit, Statement,
};
use oracle_forms_plsql::Parser;
use serde::Serialize;

use crate::builtins::{self, BuiltinResult};
use crate::program_units::ProgramRegistry;
use crate::session::FormSession;
use crate::stdfuncs;

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ParseIssue {
    pub unit: String,
    pub message: String,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct OpaqueIssue {
    pub unit: String,
    pub error: Option<String>,
    pub raw: String,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct CallIssue {
    pub name: String,
    pub reason: String,
    pub sites: Vec<String>,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct PreflightReport {
    pub module_name: String,
    pub attached_libraries: Vec<String>,
    pub loaded_libraries: Vec<String>,
    pub triggers_checked: usize,
    pub routines_checked: usize,
    pub parse_errors: Vec<ParseIssue>,
    pub opaque_statements: Vec<OpaqueIssue>,
    pub unsupported_builtins: Vec<CallIssue>,
    pub unresolved_calls: Vec<CallIssue>,
    pub unresolved_identifiers: Vec<CallIssue>,
    pub nav_targets: Vec<String>,
}

struct Walker<'a> {
    registry: &'a ProgramRegistry,
    dummy_session: FormSession,
    package_vars: HashSet<String>,
    opaque_statements: Vec<OpaqueIssue>,
    unsupported_builtins: BTreeMap<String, (String, BTreeSet<String>)>,
    unresolved_calls: BTreeMap<String, BTreeSet<String>>,
    unresolved_identifiers: BTreeMap<String, BTreeSet<String>>,
    nav_targets: BTreeSet<String>,
}

impl<'a> Walker<'a> {
    fn new(module: &ModuleIndex, registry: &'a ProgramRegistry) -> Self {
        let mut package_vars = HashSet::new();
        for lib in &module.attached_libraries {
            let _ = lib;
        }
        // Collect declared package variables from all routines/packages in registry.
        let dummy_session = FormSession::new(module.clone());
        for key in dummy_session.package_vars.keys() {
            package_vars.insert(key.to_ascii_uppercase());
        }
        Self {
            registry,
            dummy_session,
            package_vars,
            opaque_statements: Vec::new(),
            unsupported_builtins: BTreeMap::new(),
            unresolved_calls: BTreeMap::new(),
            unresolved_identifiers: BTreeMap::new(),
            nav_targets: BTreeSet::new(),
        }
    }

    fn collect_decl_names(&mut self, decls: &[Declaration], locals: &mut HashSet<String>, local_types: &mut HashSet<String>) {
        for d in decls {
            match d {
                Declaration::Variable(v) | Declaration::Constant(v) => {
                    locals.insert(v.name.to_ascii_uppercase());
                    self.package_vars.insert(v.name.to_ascii_uppercase());
                }
                Declaration::Cursor(c) => {
                    locals.insert(c.name.to_ascii_uppercase());
                }
                Declaration::Type(t) => {
                    local_types.insert(t.to_ascii_uppercase());
                }
                Declaration::Procedure(p) => {
                    locals.insert(p.name.to_ascii_uppercase());
                }
                Declaration::Function(f) => {
                    locals.insert(f.name.to_ascii_uppercase());
                }
            }
        }
    }

    fn walk_stmts(
        &mut self,
        stmts: &[Statement],
        unit: &str,
        pkg: Option<&str>,
        locals: &mut HashSet<String>,
        local_types: &mut HashSet<String>,
    ) {
        for s in stmts {
            self.walk_stmt(s, unit, pkg, locals, local_types);
        }
    }

    fn walk_stmt(
        &mut self,
        stmt: &Statement,
        unit: &str,
        pkg: Option<&str>,
        locals: &mut HashSet<String>,
        local_types: &mut HashSet<String>,
    ) {
        match stmt {
            Statement::Opaque { raw, error } => {
                self.opaque_statements.push(OpaqueIssue {
                    unit: unit.to_string(),
                    error: error.clone(),
                    raw: raw.chars().take(160).collect(),
                });
            }
            Statement::Assignment { target, value } => {
                self.walk_expr(target, unit, pkg, locals, local_types);
                self.walk_expr(value, unit, pkg, locals, local_types);
            }
            Statement::Call { target, args } => {
                let up = target.to_ascii_uppercase();
                if matches!(up.as_str(), "CALL_FORM" | "OPEN_FORM" | "NEW_FORM") {
                    if let Some(Expr::Literal(oracle_forms_plsql::ast::LiteralValue::String(s))) = args.first() {
                        self.nav_targets.insert(s.trim().to_ascii_lowercase());
                    }
                }
                self.check_call(target, unit, pkg, locals, local_types);
                for a in args {
                    self.walk_expr(a, unit, pkg, locals, local_types);
                }
            }
            Statement::If { condition, then_branch, elsifs, else_branch } => {
                self.walk_expr(condition, unit, pkg, locals, local_types);
                self.walk_stmts(then_branch, unit, pkg, locals, local_types);
                for (c, b) in elsifs {
                    self.walk_expr(c, unit, pkg, locals, local_types);
                    self.walk_stmts(b, unit, pkg, locals, local_types);
                }
                if let Some(eb) = else_branch {
                    self.walk_stmts(eb, unit, pkg, locals, local_types);
                }
            }
            Statement::Case { selector, whens, else_branch } => {
                if let Some(sel) = selector {
                    self.walk_expr(sel, unit, pkg, locals, local_types);
                }
                for (w, b) in whens {
                    self.walk_expr(w, unit, pkg, locals, local_types);
                    self.walk_stmts(b, unit, pkg, locals, local_types);
                }
                if let Some(eb) = else_branch {
                    self.walk_stmts(eb, unit, pkg, locals, local_types);
                }
            }
            Statement::Loop { body } => self.walk_stmts(body, unit, pkg, locals, local_types),
            Statement::WhileLoop { condition, body } => {
                self.walk_expr(condition, unit, pkg, locals, local_types);
                self.walk_stmts(body, unit, pkg, locals, local_types);
            }
            Statement::ForLoop { var_name, lower, upper, body, .. } => {
                self.walk_expr(lower, unit, pkg, locals, local_types);
                self.walk_expr(upper, unit, pkg, locals, local_types);
                let mut inner = locals.clone();
                inner.insert(var_name.to_ascii_uppercase());
                self.walk_stmts(body, unit, pkg, &mut inner, local_types);
            }
            Statement::CursorForLoop { var_name, body, .. } => {
                let mut inner = locals.clone();
                inner.insert(var_name.to_ascii_uppercase());
                self.walk_stmts(body, unit, pkg, &mut inner, local_types);
            }
            Statement::Return(Some(e)) | Statement::Exit { condition: Some(e) } => {
                self.walk_expr(e, unit, pkg, locals, local_types);
            }
            Statement::Block(BlockStmt { declarations, body, exception_handlers }) => {
                let mut inner = locals.clone();
                let mut inner_types = local_types.clone();
                self.collect_decl_names(declarations, &mut inner, &mut inner_types);
                self.walk_stmts(body, unit, pkg, &mut inner, &mut inner_types);
                for h in exception_handlers {
                    self.walk_stmts(&h.body, unit, pkg, &mut inner, &mut inner_types);
                }
            }
            Statement::OpenCursor { args, .. } => {
                for a in args {
                    self.walk_expr(a, unit, pkg, locals, local_types);
                }
            }
            _ => {}
        }
    }

    fn walk_expr(
        &mut self,
        expr: &Expr,
        unit: &str,
        pkg: Option<&str>,
        locals: &HashSet<String>,
        local_types: &HashSet<String>,
    ) {
        match expr {
            Expr::FunctionCall { name, args } => {
                self.check_call(name, unit, pkg, locals, local_types);
                for a in args {
                    self.walk_expr(a, unit, pkg, locals, local_types);
                }
            }
            Expr::Identifier(name) => {
                let up = name.to_ascii_uppercase();
                if locals.contains(&up)
                    || builtins::is_forms_constant(&up)
                    || matches!(
                        up.as_str(),
                        "ALERT_BUTTON1"
                            | "ALERT_BUTTON2"
                            | "ALERT_BUTTON3"
                            | "PROPERTY_TRUE"
                            | "PROPERTY_ON"
                            | "PROPERTY_FALSE"
                            | "PROPERTY_OFF"
                            | "TRUE"
                            | "FALSE"
                            | "NULL"
                            | "SQLCODE"
                            | "SQLERRM"
                            | "USER"
                            | "SYSDATE"
                    )
                    || self.registry.resolve(&up, pkg).is_some()
                    || self.is_known_builtin_or_stdfunc(&up)
                {
                    return;
                }
                if let Some(p) = pkg {
                    if self.registry.package(p).is_some_and(|pd| pd.variables.iter().any(|v| v.name.eq_ignore_ascii_case(&up))) {
                        return;
                    }
                }
                self.unresolved_identifiers.entry(up).or_default().insert(unit.to_string());
            }
            Expr::MemberAccess { object, member } => {
                if let Expr::Identifier(base) = object.as_ref() {
                    let b_up = base.to_ascii_uppercase();
                    let m_up = member.to_ascii_uppercase();
                    if locals.contains(&b_up) || self.registry.is_package(&b_up) {
                        return;
                    }
                    let full = format!("{b_up}.{m_up}");
                    if self.registry.resolve(&full, pkg).is_some() || self.is_known_builtin_or_stdfunc(&full) {
                        return;
                    }
                }
                self.walk_expr(object, unit, pkg, locals, local_types);
            }
            Expr::BinaryOp { left, right, .. } => {
                self.walk_expr(left, unit, pkg, locals, local_types);
                self.walk_expr(right, unit, pkg, locals, local_types);
            }
            Expr::UnaryOp { expr, .. } | Expr::Parenthesized(expr) => {
                self.walk_expr(expr, unit, pkg, locals, local_types);
            }
            Expr::Between { expr, low, high, .. } => {
                self.walk_expr(expr, unit, pkg, locals, local_types);
                self.walk_expr(low, unit, pkg, locals, local_types);
                self.walk_expr(high, unit, pkg, locals, local_types);
            }
            Expr::InList { expr, list, .. } => {
                self.walk_expr(expr, unit, pkg, locals, local_types);
                for item in list {
                    self.walk_expr(item, unit, pkg, locals, local_types);
                }
            }
            Expr::Case { selector, whens, else_expr } => {
                if let Some(s) = selector {
                    self.walk_expr(s, unit, pkg, locals, local_types);
                }
                for (c, v) in whens {
                    self.walk_expr(c, unit, pkg, locals, local_types);
                    self.walk_expr(v, unit, pkg, locals, local_types);
                }
                if let Some(e) = else_expr {
                    self.walk_expr(e, unit, pkg, locals, local_types);
                }
            }
            _ => {}
        }
    }

    fn is_known_builtin_or_stdfunc(&mut self, up: &str) -> bool {
        if matches!(up, "SQLCODE" | "SQLERRM" | "USER" | "SYSDATE" | "RAISE_APPLICATION_ERROR") {
            return true;
        }
        if stdfuncs::call(up, &[]).is_some() {
            return true;
        }
        matches!(builtins::dispatch(up, &[], &mut self.dummy_session), Some(_))
    }

    fn check_call(
        &mut self,
        name: &str,
        unit: &str,
        pkg: Option<&str>,
        locals: &HashSet<String>,
        local_types: &HashSet<String>,
    ) {
        let up = name.to_ascii_uppercase();
        if locals.contains(&up)
            || local_types.contains(&up)
            || self.registry.resolve(&up, pkg).is_some()
            || self.registry.is_collection_type(&up, pkg)
            || matches!(up.as_str(), "SQLCODE" | "SQLERRM" | "USER" | "SYSDATE" | "RAISE_APPLICATION_ERROR")
            || stdfuncs::call(&up, &[]).is_some()
        {
            return;
        }
        if let Some(res) = builtins::dispatch(&up, &[], &mut self.dummy_session) {
            if let BuiltinResult::Unsupported(reason) = res {
                let entry = self.unsupported_builtins.entry(up).or_insert_with(|| (reason, BTreeSet::new()));
                entry.1.insert(unit.to_string());
            }
            return;
        }
        self.unresolved_calls.entry(up).or_default().insert(unit.to_string());
    }
}

pub fn preflight_module(module: &ModuleIndex, libraries: &[ModuleIndex]) -> PreflightReport {
    let mut registry = ProgramRegistry::from_module(module);
    let mut loaded_libraries = Vec::new();
    for lib in libraries {
        loaded_libraries.push(lib.key.name.clone());
        registry.attach_library(lib);
    }

    let mut parse_errors: Vec<ParseIssue> = registry
        .errors
        .iter()
        .map(|e| ParseIssue { unit: module.key.name.clone(), message: e.clone() })
        .collect();

    let mut walker = Walker::new(module, &registry);
    let mut routines_checked = 0usize;

    for r_name in registry.routine_names() {
        if let Some(routine) = registry.resolve(&r_name, None) {
            routines_checked += 1;
            let mut locals = HashSet::new();
            let mut local_types = HashSet::new();
            for p in &routine.params {
                locals.insert(p.name.to_ascii_uppercase());
            }
            walker.collect_decl_names(&routine.declarations, &mut locals, &mut local_types);
            walker.walk_stmts(&routine.body, &r_name, routine.package.as_deref(), &mut locals, &mut local_types);
            for h in &routine.exception_handlers {
                walker.walk_stmts(&h.body, &r_name, routine.package.as_deref(), &mut locals, &mut local_types);
            }
        }
    }

    let triggers_checked = module.triggers.len();
    for trig in &module.triggers {
        let label = match (&trig.block_name, &trig.item_name) {
            (Some(b), Some(i)) => format!("{}.{}.{}", b, i, trig.name),
            (Some(b), None) => format!("{}.{}", b, trig.name),
            _ => format!("FORM.{}", trig.name),
        };
        let src = trig.source_text.as_deref().unwrap_or(&trig.first_line);
        if src.trim().is_empty() {
            continue;
        }
        let mut parser = Parser::new(src);
        let parsed = parser.parse_unit();
        for e in parser.errors {
            parse_errors.push(ParseIssue { unit: label.clone(), message: e });
        }
        if let Ok(unit) = parsed {
            let mut locals = HashSet::new();
            let mut local_types = HashSet::new();
            match unit {
                PlsqlUnit::AnonymousBlock(b) => {
                    walker.collect_decl_names(&b.declarations, &mut locals, &mut local_types);
                    walker.walk_stmts(&b.body, &label, None, &mut locals, &mut local_types);
                    for h in &b.exception_handlers {
                        walker.walk_stmts(&h.body, &label, None, &mut locals, &mut local_types);
                    }
                }
                PlsqlUnit::StatementList(stmts) => {
                    walker.walk_stmts(&stmts, &label, None, &mut locals, &mut local_types);
                }
                _ => {}
            }
        }
    }

    let to_issues = |map: BTreeMap<String, BTreeSet<String>>, reason: &str| -> Vec<CallIssue> {
        map.into_iter()
            .map(|(name, sites)| CallIssue {
                name,
                reason: reason.to_string(),
                sites: sites.into_iter().take(5).collect(),
            })
            .collect()
    };

    PreflightReport {
        module_name: module.key.name.clone(),
        attached_libraries: module.attached_libraries.iter().map(|l| l.name.clone()).collect(),
        loaded_libraries,
        triggers_checked,
        routines_checked,
        parse_errors,
        opaque_statements: walker.opaque_statements,
        unsupported_builtins: walker
            .unsupported_builtins
            .into_iter()
            .map(|(name, (reason, sites))| CallIssue {
                name,
                reason,
                sites: sites.into_iter().take(5).collect(),
            })
            .collect(),
        unresolved_calls: to_issues(walker.unresolved_calls, "Not in form/libraries/built-ins (DB object or missing built-in)"),
        unresolved_identifiers: to_issues(walker.unresolved_identifiers, "Not in local/package/built-in/constant scope"),
        nav_targets: walker.nav_targets.into_iter().collect(),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use oracle_forms_core::model::{ProgramUnitInfo, ProgramUnitType, TriggerInfo, TriggerLevel};

    #[test]
    fn preflight_flags_opaque_unsupported_and_unresolved_calls_in_one_pass() {
        let mut m: ModuleIndex = serde_json::from_value(serde_json::json!({
            "key": { "name": "TEST_MOD", "type": "FORM" },
            "formsVersion": null,
            "sourceFile": "",
            "fingerprint": { "sha256": "", "sizeBytes": 0, "lastModifiedMillis": 0 },
            "convertedFile": "",
            "parsedAt": ""
        }))
        .unwrap();
        m.triggers.push(TriggerInfo {
            name: "WHEN-BUTTON-PRESSED".into(),
            level: TriggerLevel::Form,
            block_name: None,
            item_name: None,
            first_line: String::new(),
            line_count: 1,
            inherited: None,
            text_encoding: Default::default(),
            text_ref: None,
            xml_ref: None,
            execution_hierarchy: None,
            source_text: Some("BEGIN\n  GO_ITEM('BLK.ITM');\n  OLE2.CREATE_OBJ('Excel.Application');\n  MY_DB_PROC(1);\n  IF X_UNDECLARED = 1 THEN NULL; END IF;\nEND;".into()),
        });
        m.program_units.push(ProgramUnitInfo {
            name: "HELPER".into(),
            unit_type: ProgramUnitType::Procedure,
            line_count: 1,
            first_line: String::new(),
            inherited: None,
            text_encoding: Default::default(),
            text_ref: None,
            xml_ref: None,
            source_text: Some("PROCEDURE HELPER IS BEGIN NULL; END;".into()),
        });

        let report = preflight_module(&m, &[]);
        assert_eq!(report.triggers_checked, 1);
        assert_eq!(report.routines_checked, 1);
        assert!(report.unsupported_builtins.iter().any(|c| c.name == "OLE2.CREATE_OBJ"));
        assert!(report.unresolved_calls.iter().any(|c| c.name == "MY_DB_PROC"));
        assert!(report.unresolved_identifiers.iter().any(|c| c.name == "X_UNDECLARED"));
        assert!(!report.unresolved_calls.iter().any(|c| c.name == "GO_ITEM"));
    }
}
