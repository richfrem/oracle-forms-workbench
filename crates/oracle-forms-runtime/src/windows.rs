//! Window, canvas and image display state of a running form: what `SHOW_WINDOW`, `HIDE_WINDOW`,
//! `SET_WINDOW_PROPERTY`, `SHOW_VIEW`, `READ_IMAGE_FILE`, ... change, and what navigation implies (the window and
//! canvas of the current item are shown and raised).
//!
//! Numbers in PL/SQL are in the form's coordinate unit (centimeters, inches, points or pixels); module files store
//! centimeters and inches in thousandths, and so does this state (`UNIT_SCALE`).
//!
//! The MDI window belongs to the application, not to one form: its title lives in an application variable that the
//! host carries between forms together with `:GLOBAL` values.
//!
//! Purpose: Module implementation (windows.rs).
//! Key Input Dependencies: crate::session, crate::builtins, oracle_forms_core::model
//! Index: MDI, MDI_WIDTH_PX, MDI_HEIGHT_PX, WindowState, DisplayState (from_module), unit_px, unit_scale, sync_focus,
//!   dispatch, window_property, set_window_property, item_property, mdi_title

use crate::builtins::BuiltinResult;
use crate::session::FormSession;
use crate::value::OracleValue;
use oracle_forms_core::model::{CoordinateInfo, ModuleIndex};
use std::collections::HashMap;

pub const MDI: &str = "FORMS_MDI_WINDOW";
/// Size reported for the MDI window (the browser desktop grows beyond it when a window needs the room).
pub const MDI_WIDTH_PX: f64 = 1020.0;
pub const MDI_HEIGHT_PX: f64 = 600.0;
const MDI_TITLE_VAR: &str = "$MDI.TITLE";

#[derive(Debug, Clone, PartialEq)]
pub struct WindowState {
    pub name: String,
    pub title: Option<String>,
    /// Module file units (thousandths of a centimeter/inch, else pixels or points).
    pub x: f64,
    pub y: f64,
    pub width: Option<f64>,
    pub height: Option<f64>,
    pub visible: bool,
    /// `NORMAL`, `MAXIMIZE` or `MINIMIZE`.
    pub state: String,
    /// Content canvas currently shown in the window.
    pub canvas: Option<String>,
}

#[derive(Debug, Clone, Default)]
pub struct DisplayState {
    /// In stacking order, the topmost window last.
    pub windows: Vec<WindowState>,
    /// Views explicitly shown or hidden (`SHOW_VIEW` / `HIDE_VIEW` / `SET_VIEW_PROPERTY(VISIBLE)`).
    pub views: HashMap<String, bool>,
    /// Image items filled by `READ_IMAGE_FILE`: `BLOCK.ITEM` -> file name as the form gave it.
    pub images: HashMap<String, String>,
    focused_item: Option<String>,
}

impl DisplayState {
    pub fn from_module(module: &ModuleIndex) -> Self {
        let windows = module
            .windows
            .iter()
            .map(|w| WindowState {
                name: w.name.clone(),
                title: w.title.clone(),
                x: w.x_position.unwrap_or(0) as f64,
                y: w.y_position.unwrap_or(0) as f64,
                width: w.width.map(f64::from),
                height: w.height.map(f64::from),
                visible: false,
                state: "NORMAL".into(),
                canvas: w.primary_canvas.clone().filter(|c| !c.is_empty()),
            })
            .collect();
        Self { windows, ..Default::default() }
    }

    pub fn window(&self, name: &str) -> Option<&WindowState> {
        self.windows.iter().find(|w| w.name.eq_ignore_ascii_case(name))
    }

    fn window_mut(&mut self, name: &str) -> Option<&mut WindowState> {
        self.windows.iter_mut().find(|w| w.name.eq_ignore_ascii_case(name))
    }

    fn raise(&mut self, name: &str) {
        if let Some(i) = self.windows.iter().position(|w| w.name.eq_ignore_ascii_case(name)) {
            let mut w = self.windows.remove(i);
            w.visible = true;
            self.windows.push(w);
        }
    }
}

fn is_real(c: &CoordinateInfo) -> bool {
    c.coordinate_system.as_deref().is_some_and(|s| s.eq_ignore_ascii_case("real"))
}

