#!/usr/bin/env python3
"""1.19.2 HOI4 Grounding Layer: extract structured APIs, enums, and UI tokens
from the local vanilla installation (/mnt/windows_e/Hearts of Iron IV) and
provide a deterministic query CLI.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hoi4_parser import AssignmentNode, BareValueNode, BlockNode, parse_pdx_file

REPO = Path(__file__).resolve().parent.parent
DEFAULT_VANILLA = Path(os.environ.get("HOI4_VANILLA", "/mnt/windows_e/Hearts of Iron IV"))
API_OUT = REPO / "docs" / "hoi4-modding" / "api_1.19.2.json"
SCHEMA_PATH = REPO / "docs" / "hoi4-modding" / "schema.json"


def read_text(path: Path) -> str:
    return path.read_bytes().decode("utf-8-sig", errors="replace")


def parse_effects_or_triggers(path: Path) -> dict[str, dict]:
    """Parse effects_documentation.md or triggers_documentation.md."""
    text = read_text(path)
    toc_scopes: dict[str, set[str]] = {}
    in_toc_scope: str | None = None
    body_start = len(text)

    lines = text.splitlines()
    # First pass: locate body start (first `## <lowercase/name>` that isn't TOC or `## Effects/Triggers for scope`)
    entries: dict[str, dict] = {}
    current_name: str | None = None
    buf: list[str] = []

    def flush():
        if not current_name:
            return
        block = "\n".join(buf).strip()
        scopes: list[str] = []
        targets: list[str] = []
        desc_lines: list[str] = []
        in_code = False
        for bline in block.splitlines():
            m_sc = re.match(r'^\*\s*Supported Scopes:\s*(.+)$', bline.strip())
            m_tg = re.match(r'^\*\s*Supported Targets:\s*(.+)$', bline.strip())
            if m_sc:
                scopes = [s.strip() for s in m_sc.group(1).split(",") if s.strip()]
                continue
            if m_tg:
                t_raw = m_tg.group(1).strip()
                targets = [] if t_raw.lower() == "none" else [t.strip() for t in t_raw.split(",") if t.strip()]
                continue
            desc_lines.append(bline)
        # Merge with TOC scopes if present
        merged_scopes = sorted(set(scopes) | toc_scopes.get(current_name, set()))
        entries[current_name] = {
            "name": current_name,
            "scopes": merged_scopes,
            "targets": targets,
            "doc": "\n".join(desc_lines).strip(),
        }

    for line in lines:
        m_toc_scope = re.match(r'^## (?:Effects|Triggers) for scope (.+)$', line.strip())
        if m_toc_scope:
            in_toc_scope = m_toc_scope.group(1).strip()
            continue
        if in_toc_scope and line.startswith("* ["):
            name = line[3 : line.index("]")]
            toc_scopes.setdefault(name, set()).add(in_toc_scope)
            continue
        m_entry = re.match(r'^##\s+(.+?)\s*$', line)
        if m_entry:
            heading = m_entry.group(1)
            if heading in ("Table of Content",):
                continue
            in_toc_scope = None
            flush()
            current_name = heading
            buf = []
            continue
        if current_name is not None:
            buf.append(line)
    flush()
    return entries


def parse_modifiers(path: Path) -> tuple[dict[str, dict], list[dict]]:
    """Parse modifiers_documentation.md into concrete modifiers and template patterns."""
    text = read_text(path)
    toc_cats: dict[str, set[str]] = {}
    in_toc_cat: str | None = None
    raw_entries: list[tuple[str, list[str]]] = []
    cur_heading: str | None = None
    buf: list[str] = []

    for line in text.splitlines():
        m_toc = re.match(r'^## Modifiers for scope (.+)$', line.strip())
        if m_toc:
            in_toc_cat = m_toc.group(1).strip()
            continue
        if in_toc_cat and line.startswith("* ["):
            name = line[3 : line.index("]")]
            toc_cats.setdefault(name, set()).add(in_toc_cat)
            continue
        m_head = re.match(r'^##\s+(.+?)\s*$', line)
        if m_head:
            heading = m_head.group(1).strip()
            if heading == "Table of Content":
                continue
            in_toc_cat = None
            if cur_heading is not None:
                raw_entries.append((cur_heading, buf))
            cur_heading = heading
            buf = []
            continue
        if cur_heading is not None:
            buf.append(line)
    if cur_heading is not None:
        raw_entries.append((cur_heading, buf))

    concrete: dict[str, dict] = {}
    templates: list[dict] = []

    for heading, lines in raw_entries:
        # Strip <span id="..."></span>
        clean_name = re.sub(r'<span[^>]*>.*?</span>', '', heading).strip()
        desc = ""
        decimals: int | None = None
        cats: list[str] = []
        mod_types: list[str] = []
        for l in lines:
            s = l.strip()
            m_d = re.match(r'^\*\s*\*\*Description\*\*:\s*(.+)$', s)
            if m_d:
                desc = m_d.group(1).strip()
                continue
            m_dec = re.match(r'^\*\s*Number with (\d+) decimal places', s)
            if m_dec:
                decimals = int(m_dec.group(1))
                continue
            m_cat = re.match(r'^\*\s*\*\*Categories\*\*:\s*(.+)$', s)
            if m_cat:
                cats = [c.strip() for c in m_cat.group(1).split(",") if c.strip()]
                continue
            m_mt = re.match(r'^\*\s*\*\*Modified types\*\*:\s*(.+)$', s)
            if m_mt:
                mod_types = [t.strip() for t in m_mt.group(1).split(",") if t.strip()]
                continue

        merged_cats = sorted(set(cats) | toc_cats.get(clean_name, set()))
        if "<" in clean_name and ">" in clean_name:
            # Template modifier e.g. <Ideology>_drift, state_resource_<Resource>, state_repair_speed_<Building>_factor
            m_tpl = re.match(r'^(.*?)<[^>]+>(.*)$', clean_name)
            prefix = m_tpl.group(1) if m_tpl else ""
            suffix = m_tpl.group(2) if m_tpl else ""
            templates.append({
                "pattern": clean_name,
                "prefix": prefix,
                "suffix": suffix,
                "categories": merged_cats,
                "decimals": decimals,
                "description": desc,
                "modified_types": mod_types,
            })
            # Expand all concrete instances listed in Modified types
            for mt in mod_types:
                full = f"{prefix}{mt}{suffix}"
                concrete[full] = {
                    "name": full,
                    "categories": merged_cats,
                    "decimals": decimals,
                    "description": desc,
                    "from_template": clean_name,
                }
        else:
            concrete[clean_name] = {
                "name": clean_name,
                "categories": merged_cats,
                "decimals": decimals,
                "description": desc,
            }
    return concrete, templates


def parse_dynamic_variables(path: Path) -> dict[str, dict]:
    text = read_text(path)
    out: dict[str, dict] = {}
    scope: str | None = None
    cur_name: str | None = None
    desc_lines: list[str] = []

    def flush():
        if cur_name and scope:
            entry = out.setdefault(cur_name, {"name": cur_name, "scopes": [], "description": ""})
            if scope not in entry["scopes"]:
                entry["scopes"].append(scope)
            d = "\n".join(desc_lines).strip()
            if d and not entry["description"]:
                entry["description"] = d

    for line in text.splitlines():
        m_sc = re.match(r'^## Dynamic variables for scope (.+)$', line.strip())
        if m_sc:
            flush()
            cur_name = None
            desc_lines = []
            scope = m_sc.group(1).strip()
            continue
        m_var = re.match(r'^###\s+(.+)$', line.strip())
        if m_var and scope:
            flush()
            cur_name = m_var.group(1).strip()
            desc_lines = []
            continue
        if cur_name is not None:
            desc_lines.append(line)
    flush()
    return out


def parse_simple_doc_sections(path: Path) -> dict[str, str]:
    """Parse ## <heading> sections from math/collection/loc_formatter docs."""
    text = read_text(path)
    out: dict[str, str] = {}
    cur: str | None = None
    buf: list[str] = []
    for line in text.splitlines():
        m = re.match(r'^##\s+(.+)$', line.strip())
        if m:
            h = m.group(1).strip()
            if h == "Table of Content":
                continue
            if cur is not None:
                out[cur] = "\n".join(buf).strip()
            cur = h
            buf = []
            continue
        if cur is not None:
            buf.append(line)
    if cur is not None:
        out[cur] = "\n".join(buf).strip()
    return out


