//! Attribute-level Oracle Forms inheritance for Forms2XML modules.
//!
//! Forms2XML writes only the properties an object overrides. Everything else lives in the object it is
//! subclassed from: a property class in the same module, or an object in an `.olb` / parent form, reached
//! through `ParentName` / `ParentModule` / `ParentFilename` / `ParentType` (or, for children of a subclassed
//! object, `SubclassSubObject`). This module resolves those links once, for every element type, and returns
//! the same XML text with the inherited attributes written into each start tag. Nothing is inserted on a new
//! line, so line numbers still refer to the original file.
//!
//! Precedence per object: own attributes, then the object's own visual attribute, then the same two rules
//! applied to its parent, and so on up the chain.
//!
//! Purpose: Resolve inherited properties of Forms XML before indexing.
//! Key Input Dependencies: quick_xml; a resolver callback that finds parent module files
//! Index: ParentQuery, effective_xml, Node, Doc, Doc::parse, Doc::find, Resolver (load, parent_of, effective,
//!   visual_attribute, expand_visual_attributes, inherited_children, render), parent_tag, stem, file_stem

use oracle_forms_core::error::Result;
use std::collections::{BTreeMap, HashMap, HashSet};
use std::path::PathBuf;

/// A parent module reference: the values of `ParentFilename` and `ParentModule`.
pub struct ParentQuery<'a> {
    pub file: Option<&'a str>,
    pub module: Option<&'a str>,
}

/// Attributes that identify an object (or its link to its parent) and are never inherited.
const IDENTITY: &[&str] = &[
    "Name", "ParentName", "ParentModule", "ParentModuleType", "ParentFilename", "ParentFilepath", "ParentType",
    "SubclassObjectGroup", "SubclassSubObject", "SmartClass", "DirtyInfo", "Comment", "PersistentClientInfoLength",
];

const MAX_DEPTH: usize = 24;
const MAX_MODULES: usize = 24;

#[derive(Debug, Default)]
struct Node {
    tag: String,
    /// Raw (still escaped) attribute values, so decoding stays the reader's job.
    attrs: Vec<(String, String)>,
    parent: Option<usize>,
    children: Vec<usize>,
    /// Byte offset where extra attributes go (before `>` or `/>`).
    attr_pos: usize,
    /// Byte offset of the end tag; equals `attr_pos` for an empty element.
    close_pos: usize,
    empty: bool,
}

impl Node {
    fn attr(&self, name: &str) -> Option<&str> {
        self.attrs.iter().find(|(k, _)| k == name).map(|(_, v)| v.as_str())
    }
    fn name(&self) -> &str {
        self.attr("Name").unwrap_or("")
    }
    fn flag(&self, name: &str) -> bool {
        self.attr(name).is_some_and(|v| v.eq_ignore_ascii_case("true"))
    }
}

#[derive(Debug, Default)]
struct Doc {
    nodes: Vec<Node>,
    by_name: HashMap<(String, String), Vec<usize>>,
    module_name: String,
}