/// Pixels per coordinate unit of the form.
pub fn unit_px(c: &CoordinateInfo) -> f64 {
    let unit = c.real_unit.as_deref().unwrap_or("").to_ascii_lowercase();
    match () {
        _ if !is_real(c) => 1.0,
        _ if unit.starts_with("centimeter") || unit == "cm" => 96.0 / 2.54,
        _ if unit.starts_with("inch") => 96.0,
        _ if unit.starts_with("point") => 96.0 / 72.0,
        _ => 1.0,
    }
}

/// Module file units per coordinate unit.
pub fn unit_scale(c: &CoordinateInfo) -> f64 {
    let unit = c.real_unit.as_deref().unwrap_or("").to_ascii_lowercase();
    if is_real(c) && (unit.starts_with("centimeter") || unit == "cm" || unit.starts_with("inch")) { 1000.0 } else { 1.0 }
}

/// Title of the MDI window, when form code set one.
pub fn mdi_title(session: &FormSession) -> Option<String> {
    session.global_variables.get(MDI_TITLE_VAR).and_then(|v| v.as_text())
}

/// Shows and raises the window and canvas of the current item when focus moved since the last call.
pub fn sync_focus(session: &mut FormSession) {
    let item = session.system.cursor_item.as_ref().map(|s| s.to_ascii_uppercase());
    if item.is_none() || item == session.objects.display.focused_item {
        return;
    }
    let canvas_of = |session: &FormSession, item: &str| -> Option<(String, Option<String>)> {
        let (b, i) = item.split_once('.')?;
        let info = session.module.blocks.iter().find(|x| x.name.eq_ignore_ascii_case(b))?.items.iter().find(|x| x.name.eq_ignore_ascii_case(i))?;
        let canvas = info.canvas_name.clone()?;
        let c = session.module.canvases.iter().find(|c| c.name.eq_ignore_ascii_case(&canvas))?;
        let window = c.window_name.clone().or_else(|| session.module.windows.first().map(|w| w.name.clone()))?;
        let content = c.canvas_type.as_deref().is_none_or(|t| t.eq_ignore_ascii_case("content"));
        Some((window, content.then(|| c.name.clone())))
    };
    let item = item.unwrap_or_default();
    let left = session.objects.display.focused_item.clone().and_then(|i| canvas_of(session, &i)).map(|(w, _)| w);
    session.objects.display.focused_item = Some(item.clone());
    let Some((window, content)) = canvas_of(session, &item) else { return };
    if let Some(old) = left.filter(|o| !o.eq_ignore_ascii_case(&window)) {
        let hide = session.module.windows.iter().any(|w| w.name.eq_ignore_ascii_case(&old) && w.hide_on_exit == Some(true));
        if let (true, Some(w)) = (hide, session.objects.display.window_mut(&old)) {
            w.visible = false;
        }
    }
    if let (Some(c), Some(w)) = (content, session.objects.display.window_mut(&window)) {
        w.canvas = Some(c);
    }
    session.objects.display.raise(&window);
}

fn text(args: &[OracleValue], i: usize) -> Option<String> {
    args.get(i).and_then(|v| v.as_text()).map(|s| s.trim().to_string())
}

fn number(args: &[OracleValue], i: usize) -> Option<f64> {
    text(args, i).and_then(|t| t.parse().ok())
}

fn on(v: Option<&OracleValue>) -> bool {
    v.and_then(|v| v.as_text()).is_some_and(|t| matches!(t.trim().to_ascii_uppercase().as_str(), "TRUE" | "4" | "PROPERTY_TRUE" | "PROPERTY_ON"))
}

fn flag(b: bool) -> OracleValue {
    OracleValue::varchar2(if b { "TRUE" } else { "FALSE" })
}

fn num(n: f64) -> OracleValue {
    let r = (n * 10_000.0).round() / 10_000.0;
    OracleValue::number_from_str(&r.to_string())
}

fn window_property(session: &FormSession, window: &str, prop: &str) -> OracleValue {
    let c = &session.module.coordinate;
    if window.eq_ignore_ascii_case(MDI) {
        return match prop {
            "TITLE" => OracleValue::varchar2(mdi_title(session).unwrap_or_default()),
            "WIDTH" => num(MDI_WIDTH_PX / unit_px(c)),
            "HEIGHT" => num(MDI_HEIGHT_PX / unit_px(c)),
            "X_POS" | "Y_POS" => num(0.0),
            "VISIBLE" => flag(true),
            "WINDOW_STATE" => OracleValue::varchar2("NORMAL"),
            _ => OracleValue::Null,
        };
    }
    let scale = unit_scale(c);
    let Some(w) = session.objects.display.window(window) else { return OracleValue::Null };
    match prop {
        "TITLE" => OracleValue::varchar2(w.title.clone().unwrap_or_default()),
        "X_POS" => num(w.x / scale),
        "Y_POS" => num(w.y / scale),
        "WIDTH" => w.width.map(|v| num(v / scale)).unwrap_or_default(),
        "HEIGHT" => w.height.map(|v| num(v / scale)).unwrap_or_default(),
        "VISIBLE" => flag(w.visible),
        "WINDOW_STATE" => OracleValue::varchar2(w.state.clone()),
        _ => OracleValue::Null,
    }
}