def parse_script_enums(path: Path) -> dict[str, list[str]]:
    root, _ = parse_pdx_file(str(path))
    enums: dict[str, list[str]] = {}
    for item in root.assignments():
        if isinstance(item.value, BlockNode):
            vals = [b.value for b in item.value.bare_values()]
            enums[item.key] = vals
    return enums


def parse_on_actions(vanilla: Path) -> dict[str, list[str]]:
    doc_path = vanilla / "common" / "on_actions" / "_documentation.md"
    doc_hooks: list[str] = []
    if doc_path.is_file():
        for line in read_text(doc_path).splitlines():
            m = re.match(r'^-\s*`([^`]+)`', line.strip())
            if m:
                doc_hooks.append(m.group(1))
    file_hooks: set[str] = set()
    oa_dir = vanilla / "common" / "on_actions"
    if oa_dir.is_dir():
        for p in sorted(oa_dir.glob("*.txt")):
            root, _ = parse_pdx_file(str(p))
            oa_blk = root.get("on_actions")
            if isinstance(oa_blk, BlockNode):
                for a in oa_blk.assignments():
                    file_hooks.add(a.key)
    return {
        "documented": doc_hooks,
        "vanilla_defined": sorted(file_hooks),
        "all": sorted(set(doc_hooks) | file_hooks),
    }


