//! Oracle Forms built-in subprograms.
//!
//! Semantics follow Forms: a built-in that fails (e.g. `GO_ITEM` to a missing item) does
//! **not** raise an exception. It shows a message, sets `FORM_FAILURE` to TRUE, and the
//! trigger continues. Code checks `FORM_SUCCESS` / `FORM_FAILURE` or raises
//! `FORM_TRIGGER_FAILURE` itself.
//!
//! Built-ins this runtime cannot provide (OS access, OLE, file I/O, reports, multi-form
//! navigation) are reported as unsupported instead of silently doing nothing.
//!
//! Purpose: Module implementation (builtins.rs).
//! Key Input Dependencies: None (std/crate-internal only)
//! Index: BuiltinResult, out_arg_start, is_forms_constant, arg_text, dispatch (parameter lists, record groups, timers and LOVs dispatch to param_lists, record_groups, timers, lov)

use crate::interpreter::{InteractionRequest, InteractionResponse};
use crate::session::FormSession;
use crate::value::OracleValue;

pub const ALERT_BUTTON1: i64 = 81;
pub const ALERT_BUTTON2: i64 = 82;
pub const ALERT_BUTTON3: i64 = 83;

/// Application-wide value the host carries between forms with `:GLOBAL` (no form variable can have this name).
const CURSOR_STYLE_VAR: &str = "$APP.CURSOR_STYLE";

pub const PROPERTY_TRUE: i64 = 4;
pub const PROPERTY_FALSE: i64 = 5;

/// Named Forms constants that appear as bare identifiers in built-in calls
/// (`SET_ITEM_PROPERTY('B.I', ENABLED, PROPERTY_FALSE)`). They evaluate to their own name.
pub const FORMS_CONSTANTS: &[&str] = &[
    "ENABLED", "VISIBLE", "DISPLAYED", "NAVIGABLE", "UPDATEABLE", "UPDATE_ALLOWED", "INSERT_ALLOWED",
    "QUERYABLE", "QUERY_ALLOWED", "DELETE_ALLOWED", "REQUIRED", "LABEL", "PROMPT_TEXT", "HINT_TEXT",
    "TOOLTIP_TEXT", "BACKGROUND_COLOR", "FOREGROUND_COLOR", "VISUAL_ATTRIBUTE", "FONT_NAME", "FONT_SIZE",
    "FONT_WEIGHT", "WIDTH", "HEIGHT", "X_POS", "Y_POS", "POSITION", "ITEM_TYPE", "DATATYPE", "MAX_LENGTH",
    "FORMAT_MASK", "DEFAULT_WHERE", "ORDER_BY", "CURRENT_RECORD", "QUERY_DATA_SOURCE_NAME",
    "DML_DATA_TARGET_NAME", "WINDOW_STATE", "TITLE", "MAXIMIZE", "MINIMIZE", "NORMAL", "TOPMOST_TAB_PAGE",
    "LOV_NAME", "VALIDATE_FROM_LIST", "AUTO_SKIP", "CONCEAL_DATA", "CASE_RESTRICTION",
    "NO_VALIDATE", "DO_COMMIT", "NO_COMMIT", "FULL_ROLLBACK", "ASK_COMMIT", "NO_SCREEN",
    "PRIMARY_KEY", "LOCKING_MODE", "ITEM_IS_VALID", "STATUS", "RECORD_STATUS", "CURRENT_FORM", "CURRENT_FORM_NAME",
    "USERNAME", "PASSWORD", "CONNECT_STRING", "OPERATING_SYSTEM", "USER_INTERFACE", "CALLING_FORM",
    "NO_ACKNOWLEDGE", "ACKNOWLEDGE", "QUERY_ONLY", "NO_QUERY_ONLY", "ACTIVATE", "NO_ACTIVATE", "SESSION",
    "NEW_STATUS", "INSERT_STATUS", "QUERY_STATUS", "CHANGED_STATUS", "CHECKED", "ICON_NAME",
    "NO_SESSION", "TO_SAVEPOINT", "NO_ROLLBACK", "FORM_NAME", "FIRST_BLOCK", "LAST_BLOCK", "CURRENT_BLOCK", "CHAR_COLUMN", "NUMBER_COLUMN", "DATE_COLUMN", "LONG_COLUMN",
    "END_OF_GROUP", "ALL_ROWS", "NO_CHANGE", "REPEAT", "NO_REPEAT", "RESTRICT", "NO_RESTRICT", "TIMER_NAME", "GROUP_NAME",
    "AUTO_REFRESH", "FILTER_BEFORE_DISPLAY", "TEXT_PARAMETER", "DATA_PARAMETER", "ALERT_MESSAGE_TEXT",
    "BUTTON1", "BUTTON2", "BUTTON3", "ALL_RECORDS", "FIRST_RECORD", "NEXT_RECORD", "LAST_RECORD",
    "HIDE", "NO_HIDE", "DO_REPLACE", "NO_REPLACE", "FORMS_BUILTIN", "FORMS_MDI_WINDOW", "PROPERTY_ON", "PROPERTY_OFF",
    "CURSOR_STYLE", "SHARE_LIBRARY_DATA", "NO_SHARE_LIBRARY_DATA", "NEXT_NAVIGATION_ITEM", "PREVIOUS_NAVIGATION_ITEM",
    "ITEM_CANVAS", "BLOCK_NAME", "WINDOW_SIZE", "HIDE_ON_EXIT", "WINDOW_NAME", "VIEW_SIZE", "DISPLAY_POSITION", "VIEWPORT_X_POS", "VIEWPORT_Y_POS", "NAVIGATION_STYLE",
];