fn set_window_property(session: &mut FormSession, args: &[OracleValue]) -> BuiltinResult {
    let (Some(window), Some(prop)) = (text(args, 0), text(args, 1)) else {
        return BuiltinResult::Failure("SET_WINDOW_PROPERTY requires window, property and value".into());
    };
    let prop = prop.to_ascii_uppercase();
    let value = args.get(2);
    if window.eq_ignore_ascii_case(MDI) {
        if prop == "TITLE" {
            session.global_variables.insert(MDI_TITLE_VAR.into(), OracleValue::varchar2(text(args, 2).unwrap_or_default()));
        }
        return BuiltinResult::Void;
    }
    let scale = unit_scale(&session.module.coordinate);
    let (a, b) = (number(args, 2).map(|v| v * scale), number(args, 3).map(|v| v * scale));
    let display = &mut session.objects.display;
    if prop == "VISIBLE" && on(value) {
        display.raise(&window);
    }
    let Some(w) = display.window_mut(&window) else {
        return BuiltinResult::Failure(format!("FRM-41052: Cannot find window {window}: invalid ID."));
    };
    match prop.as_str() {
        "TITLE" => w.title = text(args, 2),
        "VISIBLE" => w.visible = on(value),
        "X_POS" => w.x = a.unwrap_or(w.x),
        "Y_POS" => w.y = a.unwrap_or(w.y),
        "POSITION" => {
            w.x = a.unwrap_or(w.x);
            w.y = b.unwrap_or(w.y);
        }
        "WIDTH" => w.width = a.or(w.width),
        "HEIGHT" => w.height = a.or(w.height),
        "WINDOW_SIZE" => {
            w.width = a.or(w.width);
            w.height = b.or(w.height);
        }
        "WINDOW_STATE" => w.state = text(args, 2).unwrap_or_default().to_ascii_uppercase(),
        other => session.trace_log.push(format!("UI_PROPERTY_NOT_RENDERED: SET_WINDOW_PROPERTY {other}")),
    }
    BuiltinResult::Void
}

/// Design-time value of an item property no built-in has changed, in the form `GET_ITEM_PROPERTY` returns.
pub fn item_property(session: &FormSession, item: &str, prop: &str) -> OracleValue {
    let key = session.item_key(item);
    let Some((b, i)) = key.split_once('.') else { return OracleValue::Null };
    let Some(info) = session
        .module
        .blocks
        .iter()
        .find(|x| x.name.eq_ignore_ascii_case(b))
        .and_then(|x| x.items.iter().find(|x| x.name.eq_ignore_ascii_case(i)))
    else {
        return OracleValue::Null;
    };
    let scale = unit_scale(&session.module.coordinate);
    let opt = |v: &Option<String>| v.clone().map(OracleValue::varchar2).unwrap_or_default();
    match prop {
        "X_POS" => num(info.x_position as f64 / scale),
        "Y_POS" => num(info.y_position as f64 / scale),
        "WIDTH" => info.width.map(|v| num(v as f64 / scale)).unwrap_or_default(),
        "HEIGHT" => info.height.map(|v| num(v as f64 / scale)).unwrap_or_default(),
        "LABEL" => opt(&info.label),
        "PROMPT_TEXT" => opt(&info.prompt),
        "ITEM_CANVAS" => opt(&info.canvas_name),
        "ENABLED" => flag(info.enabled),
        "VISIBLE" | "DISPLAYED" => flag(info.visible.unwrap_or(true)),
        _ => OracleValue::Null,
    }
}