impl Doc {
    fn parse(text: &str) -> Result<Doc> {
        use quick_xml::events::Event;
        let mut reader = quick_xml::Reader::from_str(text);
        let mut doc = Doc::default();
        let mut stack: Vec<usize> = Vec::new();
        loop {
            let start = reader.buffer_position() as usize;
            let event = reader
                .read_event()
                .map_err(|e| oracle_forms_core::error::FormsError::InvalidFormat(format!("XML: {e}")))?;
            let end = reader.buffer_position() as usize;
            match event {
                Event::Start(ref e) | Event::Empty(ref e) => {
                    let empty = matches!(event, Event::Empty(_));
                    let tag = String::from_utf8_lossy(e.name().as_ref()).to_string();
                    let attrs = e
                        .attributes()
                        .flatten()
                        .map(|a| {
                            (
                                String::from_utf8_lossy(a.key.as_ref()).to_string(),
                                String::from_utf8_lossy(&a.value).to_string(),
                            )
                        })
                        .collect();
                    let attr_pos = if empty { end.saturating_sub(2) } else { end.saturating_sub(1) };
                    let id = doc.nodes.len();
                    let node = Node { tag, attrs, parent: stack.last().copied(), children: Vec::new(), attr_pos, close_pos: attr_pos, empty };
                    if let Some(&p) = stack.last() {
                        doc.nodes[p].children.push(id);
                    }
                    if matches!(node.tag.as_str(), "FormModule" | "ObjectLibrary" | "MenuModule") && doc.module_name.is_empty() {
                        doc.module_name = node.name().to_ascii_uppercase();
                    }
                    doc.by_name.entry((node.tag.clone(), node.name().to_ascii_uppercase())).or_default().push(id);
                    doc.nodes.push(node);
                    if !empty {
                        stack.push(id);
                    }
                }
                Event::End(_) => {
                    if let Some(id) = stack.pop() {
                        doc.nodes[id].close_pos = start;
                    }
                }
                Event::Eof => break,
                _ => {}
            }
        }
        Ok(doc)
    }

    /// Objects named `name` with element `tag`; an item is looked up in `owner` (its block) first.
    fn find(&self, tag: &str, name: &str, owner: Option<&str>) -> Option<usize> {
        let list = self.by_name.get(&(tag.to_string(), name.to_ascii_uppercase()))?;
        owner
            .and_then(|o| {
                list.iter().copied().find(|&id| {
                    self.nodes[id].parent.is_some_and(|p| self.nodes[p].name().eq_ignore_ascii_case(o))
                })
            })
            .or_else(|| list.first().copied())
    }

    fn child(&self, id: usize, tag: &str, name: &str) -> Option<usize> {
        self.nodes[id].children.iter().copied().find(|&c| self.nodes[c].tag == tag && self.nodes[c].name().eq_ignore_ascii_case(name))
    }
}

/// Element of a Forms object type number (`ParentType`).
fn parent_tag(code: &str) -> Option<&'static str> {
    Some(match code {
        "1" => "Alert",
        "3" => "Block",
        "4" => "Canvas",
        "14" => "Graphics",
        "15" => "Item",
        "29" => "PropertyClass",
        "39" => "VisualAttribute",
        "41" => "Window",
        _ => return None,
    })
}

fn stem(raw: &str) -> String {
    let base = raw.trim().rsplit(['/', '\\']).next().unwrap_or("");
    let lower = base.to_ascii_lowercase();
    let cut = [".olb", ".fmb", ".mmb", ".xml"].iter().find(|e| lower.ends_with(**e)).map(|e| base.len() - e.len());
    base[..cut.unwrap_or(base.len())].to_ascii_uppercase()
}

fn file_stem(q: &ParentQuery) -> Option<String> {
    [q.file, q.module].into_iter().flatten().map(stem).find(|s| !s.is_empty())
}

type Ref = (usize, usize);
type Attrs = BTreeMap<String, String>;

struct Resolver<'a> {
    docs: Vec<Doc>,
    loaded: HashMap<String, Option<usize>>,
    find_file: &'a dyn Fn(&ParentQuery) -> Option<PathBuf>,
    cache: HashMap<Ref, Attrs>,
}