def parse_scripted_gui_spec(vanilla: Path) -> dict[str, list[str]]:
    doc_path = vanilla / "common" / "scripted_guis" / "_documentation.md"
    if not doc_path.is_file():
        return {}
    text = read_text(doc_path)
    tokens: list[str] = []
    m_tok = re.search(r'# token must be one of the following:[ \t]*\r?\n[ \t]*#\s*(.+)', text)
    if m_tok:
        tokens = [t.strip() for t in m_tok.group(1).split(",") if t.strip()]
    ctx_types = re.findall(r'#\s*([a-z_]+(?:_context|_category|_action|_mapicon))\s*#', text)
    ai_scopes: list[str] = []
    m_ai = re.search(r'# possible values are:[ \t]*\r?\n[ \t]*#\s*(.+)', text)
    if m_ai:
        ai_scopes = [t.strip() for t in m_ai.group(1).split(",") if t.strip()]
    return {
        "context_types": sorted(set(ctx_types)),
        "parent_window_tokens": tokens,
        "ai_test_scopes": ai_scopes,
    }


def collect_vanilla_databases(vanilla: Path) -> dict:
    db: dict = {}

    # Buildings
    buildings: dict[str, dict] = {}
    bdir = vanilla / "common" / "buildings"
    if bdir.is_dir():
        for p in sorted(bdir.glob("*.txt")):
            root, _ = parse_pdx_file(str(p))
            blk = root.get("buildings")
            if isinstance(blk, BlockNode):
                for a in blk.assignments():
                    if isinstance(a.value, BlockNode):
                        b_info = {
                            "provincial": a.value.get("provincial") is not None
                            or any(x.key == "province_max" for x in a.value.assignments())
                            or any(
                                isinstance(x.value, BlockNode) and x.value.get("province_max") is not None
                                for x in a.value.get_all("level_cap")
                            ),
                            "only_coastal": any(x.key == "only_costal" for x in a.value.assignments()),
                        }
                        buildings[a.key] = b_info
    db["buildings"] = buildings

    # Ideologies
    ideologies: dict[str, list[str]] = {}
    idir = vanilla / "common" / "ideologies"
    if idir.is_dir():
        for p in sorted(idir.glob("*.txt")):
            root, _ = parse_pdx_file(str(p))
            blk = root.get("ideologies")
            if isinstance(blk, BlockNode):
                for group in blk.assignments():
                    if isinstance(group.value, BlockNode):
                        subs: list[str] = []
                        types_blk = group.value.get("types")
                        if isinstance(types_blk, BlockNode):
                            subs = [s.key for s in types_blk.assignments()]
                        ideologies[group.key] = subs
    db["ideologies"] = ideologies

    # State categories
    state_cats: dict[str, int] = {}
    scdir = vanilla / "common" / "state_category"
    if scdir.is_dir():
        for p in sorted(scdir.glob("*.txt")):
            root, _ = parse_pdx_file(str(p))
            blk = root.get("state_categories")
            if isinstance(blk, BlockNode):
                for a in blk.assignments():
                    if isinstance(a.value, BlockNode):
                        slots = a.value.get("local_building_slots")
                        state_cats[a.key] = int(slots.value) if isinstance(slots, BareValueNode) and slots.value.isdigit() else 0
    db["state_categories"] = state_cats

    # Resources
    resources: list[str] = []
    rdir = vanilla / "common" / "resources"
    if rdir.is_dir():
        for p in sorted(rdir.glob("*.txt")):
            root, _ = parse_pdx_file(str(p))
            blk = root.get("resources")
            if isinstance(blk, BlockNode):
                resources.extend(a.key for a in blk.assignments())
    db["resources"] = resources

    # Country tags + tag aliases
    tags: list[str] = []
    tdir = vanilla / "common" / "country_tags"
    if tdir.is_dir():
        for p in sorted(tdir.glob("*.txt")):
            root, _ = parse_pdx_file(str(p))
            tags.extend(a.key for a in root.assignments() if re.match(r'^[A-Z0-9]{3}$', a.key))
    tadir = vanilla / "common" / "country_tag_aliases"
    if tadir.is_dir():
        for p in sorted(tadir.glob("*.txt")):
            root, _ = parse_pdx_file(str(p))
            tags.extend(a.key for a in root.assignments() if re.match(r'^[A-Z0-9]{3}$', a.key))
    db["country_tags"] = sorted(set(tags))

    # Modifier definitions
    mod_defs: list[str] = []
    mdir = vanilla / "common" / "modifier_definitions"
    if mdir.is_dir():
        for p in sorted(mdir.glob("*.txt")):
            root, _ = parse_pdx_file(str(p))
            mod_defs.extend(a.key for a in root.assignments())
    db["modifier_definitions"] = sorted(set(mod_defs))

    # Vanilla events, ideas, characters, scripted_effects, scripted_triggers, dynamic_modifiers
    v_events: set[str] = set()
    edir = vanilla / "events"
    if edir.is_dir():
        for p in edir.rglob("*.txt"):
            txt = read_text(p)
            v_events.update(re.findall(r'^\s*id\s*=\s*([A-Za-z0-9_]+\.\d+)', txt, re.M))
    db["vanilla_events"] = sorted(v_events)

    v_ideas: set[str] = set()
    iddir = vanilla / "common" / "ideas"
    if iddir.is_dir():
        for p in iddir.rglob("*.txt"):
            root, _ = parse_pdx_file(str(p))
            ib = root.get("ideas")
            if isinstance(ib, BlockNode):
                for cat in ib.assignments():
                    if isinstance(cat.value, BlockNode):
                        v_ideas.update(i.key for i in cat.value.assignments())
    db["vanilla_ideas"] = sorted(v_ideas)

    v_se: set[str] = set()
    sedir = vanilla / "common" / "scripted_effects"
    if sedir.is_dir():
        for p in sedir.rglob("*.txt"):
            root, _ = parse_pdx_file(str(p))
            v_se.update(a.key for a in root.assignments())
    db["vanilla_scripted_effects"] = sorted(v_se)

    v_st: set[str] = set()
    stdir = vanilla / "common" / "scripted_triggers"
    if stdir.is_dir():
        for p in stdir.rglob("*.txt"):
            root, _ = parse_pdx_file(str(p))
            v_st.update(a.key for a in root.assignments())
    db["vanilla_scripted_triggers"] = sorted(v_st)

    v_dm: set[str] = set()
    dmdir = vanilla / "common" / "dynamic_modifiers"
    if dmdir.is_dir():
        for p in dmdir.rglob("*.txt"):
            root, _ = parse_pdx_file(str(p))
            v_dm.update(a.key for a in root.assignments())
    db["vanilla_dynamic_modifiers"] = sorted(v_dm)

    v_chars: set[str] = set()
    cdir_ch = vanilla / "common" / "characters"
    if cdir_ch.is_dir():
        for p in cdir_ch.rglob("*.txt"):
            root, _ = parse_pdx_file(str(p))
            cb = root.get("characters")
            if isinstance(cb, BlockNode):
                v_chars.update(a.key for a in cb.assignments())
    db["vanilla_characters"] = sorted(v_chars)

    # Interface fonts & core sprites
    fonts: set[str] = set()
    sprites: set[str] = set()
    ifdir = vanilla / "interface"
    if ifdir.is_dir():
        for p in ifdir.rglob("*.gfx"):
            txt = read_text(p)
            sprites.update(re.findall(r'name\s*=\s*"([^"]+)"', txt))
            # fonts in bitmapfonts
            for m in re.finditer(r'bitmapfont\s*=\s*\{[^}]*?name\s*=\s*"([^"]+)"', txt, re.S):
                fonts.add(m.group(1))
        for p in ifdir.glob("*.gui"):
            txt = read_text(p)
            fonts.update(re.findall(r'font\s*=\s*"([^"]+)"', txt))
    db["vanilla_fonts"] = sorted(fonts)
    db["vanilla_sprites"] = sorted(sprites)

    # Common subsystem inventory
    cdir = vanilla / "common"
    subsystems = []
    for entry in sorted(cdir.iterdir(), key=lambda x: x.name.lower()):
        if entry.is_dir():
            cnt = sum(1 for _ in entry.rglob("*") if _.is_file())
            subsystems.append({"name": entry.name, "kind": "dir", "files": cnt})
        else:
            subsystems.append({"name": entry.name, "kind": "file", "files": 1})
    db["common_subsystems"] = subsystems
    return db


