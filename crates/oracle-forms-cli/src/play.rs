//! Headless scripted form session runner for rapid CLI parity verification.
//!
//! Purpose: Module implementation (play.rs).
//! Key Input Dependencies: oracle_forms_core, oracle_forms_db, oracle_forms_runtime, std
//! Index: PlayConfig, run_play, resolve_libraries, prompt_secret, drain_nav

use std::collections::{HashMap, HashSet, VecDeque};
use std::fs;
use std::io::{self, Write};
use std::path::{Path, PathBuf};
use std::process::Command;
use std::sync::{Arc, Mutex};

use oracle_forms_core::error::{FormsError, Result};
use oracle_forms_core::model::ModuleIndex;
use oracle_forms_db::{create_driver, DbBackend, DbConfig};
use oracle_forms_runtime::nav::NavRequest;
use oracle_forms_runtime::{FormSession, InteractionRequest, InteractionResponse, TriggerResult};

use crate::parse_file;

pub struct PlayConfig {
    pub file: PathBuf,
    pub lib_dirs: Vec<PathBuf>,
    pub aliases: Vec<String>,
    pub params: Vec<String>,
    pub backend: String,
    pub host: Option<String>,
    pub port: Option<u16>,
    pub service: Option<String>,
    pub user: Option<String>,
    pub allow_writes: bool,
    pub steps: Vec<String>,
    pub trace: bool,
}

fn prompt_secret(label: &str) -> Result<String> {
    eprint!("{}: ", label);
    let _ = io::stderr().flush();
    let _ = Command::new("stty").arg("-echo").status();
    let mut line = String::new();
    let res = io::stdin().read_line(&mut line);
    let _ = Command::new("stty").arg("echo").status();
    eprintln!();
    res.map_err(FormsError::Io)?;
    Ok(line.trim_end_matches(['\r', '\n']).to_string())
}

fn build_alias_map(aliases: &[String]) -> HashMap<String, String> {
    let mut map = HashMap::new();
    for pair in aliases {
        if let Some((k, v)) = pair.split_once('=') {
            map.insert(k.trim().to_ascii_lowercase(), v.trim().to_string());
        }
    }
    map
}

fn resolve_form_file(name: &str, search_dirs: &[PathBuf], cache: &Path) -> std::result::Result<ModuleIndex, String> {
    let stem = Path::new(name.trim())
        .file_stem()
        .and_then(|s| s.to_str())
        .unwrap_or(name.trim());
    let variants = [stem.to_string(), stem.to_ascii_lowercase(), stem.to_ascii_uppercase()];
    let suffixes = ["_fmb.xml", ".xml", ".fmb"];
    for dir in search_dirs {
        for suf in suffixes {
            for v in &variants {
                let cand = dir.join(format!("{v}{suf}"));
                if cand.is_file() {
                    if let Ok(idx) = parse_file(&cand, cache) {
                        return Ok(idx);
                    }
                }
            }
        }
    }
    Err(format!("form '{}' not found in search directories", name))
}

fn resolve_libraries(
    module: &ModuleIndex,
    search_dirs: &[PathBuf],
    aliases: &HashMap<String, String>,
    cache: &Path,
) -> (Vec<ModuleIndex>, Vec<String>) {
    let mut resolved = Vec::new();
    let mut missing = Vec::new();
    let mut seen = HashSet::new();
    let mut explicit = HashSet::new();
    let mut queue: Vec<String> = Vec::new();

    for l in &module.attached_libraries {
        let stem = Path::new(l.name.trim())
            .file_stem()
            .and_then(|s| s.to_str())
            .unwrap_or(l.name.trim())
            .to_ascii_uppercase();
        if !stem.is_empty() {
            explicit.insert(stem);
        }
        queue.push(l.name.clone());
    }
    for og in &module.object_groups {
        if let Some(name) = og.extra_attrs.get("ParentFilename").or_else(|| og.extra_attrs.get("ParentModule")) {
            queue.push(name.clone());
        }
    }
    if let Some(ref menu) = module.menu_module {
        queue.push(menu.clone());
    }

    while !queue.is_empty() {
        let next_name = queue.remove(0);
        let base = Path::new(next_name.trim())
            .file_stem()
            .and_then(|s| s.to_str())
            .unwrap_or(next_name.trim())
            .to_string();
        let key_upper = base.to_ascii_uppercase();
        if key_upper.is_empty() || !seen.insert(key_upper.clone()) {
            continue;
        }
        let stem = aliases.get(&base.to_ascii_lowercase()).cloned().unwrap_or(base);
        let mut found = None;
        'outer: for dir in search_dirs {
            for ext in ["pld", "txt", "pll"] {
                for v in [stem.to_ascii_lowercase(), stem.to_ascii_uppercase(), stem.clone()] {
                    let cand = dir.join(format!("{v}.{ext}"));
                    if cand.is_file() {
                        if let Ok(idx) = parse_file(&cand, cache) {
                            found = Some(idx);
                            break 'outer;
                        }
                    }
                }
            }
        }
        if let Some(idx) = found {
            for sub in &idx.attached_libraries {
                let sub_stem = Path::new(sub.name.trim())
                    .file_stem()
                    .and_then(|s| s.to_str())
                    .unwrap_or(sub.name.trim())
                    .to_ascii_uppercase();
                if !sub_stem.is_empty() {
                    explicit.insert(sub_stem);
                }
                queue.push(sub.name.clone());
            }
            resolved.push(idx);
        } else if explicit.contains(&key_upper) {
            missing.push(next_name);
        }
    }
    (resolved, missing)
}

