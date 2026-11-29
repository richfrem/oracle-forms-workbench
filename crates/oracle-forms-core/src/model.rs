//! Purpose: Core data structures, DTOs, and domain models.
//! Key Input Dependencies: serde
//! Index: RawXmlNode, ModuleType, ModuleKey, ModuleFingerprint, CoordinateInfo, TextEncoding, SourceRef, InheritanceRef, BlockDml, ItemDml, ItemGeometry, RelationInfo, RadioButtonInfo, VisualStyle, VisualAttributeInfo, ListItemElementInfo, PointInfo, ItemInfo, BlockInfo, TabPageInfo, CanvasInfo, GraphicInfo, TextSegmentInfo, CompoundTextInfo, ObjectGroupChildInfo (+50 more)

use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;

#[derive(Debug, Clone, PartialEq, Eq, Default, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct RawXmlNode {
    pub tag: String,
    #[serde(default)]
    pub attrs: BTreeMap<String, String>,
    #[serde(default)]
    pub children: Vec<RawXmlNode>,
}

pub const CURRENT_INDEX_VERSION: i32 = 10;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(rename_all = "SCREAMING_SNAKE_CASE")]
pub enum ModuleType {
    Form,
    Menu,
    Library,
    ObjectLibrary,
    Report,
}

impl ModuleType {
    pub fn extension(&self) -> &'static str {
        match self {
            ModuleType::Form => "fmb",
            ModuleType::Menu => "mmb",
            ModuleType::Library => "pll",
            ModuleType::ObjectLibrary => "olb",
            ModuleType::Report => "rdf",
        }
    }

    pub fn converted_suffix(&self) -> &'static str {
        match self {
            ModuleType::Form => "_fmb.xml",
            ModuleType::Menu => "_mmb.xml",
            ModuleType::Library => ".pld",
            ModuleType::ObjectLibrary => "_olb.xml",
            ModuleType::Report => "_rdf.xml",
        }
    }

    pub fn from_extension(ext: &str) -> Option<Self> {
        match ext.to_ascii_lowercase().as_str() {
            "fmb" => Some(ModuleType::Form),
            "mmb" => Some(ModuleType::Menu),
            "pll" => Some(ModuleType::Library),
            "olb" => Some(ModuleType::ObjectLibrary),
            "pld" => Some(ModuleType::Library),
            "rdf" | "rpt" => Some(ModuleType::Report),
            "xml" => Some(ModuleType::Form),
            _ => None,
        }
    }

    pub fn match_converted(file_name: &str) -> Option<(String, ModuleType)> {
        let lower = file_name.to_ascii_lowercase();
        let types = [
            ModuleType::Form,
            ModuleType::Menu,
            ModuleType::Library,
            ModuleType::ObjectLibrary,
            ModuleType::Report,
        ];
        for t in types {
            let suffix = t.converted_suffix();
            if lower.ends_with(suffix) {
                let base = &file_name[..file_name.len() - suffix.len()];
                if !base.is_empty() {
                    return Some((base.to_ascii_uppercase(), t));
                }
            }
        }
        None
    }
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ModuleKey {
    pub name: String,
    #[serde(rename = "type")]
    pub module_type: ModuleType,
}

impl ModuleKey {
    pub fn new(name: impl Into<String>, module_type: ModuleType) -> Self {
        Self {
            name: name.into().trim().to_ascii_uppercase(),
            module_type,
        }
    }

    pub fn from_file_name(file_name: &str) -> Option<Self> {
        if let Some((base, m_type)) = ModuleType::match_converted(file_name) {
            return Some(Self::new(base, m_type));
        }
        let p = std::path::Path::new(file_name);
        let ext = p.extension()?.to_str()?;
        let stem = p.file_stem()?.to_str()?;
        let m_type = ModuleType::from_extension(ext)?;
        Some(Self::new(stem, m_type))
    }
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize, Default)]
#[serde(rename_all = "camelCase")]
pub struct ModuleFingerprint {
    pub size_bytes: u64,
    pub last_modified_millis: u64,
    pub sha256: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct CoordinateInfo {
    #[serde(default)]
    pub present: bool,
    pub coordinate_system: Option<String>,
    pub real_unit: Option<String>,
    pub character_cell_width: i32,
    pub character_cell_height: i32,
    pub default_font_scaling: bool,
}

impl Default for CoordinateInfo {
    fn default() -> Self {
        Self {
            present: false,
            coordinate_system: None,
            real_unit: Some("Point".to_string()),
            character_cell_width: 7,
            character_cell_height: 14,
            default_font_scaling: true,
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize, Default)]
#[serde(rename_all = "SCREAMING_SNAKE_CASE")]
pub enum TextEncoding {
    #[default]
    Original,
    Recovered,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct SourceRef {
    pub file: String,
    pub start_line: usize,
    pub end_line: usize,
}

impl SourceRef {
    pub fn new(file: impl Into<String>, start_line: usize, end_line: usize) -> Self {
        Self {
            file: file.into(),
            start_line,
            end_line,
        }
    }