def build_api(vanilla: Path) -> dict:
    doc_dir = vanilla / "documentation"
    if not doc_dir.is_dir():
        raise SystemExit(f"Documentation directory not found: {doc_dir}")

    version = "unknown"
    launcher = vanilla / "launcher-settings.json"
    if launcher.is_file():
        try:
            version = json.loads(read_text(launcher)).get("version", version)
        except Exception:
            pass

    effects = parse_effects_or_triggers(doc_dir / "effects_documentation.md")
    triggers = parse_effects_or_triggers(doc_dir / "triggers_documentation.md")
    modifiers, mod_templates = parse_modifiers(doc_dir / "modifiers_documentation.md")
    dynvars = parse_dynamic_variables(doc_dir / "dynamic_variables_documentation.md")
    math_fns = parse_simple_doc_sections(doc_dir / "script_math_functions.md")
    coll_inputs = parse_simple_doc_sections(doc_dir / "script_collection_input.md")
    coll_ops = parse_simple_doc_sections(doc_dir / "script_collection_operator.md")
    loc_formatters = parse_simple_doc_sections(doc_dir / "loc_formatter_documentation.md")
    console_cmds = parse_simple_doc_sections(doc_dir / "console_commands_documentation.md")

    enums = parse_script_enums(vanilla / "common" / "script_enums.txt")
    on_actions = parse_on_actions(vanilla)
    sgui_spec = parse_scripted_gui_spec(vanilla)
    vanilla_db = collect_vanilla_databases(vanilla)

    payload = {
        "game": "hearts_of_iron_iv",
        "version": version,
        "vanilla_path": str(vanilla),
        "fixed_point": {
            "min": -2147483.648,
            "max": 2147483.647,
            "note": "Conservative project numeric budget. Engine precision and ranges depend on the command; a729 preserves 0.05/100*50 = 0.025.",
        },
        "counts": {
            "effects": len(effects),
            "triggers": len(triggers),
            "modifiers_concrete": len(modifiers),
            "modifier_templates": len(mod_templates),
            "dynamic_variables": len(dynvars),
            "math_functions": len(math_fns),
            "on_actions": len(on_actions.get("all", [])),
            "vanilla_sprites": len(vanilla_db.get("vanilla_sprites", [])),
            "vanilla_tags": len(vanilla_db.get("country_tags", [])),
        },
        "effects": effects,
        "triggers": triggers,
        "modifiers": modifiers,
        "modifier_templates": mod_templates,
        "dynamic_variables": dynvars,
        "math_functions": math_fns,
        "collection_inputs": coll_inputs,
        "collection_operators": coll_ops,
        "loc_formatters": loc_formatters,
        "console_commands": console_cmds,
        "script_enums": enums,
        "on_actions": on_actions,
        "scripted_gui_spec": sgui_spec,
        "vanilla_db": vanilla_db,
    }
    return payload