pub fn dispatch(name: &str, args: &[OracleValue], session: &mut FormSession) -> Option<BuiltinResult> {
    Some(match name {
        "SET_WINDOW_PROPERTY" => set_window_property(session, args),
        "GET_WINDOW_PROPERTY" => {
            let (w, p) = (text(args, 0).unwrap_or_default(), text(args, 1).unwrap_or_default().to_ascii_uppercase());
            BuiltinResult::Value(window_property(session, &w, &p))
        }
        "SHOW_WINDOW" | "HIDE_WINDOW" | "MOVE_WINDOW" | "RESIZE_WINDOW" => {
            let Some(w) = text(args, 0) else { return Some(BuiltinResult::Failure(format!("{name} requires a window"))) };
            if session.objects.display.window(&w).is_none() && !w.eq_ignore_ascii_case(MDI) {
                return Some(BuiltinResult::Failure(format!("FRM-41052: Cannot find window {w}: invalid ID.")));
            }
            let scale = unit_scale(&session.module.coordinate);
            let pair = (number(args, 1).map(|v| v * scale), number(args, 2).map(|v| v * scale));
            if name == "SHOW_WINDOW" {
                session.objects.display.raise(&w);
            }
            if let Some(win) = session.objects.display.window_mut(&w) {
                match name {
                    "HIDE_WINDOW" => win.visible = false,
                    "RESIZE_WINDOW" => {
                        win.width = pair.0.or(win.width);
                        win.height = pair.1.or(win.height);
                    }
                    _ => {
                        win.x = pair.0.unwrap_or(win.x);
                        win.y = pair.1.unwrap_or(win.y);
                    }
                }
            }
            BuiltinResult::Void
        }
        "FIND_WINDOW" => {
            let found = text(args, 0).filter(|n| n.eq_ignore_ascii_case(MDI) || session.objects.display.window(n).is_some());
            BuiltinResult::Value(found.map(OracleValue::varchar2).unwrap_or(OracleValue::Null))
        }
        "SHOW_VIEW" | "HIDE_VIEW" => {
            if let Some(v) = text(args, 0) {
                show_view(session, &v, name == "SHOW_VIEW");
            }
            BuiltinResult::Void
        }
        "SET_VIEW_PROPERTY" | "SET_CANVAS_PROPERTY" => {
            match (text(args, 0), text(args, 1).map(|p| p.to_ascii_uppercase()).as_deref()) {
                (Some(v), Some("VISIBLE")) => show_view(session, &v, on(args.get(2))),
                (_, p) => session.trace_log.push(format!("UI_PROPERTY_NOT_RENDERED: {name} {}", p.unwrap_or(""))),
            }
            BuiltinResult::Void
        }
        "GET_VIEW_PROPERTY" | "GET_CANVAS_PROPERTY" => {
            let (v, p) = (text(args, 0).unwrap_or_default(), text(args, 1).unwrap_or_default().to_ascii_uppercase());
            let scale = unit_scale(&session.module.coordinate);
            let c = session.module.canvases.iter().find(|c| c.name.eq_ignore_ascii_case(&v));
            BuiltinResult::Value(match (p.as_str(), c) {
                ("VISIBLE", Some(_)) => flag(session.objects.display.views.get(&v.to_ascii_uppercase()).copied().unwrap_or(true)),
                ("WIDTH", Some(c)) => num(c.width as f64 / scale),
                ("HEIGHT", Some(c)) => num(c.height as f64 / scale),
                ("WINDOW_NAME", Some(c)) => c.window_name.clone().map(OracleValue::varchar2).unwrap_or_default(),
                _ => OracleValue::Null,
            })
        }
        "READ_IMAGE_FILE" => match (text(args, 0), text(args, 2)) {
            (Some(file), Some(item)) => {
                session.trace_log.push(format!("READ_IMAGE_FILE: {item}"));
                let key = session.item_key(&item);
                session.objects.display.images.insert(key, file);
                BuiltinResult::Void
            }
            _ => BuiltinResult::Failure("READ_IMAGE_FILE requires file, type and item".into()),
        },
        _ => return None,
    })
}