    pub fn line_count(&self) -> usize {
        if self.end_line >= self.start_line {
            self.end_line - self.start_line + 1
        } else {
            0
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize, Default)]
#[serde(rename_all = "camelCase")]
pub struct InheritanceRef {
    pub module: Option<String>,
    pub file: Option<String>,
    pub name: Option<String>,
    pub owner_path: Option<String>,
    pub object_group: Option<String>,
    pub parent_type: Option<String>,
    #[serde(default)]
    pub sub_object: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize, Default)]
#[serde(rename_all = "camelCase")]
pub struct BlockDml {
    pub database_block: Option<bool>,
    pub insert_allowed: Option<bool>,
    pub update_allowed: Option<bool>,
    pub delete_allowed: Option<bool>,
    pub query_allowed: Option<bool>,
    pub key_mode: Option<String>,
    pub lock_mode: Option<String>,
    pub dml_data_target_name: Option<String>,
    pub where_clause: Option<String>,
    pub order_by_clause: Option<String>,
    #[serde(default)]
    pub sql_encoding: TextEncoding,
}

impl BlockDml {
    pub fn is_empty(&self) -> bool {
        self.database_block.is_none()
            && self.insert_allowed.is_none()
            && self.update_allowed.is_none()
            && self.delete_allowed.is_none()
            && self.query_allowed.is_none()
            && self.key_mode.is_none()
            && self.lock_mode.is_none()
            && self.dml_data_target_name.is_none()
            && self.where_clause.is_none()
            && self.order_by_clause.is_none()
    }
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize, Default)]
#[serde(rename_all = "camelCase")]
pub struct ItemDml {
    pub database_item: Option<bool>,
    pub insert_allowed: Option<bool>,
    pub update_allowed: Option<bool>,
    pub update_if_null: Option<bool>,
    pub query_allowed: Option<bool>,
    pub enabled: Option<bool>,
    pub keyboard_navigable: Option<bool>,
    pub primary_key: Option<bool>,
    pub required: Option<bool>,
    pub maximum_length: Option<i32>,
    pub initial_value: Option<String>,
    pub copy_value_from_item: Option<String>,
}

impl ItemDml {
    pub fn is_empty(&self) -> bool {
        self.database_item.is_none()
            && self.insert_allowed.is_none()
            && self.update_allowed.is_none()
            && self.update_if_null.is_none()
            && self.query_allowed.is_none()
            && self.enabled.is_none()
            && self.keyboard_navigable.is_none()
            && self.primary_key.is_none()
            && self.required.is_none()
            && self.maximum_length.is_none()
            && self.initial_value.is_none()
            && self.copy_value_from_item.is_none()
    }

    pub fn over(&self, fallback: &ItemDml) -> ItemDml {
        ItemDml {
            database_item: self.database_item.or(fallback.database_item),
            insert_allowed: self.insert_allowed.or(fallback.insert_allowed),
            update_allowed: self.update_allowed.or(fallback.update_allowed),
            update_if_null: self.update_if_null.or(fallback.update_if_null),
            query_allowed: self.query_allowed.or(fallback.query_allowed),
            enabled: self.enabled.or(fallback.enabled),
            keyboard_navigable: self.keyboard_navigable.or(fallback.keyboard_navigable),
            primary_key: self.primary_key.or(fallback.primary_key),
            required: self.required.or(fallback.required),
            maximum_length: self.maximum_length.or(fallback.maximum_length),
            initial_value: self.initial_value.clone().or_else(|| fallback.initial_value.clone()),
            copy_value_from_item: self.copy_value_from_item.clone().or_else(|| fallback.copy_value_from_item.clone()),
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize, Default)]
#[serde(rename_all = "camelCase")]
pub struct ItemGeometry {
    pub width: Option<i32>,
    pub height: Option<i32>,
}

impl ItemGeometry {
    pub fn is_empty(&self) -> bool {
        self.width.is_none() && self.height.is_none()
    }

