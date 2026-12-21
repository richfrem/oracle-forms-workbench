#!/usr/bin/env python3
"""
new_component.py (CLI)
=====================================

Purpose:
    Component factory: scaffolds an Oracle Forms Java bean (for a Bean Area item) from either:
      1. A legacy template kind (--kind): process-bar, page-header, side-nav, blank
         (assets/templates/<kind>/*.java.tmpl, rendered via string.Template).
      2. An architecture profile specification (--spec <json> or --profile lightweight|structured)
         using Jinja2-compatible .j2 templates under assets/templates/profiles/<profile>/.

    Profile A (lightweight): Bean + Painter + Preview + PainterTest + FORMS-USAGE.md.
    Profile B (structured):  Bean + Model + Layout + Painter + Preview + ModelTest + LayoutTest
                             + PainterTest + FORMS-USAGE.md.

Layer: Tooling / Skill Script (building-forms-java-components)

Usage Examples:
    python3 new_component.py --list
    python3 new_component.py --kind process-bar --name ProcessBar --package demo.components --out /tmp/pb
    python3 new_component.py --spec assets/specs/example-lightweight-status.json --out /tmp/status_header
    python3 new_component.py --spec assets/specs/example-structured-timeline.json --out /tmp/timeline

Output / exit codes:
    The files written. 0 = done; 2 = bad arguments, invalid spec, unresolved template token,
    or existing output without --force.

Requirements:
    Python 3.8+ standard library only. Uses jinja2 automatically if installed; otherwise uses
    the built-in strict subset renderer covering {{ var }}, {% if %}/{% else %}/{% endif %},
    and {% for x in list %}/{% endfor %}.
"""

import argparse
import json
import re
import sys
from pathlib import Path
from string import Template
from typing import Any, Dict, List, Optional, Tuple

TEMPLATES = Path(__file__).resolve().parent.parent / "assets" / "templates"
PROFILES_DIR = TEMPLATES / "profiles"

VALID_PROFILES = ("lightweight", "structured")
VALID_DIRECTIONS = ("set", "get")
VALID_PROP_TYPES = ("string", "int", "bool", "float", "list")

JAVA_KEYWORDS = {
    "abstract", "assert", "boolean", "break", "byte", "case", "catch", "char", "class",
    "const", "continue", "default", "do", "double", "else", "enum", "extends", "final",
    "finally", "float", "for", "goto", "if", "implements", "import", "instanceof", "int",
    "interface", "long", "native", "new", "package", "private", "protected", "public",
    "return", "short", "static", "strictfp", "super", "switch", "synchronized", "this",
    "throw", "throws", "transient", "try", "void", "volatile", "while", "record", "var",
}


def kinds() -> List[str]:
    return sorted(p.name for p in TEMPLATES.iterdir() if (p / "kind.json").is_file())