fn show_view(session: &mut FormSession, view: &str, visible: bool) {
    session.objects.display.views.insert(view.to_ascii_uppercase(), visible);
    let canvas = session.module.canvases.iter().find(|c| c.name.eq_ignore_ascii_case(view));
    let Some((name, window, content)) =
        canvas.map(|c| (c.name.clone(), c.window_name.clone(), c.canvas_type.as_deref().is_none_or(|t| t.eq_ignore_ascii_case("content"))))
    else {
        return;
    };
    if let (true, true, Some(w)) = (visible, content, window) {
        if let Some(win) = session.objects.display.window_mut(&w) {
            win.canvas = Some(name);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use oracle_forms_core::model::{ModuleKey, ModuleType};

    const FORM: &str = r#"<?xml version="1.0"?><Module xmlns="http://xmlns.oracle.com/Forms"><FormModule Name="F">
<Coordinate CoordinateSystem="Real" RealUnit="Centimeter"/>
<Block Name="B"><Item Name="I1" ItemType="Text Item" CanvasName="C1" Width="5000" Height="559"/><Item Name="I2" ItemType="Text Item" CanvasName="C2" Width="5000" Height="559"/></Block>
<Canvas Name="C1" WindowName="W1" Width="16000" Height="7000"/><Canvas Name="C2" WindowName="W2" Width="9000" Height="4000"/>
<Window Name="W1" Width="16000" Height="7000" HideOnExit="true"/><Window Name="W2" Width="9000" Height="4000"/>
</FormModule></Module>"#;

    fn session() -> FormSession {
        let path = std::path::Path::new("f_fmb.xml");
        let key = ModuleKey::new("F", ModuleType::Form);
        FormSession::new(oracle_forms_xml::FormsXmlParser::parse_bytes(&key, FORM.as_bytes(), path, &std::env::temp_dir()).unwrap())
    }

    fn call(s: &mut FormSession, name: &str, args: &[&str]) -> BuiltinResult {
        let a: Vec<OracleValue> = args.iter().map(|t| OracleValue::varchar2(*t)).collect();
        dispatch(name, &a, s).unwrap()
    }

    fn get(s: &mut FormSession, w: &str, p: &str) -> Option<String> {
        match call(s, "GET_WINDOW_PROPERTY", &[w, p]) {
            BuiltinResult::Value(v) => v.as_text(),
            other => panic!("{other:?}"),
        }
    }

    #[test]
    fn window_sizes_are_in_coordinate_units_and_positions_round_trip() {
        let mut s = session();
        assert_eq!(get(&mut s, "W1", "WIDTH").as_deref(), Some("16"));
        assert!(get(&mut s, MDI, "WIDTH").unwrap().parse::<f64>().unwrap() > 20.0);
        call(&mut s, "SET_WINDOW_PROPERTY", &["W1", "POSITION", "4.25", "3"]);
        let w = s.objects.display.window("w1").unwrap().clone();
        assert_eq!((w.x, w.y), (4250.0, 3000.0));
        assert_eq!(get(&mut s, "W1", "X_POS").as_deref(), Some("4.25"));
    }

    #[test]
    fn focus_shows_raises_and_honours_hide_on_exit() {
        let mut s = session();
        s.system.cursor_item = Some("B.I1".into());
        sync_focus(&mut s);
        assert!(s.objects.display.window("W1").unwrap().visible);
        assert_eq!(s.objects.display.window("W1").unwrap().canvas.as_deref(), Some("C1"));
        s.system.cursor_item = Some("B.I2".into());
        sync_focus(&mut s);
        assert!(!s.objects.display.window("W1").unwrap().visible);
        assert_eq!(s.objects.display.windows.last().unwrap().name, "W2");
        // Hidden while it keeps focus: stays hidden until focus moves again.
        call(&mut s, "SET_WINDOW_PROPERTY", &["W2", "VISIBLE", "5"]);
        sync_focus(&mut s);
        assert!(!s.objects.display.window("W2").unwrap().visible);
    }

    #[test]
    fn titles_images_and_unknown_windows() {
        let mut s = session();
        call(&mut s, "SET_WINDOW_PROPERTY", &["W1", "TITLE", "Notice"]);
        call(&mut s, "SET_WINDOW_PROPERTY", &[MDI, "TITLE", "App [FORM]"]);
        call(&mut s, "READ_IMAGE_FILE", &["/img/caution.bmp", "BMP", "b.i1"]);
        assert_eq!(get(&mut s, "W1", "TITLE").as_deref(), Some("Notice"));
        assert_eq!(mdi_title(&s).as_deref(), Some("App [FORM]"));
        assert_eq!(s.objects.display.images["B.I1"], "/img/caution.bmp");
        assert!(matches!(call(&mut s, "SHOW_WINDOW", &["NOPE"]), BuiltinResult::Failure(_)));
        assert!(matches!(call(&mut s, "FIND_WINDOW", &["NOPE"]), BuiltinResult::Value(OracleValue::Null)));
        assert_eq!(item_property(&s, "B.I1", "WIDTH").as_text().as_deref(), Some("5"));
    }
}