    pub fn over(&self, fallback: &ItemGeometry) -> ItemGeometry {
        ItemGeometry {
            width: self.width.or(fallback.width),
            height: self.height.or(fallback.height),
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct RelationInfo {
    pub name: String,
    pub detail_block: Option<String>,
    pub join_condition: Option<String>,
    #[serde(default)]
    pub join_encoding: TextEncoding,
    pub deferred: Option<bool>,
    pub auto_query: Option<bool>,
    pub prevent_masterless_operations: Option<bool>,
    pub delete_record: Option<String>,
    pub relation_type: Option<String>,
    pub inherited: Option<InheritanceRef>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct RadioButtonInfo {
    pub name: String,
    pub label: Option<String>,
    pub value: Option<String>,
    #[serde(default)]
    pub x_position: i32,
    #[serde(default)]
    pub y_position: i32,
    pub width: Option<i32>,
    pub height: Option<i32>,
    #[serde(default = "default_true")]
    pub visible: bool,
    #[serde(default)]
    pub back_color: Option<String>,
    #[serde(default)]
    pub fore_color: Option<String>,
    #[serde(default)]
    pub font_name: Option<String>,
    #[serde(default)]
    pub font_size: Option<i32>,
}

impl Default for RadioButtonInfo {
    fn default() -> Self {
        Self {
            name: String::new(),
            label: None,
            value: None,
            x_position: 0,
            y_position: 0,
            width: None,
            height: None,
            visible: true,
            back_color: None,
            fore_color: None,
            font_name: None,
            font_size: None,
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize, Default)]
#[serde(rename_all = "camelCase")]
pub struct VisualStyle {
    pub back_color: Option<String>,
    pub fore_color: Option<String>,
    pub fill_pattern: Option<String>,
    pub font_name: Option<String>,
    pub font_size: Option<i32>,
    pub font_weight: Option<String>,
    pub font_style: Option<String>,
    pub bevel: Option<String>,
    pub visual_attribute: Option<String>,
    pub prompt_fore_color: Option<String>,
    pub prompt_font_name: Option<String>,
    pub prompt_font_size: Option<i32>,
    pub prompt_font_weight: Option<String>,
}

impl VisualStyle {
    pub fn is_empty(&self) -> bool {
        self.back_color.is_none()
            && self.fore_color.is_none()
            && self.fill_pattern.is_none()
            && self.font_name.is_none()
            && self.font_size.is_none()
            && self.font_weight.is_none()
            && self.font_style.is_none()
            && self.bevel.is_none()
            && self.visual_attribute.is_none()
            && self.prompt_fore_color.is_none()
            && self.prompt_font_name.is_none()
            && self.prompt_font_size.is_none()
            && self.prompt_font_weight.is_none()
    }

    pub fn over(&self, fallback: &VisualStyle) -> VisualStyle {
        VisualStyle {
            back_color: self.back_color.clone().or_else(|| fallback.back_color.clone()),
            fore_color: self.fore_color.clone().or_else(|| fallback.fore_color.clone()),
            fill_pattern: self.fill_pattern.clone().or_else(|| fallback.fill_pattern.clone()),
            font_name: self.font_name.clone().or_else(|| fallback.font_name.clone()),
            font_size: self.font_size.or(fallback.font_size),
            font_weight: self.font_weight.clone().or_else(|| fallback.font_weight.clone()),
            font_style: self.font_style.clone().or_else(|| fallback.font_style.clone()),
            bevel: self.bevel.clone().or_else(|| fallback.bevel.clone()),
            visual_attribute: self.visual_attribute.clone().or_else(|| fallback.visual_attribute.clone()),
            prompt_fore_color: self.prompt_fore_color.clone().or_else(|| fallback.prompt_fore_color.clone()),
            prompt_font_name: self.prompt_font_name.clone().or_else(|| fallback.prompt_font_name.clone()),
            prompt_font_size: self.prompt_font_size.or(fallback.prompt_font_size),
            prompt_font_weight: self.prompt_font_weight.clone().or_else(|| fallback.prompt_font_weight.clone()),
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize, Default)]
#[serde(rename_all = "camelCase")]
pub struct VisualAttributeInfo {
    pub name: String,
    pub back_color: Option<String>,
    pub fore_color: Option<String>,
    pub fill_pattern: Option<String>,
    pub font_name: Option<String>,
    pub font_size: Option<i32>,
    pub font_weight: Option<String>,
    pub font_style: Option<String>,
    pub prompt_fore_color: Option<String>,
    pub prompt_font_name: Option<String>,
    pub prompt_font_size: Option<i32>,
    pub prompt_font_weight: Option<String>,
    pub inherited: Option<InheritanceRef>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize, Default)]
#[serde(rename_all = "camelCase")]
pub struct ListItemElementInfo {
    pub name: String,
    pub value: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize, Default)]
#[serde(rename_all = "camelCase")]
pub struct PointInfo {
    pub name: String,
    pub x_position: i32,
    pub y_position: i32,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ItemInfo {
    pub name: String,
    pub item_type: Option<String>,
    pub data_type: Option<String>,
    pub column_name: Option<String>,
    pub canvas_name: Option<String>,
    pub prompt: Option<String>,
    pub property_class: Option<String>,
    pub visible: Option<bool>,
    pub required: Option<bool>,
    pub lov_name: Option<String>,
    /// `ValidateFromList`: the value must be one of the item's LOV values.
    #[serde(default)]
    pub validate_from_list: Option<bool>,
    /// `ConcealData`: masks input as a password field in the UI.
    #[serde(default)]
    pub conceal_data: Option<bool>,
    #[serde(default)]
    pub trigger_names: Vec<String>,
    pub inherited: Option<InheritanceRef>,
    pub dml: Option<ItemDml>,
    pub width: Option<i32>,
    pub height: Option<i32>,
    #[serde(default)]
    pub x_position: i32,
    #[serde(default)]
    pub y_position: i32,
    pub tab_page_name: Option<String>,
    pub label: Option<String>,
    #[serde(default = "default_edge")]
    pub prompt_attachment_edge: String,
    #[serde(default = "default_prompt_offset")]
    pub prompt_attachment_offset: i32,
    #[serde(default = "default_align")]
    pub prompt_align: String,
    #[serde(default)]
    pub prompt_align_offset: i32,
    #[serde(skip)]
    pub prompt_edge_set: bool,
    #[serde(skip)]
    pub prompt_offset_set: bool,
    #[serde(skip)]
    pub prompt_align_set: bool,
    #[serde(default = "default_one")]
    pub items_display: i32,
    #[serde(default)]
    pub distance_between_records: i32,
    pub back_color: Option<String>,
    pub fore_color: Option<String>,
    #[serde(default)]
    pub fill_pattern: Option<String>,
    #[serde(default)]
    pub bevel: Option<String>,
    #[serde(default)]
    pub font_name: Option<String>,
    #[serde(default)]
    pub font_size: Option<i32>,
    #[serde(default)]
    pub font_weight: Option<String>,
    #[serde(default)]
    pub font_style: Option<String>,
    #[serde(default)]
    pub visual_attribute: Option<String>,
    #[serde(default)]
    pub prompt_visual_attribute: Option<String>,
    #[serde(default)]
    pub record_visual_attribute: Option<String>,
    #[serde(default)]
    pub prompt_fore_color: Option<String>,
    #[serde(default)]
    pub prompt_font_name: Option<String>,
    #[serde(default)]
    pub prompt_font_size: Option<i32>,
    #[serde(default)]
    pub prompt_font_weight: Option<String>,
    #[serde(default)]
    pub multi_line: Option<bool>,
    #[serde(default)]
    pub show_vertical_scrollbar: Option<bool>,
    #[serde(default)]
    pub radio_buttons: Vec<RadioButtonInfo>,
    #[serde(default)]
    pub list_elements: Vec<ListItemElementInfo>,
    #[serde(default = "default_true")]
    pub enabled: bool,
    #[serde(default = "default_true")]
    pub canvas_visible: bool,
    #[serde(default)]
    pub hint: Option<String>,
    #[serde(default)]
    pub access_key: Option<String>,
    #[serde(default)]
    pub auto_hint: Option<bool>,
    #[serde(default)]
    pub previous_navigation_item_name: Option<String>,
    #[serde(default)]
    pub keyboard_navigable: Option<bool>,
    #[serde(default)]
    pub mouse_navigate: Option<bool>,
    #[serde(default)]
    pub extra_attrs: BTreeMap<String, String>,
    #[serde(default)]
    pub extra_children: Vec<RawXmlNode>,
}

impl Default for ItemInfo {
    fn default() -> Self {
        Self {
            name: String::new(),
            item_type: None,
            data_type: None,
            column_name: None,
            canvas_name: None,
            prompt: None,
            property_class: None,
            visible: Some(true),
            required: None,
            lov_name: None,
            validate_from_list: None,
            conceal_data: None,
            trigger_names: vec![],
            inherited: None,
            dml: None,
            width: None,
            height: None,
            x_position: 0,
            y_position: 0,
            tab_page_name: None,
            label: None,
            prompt_attachment_edge: default_edge(),
            prompt_attachment_offset: default_prompt_offset(),
            prompt_align: default_align(),
            prompt_align_offset: 0,
            prompt_edge_set: false,
            prompt_offset_set: false,
            prompt_align_set: false,
            items_display: 1,
            distance_between_records: 0,
            back_color: None,
            fore_color: None,
            fill_pattern: None,
            bevel: None,
            font_name: None,
            font_size: None,
            font_weight: None,
            font_style: None,
            visual_attribute: None,
            prompt_visual_attribute: None,
            record_visual_attribute: None,
            prompt_fore_color: None,
            prompt_font_name: None,
            prompt_font_size: None,
            prompt_font_weight: None,
            multi_line: None,
            show_vertical_scrollbar: None,
            radio_buttons: vec![],
            list_elements: vec![],
            enabled: true,
            canvas_visible: true,
            hint: None,
            access_key: None,
            auto_hint: None,
            previous_navigation_item_name: None,
            keyboard_navigable: None,
            mouse_navigate: None,
            extra_attrs: BTreeMap::new(),
            extra_children: Vec::new(),
        }
    }
}

fn default_edge() -> String { "Start".to_string() }
fn default_prompt_offset() -> i32 { 5 }
fn default_align() -> String { "Start".to_string() }
fn default_one() -> i32 { 1 }
fn default_true() -> bool { true }

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct BlockInfo {
    pub name: String,
    pub query_data_source_name: Option<String>,
    pub property_class: Option<String>,
    #[serde(default)]
    pub items: Vec<ItemInfo>,
    #[serde(default)]
    pub trigger_names: Vec<String>,
    pub inherited: Option<InheritanceRef>,
    pub source_ref: Option<SourceRef>,
    pub dml: Option<BlockDml>,
    #[serde(default)]
    pub data_source_column_count: i32,
    #[serde(default)]
    pub relations: Vec<RelationInfo>,
    #[serde(default = "default_one")]
    pub records_displayed: i32,
    #[serde(default)]
    pub distance_between_records: i32,
    #[serde(default = "default_orientation")]
    pub record_orientation: String,
    #[serde(default)]
    pub navigation_style: Option<String>,
    #[serde(default)]
    pub next_navigation_block_name: Option<String>,
    #[serde(default)]
    pub previous_navigation_block_name: Option<String>,
    #[serde(default)]
    pub show_scrollbar: Option<bool>,
    #[serde(default)]
    pub scrollbar_canvas_name: Option<String>,
    #[serde(default)]
    pub scrollbar_x_position: Option<i32>,
    #[serde(default)]
    pub scrollbar_y_position: Option<i32>,
    #[serde(default)]
    pub scrollbar_width: Option<i32>,
    #[serde(default)]
    pub scrollbar_length: Option<i32>,
    #[serde(default)]
    pub visual_attribute: Option<String>,
    #[serde(default)]
    pub record_visual_attribute: Option<String>,
    #[serde(default)]
    pub dml_data_type: Option<String>,
    #[serde(default)]
    pub query_data_source_type: Option<String>,
    #[serde(default)]
    pub extra_attrs: BTreeMap<String, String>,
    #[serde(default)]
    pub extra_children: Vec<RawXmlNode>,
}

impl Default for BlockInfo {
    fn default() -> Self {
        Self {
            name: String::new(),
            query_data_source_name: None,
            property_class: None,
            items: Vec::new(),
            trigger_names: Vec::new(),
            inherited: None,
            source_ref: None,
            dml: None,
            data_source_column_count: 0,
            relations: Vec::new(),
            records_displayed: 1,
            distance_between_records: 0,
            record_orientation: "Vertical".to_string(),
            navigation_style: None,
            next_navigation_block_name: None,
            previous_navigation_block_name: None,
            show_scrollbar: None,
            scrollbar_canvas_name: None,
            scrollbar_x_position: None,
            scrollbar_y_position: None,
            scrollbar_width: None,
            scrollbar_length: None,
            visual_attribute: None,
            record_visual_attribute: None,
            dml_data_type: None,
            query_data_source_type: None,
            extra_attrs: BTreeMap::new(),
            extra_children: Vec::new(),
        }
    }
}

fn default_orientation() -> String { "Vertical".to_string() }

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize, Default)]
#[serde(rename_all = "camelCase")]
pub struct TabPageInfo {
    pub name: String,
    pub label: Option<String>,
    #[serde(default)]
    pub back_color: Option<String>,
    #[serde(default)]
    pub fore_color: Option<String>,
    #[serde(default)]
    pub associated_canvases: Vec<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct CanvasInfo {
    pub name: String,
    pub canvas_type: Option<String>,
    pub window_name: Option<String>,
    pub property_class: Option<String>,
    pub raise_on_enter: Option<bool>,
    #[serde(default = "default_canvas_width")]
    pub width: i32,
    #[serde(default = "default_canvas_height")]
    pub height: i32,
    pub viewport_width: Option<i32>,
    pub viewport_height: Option<i32>,
    #[serde(default)]
    pub viewport_x_position: i32,
    #[serde(default)]
    pub viewport_y_position: i32,
    #[serde(default)]
    pub viewport_x_position_on_canvas: Option<i32>,
    #[serde(default)]
    pub viewport_y_position_on_canvas: Option<i32>,
    pub back_color: Option<String>,
    #[serde(default)]
    pub visual_attribute: Option<String>,
    #[serde(default)]
    pub inherited: Option<InheritanceRef>,
    #[serde(default)]
    pub tab_pages: Vec<TabPageInfo>,
    #[serde(default)]
    pub visible: Option<bool>,
}

impl Default for CanvasInfo {
    fn default() -> Self {
        Self {
            name: String::new(),
            canvas_type: None,
            window_name: None,
            property_class: None,
            raise_on_enter: None,
            width: default_canvas_width(),
            height: default_canvas_height(),
            viewport_width: None,
            viewport_height: None,
            viewport_x_position: 0,
            viewport_y_position: 0,
            viewport_x_position_on_canvas: None,
            viewport_y_position_on_canvas: None,
            back_color: None,
            visual_attribute: None,
            inherited: None,
            tab_pages: Vec::new(),
            visible: None,
        }
    }
}

fn default_canvas_width() -> i32 { 800 }
fn default_canvas_height() -> i32 { 600 }

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize, Default)]
#[serde(rename_all = "camelCase")]
pub struct GraphicInfo {
    pub name: String,
    pub canvas_name: Option<String>,
    pub tab_page_name: Option<String>,
    #[serde(default = "default_graphic_type")]
    pub graphics_type: String,
    pub graphics_text: Option<String>,
    pub frame_title: Option<String>,
    #[serde(default)]
    pub x_position: i32,
    #[serde(default)]
    pub y_position: i32,
    #[serde(default)]
    pub width: i32,
    #[serde(default)]
    pub height: i32,
    pub bevel: Option<String>,
    pub back_color: Option<String>,
    #[serde(default)]
    pub fore_color: Option<String>,
    #[serde(default)]
    pub edge_foreground_color: Option<String>,
    #[serde(default)]
    pub edge_back_color: Option<String>,
    #[serde(default)]
    pub fill_pattern: Option<String>,
    #[serde(default)]
    pub line_width: Option<i32>,
    #[serde(default)]
    pub font_name: Option<String>,
    #[serde(default)]
    pub font_size: Option<i32>,
    #[serde(default)]
    pub font_weight: Option<String>,
    #[serde(default)]
    pub visual_attribute: Option<String>,
    #[serde(default)]
    pub frame_title_fore_color: Option<String>,
    #[serde(default)]
    pub frame_title_back_color: Option<String>,
    #[serde(default)]
    pub frame_title_font_name: Option<String>,
    #[serde(default)]
    pub frame_title_font_size: Option<i32>,
    #[serde(default)]
    pub frame_title_font_weight: Option<String>,
    #[serde(default)]
    pub frame_title_visual_attribute: Option<String>,
    #[serde(default)]
    pub inherited: Option<InheritanceRef>,
    #[serde(default)]
    pub points: Vec<PointInfo>,
    #[serde(default)]
    pub compound_texts: Vec<CompoundTextInfo>,
    #[serde(default)]
    pub children: Vec<GraphicInfo>,
    #[serde(default)]
    pub extra_attrs: BTreeMap<String, String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Default, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct TextSegmentInfo {
    pub name: String,
    #[serde(default)]
    pub text: Option<String>,
    #[serde(default)]
    pub font_name: Option<String>,
    #[serde(default)]
    pub font_size: Option<i32>,
    #[serde(default)]
    pub font_weight: Option<String>,
    #[serde(default)]
    pub font_style: Option<String>,
    #[serde(default)]
    pub font_spacing: Option<String>,
    #[serde(default)]
    pub foreground_color: Option<String>,
    #[serde(default)]
    pub extra_attrs: BTreeMap<String, String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Default, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct CompoundTextInfo {
    pub name: String,
    #[serde(default)]
    pub text_segments: Vec<TextSegmentInfo>,
    #[serde(default)]
    pub extra_attrs: BTreeMap<String, String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Default, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ObjectGroupChildInfo {
    pub name: String,
    #[serde(default)]
    pub subclass_sub_object: Option<bool>,
    #[serde(default)]
    pub object_type: Option<String>,
    #[serde(default)]
    pub program_unit_type: Option<String>,
    #[serde(default)]
    pub extra_attrs: BTreeMap<String, String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Default, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ObjectGroupInfo {
    pub name: String,
    #[serde(default)]
    pub children: Vec<ObjectGroupChildInfo>,
    #[serde(default)]
    pub extra_attrs: BTreeMap<String, String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Default, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct FormReportInfo {
    pub name: String,
    #[serde(default)]
    pub filename: Option<String>,
    #[serde(default)]
    pub execution_mode: Option<String>,
    #[serde(default)]
    pub comm_mode: Option<String>,
    #[serde(default)]
    pub destype: Option<String>,
    #[serde(default)]
    pub desformat: Option<String>,
    #[serde(default)]
    pub desname: Option<String>,
    #[serde(default)]
    pub extra_attrs: BTreeMap<String, String>,
}

fn default_graphic_type() -> String { "Rectangle".to_string() }

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "SCREAMING_SNAKE_CASE")]
pub enum TriggerLevel {
    Form,
    Block,
    Item,
    Menu,
    PropertyClass,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct TriggerInfo {
    pub name: String,
    pub level: TriggerLevel,
    pub block_name: Option<String>,
    pub item_name: Option<String>,
    #[serde(default)]
    pub first_line: String,
    #[serde(default)]
    pub line_count: usize,
    pub inherited: Option<InheritanceRef>,
    #[serde(default)]
    pub text_encoding: TextEncoding,
    pub text_ref: Option<SourceRef>,
    pub xml_ref: Option<SourceRef>,
    /// Forms "Execution Hierarchy" property: `Override` (default), `Before` or `After`.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub execution_hierarchy: Option<String>,
    #[serde(default)]
    pub source_text: Option<String>,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "SCREAMING_SNAKE_CASE")]
pub enum ProgramUnitType {
    Procedure,
    Function,
    PackageSpec,
    PackageBody,
    Unknown,
}

impl ProgramUnitType {
    pub fn from_forms(val: &str) -> Self {
        match val.trim().to_ascii_uppercase().as_str() {
            "PROCEDURE" => ProgramUnitType::Procedure,
            "FUNCTION" => ProgramUnitType::Function,
            "PACKAGE SPEC" | "PACKAGE SPECIFICATION" | "PACKAGE" => ProgramUnitType::PackageSpec,
            "PACKAGE BODY" => ProgramUnitType::PackageBody,
            _ => ProgramUnitType::Unknown,
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ProgramUnitInfo {
    pub name: String,
    #[serde(default = "default_prog_type")]
    pub unit_type: ProgramUnitType,
    #[serde(default)]
    pub line_count: usize,
    #[serde(default)]
    pub first_line: String,
    pub inherited: Option<InheritanceRef>,
    #[serde(default)]
    pub text_encoding: TextEncoding,
    pub text_ref: Option<SourceRef>,
    pub xml_ref: Option<SourceRef>,
    #[serde(default)]
    pub source_text: Option<String>,
}

fn default_prog_type() -> ProgramUnitType { ProgramUnitType::Unknown }

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct AttachedLibraryInfo {
    pub name: String,
    pub library_location: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize, Default)]
#[serde(rename_all = "camelCase")]
pub struct LovInfo {
    pub name: String,
    pub record_group_name: Option<String>,
    /// Column names only (kept for the binary reader/writer); see `mappings` for detail.
    #[serde(default)]
    pub column_mappings: Vec<String>,
    #[serde(default)]
    pub title: Option<String>,
    /// Column mappings with their return items, in LOV column order.
    #[serde(default)]
    pub mappings: Vec<LovColumnMappingInfo>,
    /// `FilterBeforeDisplay`: ask for a filter value before showing the list.
    #[serde(default)]
    pub filter_before_display: Option<bool>,
    /// `AutoRefresh`: re-run the record group query every time the LOV is shown.
    #[serde(default)]
    pub auto_refresh: Option<bool>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize, Default)]
#[serde(rename_all = "camelCase")]
pub struct LovColumnMappingInfo {
    /// LOV column name (matches a record group column).
    pub name: String,
    /// Item that receives the column value when the user picks a row.
    pub return_item: Option<String>,
    pub title: Option<String>,
    pub display_width: Option<i32>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize, Default)]
#[serde(rename_all = "camelCase")]
pub struct RecordGroupInfo {
    pub name: String,
    pub query_text: Option<String>,
    #[serde(default)]
    pub columns: Vec<String>,
    /// `Query` or `Static` (`RecordGroupType`).
    #[serde(default)]
    pub group_type: Option<String>,
    /// Column detail including the rows of a static group.
    #[serde(default)]
    pub column_specs: Vec<RecordGroupColumnInfo>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize, Default)]
#[serde(rename_all = "camelCase")]
pub struct RecordGroupColumnInfo {
    pub name: String,
    pub data_type: Option<String>,
    pub max_length: Option<i32>,
    /// Static data, one value per row in order (`RecordGroupColumnRow`).
    #[serde(default)]
    pub rows: Vec<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize, Default)]
#[serde(rename_all = "camelCase")]
pub struct WindowInfo {
    pub name: String,
    pub title: Option<String>,
    pub modal: Option<bool>,
    pub width: Option<i32>,
    pub height: Option<i32>,
    pub horizontal_toolbar_canvas_name: Option<String>,
    pub vertical_toolbar_canvas_name: Option<String>,
    #[serde(default)]
    pub property_class: Option<String>,
    #[serde(default)]
    pub inherited: Option<InheritanceRef>,
    #[serde(default)]
    pub minimize_allowed: Option<bool>,
    #[serde(default)]
    pub maximize_allowed: Option<bool>,
    #[serde(default)]
    pub resize_allowed: Option<bool>,
    #[serde(default)]
    pub window_style: Option<String>,
    #[serde(default)]
    pub visual_attribute: Option<String>,
    #[serde(default)]
    pub back_color: Option<String>,
    #[serde(default)]
    pub x_position: Option<i32>,
    #[serde(default)]
    pub y_position: Option<i32>,
    #[serde(default)]
    pub close_allowed: Option<bool>,
    #[serde(default)]
    pub hide_on_exit: Option<bool>,
    #[serde(default)]
    pub primary_canvas: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct AlertInfo {
    pub name: String,
    pub message: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub title: Option<String>,
    /// Button labels; Forms shows only the buttons that have a label.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub button1_label: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub button2_label: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub button3_label: Option<String>,
    /// 1, 2 or 3.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub default_button: Option<u8>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ParameterInfo {
    pub name: String,
    pub data_type: Option<String>,
    pub default_value: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize, Default)]
#[serde(rename_all = "camelCase")]
pub struct PropertyClassInfo {
    pub name: String,
    pub item: Option<ItemDml>,
    pub block: Option<BlockDml>,
    pub geometry: Option<ItemGeometry>,
    pub property_class: Option<String>,
    pub inherited: Option<InheritanceRef>,
    #[serde(default)]
    pub style: Option<VisualStyle>,
    #[serde(default)]
    pub item_type: Option<String>,
    #[serde(default)]
    pub prompt: Option<String>,
    #[serde(default)]
    pub label: Option<String>,
    #[serde(default)]
    pub prompt_attachment_edge: Option<String>,
    #[serde(default)]
    pub prompt_attachment_offset: Option<i32>,
    #[serde(default)]
    pub prompt_align: Option<String>,
    #[serde(default)]
    pub items_display: Option<i32>,
    #[serde(default)]
    pub distance_between_records: Option<i32>,
    #[serde(default)]
    pub triggers: Vec<TriggerInfo>,
    #[serde(default)]
    pub smart_class: Option<bool>,
    #[serde(default)]
    pub extra_attrs: BTreeMap<String, String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize, Default)]
#[serde(rename_all = "camelCase")]
pub struct MenuItemInfo {
    pub name: String,
    pub label: Option<String>,
    pub command_type: Option<String>,
    #[serde(default)]
    pub sub_menu_name: Option<String>,
    #[serde(default)]
    pub menu_item_type: Option<String>,
    #[serde(default)]
    pub visible: Option<bool>,
    #[serde(default)]
    pub enabled: Option<bool>,
    #[serde(default)]
    pub magic_item: Option<String>,
    pub command_ref: Option<SourceRef>,
    #[serde(default)]
    pub command_text: Option<String>,
    #[serde(default)]
    pub text_encoding: TextEncoding,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct MenuInfo {
    pub name: String,
    #[serde(default)]
    pub items: Vec<MenuItemInfo>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ObjectLibraryEntry {
    pub name: String,
    pub object_type: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ObjectLibraryTabInfo {
    pub name: String,
    #[serde(default)]
    pub entries: Vec<ObjectLibraryEntry>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ObjectRef {
    pub object_type: String,
    pub name: String,
    pub owner_path: Option<String>,
    pub inherited: Option<InheritanceRef>,
    #[serde(rename = "ref")]
    pub reference: SourceRef,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ModuleIndex {
    pub key: ModuleKey,
    pub forms_version: Option<String>,
    #[serde(default = "default_index_version")]
    pub index_version: i32,
    pub source_file: String,
    pub fingerprint: ModuleFingerprint,
    pub converted_file: String,
    pub parsed_at: String, // ISO 8601 string timestamp
    #[serde(default)]
    pub coordinate: CoordinateInfo,
    #[serde(default)]
    pub blocks: Vec<BlockInfo>,
    #[serde(default)]
    pub triggers: Vec<TriggerInfo>,
    #[serde(default)]
    pub program_units: Vec<ProgramUnitInfo>,
    #[serde(default)]
    pub attached_libraries: Vec<AttachedLibraryInfo>,
    #[serde(default)]
    pub lovs: Vec<LovInfo>,
    #[serde(default)]
    pub record_groups: Vec<RecordGroupInfo>,
    #[serde(default)]
    pub windows: Vec<WindowInfo>,
    #[serde(default)]
    pub canvases: Vec<CanvasInfo>,
    #[serde(default)]
    pub graphics: Vec<GraphicInfo>,
    #[serde(default)]
    pub alerts: Vec<AlertInfo>,
    #[serde(default)]
    pub parameters: Vec<ParameterInfo>,
    #[serde(default)]
    pub visual_attributes: Vec<String>,
    #[serde(default)]
    pub visual_attribute_details: Vec<VisualAttributeInfo>,
    #[serde(default)]
    pub property_classes: Vec<String>,
    #[serde(default)]
    pub property_class_details: Vec<PropertyClassInfo>,
    #[serde(default)]
    pub editors: Vec<String>,
    #[serde(default)]
    pub menu_module: Option<String>,
    #[serde(default)]
    pub menus: Vec<MenuInfo>,
    #[serde(default)]
    pub object_library_tabs: Vec<ObjectLibraryTabInfo>,
    #[serde(default)]
    pub object_refs: Vec<ObjectRef>,
    #[serde(default)]
    pub first_navigation_block_name: Option<String>,
    #[serde(default)]
    pub runtime_comp: Option<String>,
    #[serde(default)]
    pub title: Option<String>,
    #[serde(default)]
    pub console_window: Option<String>,
    #[serde(default)]
    pub horizontal_toolbar_canvas: Option<String>,
    #[serde(default)]
    pub vertical_toolbar_canvas: Option<String>,
    #[serde(default)]
    pub object_groups: Vec<ObjectGroupInfo>,
    #[serde(default)]
    pub form_reports: Vec<FormReportInfo>,
    #[serde(default)]
    pub extra_attrs: BTreeMap<String, String>,
    #[serde(default)]
    pub extra_children: Vec<RawXmlNode>,
}

fn default_index_version() -> i32 { CURRENT_INDEX_VERSION }

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ModuleSummaryDto {
    pub module_name: String,
    pub module_type: String,
    pub title: Option<String>,
    pub forms_version: Option<String>,
    pub block_count: usize,
    pub item_count: usize,
    pub canvas_count: usize,
    pub window_count: usize,
    pub trigger_count: usize,
    pub program_unit_count: usize,
}

impl ModuleIndex {
    pub fn to_summary(&self) -> ModuleSummaryDto {
        let total_items: usize = self.blocks.iter().map(|b| b.items.len()).sum();
        let title = self.windows.iter().find_map(|w| w.title.clone()).unwrap_or_else(|| self.key.name.clone());
        let type_str = match self.key.module_type {
            ModuleType::Form => "FORM",
            ModuleType::Menu => "MENU",
            ModuleType::Library => "LIBRARY",
            ModuleType::ObjectLibrary => "OBJECT_LIBRARY",
            ModuleType::Report => "REPORT",
        };
        ModuleSummaryDto {
            module_name: self.key.name.clone(),
            module_type: type_str.to_string(),
            title: Some(title),
            forms_version: self.forms_version.clone(),
            block_count: self.blocks.len(),
            item_count: total_items,
            canvas_count: self.canvases.len(),
            window_count: self.windows.len(),
            trigger_count: self.triggers.len(),
            program_unit_count: self.program_units.len(),
        }
    }

    pub fn to_payload(self) -> ModuleViewPayload {
        let summary = self.to_summary();
        ModuleViewPayload {
            summary,
            module_index: self,
        }
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ModuleViewPayload {
    pub summary: ModuleSummaryDto,
    pub module_index: ModuleIndex,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct OpenFileRequest {
    pub file_path: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ErrorResponse {
    pub error: String,
    #[serde(default)]
    pub requires_conversion: bool,
    #[serde(default)]
    pub sample_options: Vec<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct CodeResponse {
    pub module_name: String,
    pub path: String,
    pub code: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct XmlSliceResponse {
    pub module_name: String,
    pub start_line: usize,
    pub end_line: usize,
    pub xml: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct EffectiveItemProperties {
    pub width: Option<i32>,
    pub height: Option<i32>,
    pub x_position: i32,
    pub y_position: i32,
    pub prompt: Option<String>,
    pub item_type: Option<String>,
    pub dml: Option<ItemDml>,
    pub resolved_through: Vec<String>,
}