impl Resolver<'_> {
    fn load(&mut self, q: &ParentQuery) -> Option<usize> {
        let key = file_stem(q)?;
        if let Some(hit) = self.loaded.get(&key) {
            return *hit;
        }
        let doc = if self.docs.len() >= MAX_MODULES {
            None
        } else {
            (self.find_file)(q)
                .and_then(|p| std::fs::read(p).ok())
                .and_then(|b| Doc::parse(&String::from_utf8_lossy(&b)).ok())
        };
        let id = doc.map(|d| {
            self.docs.push(d);
            self.docs.len() - 1
        });
        self.loaded.insert(key, id);
        id
    }

    /// The object `r` is subclassed from.
    fn parent_of(&mut self, r: Ref, depth: usize) -> Option<Ref> {
        if depth > MAX_DEPTH {
            return None;
        }
        let (d, id) = r;
        let node = &self.docs[d].nodes[id];
        let (tag, name) = (node.tag.clone(), node.name().to_string());
        let owner = node.parent;
        let parent_name = node.attr("ParentName").map(str::to_string);
        let Some(parent_name) = parent_name else {
            // Children of a subclassed object inherit from the same-named child of its parent.
            if !node.flag("SubclassSubObject") {
                return None;
            }
            let mut up = self.parent_of((d, owner?), depth + 1);
            let mut hops = 0;
            while let Some((pd, pid)) = up {
                if let Some(c) = self.docs[pd].child(pid, &tag, &name) {
                    return Some((pd, c));
                }
                hops += 1;
                if hops > MAX_DEPTH {
                    return None;
                }
                up = self.parent_of((pd, pid), depth + 1);
            }
            return None;
        };
        let file = node.attr("ParentFilename").filter(|s| !s.is_empty()).map(str::to_string);
        let module = node.attr("ParentModule").filter(|s| !s.is_empty()).map(str::to_string);
        let kind = node.attr("ParentType").map(str::to_string);
        let owner_name = owner.map(|o| self.docs[d].nodes[o].name().to_string());
        let local = file.is_none() && module.as_deref().is_none_or(|m| m.eq_ignore_ascii_case(&self.docs[d].module_name));
        let target = if local { d } else { self.load(&ParentQuery { file: file.as_deref(), module: module.as_deref() })? };
        let doc = &self.docs[target];
        let mut tries: Vec<(String, &str)> = Vec::new();
        match kind.as_deref() {
            // Subclassed through an object group: the parent is the object of the same name.
            Some("23") => tries.push((tag.clone(), name.as_str())),
            Some(code) => {
                if let Some(t) = parent_tag(code) {
                    tries.push((t.to_string(), parent_name.as_str()));
                }
                tries.push((tag.clone(), parent_name.as_str()));
                tries.push(("PropertyClass".into(), parent_name.as_str()));
            }
            None => {
                tries.push(("PropertyClass".into(), parent_name.as_str()));
                tries.push((tag.clone(), parent_name.as_str()));
            }
        }
        tries
            .into_iter()
            .filter_map(|(t, n)| doc.find(&t, n, owner_name.as_deref()))
            .find(|&p| (target, p) != r)
            .map(|p| (target, p))
    }

    /// Own, visual-attribute and inherited attributes of an object.
    fn effective(&mut self, r: Ref, active: &mut HashSet<Ref>) -> Attrs {
        if let Some(hit) = self.cache.get(&r) {
            return hit.clone();
        }
        if active.len() > MAX_DEPTH || !active.insert(r) {
            return Attrs::new();
        }
        let mut out: Attrs = self.docs[r.0].nodes[r.1].attrs.iter().cloned().collect();
        self.expand_visual_attributes(r, &mut out, active);
        if let Some(p) = self.parent_of(r, 0) {
            for (k, v) in self.effective(p, active) {
                if !IDENTITY.contains(&k.as_str()) {
                    out.entry(k).or_insert(v);
                }
            }
        }
        active.remove(&r);
        self.cache.insert(r, out.clone());
        out
    }

    fn visual_attribute(&mut self, doc: usize, name: &str, active: &mut HashSet<Ref>) -> Option<Attrs> {
        if name.is_empty() || name.eq_ignore_ascii_case("DEFAULT") {
            return None;
        }
        let hit = std::iter::once(doc)
            .chain(0..self.docs.len())
            .find_map(|d| self.docs[d].find("VisualAttribute", name, None).map(|id| (d, id)))?;
        Some(self.effective(hit, active))
    }

    /// Fills colours and fonts from the visual attributes the object itself names.
    fn expand_visual_attributes(&mut self, r: Ref, out: &mut Attrs, active: &mut HashSet<Ref>) {
        if self.docs[r.0].nodes[r.1].tag == "VisualAttribute" {
            return;
        }
        const BASE: &[&str] = &["BackColor", "ForegroundColor", "FontName", "FontSize", "FontWeight", "FontStyle"];
        for (link, prefix) in [("VisualAttributeName", ""), ("PromptVisualAttributeName", "Prompt"), ("FrameTitleVisualAttributeName", "FrameTitle")] {
            let Some(name) = out.get(link).cloned() else { continue };
            let Some(va) = self.visual_attribute(r.0, &name, active) else { continue };
            for base in BASE {
                let key = format!("{prefix}{base}");
                if let Some(v) = va.get(&key).or_else(|| va.get(*base)) {
                    if !(prefix == "Prompt" && *base == "BackColor") {
                        out.entry(key).or_insert_with(|| v.clone());
                    }
                }
            }
        }
    }

    /// Children the export left to the parent: drawings and tab pages of canvases, list elements, radio
    /// buttons, record-group and LOV columns. Blocks, items and triggers are always listed by Forms2XML.
    fn inherited_children(&mut self, r: Ref) -> Vec<Ref> {
        let (d, id) = r;
        let wanted: &[&str] = match self.docs[d].nodes[id].tag.as_str() {
            "Canvas" => &["Graphics", "TabPage"],
            "TabPage" => &["Graphics"],
            "Item" => &["ListItemElement", "RadioButton"],
            "RecordGroup" => &["RecordGroupColumn"],
            "LOV" => &["LOVColumnMapping"],
            "Graphics" => &["CompoundText", "Point"],
            "CompoundText" => &["TextSegment"],
            _ => return Vec::new(),
        };
        let mut have: HashSet<(String, String)> = self.docs[d].nodes[id]
            .children
            .iter()
            .map(|&c| (self.docs[d].nodes[c].tag.clone(), self.docs[d].nodes[c].name().to_ascii_uppercase()))
            .collect();
        let own_tags: HashSet<String> = have.iter().map(|(t, _)| t.clone()).collect();
        let mut out = Vec::new();
        let mut up = self.parent_of(r, 0);
        for _ in 0..MAX_DEPTH {
            let Some((pd, pid)) = up else { break };
            for &c in &self.docs[pd].nodes[pid].children {
                let n = &self.docs[pd].nodes[c];
                // Positional lists (no merge): an overriding child list replaces the parent's.
                let positional = matches!(n.tag.as_str(), "ListItemElement" | "RecordGroupColumn" | "Point" | "TextSegment");
                if !wanted.contains(&n.tag.as_str()) || (positional && own_tags.contains(&n.tag)) {
                    continue;
                }
                if have.insert((n.tag.clone(), n.name().to_ascii_uppercase())) {
                    out.push((pd, c));
                }
            }
            up = self.parent_of((pd, pid), 0);
        }
        out
    }

    fn render(&mut self, r: Ref, buf: &mut String, depth: usize) {
        let attrs = self.effective(r, &mut HashSet::new());
        let tag = self.docs[r.0].nodes[r.1].tag.clone();
        buf.push('<');
        buf.push_str(&tag);
        for (k, v) in &attrs {
            // The link back to the parent module is resolved already.
            if !IDENTITY.contains(&k.as_str()) || k == "Name" {
                push_attr(buf, k, v);
            }
        }
        buf.push('>');
        if depth < MAX_DEPTH {
            let mut kids: Vec<Ref> = self.docs[r.0].nodes[r.1].children.iter().map(|&c| (r.0, c)).collect();
            kids.extend(self.inherited_children(r));
            for k in kids {
                self.render(k, buf, depth + 1);
            }
        }
        buf.push_str("</");
        buf.push_str(&tag);
        buf.push('>');
    }
}