def snake(name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


def _resolve_expr(expr: str, ctx: Dict[str, Any]) -> Any:
    parts = expr.strip().split(".")
    cur: Any = ctx
    for p in parts:
        if isinstance(cur, dict) and p in cur:
            cur = cur[p]
        else:
            raise ValueError(f"Unresolved template variable: {expr!r}")
    return cur


def _eval_cond(cond: str, ctx: Dict[str, Any]) -> bool:
    c = cond.strip()
    if c.startswith("not "):
        return not _eval_cond(c[4:], ctx)
    val = _resolve_expr(c, ctx)
    return bool(val)


def _render_j2_tokens(tokens: List[Tuple[str, str]], ctx: Dict[str, Any]) -> str:
    out: List[str] = []
    i = 0
    n = len(tokens)
    while i < n:
        kind, text = tokens[i]
        if kind == "text":
            out.append(text)
            i += 1
        elif kind == "var":
            val = _resolve_expr(text, ctx)
            out.append(str(val))
            i += 1
        elif kind == "tag":
            stripped = text.strip()
            if stripped.startswith("if "):
                cond = stripped[3:].strip()
                depth = 1
                else_idx = -1
                j = i + 1
                while j < n and depth > 0:
                    if tokens[j][0] == "tag":
                        t = tokens[j][1].strip()
                        if t.startswith("if ") or t.startswith("for "):
                            depth += 1
                        elif t == "endif" or t == "endfor":
                            depth -= 1
                        elif t == "else" and depth == 1:
                            else_idx = j
                    j += 1
                if depth != 0:
                    raise ValueError(f"Unclosed {{% if {cond} %}} block")
                end_idx = j - 1
                if _eval_cond(cond, ctx):
                    branch = tokens[i + 1 : else_idx if else_idx != -1 else end_idx]
                    out.append(_render_j2_tokens(branch, ctx))
                elif else_idx != -1:
                    branch = tokens[else_idx + 1 : end_idx]
                    out.append(_render_j2_tokens(branch, ctx))
                i = end_idx + 1
            elif stripped.startswith("for "):
                m = re.fullmatch(r"for\s+([A-Za-z_][A-Za-z0-9_]*)\s+in\s+([A-Za-z_][A-Za-z0-9_.]*)", stripped)
                if not m:
                    raise ValueError(f"Unsupported for-loop syntax: {stripped!r}")
                loop_var, seq_expr = m.group(1), m.group(2)
                depth = 1
                j = i + 1
                while j < n and depth > 0:
                    if tokens[j][0] == "tag":
                        t = tokens[j][1].strip()
                        if t.startswith("if ") or t.startswith("for "):
                            depth += 1
                        elif t == "endif" or t == "endfor":
                            depth -= 1
                    j += 1
                if depth != 0:
                    raise ValueError(f"Unclosed {{% {stripped} %}} block")
                end_idx = j - 1
                body = tokens[i + 1 : end_idx]
                seq = _resolve_expr(seq_expr, ctx)
                for item in seq:
                    inner = dict(ctx)
                    inner[loop_var] = item
                    out.append(_render_j2_tokens(body, inner))
                i = end_idx + 1
            else:
                raise ValueError(f"Unsupported template tag: {stripped!r}")
        else:
            i += 1
    return "".join(out)


def render_j2(template_text: str, ctx: Dict[str, Any]) -> str:
    """Render a Jinja2 template using jinja2 if available, otherwise strict stdlib renderer."""
    try:
        import jinja2  # type: ignore
        env = jinja2.Environment(
            undefined=jinja2.StrictUndefined,
            trim_blocks=True,
            lstrip_blocks=True,
            autoescape=False,
        )
        rendered = env.from_string(template_text).render(**ctx)
    except ImportError:
        pattern = re.compile(r"(\{\{.*?\}\}|\{%.*?%\})", re.DOTALL)
        raw_parts = pattern.split(template_text)
        tokens: List[Tuple[str, str]] = []
        for idx, part in enumerate(raw_parts):
            if not part:
                continue
            if part.startswith("{{") and part.endswith("}}"):
                tokens.append(("var", part[2:-2]))
            elif part.startswith("{%") and part.endswith("%}"):
                # Trim trailing newline right after block tags for clean Java output
                tokens.append(("tag", part[2:-2]))
                if idx + 1 < len(raw_parts) and raw_parts[idx + 1].startswith("\n"):
                    raw_parts[idx + 1] = raw_parts[idx + 1][1:]
            else:
                tokens.append(("text", part))
        rendered = _render_j2_tokens(tokens, ctx)

    # Hard gate: reject any unresolved Jinja2 delimiters in rendered output
    if re.search(r"\{\{|\}\}|\{%|%\}", rendered):
        raise ValueError("Rendered output contains unresolved template delimiters")
    return rendered


def validate_identifier_class(name: str) -> List[str]:
    errs = []
    if not re.fullmatch(r"[A-Z][A-Za-z0-9]{1,40}", name):
        errs.append(f"name {name!r} must be a CamelCase Java class name (2-41 chars)")
    if name.lower() in JAVA_KEYWORDS:
        errs.append(f"name {name!r} conflicts with a Java keyword")
    return errs


def validate_package(pkg: str) -> List[str]:
    errs = []
    if not re.fullmatch(r"[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)*", pkg):
        errs.append(f"package {pkg!r} must be lowercase and dotted, e.g. demo.components")
    else:
        for seg in pkg.split("."):
            if seg in JAVA_KEYWORDS:
                errs.append(f"package segment {seg!r} is a Java keyword")
    return errs


def validate_spec(spec: Dict[str, Any]) -> List[str]:
    """Validate a profile component specification JSON object."""
    errs: List[str] = []
    required = ["name", "package", "profile", "summary", "interactive", "min_size",
                "visual_states", "native_fallback", "properties", "events"]
    for key in required:
        if key not in spec:
            errs.append(f"missing required field: {key}")
    if errs:
        return errs

    errs += validate_identifier_class(str(spec["name"]))
    errs += validate_package(str(spec["package"]))

    profile = spec["profile"]
    if profile not in VALID_PROFILES:
        errs.append(f"profile {profile!r} must be one of {', '.join(VALID_PROFILES)}")

    jar = spec.get("jar") or (snake(spec["name"]) + ".jar")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+\.jar", str(jar)):
        errs.append(f"jar {jar!r} must be a plain file name ending in .jar")

    if not isinstance(spec["summary"], str) or not spec["summary"].strip():
        errs.append("summary must be a non-empty string")
    if not isinstance(spec["interactive"], bool):
        errs.append("interactive must be a boolean")
    if not isinstance(spec["native_fallback"], str) or not spec["native_fallback"].strip():
        errs.append("native_fallback must be a non-empty string")

    ms = spec["min_size"]
    if not isinstance(ms, dict) or not isinstance(ms.get("width"), int) or not isinstance(ms.get("height"), int):
        errs.append("min_size must have integer width and height")
    elif ms["width"] <= 0 or ms["height"] <= 0:
        errs.append("min_size width and height must be positive")

    ba = spec.get("bean_area")
    if ba is not None:
        if not isinstance(ba, dict) or not isinstance(ba.get("width"), int) or not isinstance(ba.get("height"), int):
            errs.append("bean_area must have integer width and height")
        elif isinstance(ms, dict) and isinstance(ms.get("width"), int) and isinstance(ms.get("height"), int):
            if ba["width"] < ms["width"] or ba["height"] < ms["height"]:
                errs.append("bean_area dimensions must be >= min_size dimensions")

    vs = spec["visual_states"]
    if not isinstance(vs, list) or not vs or not all(isinstance(s, str) and s.strip() for s in vs):
        errs.append("visual_states must be a non-empty list of strings")

    seen_props = set()
    props = spec["properties"]
    if not isinstance(props, list) or not props:
        errs.append("properties must be a non-empty list")
    else:
        for p in props:
            if not isinstance(p, dict):
                errs.append("each property must be an object")
                continue
            pname = str(p.get("name", ""))
            if not re.fullmatch(r"[A-Z][A-Z0-9_]{0,40}", pname):
                errs.append(f"property name {pname!r} must be UPPER_SNAKE_CASE")
            if pname in seen_props:
                errs.append(f"duplicate property name: {pname}")
            seen_props.add(pname)
            if p.get("direction") not in VALID_DIRECTIONS:
                errs.append(f"property {pname}: direction must be 'set' or 'get'")
            if p.get("type") not in VALID_PROP_TYPES:
                errs.append(f"property {pname}: type must be one of {', '.join(VALID_PROP_TYPES)}")

    seen_events = set()
    events = spec["events"]
    if not isinstance(events, list):
        errs.append("events must be a list")
    else:
        for ev in events:
            if not isinstance(ev, dict):
                errs.append("each event must be an object")
                continue
            ename = str(ev.get("name", ""))
            if not re.fullmatch(r"[A-Z][A-Z0-9_]{0,40}", ename):
                errs.append(f"event name {ename!r} must be UPPER_SNAKE_CASE")
            if ename in seen_events:
                errs.append(f"duplicate event name: {ename}")
            seen_events.add(ename)
            params = ev.get("parameters", [])
            if not isinstance(params, list):
                errs.append(f"event {ename}: parameters must be a list")
            else:
                for pr in params:
                    pr_name = pr["name"] if isinstance(pr, dict) else str(pr)
                    if not re.fullmatch(r"[A-Z][A-Z0-9_]{0,40}", pr_name):
                        errs.append(f"event {ename}: parameter {pr_name!r} must be UPPER_SNAKE_CASE")
    return errs


def normalize_spec_for_context(spec: Dict[str, Any]) -> Dict[str, Any]:
    cls = spec["name"]
    pkg = spec["package"]
    jar = spec.get("jar") or (snake(cls) + ".jar")
    min_size = spec["min_size"]
    bean_area = spec.get("bean_area") or dict(min_size)

    norm_events = []
    for ev in spec["events"]:
        norm_params = []
        for p in ev.get("parameters", []):
            if isinstance(p, dict):
                norm_params.append({
                    "name": p["name"],
                    "type": p.get("type", "string"),
                    "meaning": p.get("meaning", ""),
                })
            else:
                norm_params.append({"name": str(p), "type": "string", "meaning": ""})
        norm_events.append({
            "name": ev["name"],
            "parameters": norm_params,
            "param_names_csv": ", ".join(f"`{p['name']}`" for p in norm_params) or "none",
            "meaning": ev.get("meaning", ""),
        })

    norm_props = []
    for p in spec["properties"]:
        norm_props.append({
            "name": p["name"],
            "direction": p["direction"],
            "type": p["type"],
            "default": str(p.get("default", "")),
            "example": str(p.get("example", "")),
            "meaning": p.get("meaning", ""),
        })

    primary_ev = norm_events[0] if norm_events else None
    return {
        "name": cls,
        "class_name": cls,
        "package_name": pkg,
        "fq_class": f"{pkg}.{cls}",
        "item_name": snake(cls).upper(),
        "jar": jar,
        "profile": spec["profile"],
        "summary": spec["summary"],
        "interactive": bool(spec["interactive"]),
        "min_width": min_size["width"],
        "min_height": min_size["height"],
        "bean_width": bean_area["width"],
        "bean_height": bean_area["height"],
        "visual_states": spec["visual_states"],
        "visual_states_csv": ", ".join(spec["visual_states"]),
        "native_fallback": spec["native_fallback"],
        "properties": norm_props,
        "set_properties": [p for p in norm_props if p["direction"] == "set"],
        "events": norm_events,
        "has_events": bool(norm_events),
        "primary_event_name": primary_ev["name"] if primary_ev else "",
        "primary_event_has_param": bool(primary_ev and primary_ev["parameters"]),
        "primary_event_param": primary_ev["parameters"][0]["name"] if (primary_ev and primary_ev["parameters"]) else "",
    }


def scaffold_profile(spec: Dict[str, Any], out: Path, force: bool) -> int:
    errs = validate_spec(spec)
    if errs:
        for e in errs:
            print(f"FAIL  spec: {e}", file=sys.stderr)
        return 2
    if (out / "component.json").exists() and not force:
        print(f"FAIL  {out} already has a component (use --force to regenerate)", file=sys.stderr)
        return 2

    ctx = normalize_spec_for_context(spec)
    profile = spec["profile"]
    tdir = PROFILES_DIR / profile
    if not tdir.is_dir():
        print(f"FAIL  profile template folder missing: {tdir}", file=sys.stderr)
        return 2

    src_dir = out / "src" / Path(*ctx["package_name"].split("."))
    test_dir = out / "test" / Path(*ctx["package_name"].split("."))
    src_dir.mkdir(parents=True, exist_ok=True)
    test_dir.mkdir(parents=True, exist_ok=True)

    file_map = [
        ("Bean.java.j2", src_dir / f"{ctx['class_name']}.java"),
        ("Model.java.j2", src_dir / f"{ctx['class_name']}Model.java"),
        ("Layout.java.j2", src_dir / f"{ctx['class_name']}Layout.java"),
        ("Painter.java.j2", src_dir / f"{ctx['class_name']}Painter.java"),
        ("ComponentPreview.java.j2", src_dir / f"{ctx['class_name']}Preview.java"),
        ("ModelTest.java.j2", test_dir / f"{ctx['class_name']}ModelTest.java"),
        ("LayoutTest.java.j2", test_dir / f"{ctx['class_name']}LayoutTest.java"),
        ("PainterTest.java.j2", test_dir / f"{ctx['class_name']}PainterTest.java"),
        ("FORMS-USAGE.md.j2", out / "FORMS-USAGE.md"),
    ]

    written = []
    for tmpl_name, target in file_map:
        tpath = tdir / tmpl_name
        if not tpath.is_file():
            continue
        rendered = render_j2(tpath.read_text(encoding="utf-8"), ctx)
        target.write_text(rendered, encoding="utf-8")
        written.append(target)

    component = {
        "name": ctx["class_name"],
        "package": ctx["package_name"],
        "class": ctx["fq_class"],
        "profile": profile,
        "jar": ctx["jar"],
        "preview_class": f"{ctx['package_name']}.{ctx['class_name']}Preview",
        "java_release": 17,
        "interactive": ctx["interactive"],
        "min_size": {"width": ctx["min_width"], "height": ctx["min_height"]},
        "bean_area": {"width": ctx["bean_width"], "height": ctx["bean_height"]},
        "visual_states": ctx["visual_states"],
        "native_fallback": ctx["native_fallback"],
        "properties": spec["properties"],
        "events": spec["events"],
        "preview": spec.get("preview", {
            "width": ctx["bean_width"],
            "height": ctx["bean_height"],
            "cases": [],
        }),
    }
    comp_json = out / "component.json"
    comp_json.write_text(json.dumps(component, indent=2) + "\n", encoding="utf-8")
    written.append(comp_json)

    for w in written:
        print(f"wrote {w}")
    print(f"profile: {profile} ({len(written)} files)")
    return 0


def usage_doc(spec: Dict, cls: str, pkg: str, jar: str) -> str:
    """FORMS-USAGE.md for legacy --kind scaffolding."""
    item = "CTL." + snake(cls).upper()
    ba = spec["bean_area"]
    props = "\n".join(f"| `{p['name']}` | {p['direction']} | `{p['example']}` | {p['meaning']} |"
                      for p in spec["properties"])
    sets = "\n".join(f"SET_CUSTOM_PROPERTY('{item}', 1, '{p['name']}', '{p['example']}');"
                     for p in spec["properties"] if p["direction"] == "set")
    gets = "\n".join(f"v_text := GET_CUSTOM_PROPERTY('{item}', 1, '{p['name']}');"
                     for p in spec["properties"] if p["direction"] == "get")
    events = "\n".join(f"| `{e['name']}` | {', '.join('`%s`' % x for x in e['parameters'])} | {e['meaning']} |"
                       for e in spec["events"])
    ev = spec["events"][0] if spec["events"] else {"name": "EVENT", "parameters": ["VALUE"]}
    reads = "\n".join(f"  GET_PARAMETER_ATTR(v_params, '{p}', v_type, v_{p.lower()});" for p in ev["parameters"])
    decls = "\n".join(f"  v_{p.lower()} VARCHAR2(200);" for p in ev["parameters"])
    return f"""# {cls}: how a form uses it

Generated by `building-forms-java-components` (kind `{spec['kind']}`). {spec['summary']}

| | |
|---|---|
| Implementation Class | `{pkg}.{cls}` |
| Jar | `{jar}` (listed in the `archive` of the formsweb.cfg section the app runs with) |
| Suggested size | {ba['width']} x {ba['height']} pixels |

## 1. The Bean Area item (Forms XML)

```xml
<Item Name="{snake(cls).upper()}" ItemType="Bean Area" ImplementationClass="{pkg}.{cls}"
      CanvasName="CV" XPosition="24" YPosition="64" Width="{ba['width']}" Height="{ba['height']}"
      KeyboardNavigable="false"/>
```

Put it in a control (non-database) block with one record.

## 2. Properties (PL/SQL to Java and back)

| Property | Direction | Example | Meaning |
|---|---|---|---|
{props}

```sql
{sets}
{gets}
```

Set properties after the form has started (WHEN-NEW-FORM-INSTANCE or later); the bean does not exist
in PRE-FORM. Values are strings.

## 3. Events (Java to PL/SQL)

| Event | Parameters | Meaning |
|---|---|---|
{events}

WHEN-CUSTOM-ITEM-EVENT on the Bean Area item:

```sql
DECLARE
  v_params ParamList := GET_PARAMETER_LIST(:SYSTEM.CUSTOM_ITEM_EVENT_PARAMETERS);
  v_type   NUMBER;
{decls}
BEGIN
  IF :SYSTEM.CUSTOM_ITEM_EVENT = '{ev['name']}' THEN
{reads}
    -- react here; keep rules in the database
  END IF;
END;
```
"""


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Scaffold an Oracle Forms Java bean from a kind or profile spec.")
    ap.add_argument("--kind")
    ap.add_argument("--spec", help="Path to a component-spec JSON file (uses .j2 profile templates)")
    ap.add_argument("--profile", choices=VALID_PROFILES, help="Override or select lightweight/structured profile")
    ap.add_argument("--name")
    ap.add_argument("--package")
    ap.add_argument("--jar")
    ap.add_argument("--out")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args(argv)

    if a.list:
        print("Template kinds (--kind):")
        for k in kinds():
            print(f"  {k:14} {json.loads((TEMPLATES / k / 'kind.json').read_text())['summary']}")
        print("Architecture profiles (--spec / --profile):")
        print("  lightweight    Profile A: Bean + Painter + Preview + PainterTest (headers, badges, indicators)")
        print("  structured     Profile B: Bean + Model + Layout + Painter + Preview + Model/Layout/Painter tests")
        return 0

    if a.spec:
        if not a.out:
            ap.error("--out is required with --spec")
        spec_path = Path(a.spec)
        if not spec_path.is_file():
            print(f"FAIL  spec file not found: {spec_path}", file=sys.stderr)
            return 2
        try:
            spec = json.loads(spec_path.read_text(encoding="utf-8"))
        except ValueError as ex:
            print(f"FAIL  invalid JSON in {spec_path}: {ex}", file=sys.stderr)
            return 2
        if a.profile:
            spec["profile"] = a.profile
        if a.name:
            spec["name"] = a.name
        if a.package:
            spec["package"] = a.package
        if a.jar:
            spec["jar"] = a.jar
        return scaffold_profile(spec, Path(a.out), a.force)

    if a.profile and not a.kind:
        if not (a.name and a.package and a.out):
            ap.error("--name, --package and --out are required with --profile")
        default_spec_name = ("example-lightweight-status.json" if a.profile == "lightweight"
                             else "example-structured-timeline.json")
        spec = json.loads((TEMPLATES.parent / "specs" / default_spec_name).read_text(encoding="utf-8"))
        spec["name"] = a.name
        spec["package"] = a.package
        spec["profile"] = a.profile
        spec["jar"] = a.jar or (snake(a.name) + ".jar")
        return scaffold_profile(spec, Path(a.out), a.force)

    if not (a.kind and a.name and a.package and a.out):
        ap.error("Provide either --spec <json> --out <dir>, --profile <p> --name <N> --package <P> --out <dir>, "
                 "or --kind <k> --name <N> --package <P> --out <dir>")
    if a.kind not in kinds():
        print(f"FAIL  unknown kind {a.kind}; choose from {', '.join(kinds())}", file=sys.stderr)
        return 2
    errs = validate_identifier_class(a.name) + validate_package(a.package)
    if errs:
        for e in errs:
            print(f"FAIL  {e}", file=sys.stderr)
        return 2
    jar = a.jar or snake(a.name) + ".jar"
    if not re.fullmatch(r"[A-Za-z0-9_.-]+\.jar", jar):
        print("FAIL  --jar must be a plain file name ending in .jar", file=sys.stderr)
        return 2
    out = Path(a.out)
    if (out / "component.json").exists() and not a.force:
        print(f"FAIL  {out} already has a component (use --force to regenerate)", file=sys.stderr)
        return 2

    spec = json.loads((TEMPLATES / a.kind / "kind.json").read_text())
    values = {"PACKAGE": a.package, "CLASS": a.name}
    src = out / "src" / Path(*a.package.split("."))
    src.mkdir(parents=True, exist_ok=True)
    written = []
    for tmpl in sorted((TEMPLATES / a.kind).glob("*.java.tmpl")):
        target = src / tmpl.name.replace("__CLASS__", a.name)[:-len(".tmpl")]
        target.write_text(Template(tmpl.read_text()).substitute(values))
        written.append(target)
    component = {
        "name": a.name, "package": a.package, "class": f"{a.package}.{a.name}", "kind": a.kind, "jar": jar,
        "preview_class": f"{a.package}.{a.name}Preview", "java_release": 17,
        "bean_area": spec["bean_area"], "properties": spec["properties"], "events": spec["events"],
        "preview": spec["preview"],
    }
    (out / "component.json").write_text(json.dumps(component, indent=2) + "\n")
    (out / "FORMS-USAGE.md").write_text(usage_doc(spec, a.name, a.package, jar))
    written += [out / "component.json", out / "FORMS-USAGE.md"]
    for w in written:
        print(f"wrote {w}")
    print(f"next: python3 {Path(__file__).parent / 'build_component.py'} {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
