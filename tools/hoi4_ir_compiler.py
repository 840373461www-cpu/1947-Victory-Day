#!/usr/bin/env python3
"""Module 3: HOI4 1.19.2 Declarative Data-Layer IR Compiler.

Compiles a schema-validated JSON IR bundle into deterministic HOI4 1.19.2 files:
  - common/national_focus/*.txt (with automatic non-colliding x/y layout)
  - common/characters/*.txt
  - common/ideas/*.txt
  - common/decisions/categories/*.txt + common/decisions/*.txt
  - events/*.txt (with automatic add_namespace)
  - common/country_tags/*.txt + common/countries/*.txt + history/countries/*.txt
  - interface/*_generated.gfx (placeholder GFX registration for non-vanilla sprites)
  - localisation/<lang>/*_l_<lang>.yml (strict UTF-8 BOM)

Resolves @state:<name_or_id> symbols via world_topology.json, runs compile-time
topology assertions, and runs hoi4_verify on all generated output before exiting.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hoi4_verify import verify_paths, GroundingContext
from hoi4_parser import parse_pdx
from jsonschema import Draft202012Validator

REPO = Path(__file__).resolve().parent.parent
API_JSON = REPO / "docs" / "hoi4-modding" / "api_1.19.2.json"
TOPOLOGY_JSON = REPO / "docs" / "hoi4-modding" / "world_topology.json"
DEFAULT_VANILLA = Path(os.environ.get("HOI4_VANILLA", "/mnt/windows_e/Hearts of Iron IV"))


class IRCompileError(Exception):
    pass


def format_pdx_value(val: Any, indent: int = 0) -> str:
    pad = "\t" * indent
    if isinstance(val, bool):
        return "yes" if val else "no"
    if isinstance(val, (int, float)):
        return str(val)
    if isinstance(val, str):
        # Raw multi-line block or inline statement if starting with '{' or containing '='
        s = val.strip()
        if s.startswith("{") and s.endswith("}"):
            return s
        if re.fullmatch(r"[A-Za-z0-9_.\-:]+", s):
            return s
        return json.dumps(s, ensure_ascii=False)
    if isinstance(val, list):
        if all(not isinstance(x, (dict, list)) for x in val):
            inner = " ".join(format_pdx_value(x) for x in val)
            return f"{{ {inner} }}"
        lines = ["{"]
        for x in val:
            lines.append(f"{pad}\t{format_pdx_value(x, indent + 1)}")
        lines.append(f"{pad}}}")
        return "\n".join(lines)
    if isinstance(val, dict):
        lines = ["{"]
        for k, v in val.items():
            if isinstance(v, list) and k in ("prerequisite", "mutually_exclusive", "add_core_of", "option"):
                for item in v:
                    lines.append(f"{pad}\t{k} = {format_pdx_value(item, indent + 1)}")
            else:
                lines.append(f"{pad}\t{k} = {format_pdx_value(v, indent + 1)}")
        lines.append(f"{pad}}}")
        return "\n".join(lines)
    raise IRCompileError(f"Unsupported IR value type: {type(val)}")


def format_raw_or_dict_block(spec: Any, indent: int) -> str:
    pad = "\t" * indent
    if isinstance(spec, list):
        spec = "\n".join(spec)
    if isinstance(spec, str):
        body = spec.strip()
        if body.startswith("{") and body.endswith("}"):
            body = body[1:-1].strip()
        _, errors = parse_pdx(body)
        if errors:
            first = errors[0]
            raise IRCompileError(f"Invalid script body at {first.line}:{first.col}: {first.message}")
        lines = ["{"]
        lines.extend(f"{pad}\t{line}" for line in body.splitlines())
        lines.append(f"{pad}}}")
        return "\n".join(lines)
    if isinstance(spec, dict):
        formatted = format_pdx_value(spec, indent)
        inner = formatted.strip()
        if inner.startswith("{") and inner.endswith("}"):
            inner = inner[1:-1].strip()
        _, errors = parse_pdx(inner)
        if errors:
            first = errors[0]
            raise IRCompileError(f"Invalid script body at {first.line}:{first.col}: {first.message}")
        return formatted
    raise IRCompileError(f"Expected string or object for script block, got {type(spec)}")


class SymbolResolver:
    def __init__(self, topology: dict | None):
        self.states = topology.get("states", {}) if topology else {}
        self.by_name: dict[str, set[int]] = {}
        for sid_str, st in self.states.items():
            sid = int(sid_str)
            aliases = {st["name"], sid_str, *st.get("aliases", [])}
            for alias in aliases:
                keys = {alias.casefold(), re.sub(r"[^\w]+", "_", alias.casefold()).strip("_")}
                for key in keys:
                    self.by_name.setdefault(key, set()).add(sid)

    def resolve_state(self, ref: str | int) -> int:
        if isinstance(ref, int):
            if self.states and str(ref) not in self.states:
                raise IRCompileError(f"State ID {ref} not found in world_topology.json")
            return ref
        s = str(ref).strip()
        if s.isdigit():
            sid = int(s)
            if self.states and str(sid) not in self.states:
                raise IRCompileError(f"State ID {sid} not found in world_topology.json")
            return sid
        if s.startswith("@state:"):
            token = s[7:].strip().strip('"')
            if token.isdigit():
                sid = int(token)
                if self.states and str(sid) not in self.states:
                    raise IRCompileError(f"Symbol {s} -> ID {sid} not found in world_topology.json")
                return sid
            token_cf = token.casefold()
            matches = self.by_name.get(token_cf, set())
            if not matches:
                norm_token = re.sub(r"[^\w]+", "_", token_cf).strip("_")
                matches = self.by_name.get(norm_token, set())
            if len(matches) == 1:
                return next(iter(matches))
            if len(matches) > 1:
                raise IRCompileError(f"Ambiguous state symbol '{s}': matches {matches}")
            raise IRCompileError(f"Unknown state symbol '{s}' (no match in world_topology.json)")
        raise IRCompileError(f"Invalid state reference '{ref}' (use integer ID or @state:<id_or_name>)")

    def _replace_state_refs_outside_comments(self, text: str) -> str:
        out_lines: list[str] = []
        pattern = re.compile(r'@state:(?:"[^"]+"|[\w-]+)')
        for line in text.splitlines(keepends=True):
            in_quotes = False
            escape = False
            comment_idx = None
            for i, ch in enumerate(line):
                if escape:
                    escape = False
                    continue
                if ch == "\\" and in_quotes:
                    escape = True
                    continue
                if ch == '"':
                    in_quotes = not in_quotes
                    continue
                if ch == "#" and not in_quotes:
                    comment_idx = i
                    break
            if comment_idx is None:
                out_lines.append(pattern.sub(lambda m: str(self.resolve_state(m.group(0))), line))
            else:
                code_part = line[:comment_idx]
                comment_part = line[comment_idx:]
                out_lines.append(pattern.sub(lambda m: str(self.resolve_state(m.group(0))), code_part) + comment_part)
        return "".join(out_lines)

    def resolve_text(self, obj: Any) -> Any:
        """Resolve references only inside an explicitly selected script field."""
        if isinstance(obj, str):
            return self._replace_state_refs_outside_comments(obj)
        if isinstance(obj, list):
            return [self.resolve_text(x) for x in obj]
        if isinstance(obj, dict):
            return {self.resolve_text(k): self.resolve_text(v) for k, v in obj.items()}
        return obj


def validate_ir_schema(ir: dict, api: dict, mod_root: Path = REPO, vanilla: Path | None = None) -> None:
    schema = json.loads((REPO / "docs/hoi4-modding/ir_schema.json").read_text())
    errors = sorted(Draft202012Validator(schema).iter_errors(ir),
                    key=lambda error: str(list(error.absolute_path)))
    if errors:
        error = errors[0]
        location = ".".join(str(part) for part in error.absolute_path) or "<root>"
        raise IRCompileError(f"IR schema {location}: {error.message}")
    if not isinstance(ir, dict):
        raise IRCompileError("IR root must be a JSON object")
    prefix = ir.get("mod_prefix")
    if not prefix or not re.fullmatch(r"[A-Za-z0-9_]+", str(prefix)):
        raise IRCompileError("Missing or invalid 'mod_prefix' (must match ^[A-Za-z0-9_]+$)")

    context = GroundingContext(api, mod_root, vanilla if vanilla is not None else Path(api.get("vanilla_path", DEFAULT_VANILLA)))
    valid_ideologies = context.ideologies
    valid_sub_ideologies = context.sub_ideologies
    valid_slots = set(api.get("script_enums", {}).get("script_enum_advisor_slot_type", []))

    for ch in ir.get("characters", []):
        if not ch.get("id"):
            raise IRCompileError("Character missing required field 'id'")
        if "country_leader" in ch:
            ideo = ch["country_leader"].get("ideology")
            if ideo and valid_sub_ideologies and ideo not in valid_sub_ideologies and ideo not in valid_ideologies:
                raise IRCompileError(f"Character '{ch['id']}' uses unknown sub-ideology '{ideo}'")
        if "advisor" in ch:
            slot = ch["advisor"].get("slot")
            if slot and valid_slots and slot not in valid_slots:
                raise IRCompileError(f"Character '{ch['id']}' advisor uses invalid slot '{slot}' (valid: {sorted(valid_slots)})")

    for idea in ir.get("ideas", []):
        if not idea.get("id"):
            raise IRCompileError("Idea missing required field 'id'")

    for ft in ir.get("focus_trees", []):
        if not ft.get("id") or not ft.get("country_tag"):
            raise IRCompileError("focus_tree requires 'id' and 'country_tag'")
        if not re.fullmatch(r"[A-Z0-9]{3}", ft["country_tag"]):
            raise IRCompileError(f"focus_tree '{ft['id']}' has invalid country_tag '{ft['country_tag']}'")

    for ev in ir.get("events", []):
        eid = ev.get("id", "")
        if "." not in eid:
            raise IRCompileError(f"Event '{eid}' id must be '<namespace>.<num>'")
        if not ev.get("hidden") and not ev.get("options"):
            raise IRCompileError(f"Event '{eid}' must define at least one option")


def run_topology_assertions(assertions: list[dict], resolver: SymbolResolver) -> None:
    if not assertions:
        return
    if not resolver.states:
        raise IRCompileError("IR contains topology assertions but world_topology.json is missing")
    for idx, a in enumerate(assertions, start=1):
        atype = a.get("type")
        if atype == "state_coastal":
            sid = resolver.resolve_state(a["state"])
            actual = resolver.states[str(sid)]["coastal"]
            if actual != bool(a["expected"]):
                raise IRCompileError(f"Assertion #{idx} failed: state {sid} coastal={actual}, expected {a['expected']}")
        elif atype == "states_adjacent":
            sa = resolver.resolve_state(a["a"])
            sb = resolver.resolve_state(a["b"])
            adj = resolver.states[str(sa)]["adjacent_states"]
            if sb not in adj:
                raise IRCompileError(f"Assertion #{idx} failed: state {sa} and {sb} are NOT adjacent (adj={adj})")
        elif atype == "state_owner":
            sid = resolver.resolve_state(a["state"])
            actual = resolver.states[str(sid)]["owner"]
            if actual != a["owner"]:
                raise IRCompileError(f"Assertion #{idx} failed: state {sid} owner='{actual}', expected '{a['owner']}'")
        else:
            raise IRCompileError(f"Unknown assertion type '{atype}'")


def compile_ir(ir: dict, out_dir: Path, api: dict, topology: dict | None, mod_root: Path = REPO,
               vanilla: Path | None = None) -> list[Path]:
    validate_ir_schema(ir, api, mod_root, vanilla)
    resolver = SymbolResolver(topology)
    run_topology_assertions(ir.get("assertions", []), resolver)

    # Transform only supported script fields. Localised prose is preserved verbatim.
    ir = json.loads(json.dumps(ir))
    script_fields = {"allowed", "available", "visible", "trigger", "bypass", "modifier",
                     "completion_reward", "complete_effect", "remove_effect", "immediate",
                     "effect", "ai_chance", "allow_branch", "select_effect", "ai_will_do"}
    def resolve_fields(value):
        if isinstance(value, list):
            return [resolve_fields(item) for item in value]
        if isinstance(value, dict):
            return {key: resolver.resolve_text(item) if key in script_fields else resolve_fields(item)
                    for key, item in value.items()}
        return value
    ir = resolve_fields(ir)

    prefix = ir["mod_prefix"]
    lang = ir.get("localisation_lang", "simp_chinese")
    vanilla_sprites = set(api.get("vanilla_db", {}).get("vanilla_sprites", []))
    existing_sprites = set(vanilla_sprites)
    for gfx_file in (mod_root / "interface").rglob("*.gfx"):
        if gfx_file.name == f"{prefix}_generated.gfx":
            continue
        existing_sprites.update(re.findall(
            r'\bname\s*=\s*"([^"]+)"',
            gfx_file.read_text(encoding="utf-8-sig"),
        ))
    needed_sprites: dict[str, str] = {}
    loc_entries: list[tuple[str, str]] = []
    written: list[Path] = []

    def emit(rel: str, content: str, bom: bool = False) -> None:
        dest = out_dir / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        raw = content.encode("utf-8")
        if bom:
            raw = b"\xef\xbb\xbf" + raw
        dest.write_bytes(raw)
        written.append(dest)

    def register_sprite(name: str | None, tex: str = "gfx/interface/ideas/idea_unknown.dds") -> None:
        if name and name.startswith("GFX_") and name not in existing_sprites:
            needed_sprites.setdefault(name, tex)

    # 1. Country tags & definitions & history
    tags = ir.get("tags", [])
    if tags:
        tag_lines = []
        for t in tags:
            tag = t["tag"]
            cname = t.get("file_name", f"{tag}_{prefix}")
            tag_lines.append(f'{tag} = "countries/{cname}.txt"')
            color = t.get("color", [120, 120, 120])
            gc = t.get("graphical_culture", "western_european_gfx")
            gc2 = t.get("graphical_culture_2d", "western_european_2d")
            emit(
                f"common/countries/{cname}.txt",
                f"graphical_culture = {gc}\ngraphical_culture_2d = {gc2}\ncolor = {{ {color[0]} {color[1]} {color[2]} }}\n",
            )
            cap = resolver.resolve_state(t["capital"])
            h_lines = [f"capital = {cap}"]
            if t.get("oob"):
                h_lines.append(f'oob = {json.dumps(t["oob"])}')
            if "research_slots" in t:
                h_lines.append(f"set_research_slots = {int(t['research_slots'])}")
            if "stability" in t:
                h_lines.append(f"set_stability = {t['stability']}")
            if "war_support" in t:
                h_lines.append(f"set_war_support = {t['war_support']}")
            ideo = t.get("ideology", "neutrality")
            h_lines.append(f"set_politics = {{\n\truling_party = {ideo}\n\telections_allowed = no\n}}")
            pops = t.get("popularities", {ideo: 100})
            pop_inner = " ".join(f"{k} = {v}" for k, v in pops.items())
            h_lines.append(f"set_popularities = {{ {pop_inner} }}")
            for cid in t.get("recruit_characters", []):
                h_lines.append(f"recruit_character = {cid}")
            if t.get("ideas"):
                h_lines.append("add_ideas = { " + " ".join(t["ideas"]) + " }")
            emit(f"history/countries/{tag} - {cname}.txt", "\n".join(h_lines) + "\n")
            loc_entries.append((f"{tag}_{ideo}", t.get("name", tag)))
            loc_entries.append((f"{tag}_{ideo}_DEF", t.get("def_name", t.get("name", tag))))
        emit(f"common/country_tags/{prefix}_countries.txt", "\n".join(tag_lines) + "\n")

    # 2. Characters
    chars = ir.get("characters", [])
    if chars:
        by_tag: dict[str, list[dict]] = {}
        for ch in chars:
            by_tag.setdefault(ch.get("tag", prefix), []).append(ch)
        for ctag, clist in by_tag.items():
            lines = ["characters = {"]
            for ch in clist:
                cid = ch["id"]
                loc_entries.append((cid, ch.get("name", cid)))
                lines.append(f"\t{cid} = {{")
                lines.append(f"\t\tname = {cid}")
                if ch.get("gender"):
                    lines.append(f"\t\tgender = {ch['gender']}")
                pl = ch.get("portrait_large", f"GFX_portrait_{cid}")
                ps = ch.get("portrait_small", f"GFX_portrait_{cid}_small")
                register_sprite(pl, "gfx/leaders/leader_unknown.dds")
                register_sprite(ps, "gfx/interface/ideas/idea_unknown.dds")
                lines.append("\t\tportraits = {")
                lines.append(f"\t\t\tcivilian = {{ large = {pl} small = {ps} }}")
                if "corps_commander" in ch:
                    lines.append(f"\t\t\tarmy = {{ large = {pl} small = {ps} }}")
                lines.append("\t\t}")
                if "country_leader" in ch:
                    cl = ch["country_leader"]
                    lines.append("\t\tcountry_leader = {")
                    lines.append(f"\t\t\tideology = {cl['ideology']}")
                    lines.append("\t\t\texpire = " + json.dumps(cl.get("expire", "1965.1.1.1")))
                    if cl.get("traits"):
                        lines.append(f"\t\t\ttraits = {{ {' '.join(cl['traits'])} }}")
                    lines.append("\t\t}")
                if "advisor" in ch:
                    adv = ch["advisor"]
                    lines.append("\t\tadvisor = {")
                    lines.append(f"\t\t\tslot = {adv['slot']}")
                    lines.append(f"\t\t\tidea_token = {adv['idea_token']}")
                    if "cost" in adv:
                        lines.append(f"\t\t\tcost = {adv['cost']}")
                    if adv.get("traits"):
                        lines.append(f"\t\t\ttraits = {{ {' '.join(adv['traits'])} }}")
                    lines.append("\t\t}")
                if "corps_commander" in ch:
                    cc = ch["corps_commander"]
                    lines.append("\t\tcorps_commander = {")
                    if cc.get("traits"):
                        lines.append(f"\t\t\ttraits = {{ {' '.join(cc['traits'])} }}")
                    lines.append(f"\t\t\tskill = {cc.get('skill', 2)}")
                    lines.append(f"\t\t\tattack_skill = {cc.get('attack', 2)}")
                    lines.append(f"\t\t\tdefense_skill = {cc.get('defense', 2)}")
                    lines.append(f"\t\t\tplanning_skill = {cc.get('planning', 2)}")
                    lines.append(f"\t\t\tlogistics_skill = {cc.get('logistics', 2)}")
                    lines.append("\t\t}")
                lines.append("\t}")
            lines.append("}")
            emit(f"common/characters/{ctag}_{prefix}.txt", "\n".join(lines) + "\n")

    # 3. Ideas
    ideas = ir.get("ideas", [])
    if ideas:
        by_cat: dict[str, list[dict]] = {}
        for idea in ideas:
            by_cat.setdefault(idea.get("category", "country"), []).append(idea)
        lines = ["ideas = {"]
        for cat, ilist in by_cat.items():
            lines.append(f"\t{cat} = {{")
            for idea in ilist:
                iid = idea["id"]
                loc_entries.append((iid, idea.get("name", iid)))
                loc_entries.append((f"{iid}_desc", idea.get("desc", f"{iid} description")))
                lines.append(f"\t\t{iid} = {{")
                if idea.get("picture"):
                    picture = idea["picture"].removeprefix("GFX_idea_")
                    register_sprite(f"GFX_idea_{picture}")
                    lines.append(f"\t\t\tpicture = {picture}")
                lines.append(f"\t\t\tremoval_cost = {idea.get('removal_cost', -1)}")
                if "allowed" in idea:
                    lines.append(f"\t\t\tallowed = {format_raw_or_dict_block(idea['allowed'], 3)}")
                else:
                    lines.append("\t\t\tallowed = { always = yes }")
                if "available" in idea:
                    lines.append(f"\t\t\tavailable = {format_raw_or_dict_block(idea['available'], 3)}")
                if "modifier" in idea:
                    lines.append(f"\t\t\tmodifier = {format_raw_or_dict_block(idea['modifier'], 3)}")
                lines.append("\t\t}")
            lines.append("\t}")
        lines.append("}")
        emit(f"common/ideas/{prefix}_ideas.txt", "\n".join(lines) + "\n")

    # 4. Focus Trees (auto-layout + zero-collision guarantee)
    for ft in ir.get("focus_trees", []):
        ft_id = ft["id"]
        ctag = ft["country_tag"]
        focuses = ft.get("focuses", [])
        focus_by_id = {focus["id"]: focus for focus in focuses}
        if len(focus_by_id) != len(focuses):
            raise IRCompileError(f"Focus tree '{ft_id}' has duplicate focus IDs")
        requirements = {}
        exclusions = {fid: set() for fid in focus_by_id}
        for focus in focuses:
            fid = focus["id"]
            parents = focus.get("parent", [])
            parents = [parents] if isinstance(parents, str) else parents
            if "prerequisites" in focus and parents:
                raise IRCompileError(f"Focus '{fid}' must choose parent or prerequisites")
            requirements[fid] = focus.get("prerequisites", [[parent] for parent in parents])
            refs = [ref for group in requirements[fid] for ref in group]
            refs += focus.get("mutually_exclusive", [])
            if focus.get("relative_position_id"):
                refs.append(focus["relative_position_id"])
            for target in refs:
                if target not in focus_by_id or target == fid:
                    raise IRCompileError(f"Focus '{fid}' has invalid reference '{target}'")
            for target in focus.get("mutually_exclusive", []):
                exclusions[fid].add(target)
                exclusions[target].add(fid)
        visiting, visited = set(), set()
        def check_prerequisites(fid):
            if fid in visiting:
                raise IRCompileError(f"Focus tree '{ft_id}' has a prerequisite cycle at '{fid}'")
            if fid in visited:
                return
            visiting.add(fid)
            for group in requirements[fid]:
                for target in group:
                    check_prerequisites(target)
            visiting.remove(fid)
            visited.add(fid)
        for fid in focus_by_id:
            check_prerequisites(fid)
        abs_pos: dict[str, tuple[int, int]] = {}
        occupied: dict[tuple[int, int], str] = {}

        # Topological / multi-pass coordinate resolution
        pending = list(focuses)
        resolved_focuses: list[tuple[dict, int, int, str | None]] = []
        max_passes = len(pending) + 2
        for _ in range(max_passes):
            if not pending:
                break
            next_pending = []
            for f in pending:
                fid = f["id"]
                parents = f.get("parent")
                if isinstance(parents, str):
                    parents_list = [parents]
                elif isinstance(parents, list):
                    parents_list = parents
                else:
                    parents_list = []

                groups = requirements[fid]
                anchor = (f.get("relative_position_id") or (parents_list[0] if parents_list else None)
                          or (groups[0][0] if groups else None))
                if anchor and anchor not in abs_pos:
                    next_pending.append(f)
                    continue

                if anchor and (f.get("relative_position_id") or ("x" not in f and "y" not in f)):
                    px, py = abs_pos[anchor]
                    dx = int(f.get("x", f.get("dx", 0)))
                    dy = int(f.get("y", f.get("dy", 1)))
                    ax, ay = px + dx, py + dy
                    rel_parent = anchor
                else:
                    ax = int(f.get("x", 0))
                    ay = int(f.get("y", 0))
                    rel_parent = None

                if (ax, ay) in occupied:
                    raise IRCompileError(
                        f"Focus tree '{ft_id}' coordinate collision at ({ax}, {ay}) between '{fid}' and '{occupied[(ax, ay)]}'"
                    )
                abs_pos[fid] = (ax, ay)
                occupied[(ax, ay)] = fid
                resolved_focuses.append((f, ax, ay, rel_parent))
            pending = next_pending
        if pending:
            unresolved = [f["id"] for f in pending]
            raise IRCompileError(f"Focus tree '{ft_id}' has cyclic or missing parent refs for: {unresolved}")

        cfp = ft.get("continuous_focus_position", [50, 1400])
        lines = [
            "focus_tree = {",
            f"\tid = {ft_id}",
            "\tcountry = {",
            "\t\tfactor = 0",
            "\t\tmodifier = {",
            "\t\t\tadd = 10",
            f"\t\t\ttag = {ctag}",
            "\t\t}",
            "\t}",
            f"\tdefault = {'yes' if ft.get('default') else 'no'}",
            f"\tcontinuous_focus_position = {{ x = {cfp[0]} y = {cfp[1]} }}",
        ]
        for f, ax, ay, rel_parent in resolved_focuses:
            fid = f["id"]
            icon = f["icon"]
            register_sprite(icon, "gfx/interface/goals/goal_unknown.dds")
            loc_entries.append((fid, f.get("name", fid)))
            loc_entries.append((f"{fid}_desc", f.get("desc", f"{fid} description")))
            lines.append("\tfocus = {")
            lines.append(f"\t\tid = {fid}")
            lines.append(f"\t\ticon = {icon}")
            if rel_parent:
                lines.append(f"\t\trelative_position_id = {rel_parent}")
                lines.append(f"\t\tx = {int(f.get('x', f.get('dx', 0)))}")
                lines.append(f"\t\ty = {int(f.get('y', f.get('dy', 1)))}")
            else:
                lines.append(f"\t\tx = {ax}")
                lines.append(f"\t\ty = {ay}")
            lines.append(f"\t\tcost = {f.get('cost', 5)}")

            for group in requirements[fid]:
                lines.append("\t\tprerequisite = { " + " ".join(f"focus = {target}" for target in group) + " }")
            if exclusions[fid]:
                lines.append("\t\tmutually_exclusive = { " + " ".join(f"focus = {target}" for target in sorted(exclusions[fid])) + " }")
            if f.get("search_filters"):
                lines.append(f"\t\tsearch_filters = {{ {' '.join(f['search_filters'])} }}")
            for field in ("available", "bypass", "allow_branch", "select_effect", "ai_will_do"):
                if field in f:
                    body = format_raw_or_dict_block(f[field], 2)
                    lines.append(f"\t\t{field} = {body}")
            for field in ("cancel_if_invalid", "continue_if_invalid"):
                if field in f:
                    lines.append(f"\t\t{field} = {format_pdx_value(f[field])}")
            if "completion_reward" in f:
                lines.append(f"\t\tcompletion_reward = {format_raw_or_dict_block(f['completion_reward'], 2)}")
            else:
                lines.append("\t\tcompletion_reward = { add_political_power = 25 }")
            lines.append("\t}")
        lines.append("}")
        emit(f"common/national_focus/{ft_id}.txt", "\n".join(lines) + "\n")

    # 5. Decisions & Categories
    dec_cfg = ir.get("decisions", {})
    cats = dec_cfg.get("categories", [])
    if cats:
        clines = []
        for c in cats:
            cid = c["id"]
            icon = c.get("icon", "GFX_decision_category_generic")
            register_sprite(icon)
            loc_entries.append((cid, c.get("name", cid)))
            loc_entries.append((f"{cid}_desc", c.get("desc", f"{cid} description")))
            clines.append(f"{cid} = {{")
            clines.append(f"\ticon = {icon}")
            clines.append(f"\tpriority = {c.get('priority', 50)}")
            if "allowed" in c:
                clines.append(f"\tallowed = {format_raw_or_dict_block(c['allowed'], 1)}")
            if "visible" in c:
                clines.append(f"\tvisible = {format_raw_or_dict_block(c['visible'], 1)}")
            if c.get("scripted_gui"):
                clines.append(f"\tscripted_gui = {c['scripted_gui']}")
            clines.append("}")
        emit(f"common/decisions/categories/{prefix}_decision_categories.txt", "\n".join(clines) + "\n")

    dec_items = dec_cfg.get("items", [])
    if dec_items:
        by_dcat: dict[str, list[dict]] = {}
        for d in dec_items:
            by_dcat.setdefault(d["category"], []).append(d)
        dlines = []
        for dcat, dlist in by_dcat.items():
            dlines.append(f"{dcat} = {{")
            for d in dlist:
                did = d["id"]
                icon = d.get("icon", "GFX_decision_generic_political_discourse")
                register_sprite(icon)
                loc_entries.append((did, d.get("name", did)))
                loc_entries.append((f"{did}_desc", d.get("desc", f"{did} description")))
                dlines.append(f"\t{did} = {{")
                dlines.append(f"\t\ticon = {icon}")
                if "cost" in d:
                    dlines.append(f"\t\tcost = {d['cost']}")
                if "days_remove" in d:
                    dlines.append(f"\t\tdays_remove = {d['days_remove']}")
                if "fire_only_once" in d:
                    dlines.append(f"\t\tfire_only_once = {'yes' if d['fire_only_once'] else 'no'}")
                for tk in ("allowed", "available", "visible"):
                    if tk in d:
                        dlines.append(f"\t\t{tk} = {format_raw_or_dict_block(d[tk], 2)}")
                for ek in ("complete_effect", "remove_effect"):
                    if ek in d:
                        dlines.append(f"\t\t{ek} = {format_raw_or_dict_block(d[ek], 2)}")
                if "modifier" in d:
                    dlines.append(f"\t\tmodifier = {format_raw_or_dict_block(d['modifier'], 2)}")
                dlines.append("\t}")
            dlines.append("}")
        emit(f"common/decisions/{prefix}_decisions.txt", "\n".join(dlines) + "\n")

    # 6. Events
    events = ir.get("events", [])
    if events:
        namespaces = sorted({ev["id"].split(".", 1)[0] for ev in events})
        elines = [f"add_namespace = {ns}" for ns in namespaces] + [""]
        for ev in events:
            eid = ev["id"]
            etype = ev.get("type", "country_event")
            tkey = f"{eid}.t"
            dkey = f"{eid}.d"
            loc_entries.append((tkey, ev.get("title", eid)))
            loc_entries.append((dkey, ev.get("desc", f"{eid} description")))
            elines.append(f"{etype} = {{")
            elines.append(f"\tid = {eid}")
            elines.append(f"\ttitle = {tkey}")
            elines.append(f"\tdesc = {dkey}")
            if ev.get("picture"):
                register_sprite(ev["picture"], "gfx/event_pictures/report_event_generic_sign_treaty1.dds")
                elines.append(f"\tpicture = {ev['picture']}")
            elines.append(f"\tis_triggered_only = {'yes' if ev.get('is_triggered_only', True) else 'no'}")
            for flag in ("hidden", "major"):
                if flag in ev:
                    elines.append(f"\t{flag} = {format_pdx_value(ev[flag])}")
            if ev.get("fire_only_once"):
                elines.append("\tfire_only_once = yes")
            if "trigger" in ev:
                elines.append(f"\ttrigger = {format_raw_or_dict_block(ev['trigger'], 1)}")
            if "immediate" in ev:
                elines.append(f"\timmediate = {format_raw_or_dict_block(ev['immediate'], 1)}")
            for idx, opt in enumerate(ev.get("options", []), start=1):
                suffix = chr(96 + idx)
                # .t and .d are reserved for event title and description.
                okey = f"{eid}.option_{suffix}" if suffix in ("d", "t") else f"{eid}.{suffix}"
                loc_entries.append((okey, opt.get("name", f"Option {idx}")))
                elines.append("\toption = {")
                elines.append(f"\t\tname = {okey}")
                if "ai_chance" in opt:
                    elines.append(f"\t\tai_chance = {format_raw_or_dict_block(opt['ai_chance'], 2)}")
                if "trigger" in opt:
                    elines.append(f"\t\ttrigger = {format_raw_or_dict_block(opt['trigger'], 2)}")
                if "effect" in opt:
                    body = format_raw_or_dict_block(opt["effect"], 2).splitlines()[1:-1]
                    elines.extend(body)
                elines.append("\t}")
            elines.append("}")
        emit(f"events/{prefix}_events.txt", "\n".join(elines) + "\n")

    # 7. Placeholder GFX registration
    if needed_sprites or (out_dir / f"interface/{prefix}_generated.gfx").is_file():
        glines = ["spriteTypes = {"]
        for sname, tex in sorted(needed_sprites.items()):
            glines.append("\tspriteType = {")
            glines.append(f'\t\tname = "{sname}"')
            glines.append(f'\t\ttexturefile = "{tex}"')
            glines.append("\t}")
        glines.append("}")
        emit(f"interface/{prefix}_generated.gfx", "\n".join(glines) + "\n")

    # 8. UTF-8 BOM Localisation
    if loc_entries:
        seen_k: set[str] = set()
        yl = [f"l_{lang}:"]
        for k, v in loc_entries:
            if k in seen_k:
                continue
            seen_k.add(k)
            esc = json.dumps(str(v), ensure_ascii=False)
            yl.append(f' {k}:0 {esc}')
        emit(f"localisation/{lang}/{prefix}_generated_l_{lang}.yml", "\n".join(yl) + "\n", bom=True)

    return written


def main() -> int:
    ap = argparse.ArgumentParser(description="HOI4 1.19.2 Declarative IR Compiler")
    ap.add_argument("ir_file", help="Path to IR JSON file")
    ap.add_argument("--out-dir", required=True, help="Output directory (e.g. dist/ir_preview)")
    ap.add_argument("--mod-root", default=str(REPO))
    ap.add_argument("--vanilla", default=str(DEFAULT_VANILLA))
    ap.add_argument("--no-verify", action="store_true")
    args = ap.parse_args()

    if not API_JSON.is_file():
        print(f"Missing {API_JSON}; run `python3 tools/hoi4_grounding.py build` first.", file=sys.stderr)
        return 2
    api = json.loads(API_JSON.read_bytes().decode("utf-8"))
    topology = json.loads(TOPOLOGY_JSON.read_bytes().decode("utf-8")) if TOPOLOGY_JSON.is_file() else None
    ir = json.loads(Path(args.ir_file).read_bytes().decode("utf-8"))

    out_dir = Path(args.out_dir).resolve()
    written = compile_ir(ir, out_dir, api, topology, Path(args.mod_root).resolve(), Path(args.vanilla))
    print(f"Compiled {len(written)} file(s) -> {out_dir}")
    for p in written:
        print(f"  + {p.relative_to(out_dir)}")

    if not args.no_verify:
        issues = verify_paths(
            [out_dir],
            base_root=out_dir,
            mod_root=Path(args.mod_root).resolve(),
            vanilla=Path(args.vanilla),
            overlay_roots=[out_dir],
        )
        errs = [i for i in issues if i.severity == "error"]
        warns = [i for i in issues if i.severity == "warning"]
        print(f"Post-compile verification: {len(errs)} error(s), {len(warns)} warning(s)")
        for iss in issues:
            tag = "ERR " if iss.severity == "error" else "WARN"
            print(f"  [{tag}] {iss.path}:{iss.line}:{iss.col} [{iss.code}] {iss.message}")
        if errs:
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