def update_schema_json(api: dict) -> None:
    if not SCHEMA_PATH.is_file():
        return
    schema = json.loads(read_text(SCHEMA_PATH))
    schema["version"] = "1.19.2"
    schema["full_version"] = api["version"]
    schema["generated_from"] = api["vanilla_path"]
    schema["api_grounding_file"] = "docs/hoi4-modding/api_1.19.2.json"
    schema["fixed_point_limits"] = api["fixed_point"]
    schema.setdefault("enums_1_19_2", {})
    schema["enums_1_19_2"] = {
        "ideologies": api["vanilla_db"]["ideologies"],
        "resources": api["vanilla_db"]["resources"],
        "state_categories": api["vanilla_db"]["state_categories"],
        "buildings": sorted(api["vanilla_db"]["buildings"].keys()),
        "advisor_slots": api["script_enums"].get("script_enum_advisor_slot_type", []),
        "scripted_gui": api["scripted_gui_spec"],
    }
    SCHEMA_PATH.write_text(json.dumps(schema, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def cmd_build(args: argparse.Namespace) -> int:
    vanilla = Path(args.vanilla)
    api = build_api(vanilla)
    API_OUT.parent.mkdir(parents=True, exist_ok=True)
    API_OUT.write_text(json.dumps(api, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    update_schema_json(api)
    print(f"Built {API_OUT.relative_to(REPO)} ({api['version']})")
    for k, v in api["counts"].items():
        print(f"  {k:22s}: {v}")
    return 0


def cmd_query(args: argparse.Namespace) -> int:
    if not API_OUT.is_file():
        print(f"Missing {API_OUT}; run `build` first.", file=sys.stderr)
        return 2
    api = json.loads(read_text(API_OUT))
    kw = args.keyword.lower()
    scope_filter = args.scope.upper() if args.scope else None
    kinds = [args.kind] if args.kind else ["effect", "trigger", "modifier", "dynvar", "on_action", "enum"]
    shown = 0
    limit = args.limit

    def print_item(kind: str, name: str, scopes: list[str], extra: str = ""):
        nonlocal shown
        if shown >= limit:
            return
        sc_str = ",".join(scopes) if scopes else "-"
        print(f"[{kind}] {name}  (scopes: {sc_str})")
        if extra:
            for line in extra.splitlines()[:4]:
                print(f"    {line}")
        shown += 1

    if "effect" in kinds:
        for name, info in sorted(api["effects"].items()):
            if kw in name.lower() or (args.search_doc and kw in info.get("doc", "").lower()):
                if scope_filter and scope_filter not in [s.upper() for s in info.get("scopes", [])]:
                    continue
                print_item("effect", name, info.get("scopes", []), info.get("doc", ""))
    if "trigger" in kinds:
        for name, info in sorted(api["triggers"].items()):
            if kw in name.lower() or (args.search_doc and kw in info.get("doc", "").lower()):
                if scope_filter and scope_filter not in [s.upper() for s in info.get("scopes", [])]:
                    continue
                print_item("trigger", name, info.get("scopes", []), info.get("doc", ""))
    if "modifier" in kinds:
        for name, info in sorted(api["modifiers"].items()):
            if kw in name.lower() or (args.search_doc and kw in info.get("description", "").lower()):
                if scope_filter and scope_filter not in [s.upper() for s in info.get("categories", [])]:
                    continue
                print_item("modifier", name, info.get("categories", []), info.get("description", ""))
    if "dynvar" in kinds:
        for name, info in sorted(api["dynamic_variables"].items()):
            if kw in name.lower():
                if scope_filter and scope_filter not in [s.upper() for s in info.get("scopes", [])]:
                    continue
                print_item("dynvar", name, info.get("scopes", []), info.get("description", ""))
    if "on_action" in kinds:
        for name in api["on_actions"].get("all", []):
            if kw in name.lower():
                print_item("on_action", name, ["global/event"])
    if "enum" in kinds:
        for ename, vals in api["script_enums"].items():
            matched = [v for v in vals if kw in v.lower() or kw in ename.lower()]
            if matched:
                print_item("enum", ename, [f"{len(matched)} match"], ", ".join(matched[:15]))
    if shown == 0:
        print("No matches.")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="HOI4 1.19.2 Grounding Layer Builder & Query CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_build = sub.add_parser("build", help="Build api_1.19.2.json from vanilla installation")
    p_build.add_argument("--vanilla", default=str(DEFAULT_VANILLA))

    p_q = sub.add_parser("query", help="Query 1.19.2 effects/triggers/modifiers/dynvars/enums")
    p_q.add_argument("keyword")
    p_q.add_argument("--kind", choices=["effect", "trigger", "modifier", "dynvar", "on_action", "enum"])
    p_q.add_argument("--scope", help="Filter by scope/category (e.g. COUNTRY, STATE, CHARACTER)")
    p_q.add_argument("--search-doc", action="store_true", help="Also search inside doc descriptions")
    p_q.add_argument("--limit", type=int, default=25)

    args = ap.parse_args()
    if args.cmd == "build":
        return cmd_build(args)
    if args.cmd == "query":
        return cmd_query(args)
    return 1


if __name__ == "__main__":
    sys.exit(main())