/// `WEB.SHOW_DOCUMENT(url [, target])`: asks the browser to open a document. Only `http`,
/// `https` and workbench-relative (`/...`) URLs are allowed.
fn show_document(name: &str, args: &[OracleValue], session: &mut FormSession) -> Option<BuiltinResult> {
    if name != "WEB.SHOW_DOCUMENT" {
        return None;
    }
    let url = arg_text(args, 0).unwrap_or_default();
    let lower = url.trim().to_ascii_lowercase();
    if !(lower.starts_with("http://") || lower.starts_with("https://") || (lower.starts_with('/') && !lower.starts_with("//"))) {
        return Some(BuiltinResult::Failure(format!("WEB.SHOW_DOCUMENT: '{url}' is not an http, https or workbench URL")));
    }
    let target = arg_text(args, 1).filter(|t| !t.trim().is_empty()).unwrap_or_else(|| "_blank".to_string());
    session.actions.push(serde_json::json!({ "kind": "openUrl", "url": url.trim(), "target": target }));
    Some(BuiltinResult::Void)
}

/// Built-ins whose trailing arguments are OUT parameters: the index of the first OUT
/// argument. The interpreter evaluates only the IN arguments, runs the built-in, and then
/// assigns `RuntimeObjects::pending_out` to the OUT argument targets.
pub fn out_arg_start(name_upper: &str) -> Option<usize> {
    match name_upper {
        "GET_PARAMETER_ATTR" => Some(2),
        "TEXT_IO.GET_LINE" | "CLIENT_TEXT_IO.GET_LINE" => Some(1),
        _ => None,
    }
}

pub fn is_forms_constant(name: &str) -> bool {
    FORMS_CONSTANTS.iter().any(|c| c.eq_ignore_ascii_case(name))
}

#[derive(Debug, Clone, PartialEq)]
pub enum BuiltinResult {
    /// Function result.
    Value(OracleValue),
    /// Procedure completed.
    Void,
    /// Built-in failed: message shown, `FORM_FAILURE` set, execution continues.
    Failure(String),
    /// Built-in exists in Forms but this runtime cannot run it.
    Unsupported(String),
    /// The built-in raises a PL/SQL exception (for example `NO_DATA_FOUND` at end of file).
    Raise { name: String, code: i64, message: String },
}