fn push_attr(buf: &mut String, name: &str, raw: &str) {
    let v = raw.replace('\r', "").replace('\n', "&#10;").replace('"', "&quot;");
    buf.push(' ');
    buf.push_str(name);
    buf.push_str("=\"");
    buf.push_str(&v);
    buf.push('"');
}

/// `text` with every inherited attribute (and inherited drawing/list child) written in place.
/// Unresolvable parents leave the object as exported.
pub fn effective_xml(text: &str, find_file: &dyn Fn(&ParentQuery) -> Option<PathBuf>) -> Result<String> {
    let doc = Doc::parse(text)?;
    let mut loaded = HashMap::new();
    loaded.insert(doc.module_name.clone(), Some(0));
    let mut res = Resolver { docs: vec![doc], loaded, find_file, cache: HashMap::new() };
    // (position, original bytes replaced, new text)
    let mut inserts: Vec<(usize, usize, String)> = Vec::new();
    for id in 0..res.docs[0].nodes.len() {
        let eff = res.effective((0, id), &mut HashSet::new());
        let kids = res.inherited_children((0, id));
        let node = &res.docs[0].nodes[id];
        let (attr_pos, close_pos, empty, tag) = (node.attr_pos, node.close_pos, node.empty, node.tag.clone());
        let mut extra = String::new();
        for (k, v) in &eff {
            if node.attr(k).is_none() {
                push_attr(&mut extra, k, v);
            }
        }
        let mut body = String::new();
        for k in kids {
            res.render(k, &mut body, 0);
        }
        if empty && !body.is_empty() {
            inserts.push((attr_pos, 2, format!("{extra}>{body}</{tag}>")));
        } else {
            if !extra.is_empty() {
                inserts.push((attr_pos, 0, extra));
            }
            if !body.is_empty() {
                inserts.push((close_pos, 0, body));
            }
        }
    }
    inserts.sort_by_key(|(p, _, _)| *p);
    let mut out = String::with_capacity(text.len() + inserts.iter().map(|(_, _, s)| s.len()).sum::<usize>());
    let mut at = 0;
    for (pos, skip, s) in inserts {
        out.push_str(&text[at..pos]);
        out.push_str(&s);
        at = pos + skip;
    }
    out.push_str(&text[at..]);
    Ok(out)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::fs;

    const LIB: &str = r#"<?xml version="1.0"?><Module xmlns="http://xmlns.oracle.com/Forms"><ObjectLibrary Name="UILIB"><ObjectLibraryTab Name="T">
<VisualAttribute Name="VA_REQ" BackColor="white" ForegroundColor="black" FontName="Arial" FontSize="900" FontWeight="Bold"/>
<VisualAttribute Name="VA_PROMPT" PromptForegroundColor="black" PromptFontName="Arial" PromptFontWeight="Bold"/>
<Item Name="REQ_ITEM" PromptAttachmentEdge="Top" Height="559" VisualAttributeName="VA_REQ" PromptVisualAttributeName="VA_PROMPT"/>
<Canvas Name="CNV_BASE" BackColor="gray" Width="20800" Height="11600"/>
<Window Name="WIN_BASE" WindowStyle="Document" Width="20800"/>
</ObjectLibraryTab></ObjectLibrary></Module>"#;

    const PARENT: &str = r#"<?xml version="1.0"?><Module xmlns="http://xmlns.oracle.com/Forms"><FormModule Name="BASEFORM">
<PropertyClass Name="CLSWIN" Modal="true"/>
<Block Name="PICK" RecordsDisplayCount="10" ParentModule="BASEFORM" ParentName="X"><Item Name="SEL" ItemType="Push Button" Label="Select"><Trigger Name="WHEN-BUTTON-PRESSED" TriggerText="do_it;&amp;#10;"/></Item></Block>
<Canvas Name="CPICK" WindowName="WPICK" Width="20260"><Graphics Name="FRAME1" GraphicsType="Frame" FrameTitle="Choices"/></Canvas>
</FormModule></Module>"#;

    const CHILD: &str = r#"<?xml version="1.0"?><Module xmlns="http://xmlns.oracle.com/Forms"><FormModule Name="CHILD">
<PropertyClass Name="CLSWIN" ParentModule="BASEFORM" ParentName="CLSWIN" ParentFilename="baseform.fmb" ParentType="29" SubclassObjectGroup="true"/>
<Block Name="B"><Item Name="I" Width="100" ParentModule="UILIB" ParentFilename="uilib.olb" ParentName="REQ_ITEM" ParentType="15"/><Item Name="J" FontWeight="Medium" ParentModule="UILIB" ParentFilename="uilib.olb" ParentName="REQ_ITEM" ParentType="15"/></Block>
<Block Name="PICK" ParentModule="BASEFORM" ParentName="PICK" ParentFilename="baseform.fmb" ParentType="3" SubclassObjectGroup="true"><Item Name="SEL" SubclassSubObject="true"><Trigger Name="WHEN-BUTTON-PRESSED" SubclassSubObject="true"/></Item></Block>
<Canvas Name="C1" Width="9500" ParentModule="UILIB" ParentFilename="uilib.olb" ParentName="CNV_BASE" ParentType="4"/>
<Canvas Name="CPICK" ParentModule="BASEFORM" ParentName="CPICK" ParentFilename="baseform.fmb" ParentType="4" SubclassObjectGroup="true"/>
<Window Name="W0" ParentModule="CHILD" ParentName="CLSWIN" ParentType="29"/>
</FormModule></Module>"#;

    fn resolved() -> String {
        let dir = std::env::temp_dir().join(format!("ofw-inherit-{}-{:?}", std::process::id(), std::thread::current().id()));
        fs::create_dir_all(&dir).unwrap();
        fs::write(dir.join("uilib_olb.xml"), LIB).unwrap();
        fs::write(dir.join("baseform_fmb.xml"), PARENT).unwrap();
        let d = dir.clone();
        effective_xml(CHILD, &move |q| {
            let s = file_stem(q)?.to_ascii_lowercase();
            ["olb", "fmb"].iter().map(|e| d.join(format!("{s}_{e}.xml"))).find(|p| p.is_file())
        })
        .unwrap()
    }

    fn node<'a>(d: &'a Doc, tag: &str, name: &str) -> &'a Node {
        &d.nodes[d.find(tag, name, None).unwrap()]
    }

    #[test]
    fn items_inherit_olb_geometry_prompt_and_visual_attribute_and_own_values_win() {
        let d = Doc::parse(&resolved()).unwrap();
        let i = node(&d, "Item", "I");
        assert_eq!((i.attr("Width"), i.attr("Height"), i.attr("PromptAttachmentEdge")), (Some("100"), Some("559"), Some("Top")));
        assert_eq!((i.attr("BackColor"), i.attr("FontName"), i.attr("PromptFontWeight")), (Some("white"), Some("Arial"), Some("Bold")));
        assert_eq!(node(&d, "Item", "J").attr("FontWeight"), Some("Medium"));
        let c = node(&d, "Canvas", "C1");
        assert_eq!((c.attr("Width"), c.attr("Height"), c.attr("BackColor")), (Some("9500"), Some("11600"), Some("gray")));
    }

    #[test]
    fn windows_inherit_through_a_local_class_that_is_itself_subclassed() {
        let d = Doc::parse(&resolved()).unwrap();
        assert_eq!(node(&d, "Window", "W0").attr("Modal"), Some("true"));
    }

    #[test]
    fn sub_objects_of_subclassed_blocks_and_canvases_come_from_the_parent_form() {
        let text = resolved();
        let d = Doc::parse(&text).unwrap();
        let sel = node(&d, "Item", "SEL");
        assert_eq!((sel.attr("ItemType"), sel.attr("Label")), (Some("Push Button"), Some("Select")));
        assert_eq!(node(&d, "Trigger", "WHEN-BUTTON-PRESSED").attr("TriggerText"), Some("do_it;&amp;#10;"));
        assert_eq!(node(&d, "Canvas", "CPICK").attr("WindowName"), Some("WPICK"));
        assert_eq!(node(&d, "Graphics", "FRAME1").attr("FrameTitle"), Some("Choices"));
        assert_eq!(text.lines().count(), CHILD.lines().count(), "line numbers must not move");
    }
}