fn resolve_tns_alias(alias: &str) -> Option<String> {
    let target = alias.trim().to_ascii_uppercase();
    if target.is_empty() || target.contains(':') || target.starts_with('(') {
        return None;
    }
    let mut dirs: Vec<PathBuf> = Vec::new();
    for var in ["OFW_TNS_ADMIN", "TNS_ADMIN"] {
        if let Ok(v) = std::env::var(var) {
            if !v.trim().is_empty() {
                dirs.push(PathBuf::from(v));
            }
        }
    }
    if let Ok(oh) = std::env::var("ORACLE_HOME") {
        if !oh.trim().is_empty() {
            dirs.push(PathBuf::from(oh).join("network").join("admin"));
        }
    }
    if let Ok(home) = std::env::var("HOME") {
        dirs.push(PathBuf::from(home).join("oracle_home_14c").join("network").join("admin"));
    }
    for dir in dirs {
        let path = dir.join("tnsnames.ora");
        let Ok(raw) = fs::read_to_string(&path) else { continue };
        if let Some(desc) = parse_tns_entry(&raw, &target) {
            return Some(desc);
        }
    }
    None
}

fn parse_tns_entry(raw: &str, target_upper: &str) -> Option<String> {
    let cleaned: String = raw
        .lines()
        .map(|l| l.split('#').next().unwrap_or(""))
        .collect::<Vec<_>>()
        .join(" ");
    let bytes = cleaned.as_bytes();
    let mut i = 0usize;
    while i < bytes.len() {
        while i < bytes.len() && bytes[i].is_ascii_whitespace() {
            i += 1;
        }
        let start = i;
        while i < bytes.len() && !bytes[i].is_ascii_whitespace() && bytes[i] != b'=' && bytes[i] != b'(' {
            i += 1;
        }
        let name = cleaned[start..i].trim().to_ascii_uppercase();
        while i < bytes.len() && bytes[i].is_ascii_whitespace() {
            i += 1;
        }
        if i < bytes.len() && bytes[i] == b'=' {
            i += 1;
            while i < bytes.len() && bytes[i].is_ascii_whitespace() {
                i += 1;
            }
            if i < bytes.len() && bytes[i] == b'(' {
                let val_start = i;
                let mut depth = 0i32;
                while i < bytes.len() {
                    if bytes[i] == b'(' {
                        depth += 1;
                    } else if bytes[i] == b')' {
                        depth -= 1;
                        if depth == 0 {
                            i += 1;
                            break;
                        }
                    }
                    i += 1;
                }
                let val = cleaned[val_start..i].trim().to_string();
                let matches = name
                    .split(',')
                    .any(|part| part.trim().split('.').next().unwrap_or("") == target_upper);
                if matches {
                    return Some(val);
                }
                continue;
            }
        }
        if i == start {
            i += 1;
        }
    }
    None
}

#[derive(Clone)]
struct WireCtx {
    allow_writes: bool,
    base_db: Option<DbConfig>,
    alert_answers: Arc<Mutex<VecDeque<i64>>>,
    printed_alerts: Arc<Mutex<Vec<String>>>,
    search_dirs: Vec<PathBuf>,
    aliases: HashMap<String, String>,
    cache: PathBuf,
    trace: bool,
}