/// Built-ins that exist in Forms but are deliberately not provided by this runtime.
const UNSUPPORTED: &[(&str, &str)] = &[
    ("RUN_PRODUCT", "launches Oracle Reports/Graphics"),
    ("RUN_REPORT_OBJECT", "runs an Oracle Report"),
    ("EXEC_SQL", "dynamic SQL via EXEC_SQL is not supported"),
];

fn redact_identified_by(sql: &str) -> String {
    let re = regex::Regex::new(r#"(?i)\bIDENTIFIED\s+BY\s+(?:"[^"]*"|'[^']*'|[^\s;,)]+)"#)
        .expect("valid redaction regex");
    re.replace_all(sql, "IDENTIFIED BY ***").into_owned()
}
const UNSUPPORTED_PREFIXES: &[(&str, &str)] = &[
    ("OLE2.", "OLE automation"),
    ("CLIENT_TEXT_IO.", "client file I/O"),
    ("WEBUTIL", "WebUtil client integration"),
    ("CLIENT_", "WebUtil client integration"),
    ("D2KWUTIL", "Windows utilities"),
    ("DDE.", "Windows DDE"),
];

fn arg_text(args: &[OracleValue], idx: usize) -> Option<String> {
    args.get(idx).and_then(|v| v.as_text())
}

/// Returns `Some(result)` if `name` is a Forms built-in, `None` otherwise (so the caller
/// can try user program units, standard SQL functions, or the database).
pub fn dispatch(name: &str, args: &[OracleValue], session: &mut FormSession) -> Option<BuiltinResult> {
    let name_upper = name.to_ascii_uppercase();

    if let Some(res) = crate::webutil::dispatch(&name_upper, args, session) {
        return Some(res);
    }

    if let Some((_, why)) = UNSUPPORTED.iter().find(|(n, _)| *n == name_upper) {
        return Some(BuiltinResult::Unsupported(format!("{} ({})", name_upper, why)));
    }
    if let Some((_, why)) = UNSUPPORTED_PREFIXES.iter().find(|(p, _)| name_upper.starts_with(p)) {
        return Some(BuiltinResult::Unsupported(format!("{} ({})", name_upper, why)));
    }

    let nav = |r: Result<(), crate::session::RuntimeError>| match r {
        Ok(()) => BuiltinResult::Void,
        Err(e) => BuiltinResult::Failure(e.to_string()),
    };

    let result = match name_upper.as_str() {
        // Navigation
        "GO_ITEM" => match arg_text(args, 0) {
            Some(item) => nav(session.go_item(&item)),
            None => BuiltinResult::Failure("GO_ITEM requires an item name".into()),
        },
        "GO_BLOCK" => match arg_text(args, 0) {
            Some(block) => nav(session.go_block(&block)),
            None => BuiltinResult::Failure("GO_BLOCK requires a block name".into()),
        },
        "GO_RECORD" => match args.first().and_then(|v| v.as_i64()) {
            Some(n) if n >= 1 => nav(session.go_record(n as usize)),
            _ => BuiltinResult::Failure("GO_RECORD requires a record number >= 1".into()),
        },
        "NEXT_ITEM" => nav(session.next_item()),
        "PREVIOUS_ITEM" => nav(session.previous_item()),
        "NEXT_BLOCK" | "PREVIOUS_BLOCK" => {
            let blocks: Vec<String> = session.module.blocks.iter().map(|b| b.name.clone()).collect();
            let cur = session.active_block().map(str::to_string);
            let target = cur.and_then(|c| {
                let idx = blocks.iter().position(|b| b.eq_ignore_ascii_case(&c))?;
                if name_upper == "NEXT_BLOCK" {
                    blocks.get(idx + 1).cloned()
                } else if idx > 0 {
                    blocks.get(idx - 1).cloned()
                } else {
                    None
                }
            });
            match target {
                Some(b) => nav(session.go_block(&b)),
                None => BuiltinResult::Failure(format!("{}: no target block", name_upper)),
            }
        }
        "NEXT_RECORD" => nav(session.next_record()),
        "PREVIOUS_RECORD" => nav(session.previous_record()),
        "FIRST_RECORD" => nav(session.first_record()),
        "LAST_RECORD" => nav(session.last_record()),

        // Query & record lifecycle
        "EXECUTE_QUERY" => match session.active_block().map(str::to_string) {
            Some(block) => nav(session.execute_query_on_block(&block)),
            None => BuiltinResult::Failure("EXECUTE_QUERY: no current block".into()),
        },
        "ENTER_QUERY" => {
            session.system.set_var("MODE", "ENTER-QUERY");
            BuiltinResult::Void
        }
        "CREATE_RECORD" => nav(session.create_record()),
        "DELETE_RECORD" => nav(session.delete_record()),
        "CLEAR_RECORD" => nav(session.clear_record()),
        "CLEAR_BLOCK" => {
            if let Some(block) = session.active_block().map(str::to_string) {
                session.clear_block(&block);
            }
            BuiltinResult::Void
        }
        "CLEAR_FORM" => {
            session.clear_form();
            BuiltinResult::Void
        }
        "COMMIT_FORM" => nav(session.commit()),
        "POST" => nav(session.post()),
        "DO_KEY" => match arg_text(args, 0) {
            Some(key) => nav(session.do_key(&key)),
            None => BuiltinResult::Failure("DO_KEY requires a built-in name".into()),
        },
        // Runs a user-named (or any) trigger in the current item's scope.
        "EXECUTE_TRIGGER" => match arg_text(args, 0).filter(|t| !t.trim().is_empty()) {
            Some(name) => {
                let name = name.trim().to_ascii_uppercase();
                if !session.module.triggers.iter().any(|t| t.name.eq_ignore_ascii_case(&name)) {
                    BuiltinResult::Failure(format!("FRM-41028: Unknown trigger {name}."))
                } else {
                    let (block, item) = session
                        .system
                        .cursor_item
                        .as_deref()
                        .and_then(|ci| ci.split_once('.'))
                        .map(|(b, i)| (Some(b.to_string()), Some(i.to_string())))
                        .unwrap_or((None, None));
                    match session.dispatch_event(&name, item.as_deref(), block.as_deref()) {
                        crate::trigger::TriggerResult::Success => BuiltinResult::Void,
                        crate::trigger::TriggerResult::Failure(m) | crate::trigger::TriggerResult::UnhandledException(m) => BuiltinResult::Failure(m),
                    }
                }
            }
            None => BuiltinResult::Failure("EXECUTE_TRIGGER requires a trigger name".into()),
        },
        "SYNCHRONIZE" | "VALIDATE" | "DISPLAY_ERROR" => BuiltinResult::Void,
        "BELL" | "PAUSE" | "REDISPLAY" => BuiltinResult::Void,
        "CHECK_PACKAGE_FAILURE" => {
            if session.last_builtin_failed {
                BuiltinResult::Raise {
                    name: "FORM_TRIGGER_FAILURE".to_string(),
                    code: -100501,
                    message: "FORM_TRIGGER_FAILURE".to_string(),
                }
            } else {
                BuiltinResult::Void
            }
        }

        // Status
        "FORM_SUCCESS" => BuiltinResult::Value(OracleValue::boolean(!session.last_builtin_failed)),
        "FORM_FAILURE" => BuiltinResult::Value(OracleValue::boolean(session.last_builtin_failed)),
        "FORM_FATAL" => BuiltinResult::Value(OracleValue::boolean(false)),
        "ERROR_TEXT" | "DBMS_ERROR_TEXT" => BuiltinResult::Value(OracleValue::varchar2(session.last_error_text.clone().unwrap_or_default())),
        "ERROR_CODE" | "DBMS_ERROR_CODE" => BuiltinResult::Value(OracleValue::number(if session.last_builtin_failed { 1.0 } else { 0.0 })),
        "ERROR_TYPE" => BuiltinResult::Value(OracleValue::varchar2(if session.last_builtin_failed { "FRM" } else { "" })),
        // Workbench messages carry no FRM number; 0 is what Forms reports when there is none.
        "MESSAGE_CODE" => BuiltinResult::Value(OracleValue::int(0)),
        "MESSAGE_TYPE" => BuiltinResult::Value(OracleValue::varchar2(if session.messages.is_empty() { "" } else { "FRM" })),
        "MESSAGE_TEXT" => BuiltinResult::Value(OracleValue::varchar2(session.messages.last().cloned().unwrap_or_default())),

        // Messages & alerts
        "MESSAGE" => {
            let msg = arg_text(args, 0).unwrap_or_default();
            session.messages.push(msg.clone());
            session.trace_log.push(format!("MESSAGE: {}", msg));
            BuiltinResult::Void
        }
        "SHOW_ALERT" => {
            let alert_name = arg_text(args, 0).unwrap_or_default().to_ascii_uppercase();
            let def = session.alerts.get(&alert_name).cloned();
            let Some(def) = def else {
                return Some(BuiltinResult::Failure(format!("FRM-41039: Alert {} not found", alert_name)));
            };
            let request = InteractionRequest::ShowAlert {
                alert_name: alert_name.clone(),
                message: def.message.clone(),
                button1: def.button1.clone(),
                button2: def.button2.clone(),
                button3: def.button3.clone(),
                default_button: def.default_button,
            };
            let button = match session.interaction_handler.as_mut() {
                Some(handler) => match handler(&request) {
                    InteractionResponse::AlertButton(code) => code,
                    InteractionResponse::Acknowledge | InteractionResponse::LovSelection(_) => ALERT_BUTTON1 + def.default_button.saturating_sub(1) as i64,
                },
                None => {
                    // No user attached (batch run, tests): answer with the default button
                    // and record that this happened.
                    let code = ALERT_BUTTON1 + def.default_button.saturating_sub(1) as i64;
                    session.trace_log.push(format!("ALERT_AUTO_ANSWERED: {} -> button {}", alert_name, def.default_button));
                    code
                }
            };
            BuiltinResult::Value(OracleValue::int(button))
        }
        "SET_ALERT_PROPERTY" => {
            let alert = arg_text(args, 0).unwrap_or_default().to_ascii_uppercase();
            let prop = arg_text(args, 1).unwrap_or_default().to_ascii_uppercase();
            let value = arg_text(args, 2).unwrap_or_default();
            match session.alerts.get_mut(&alert) {
                Some(a) if prop == "ALERT_MESSAGE_TEXT" => {
                    a.message = value;
                    BuiltinResult::Void
                }
                Some(_) => BuiltinResult::Void,
                None => BuiltinResult::Failure(format!("FRM-41039: Alert {} not found", alert)),
            }
        }
        "SET_ALERT_BUTTON_PROPERTY" => {
            let alert = arg_text(args, 0).unwrap_or_default().to_ascii_uppercase();
            let button = arg_text(args, 1).unwrap_or_default().trim().to_ascii_uppercase();
            let is_label = arg_text(args, 2).is_some_and(|p| p.trim().eq_ignore_ascii_case("LABEL"));
            let label = arg_text(args, 3).unwrap_or_default();
            let Some(a) = session.alerts.get_mut(&alert) else {
                return Some(BuiltinResult::Failure(format!("FRM-41039: Alert {} not found", alert)));
            };
            if is_label {
                match button.as_str() {
                    "81" | "ALERT_BUTTON1" => a.button1 = label,
                    "82" | "ALERT_BUTTON2" => a.button2 = Some(label),
                    "83" | "ALERT_BUTTON3" => a.button3 = Some(label),
                    _ => {}
                }
            }
            BuiltinResult::Void
        }

        // Dynamic access
        "NAME_IN" => match arg_text(args, 0) {
            Some(var) => BuiltinResult::Value(session.get_bind_value(&var)),
            None => BuiltinResult::Value(OracleValue::Null),
        },
        "COPY" => {
            if let (Some(val), Some(target)) = (args.first(), arg_text(args, 1)) {
                session.set_bind_value(&target, val.clone());
            }
            BuiltinResult::Void
        }
        "DEFAULT_VALUE" => {
            if let (Some(val), Some(target)) = (args.first(), arg_text(args, 1)) {
                if session.get_bind_value(&target).is_null() {
                    session.set_bind_value(&target, val.clone());
                }
            }
            BuiltinResult::Void
        }
        "ERASE" => {
            if let Some(var) = arg_text(args, 0) {
                session.erase_global(&var);
            }
            BuiltinResult::Void
        }

        // Properties
        "SET_ITEM_PROPERTY" | "SET_ITEM_INSTANCE_PROPERTY" => {
            match (arg_text(args, 0), arg_text(args, 1)) {
                (Some(item), Some(prop)) => {
                    let prop_up = prop.trim().to_ascii_uppercase();
                    if prop_up == "POSITION" {
                        if let Some(x) = args.get(2).cloned() {
                            session.set_item_property(&item, "X_POS", x);
                        }
                        if let Some(y) = args.get(3).cloned() {
                            session.set_item_property(&item, "Y_POS", y);
                        }
                    } else {
                        let norm_prop = if prop_up == "VISIBLE" { "DISPLAYED" } else { prop_up.as_str() };
                        let value = args.get(2).cloned().unwrap_or(OracleValue::Null);
                        session.set_item_property(&item, norm_prop, value);
                    }
                    BuiltinResult::Void
                }
                _ => BuiltinResult::Failure(format!("{} requires item, property and value", name_upper)),
            }
        }
        "GET_ITEM_PROPERTY" => match (arg_text(args, 0), arg_text(args, 1)) {
            (Some(item), Some(prop)) => {
                let up = prop.trim().to_ascii_uppercase();
                // Set under one name, read under either.
                let key = if up == "VISIBLE" { "DISPLAYED" } else { up.as_str() };
                let set = session.get_item_property(&item, key);
                BuiltinResult::Value(match (key, set.as_text().as_deref()) {
                    (_, None) => crate::windows::item_property(session, &item, key),
                    ("ENABLED" | "DISPLAYED" | "NAVIGABLE" | "UPDATEABLE" | "UPDATE_ALLOWED" | "INSERT_ALLOWED" | "REQUIRED" | "QUERYABLE", Some("4")) => OracleValue::varchar2("TRUE"),
                    ("ENABLED" | "DISPLAYED" | "NAVIGABLE" | "UPDATEABLE" | "UPDATE_ALLOWED" | "INSERT_ALLOWED" | "REQUIRED" | "QUERYABLE", Some("5")) => OracleValue::varchar2("FALSE"),
                    _ => set,
                })
            }
            _ => BuiltinResult::Value(OracleValue::Null),
        },
        "SET_BLOCK_PROPERTY" => match (arg_text(args, 0), arg_text(args, 1)) {
            (Some(block), Some(prop)) => {
                let value = args.get(2).cloned().unwrap_or(OracleValue::Null);
                session.set_block_property(&block, &prop, value);
                BuiltinResult::Void
            }
            _ => BuiltinResult::Failure("SET_BLOCK_PROPERTY requires block, property and value".into()),
        },
        "GET_BLOCK_PROPERTY" => match (arg_text(args, 0), arg_text(args, 1)) {
            (Some(block), Some(prop)) => BuiltinResult::Value(session.get_block_property(&block, &prop)),
            _ => BuiltinResult::Value(OracleValue::Null),
        },
        "GET_APPLICATION_PROPERTY" => {
            let prop = arg_text(args, 0).unwrap_or_default().to_ascii_uppercase();
            BuiltinResult::Value(match prop.as_str() {
                "USERNAME" => OracleValue::varchar2(session.db_username.clone().unwrap_or_default()),
                "CONNECT_STRING" | "DATASOURCE" => {
                    OracleValue::varchar2(session.db_connect_string.clone().unwrap_or_default())
                }
                "CURRENT_FORM" | "CURRENT_FORM_NAME" => OracleValue::varchar2(session.module.key.name.clone()),
                "OPERATING_SYSTEM" => OracleValue::varchar2(std::env::consts::OS.to_ascii_uppercase()),
                "USER_INTERFACE" => OracleValue::varchar2("WEB"),
                "CALLING_FORM" => session.calling_form.clone().map(OracleValue::varchar2).unwrap_or(OracleValue::Null),
                "CURSOR_STYLE" => session
                    .global_variables
                    .get(CURSOR_STYLE_VAR)
                    .cloned()
                    .unwrap_or_else(|| OracleValue::varchar2("DEFAULT")),
                "TIMER_NAME" => session.objects.expired_timer.clone().map(OracleValue::varchar2).unwrap_or(OracleValue::Null),
                _ => OracleValue::Null,
            })
        }
        "LOGON" => {
            let raw_user = arg_text(args, 0).unwrap_or_default();
            let raw_pass = arg_text(args, 1).unwrap_or_default();
            let (password, pass_conn) = match raw_pass.split_once('@') {
                Some((p, c)) => (p.trim().to_string(), Some(c.trim().to_string()).filter(|s| !s.is_empty())),
                None => (raw_pass, None),
            };
            let (username, user_conn) = match raw_user.split_once('@') {
                Some((u, c)) => (u.trim().to_string(), Some(c.trim().to_string()).filter(|s| !s.is_empty())),
                None => (raw_user.trim().to_string(), None),
            };
            if username.is_empty() && password.is_empty() && !session.in_on_logon {
                let has_on_logon = session.module.triggers.iter().any(|t| {
                    t.name.eq_ignore_ascii_case("ON-LOGON")
                        && t.block_name.is_none()
                        && t.item_name.is_none()
                });
                if has_on_logon {
                    session.in_on_logon = true;
                    let res = session.dispatch_event("ON-LOGON", None, None);
                    session.in_on_logon = false;
                    return Some(match res {
                        crate::trigger::TriggerResult::Failure(m)
                        | crate::trigger::TriggerResult::UnhandledException(m) => {
                            BuiltinResult::Failure(format!("ON-LOGON: {m}"))
                        }
                        _ => BuiltinResult::Void,
                    });
                }
            }
            if username.is_empty() {
                BuiltinResult::Failure("LOGON requires a username".into())
            } else {
                let connect_string = pass_conn.or(user_conn);
                let trace_target = match &connect_string {
                    Some(c) => format!("LOGON: {}@{}", username.to_ascii_uppercase(), c),
                    None => format!("LOGON: {}", username.to_ascii_uppercase()),
                };
                session.trace_log.push(trace_target);
                if let Some(mut handler) = session.logon_handler.take() {
                    let res = handler(&username, &password, connect_string.as_deref());
                    session.logon_handler = Some(handler);
                    match res {
                        Ok(maybe_driver) => {
                            if let Some(drv) = maybe_driver {
                                session.database_driver = Some(drv);
                            }
                            session.db_username = Some(username.to_ascii_uppercase());
                            session.db_connect_string = connect_string;
                            BuiltinResult::Void
                        }
                        Err(e) => BuiltinResult::Failure(format!("LOGON: {e}")),
                    }
                } else if session.database_driver.is_some() {
                    session.db_username = Some(username.to_ascii_uppercase());
                    session.db_connect_string = connect_string;
                    BuiltinResult::Void
                } else {
                    BuiltinResult::Failure("LOGON: no database connection or logon handler configured".into())
                }
            }
        }
        "LOGOUT" => {
            session.trace_log.push("LOGOUT".to_string());
            session.db_username = None;
            session.db_connect_string = None;
            session.database_driver = None;
            session.posted_uncommitted = false;
            BuiltinResult::Void
        }
        "FORMS_DDL" => {
            let sql = arg_text(args, 0).unwrap_or_default();
            let trimmed = sql.trim();
            if trimmed.is_empty() {
                BuiltinResult::Failure("FORMS_DDL requires a non-empty SQL statement".into())
            } else if session.read_only {
                BuiltinResult::Failure("FORMS_DDL blocked: this preview session is read-only".into())
            } else {
                let redacted = redact_identified_by(trimmed);
                session.trace_log.push(format!("FORMS_DDL: {redacted}"));
                match session.database_driver.clone() {
                    Some(driver) => match crate::session::block_on_future(
                        driver.execute(&oracle_forms_db::BoundSql::new(trimmed)),
                    ) {
                        Ok(_) => BuiltinResult::Void,
                        Err(e) => BuiltinResult::Failure(format!(
                            "FORMS_DDL failed: {}",
                            redact_identified_by(&e.to_string())
                        )),
                    },
                    None => BuiltinResult::Failure("FORMS_DDL: no database connection configured".into()),
                }
            }
        }
        // Visual-only properties: accepted so form logic continues; recorded in the trace.
        "SET_TAB_PAGE_PROPERTY" | "SET_RADIO_BUTTON_PROPERTY" | "SET_FORM_PROPERTY" | "SET_APPLICATION_PROPERTY" => {
            if name_upper == "SET_APPLICATION_PROPERTY" && arg_text(args, 0).is_some_and(|p| p.trim().eq_ignore_ascii_case("CURSOR_STYLE")) {
                // Forms read it back to save and restore the pointer, so it must keep its value.
                let style = arg_text(args, 1).unwrap_or_default().to_ascii_uppercase();
                session.global_variables.insert(CURSOR_STYLE_VAR.into(), OracleValue::varchar2(style));
                return Some(BuiltinResult::Void);
            }
            session.trace_log.push(format!("UI_PROPERTY_NOT_RENDERED: {}", name_upper));
            BuiltinResult::Void
        }

        // Object lookup: ids are represented by the object name.
        "FIND_ALERT" => {
            let found = arg_text(args, 0)
                .and_then(|name| session.alerts.keys().find(|k| k.eq_ignore_ascii_case(&name)).cloned());
            BuiltinResult::Value(found.map(OracleValue::varchar2).unwrap_or(OracleValue::Null))
        }
        "FIND_ITEM" | "FIND_BLOCK" | "FIND_CANVAS" | "FIND_VIEW"
        | "FIND_TAB_PAGE" | "FIND_RELATION" => {
            BuiltinResult::Value(args.first().cloned().unwrap_or(OracleValue::Null))
        }
        "ID_NULL" => BuiltinResult::Value(OracleValue::boolean(args.first().map(|v| v.is_null()).unwrap_or(true))),

        _ => {
            let name = name_upper.as_str();
            match crate::param_lists::dispatch(name, args, session)
                .or_else(|| crate::record_groups::dispatch(name, args, session))
                .or_else(|| crate::timers::dispatch(name, args, session))
                .or_else(|| crate::lov::dispatch(name, args, session))
                .or_else(|| crate::nav::dispatch(name, args, session))
                .or_else(|| crate::textio::dispatch(name, args, session))
                .or_else(|| crate::host::dispatch(name, args, session))
                .or_else(|| crate::ui_builtins::dispatch(name, args, session))
                .or_else(|| crate::windows::dispatch(name, args, session))
                .or_else(|| show_document(name, args, session))
            {
                Some(r) => r,
                None => return None,
            }
        }
    };

    if let BuiltinResult::Failure(msg) = &result {
        session.trace_log.push(format!("BUILTIN_FAILED: {}: {}", name_upper, msg));
        session.messages.push(msg.clone());
    } else {
        session.trace_log.push(format!("BUILTIN: {}", name_upper));
    }
    Some(result)
}
