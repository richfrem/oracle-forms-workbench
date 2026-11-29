//! WebUtil & client-integration built-in equivalents for the native Rust runtime.
//!
//! Replaces Java/JACOB client calls (`WEBUTIL_CLIENTINFO.*`, `CLIENT_WIN_API_ENVIRONMENT.*`,
//! `CLIENT_TEXT_IO.*`, `CLIENT_HOST`, `WEBUTIL_BROWSER.*`) with safe runtime/sandbox
//! implementations.
//!
//! Purpose: Module implementation (webutil.rs).
//! Key Input Dependencies: crate::host, crate::session, crate::textio, crate::value
//! Index: dispatch, safe_client_env

use crate::builtins::BuiltinResult;
use crate::session::FormSession;
use crate::value::OracleValue;

const SAFE_CLIENT_ENV_KEYS: &[&str] = &[
    "USER",
    "USERNAME",
    "HOSTNAME",
    "COMPUTERNAME",
    "LANG",
    "TZ",
    "TEMP",
    "TMP",
];

fn safe_client_env(key: &str) -> Option<String> {
    let upper = key.trim().to_ascii_uppercase();
    if upper == "OS" {
        return Some(std::env::consts::OS.to_ascii_uppercase());
    }
    if SAFE_CLIENT_ENV_KEYS.contains(&upper.as_str()) {
        return std::env::var(&upper).ok().filter(|v| !v.is_empty());
    }
    None
}

fn arg_text(args: &[OracleValue], idx: usize) -> Option<String> {
    args.get(idx).and_then(|v| v.as_text())
}

pub fn dispatch(name_upper: &str, args: &[OracleValue], session: &mut FormSession) -> Option<BuiltinResult> {
    if let Some(rest) = name_upper.strip_prefix("CLIENT_TEXT_IO.") {
        let forwarded = format!("TEXT_IO.{rest}");
        return crate::textio::dispatch(&forwarded, args, session);
    }

    if name_upper == "CLIENT_HOST" || name_upper == "WEBUTIL_HOST.HOST" {
        return crate::host::dispatch("HOST", args, session);
    }

    match name_upper {
        "WEBUTIL_CLIENTINFO.GET_IP_ADDRESS" => Some(BuiltinResult::Value(OracleValue::varchar2("127.0.0.1"))),
        "WEBUTIL_CLIENTINFO.GET_HOST_NAME" => {
            let host = std::env::var("HOSTNAME")
                .or_else(|_| std::env::var("COMPUTERNAME"))
                .unwrap_or_else(|_| "localhost".to_string());
            Some(BuiltinResult::Value(OracleValue::varchar2(host)))
        }
        "WEBUTIL_CLIENTINFO.GET_USER_NAME" => {
            let user = session
                .db_username
                .clone()
                .or_else(|| std::env::var("USER").ok())
                .unwrap_or_default();
            Some(BuiltinResult::Value(OracleValue::varchar2(user)))
        }
        "WEBUTIL_CLIENTINFO.GET_OPERATING_SYSTEM" => {
            Some(BuiltinResult::Value(OracleValue::varchar2(std::env::consts::OS.to_ascii_uppercase())))
        }
        "WEBUTIL_CLIENTINFO.GET_LANGUAGE" => Some(BuiltinResult::Value(OracleValue::varchar2("AMERICAN"))),
        "WEBUTIL_CLIENTINFO.GET_TIME_ZONE" => Some(BuiltinResult::Value(OracleValue::varchar2("UTC"))),
        "WEBUTIL_CLIENTINFO.GET_SYSTEM_PROPERTY" => {
            let prop = arg_text(args, 0).unwrap_or_default().trim().to_ascii_lowercase();
            let val = match prop.as_str() {
                "user.name" => session.db_username.clone().unwrap_or_else(|| "user".to_string()),
                "os.name" => std::env::consts::OS.to_string(),
                "file.separator" => "/".to_string(),
                "path.separator" => ":".to_string(),
                "user.home" | "java.io.tmpdir" => "/tmp".to_string(),
                _ => String::new(),
            };
            Some(BuiltinResult::Value(OracleValue::varchar2(val)))
        }
        "WEBUTIL_CLIENTINFO.GET_DATE_TIME" => {
            let secs = std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .map(|d| d.as_secs())
                .unwrap_or(0);
            Some(BuiltinResult::Value(OracleValue::varchar2(secs.to_string())))
        }
        "CLIENT_WIN_API_ENVIRONMENT.GET_ENVIRONMENT_STRING" => {
            let var = arg_text(args, 0).unwrap_or_default();
            session.trace_log.push(format!("WEBUTIL_ENV: {}", var.trim()));
            Some(BuiltinResult::Value(
                safe_client_env(&var)
                    .map(OracleValue::varchar2)
                    .unwrap_or(OracleValue::Null),
            ))
        }
        "WEBUTIL_BROWSER.SHOW_URL" | "WEBUTIL_BROWSER.NAVIGATE" => {
            let url = arg_text(args, 0).unwrap_or_default();
            let lower = url.trim().to_ascii_lowercase();
            if !(lower.starts_with("http://")
                || lower.starts_with("https://")
                || (lower.starts_with('/') && !lower.starts_with("//")))
            {
                return Some(BuiltinResult::Failure(format!(
                    "{}: '{}' is not an http, https or workbench URL",
                    name_upper, url
                )));
            }
            session
                .actions
                .push(serde_json::json!({ "kind": "openUrl", "url": url.trim(), "target": "_blank" }));
            Some(BuiltinResult::Void)
        }
        "WEBUTIL_CORE.IS_WEBUTIL_LOADED" => Some(BuiltinResult::Value(OracleValue::boolean(true))),
        _ => None,
    }
}