fn wire_session(s: &mut FormSession, ctx: &WireCtx) {
    s.read_only = !ctx.allow_writes;
    let answers = Arc::clone(&ctx.alert_answers);
    let logs = Arc::clone(&ctx.printed_alerts);
    s.set_interaction_handler(Box::new(move |req| match req {
        InteractionRequest::ShowAlert { alert_name, message, .. } => {
            if let Ok(mut g) = logs.lock() {
                g.push(format!("[ALERT] {}: {}", alert_name, message));
            }
            let btn = answers
                .lock()
                .ok()
                .and_then(|mut q| q.pop_front())
                .unwrap_or(oracle_forms_runtime::builtins::ALERT_BUTTON1);
            InteractionResponse::AlertButton(btn)
        }
        InteractionRequest::ShowLov { lov_name, rows, .. } => {
            if let Ok(mut g) = logs.lock() {
                g.push(format!("[LOV] {} ({} rows)", lov_name, rows.len()));
            }
            InteractionResponse::LovSelection(if rows.is_empty() { None } else { Some(0) })
        }
    }));

    if let Some(db_cfg) = ctx.base_db.clone() {
        s.set_logon_handler(Box::new(move |u, p, conn| {
            let mut cfg = db_cfg.clone();
            cfg.username = Some(u.to_string());
            cfg.password = Some(p.to_string());
            if let Some(c) = conn.map(str::trim).filter(|c| !c.is_empty()) {
                let resolved = if cfg.host.is_none() {
                    resolve_tns_alias(c).unwrap_or_else(|| c.to_string())
                } else {
                    let base_is_sid = cfg.service_name.as_deref().is_some_and(|s| s.to_ascii_lowercase().starts_with("sid:"));
                    if base_is_sid && !c.contains(':') && !c.starts_with('(') {
                        format!("sid:{}", c)
                    } else {
                        c.to_string()
                    }
                };
                cfg.service_name = Some(resolved);
            } else if cfg.host.is_none() {
                if let Some(ref svc) = cfg.service_name {
                    if let Some(desc) = resolve_tns_alias(svc) {
                        cfg.service_name = Some(desc);
                    }
                }
            }
            let drv = create_driver(&cfg).map_err(|e| e.to_string())?;
            let rt = tokio::runtime::Handle::current();
            let check = tokio::task::block_in_place(|| rt.block_on(drv.test_connection()));
            check.map_err(|e| e.to_string())?;
            Ok(Some(drv.into()))
        }));
    }

    let child_ctx = ctx.clone();
    s.nav_handler = Some(Box::new(move |caller, spec| {
        println!("[NAV] CALL_FORM {}", spec.form);
        let child_mod = resolve_form_file(&spec.form, &child_ctx.search_dirs, &child_ctx.cache)?;
        let (child_libs, missing) = resolve_libraries(&child_mod, &child_ctx.search_dirs, &child_ctx.aliases, &child_ctx.cache);
        if !missing.is_empty() {
            println!("[WARN] missing libraries in {}: {}", spec.form, missing.join(", "));
        }
        let mut child = FormSession::new(child_mod);
        for lib in &child_libs {
            child.attach_library(lib);
        }
        child.global_variables = caller.global_variables.clone();
        child.database_driver = caller.database_driver.clone();
        child.db_username = caller.db_username.clone();
        child.db_connect_string = caller.db_connect_string.clone();
        child.calling_form = Some(caller.module.key.name.clone());
        for (k, v) in &spec.params {
            child.global_variables.insert(
                format!("PARAMETER.{}", k.trim().to_ascii_uppercase()),
                oracle_forms_runtime::OracleValue::varchar2(v.clone()),
            );
        }
        wire_session(&mut child, &child_ctx);
        if spec.query_only {
            child.read_only = true;
        }
        let mut child_trace = 0usize;
        let res = child.start();
        flush_session_output(&mut child, child_ctx.trace, &mut child_trace, &child_ctx.printed_alerts);
        caller.global_variables = child.global_variables;
        res.map_err(|e| e.to_string())
    }));
}

fn flush_session_output(s: &mut FormSession, trace: bool, trace_cursor: &mut usize, printed_alerts: &Arc<Mutex<Vec<String>>>) {
    if let Ok(mut g) = printed_alerts.lock() {
        for line in g.drain(..) {
            println!("{}", line);
        }
    }
    for msg in s.messages.drain(..) {
        println!("[MSG] {}", msg);
    }
    if trace {
        for line in s.trace_log.iter().skip(*trace_cursor) {
            println!("  {}", line);
        }
    }
    *trace_cursor = s.trace_log.len();
}

pub fn run_play(cfg: PlayConfig) -> Result<()> {
    let temp_cache = std::env::temp_dir().join("forms-cli-play-cache");
    let _ = fs::create_dir_all(&temp_cache);
    let module = parse_file(&cfg.file, &temp_cache)?;

    let mut search_dirs = Vec::new();
    if let Some(p) = cfg.file.parent() {
        search_dirs.push(if p.as_os_str().is_empty() { PathBuf::from(".") } else { p.to_path_buf() });
    }
    search_dirs.extend(cfg.lib_dirs.clone());
    let aliases = build_alias_map(&cfg.aliases);

    let base_db = if cfg.backend.eq_ignore_ascii_case("none") {
        None
    } else {
        let backend = DbBackend::parse(&cfg.backend).map_err(|e| FormsError::Database(e.to_string()))?;
        Some(DbConfig {
            backend,
            host: cfg.host.clone(),
            port: cfg.port,
            service_name: cfg.service.clone(),
            username: cfg.user.clone(),
            password: None,
            ..Default::default()
        })
    };

    let mut initial_driver = None;
    let mut base_db_cfg = base_db;
    if let Some(ref mut db_cfg) = base_db_cfg {
        if db_cfg.host.is_none() {
            if let Some(ref svc) = db_cfg.service_name {
                if let Some(desc) = resolve_tns_alias(svc) {
                    db_cfg.service_name = Some(desc);
                }
            }
        }
        if db_cfg.username.is_some() && db_cfg.password.is_none() && matches!(db_cfg.backend, DbBackend::Oracle | DbBackend::OracleThin) {
            db_cfg.password = Some(prompt_secret("Database password")?);
        }
        if db_cfg.username.is_some() || matches!(db_cfg.backend, DbBackend::Mock | DbBackend::Sqlite) {
            let drv = create_driver(db_cfg).map_err(|e| FormsError::Database(e.to_string()))?;
            let rt = tokio::runtime::Handle::current();
            tokio::task::block_in_place(|| rt.block_on(drv.test_connection()))
                .map_err(|e| FormsError::Database(e.to_string()))?;
            initial_driver = Some(drv);
        }
    }

    let alert_answers = Arc::new(Mutex::new(VecDeque::new()));
    let printed_alerts = Arc::new(Mutex::new(Vec::new()));

    let (libs, missing) = resolve_libraries(&module, &search_dirs, &aliases, &temp_cache);
    if !missing.is_empty() {
        println!("[WARN] missing libraries: {}", missing.join(", "));
    }

    let mut root = FormSession::new(module);
    for lib in &libs {
        root.attach_library(lib);
    }
    for p in &cfg.params {
        if let Some((k, v)) = p.split_once('=') {
            root.global_variables.insert(
                format!("PARAMETER.{}", k.trim().to_ascii_uppercase()),
                oracle_forms_runtime::OracleValue::varchar2(v.trim().to_string()),
            );
        }
    }
    if let Some(drv) = initial_driver {
        root.set_database_driver(drv.into());
    }
    let wire_ctx = WireCtx {
        allow_writes: cfg.allow_writes,
        base_db: base_db_cfg.clone(),
        alert_answers: Arc::clone(&alert_answers),
        printed_alerts: Arc::clone(&printed_alerts),
        search_dirs: search_dirs.clone(),
        aliases: aliases.clone(),
        cache: temp_cache.clone(),
        trace: cfg.trace,
    };
    wire_session(&mut root, &wire_ctx);

    println!("[START] {}", root.module.key.name);
    let mut trace_cursor = 0usize;
    if let Err(e) = root.start() {
        flush_session_output(&mut root, cfg.trace, &mut trace_cursor, &printed_alerts);
        return Err(FormsError::InvalidFormat(format!("Startup failed: {}", e)));
    }
    flush_session_output(&mut root, cfg.trace, &mut trace_cursor, &printed_alerts);

    let mut stack: Vec<(FormSession, usize)> = vec![(root, trace_cursor)];

    for raw_step in &cfg.steps {
        let Some((cur, cur_trace)) = stack.last_mut() else { break };
        if let Some(rest) = raw_step.strip_prefix("alert:") {
            let n: i64 = rest.trim().parse().unwrap_or(1);
            let code = match n {
                2 => oracle_forms_runtime::builtins::ALERT_BUTTON2,
                3 => oracle_forms_runtime::builtins::ALERT_BUTTON3,
                _ => oracle_forms_runtime::builtins::ALERT_BUTTON1,
            };
            if let Ok(mut q) = alert_answers.lock() {
                q.push_back(code);
            }
            continue;
        }
        if let Some(rest) = raw_step.strip_prefix("set:") {
            let Some((item, val)) = rest.split_once('=') else {
                return Err(FormsError::InvalidFormat(format!("Invalid set step: {}", raw_step)));
            };
            let resolved_val = if val == "@prompt" {
                prompt_secret(&format!("Value for {}", item))?
            } else {
                val.to_string()
            };
            println!("[STEP] set {} = {}", item, if val == "@prompt" { "***" } else { &resolved_val });
            cur.set_item_value(item.trim(), serde_json::Value::String(resolved_val))
                .map_err(|e| FormsError::InvalidFormat(e.to_string()))?;
        } else if let Some(item) = raw_step.strip_prefix("press:") {
            println!("[STEP] press {}", item);
            match cur.press_button(item.trim()) {
                TriggerResult::Success => {}
                TriggerResult::Failure(msg) | TriggerResult::UnhandledException(msg) => {
                    flush_session_output(cur, cfg.trace, cur_trace, &printed_alerts);
                    return Err(FormsError::InvalidFormat(format!("Trigger failed on {}: {}", item, msg)));
                }
            }
        } else if let Some(rest) = raw_step.strip_prefix("select:") {
            let Some((block, row_str)) = rest.split_once('=') else {
                return Err(FormsError::InvalidFormat(format!("Invalid select step: {}", raw_step)));
            };
            let row: usize = row_str.trim().parse().unwrap_or(1);
            println!("[STEP] select {} record {}", block, row);
            cur.go_block(block.trim()).map_err(|e| FormsError::InvalidFormat(e.to_string()))?;
            cur.go_record(row).map_err(|e| FormsError::InvalidFormat(e.to_string()))?;
        } else if let Some(key) = raw_step.strip_prefix("key:") {
            println!("[STEP] key {}", key);
            cur.do_key(key.trim()).map_err(|e| FormsError::InvalidFormat(e.to_string()))?;
        } else if raw_step == "tick" || raw_step.starts_with("tick:") {
            let ms: i64 = raw_step.strip_prefix("tick:").and_then(|v| v.trim().parse().ok()).unwrap_or(10_000);
            println!("[STEP] tick {}ms", ms);
            let fired = cur.fire_due_timers(ms);
            for t in fired {
                println!("[TIMER] {}", t);
            }
        } else {
            return Err(FormsError::InvalidFormat(format!("Unknown step: {}", raw_step)));
        }

        flush_session_output(cur, cfg.trace, cur_trace, &printed_alerts);

        // Process any queued navigation (OPEN_FORM / NEW_FORM / EXIT_FORM / GO_FORM).
        while let Some(nav_req) = stack.last_mut().and_then(|(s, _)| if s.nav_queue.is_empty() { None } else { Some(s.nav_queue.remove(0)) }) {
            match nav_req {
                NavRequest::New(spec) => {
                    println!("[NAV] NEW_FORM {}", spec.form);
                    let next_mod = resolve_form_file(&spec.form, &search_dirs, &temp_cache)
                        .map_err(FormsError::InvalidFormat)?;
                    let (next_libs, _) = resolve_libraries(&next_mod, &search_dirs, &aliases, &temp_cache);
                    let mut next = FormSession::new(next_mod);
                    for lib in &next_libs {
                        next.attach_library(lib);
                    }
                    if let Some((prev, _)) = stack.pop() {
                        next.global_variables = prev.global_variables;
                        next.database_driver = prev.database_driver;
                        next.db_username = prev.db_username;
                        next.db_connect_string = prev.db_connect_string;
                    }
                    for (k, v) in spec.params {
                        next.global_variables.insert(
                            format!("PARAMETER.{}", k.trim().to_ascii_uppercase()),
                            oracle_forms_runtime::OracleValue::varchar2(v),
                        );
                    }
                    wire_session(&mut next, &wire_ctx);
                    let mut next_trace = 0usize;
                    if let Err(e) = next.start() {
                        flush_session_output(&mut next, cfg.trace, &mut next_trace, &printed_alerts);
                        return Err(FormsError::InvalidFormat(format!("NEW_FORM {} failed: {}", spec.form, e)));
                    }
                    flush_session_output(&mut next, cfg.trace, &mut next_trace, &printed_alerts);
                    stack.push((next, next_trace));
                }
                NavRequest::CloseForm(name) => {
                    if let Some((closed, _)) = stack.pop() {
                        println!("[NAV] EXIT_FORM {} ({})", closed.module.key.name, name);
                        if let Some((parent, _)) = stack.last_mut() {
                            parent.global_variables = closed.global_variables;
                        }
                    }
                }
                NavRequest::Open(spec) => {
                    println!("[NAV] OPEN_FORM {}", spec.form);
                    let next_mod = resolve_form_file(&spec.form, &search_dirs, &temp_cache)
                        .map_err(FormsError::InvalidFormat)?;
                    let (next_libs, _) = resolve_libraries(&next_mod, &search_dirs, &aliases, &temp_cache);
                    let mut next = FormSession::new(next_mod);
                    for lib in &next_libs {
                        next.attach_library(lib);
                    }
                    if let Some((parent, _)) = stack.last() {
                        next.global_variables = parent.global_variables.clone();
                        next.database_driver = parent.database_driver.clone();
                        next.db_username = parent.db_username.clone();
                        next.db_connect_string = parent.db_connect_string.clone();
                    }
                    for (k, v) in spec.params {
                        next.global_variables.insert(
                            format!("PARAMETER.{}", k.trim().to_ascii_uppercase()),
                            oracle_forms_runtime::OracleValue::varchar2(v),
                        );
                    }
                    wire_session(&mut next, &wire_ctx);
                    let mut next_trace = 0usize;
                    if let Err(e) = next.start() {
                        flush_session_output(&mut next, cfg.trace, &mut next_trace, &printed_alerts);
                        return Err(FormsError::InvalidFormat(format!("OPEN_FORM {} failed: {}", spec.form, e)));
                    }
                    flush_session_output(&mut next, cfg.trace, &mut next_trace, &printed_alerts);
                    stack.push((next, next_trace));
                }
                NavRequest::GoForm(name) => {
                    println!("[NAV] GO_FORM {}", name);
                }
            }
        }
    }

    if let Some((active, _)) = stack.last() {
        println!(
            "[DONE] active_form={} active_block={:?} active_item={:?}",
            active.module.key.name,
            active.active_block(),
            active.system.cursor_item
        );
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn play_runs_synthetic_form_and_steps() {
        let dir = std::env::temp_dir().join(format!("ofw_play_test_{}", std::process::id()));
        let _ = fs::create_dir_all(&dir);
        let xml_path = dir.join("demo_fmb.xml");
        let xml = r#"<?xml version="1.0" encoding="UTF-8"?>
<Module version="122140000" xmlns="http://xmlns.oracle.com/Forms">
  <FormModule Name="DEMO">
    <Block Name="BLK">
      <Item Name="FLD" ItemType="Text Item"/>
      <Item Name="BTN" ItemType="Push Button">
        <Trigger Name="WHEN-BUTTON-PRESSED" TriggerText="MESSAGE('hello ' || :BLK.FLD);"/>
      </Item>
    </Block>
  </FormModule>
</Module>"#;
        fs::write(&xml_path, xml).unwrap();
        let cfg = PlayConfig {
            file: xml_path,
            lib_dirs: vec![],
            aliases: vec![],
            params: vec!["MODE=TEST".to_string()],
            backend: "none".to_string(),
            host: None,
            port: None,
            service: None,
            user: None,
            allow_writes: false,
            steps: vec![
                "set:BLK.FLD=world".to_string(),
                "press:BLK.BTN".to_string(),
            ],
            trace: true,
        };
        let res = run_play(cfg);
        let _ = fs::remove_dir_all(&dir);
        assert!(res.is_ok(), "play failed: {:?}", res);
    }
}
