#!/usr/bin/env python3
"""1.19.2 HOI4 Deterministic Static Verifier CLI.

Validates Clausewitz AST syntax, UTF-8-BOM localisation, 1.19.2 API whitelist,
Scope stack transitions, cross-file references, and performance/fixed-point guardrails.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from functools import lru_cache

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hoi4_parameters import parameter_errors, reference_errors
from hoi4_parser import AssignmentNode, BareValueNode, BlockNode, ParseError, parse_loc_file, parse_pdx_file

REPO = Path(__file__).resolve().parent.parent
DEFAULT_VANILLA = Path(os.environ.get("HOI4_VANILLA", "/mnt/windows_e/Hearts of Iron IV"))
API_JSON = REPO / "docs" / "hoi4-modding" / "api_1.19.2.json"

FIXED_POINT_MAX = 2147483.647

# Structural keywords (case-insensitive)
EFFECT_CONTAINERS = {
    "if", "else_if", "else", "hidden_effect", "effect_tooltip",
    "custom_override_tooltip", "random", "while_loop_effect",
    "for_each_loop", "for_loop_effect",
}
TRIGGER_CONTAINERS = {
    "and", "or", "not", "nand", "nor", "if", "else_if", "else",
    "hidden_trigger", "custom_trigger_tooltip", "custom_override_tooltip",
    "count_triggers", "calc_true_if", "all_of", "any_of",
}
# Scope changers that recurse with a specific new scope
SCOPE_TRANSITIONS: dict[str, str] = {
    "owner": "COUNTRY",
    "controller": "COUNTRY",
    "overlord": "COUNTRY",
    "faction_leader": "COUNTRY",
    "host": "COUNTRY",
    "party_leader": "CHARACTER",
    "capital_scope": "STATE",
    "for_each_scope_loop": "ANY",
    "all_of_scopes": "ANY",
    "any_of_scopes": "ANY",
}

CONTAINER_PARAMETERS = {
    "for_each_loop": {"array", "value", "index", "break"},
    "for_each_scope_loop": {"array", "break", "tooltip"},
    "for_loop_effect": {"start", "end", "compare", "add", "value", "break"},
    "while_loop_effect": {"break"},
    "random": {"chance", "seed"},
    "custom_override_tooltip": {"tooltip"},
    "custom_trigger_tooltip": {"tooltip"},
    "all_of": {"array", "value", "index"},
    "any_of": {"array", "value", "index"},
    "all_of_scopes": {"array", "tooltip"},
    "any_of_scopes": {"array", "tooltip"},
    "count_triggers": {"amount"},
    "calc_true_if": {"amount"},
}
# History-only commands are documented by their original country-history uses.
HISTORY_COMMANDS = {"capital", "oob", "set_oob", "set_air_oob", "set_naval_oob",
                    "starting_train_buffer", "set_convoys"}
# Current execution scope, as opposed to the ROOT event target.
ON_ACTION_SCOPE = {
    "on_startup": "GLOBAL", "on_daily": "COUNTRY", "on_weekly": "COUNTRY",
    "on_monthly": "COUNTRY", "on_state_control_changed": "COUNTRY",
    "on_naval_invasion": "STATE", "on_paradrop": "STATE",
    "on_units_paradropped_in_state": "STATE",
}


def container_body(block: BlockNode, name: str) -> BlockNode:
    parameters = CONTAINER_PARAMETERS.get(name, set())
    return BlockNode(items=[x for x in block.items
                           if not isinstance(x, AssignmentNode) or x.key.lower() not in parameters],
                     line=block.line, col=block.col)


def verify_weight_modifier(block, scope, ctx, path, issues):
    for sub in block.assignments():
        if sub.key.lower() not in {"factor", "add", "base"}:
            verify_trigger_statement(sub, scope, ctx, path, issues)


ITERATOR_PREFIXES = ("every_", "random_", "any_", "all_")


def infer_iterator_scope(name: str) -> str | None:
    low = name.lower()
    if low == "random_list":
        return None
    if low in ("for_each_scope_loop", "all_of_scopes", "any_of_scopes"):
        return "ANY"
    if not low.startswith(ITERATOR_PREFIXES):
        return None
    if "state" in low or low in ("every_neighbor_state", "any_neighbor_state"):
        return "STATE"
    if any(w in low for w in ("country", "countries", "faction_member", "claimant", "subject")):
        return "COUNTRY"
    if any(w in low for w in ("character", "army_leader", "unit_leader", "navy_leader", "operative", "scientist")):
        return "CHARACTER"
    if "military_industrial_organization" in low:
        return "INDUSTRIAL_ORG"
    if "strategic_region" in low:
        return "STRATEGIC_REGION"
    if "purchase_contract" in low:
        return "PURCHASE_CONTRACT"
    if "special_project" in low:
        return "SPECIAL_PROJECT"
    if "raid" in low:
        return "RAID_INSTANCE"
    return "ANY"


def is_scope_ref_token(key: str, known_tags: set[str], known_chars: set[str] | None = None) -> str | None:
    """Detect dynamic scope switch keys like TAG, state_id, character_id, ROOT, PREV, FROM, mio:..., var:..."""
    if key in known_tags:
        return "COUNTRY"
    if known_chars and key in known_chars:
        return "CHARACTER"
    if key.isdigit():
        return "STATE"
    parts = key.split(".")
    first = parts[0].lower()
    if first in ("root", "prev", "from", "this"):
        last = parts[-1].lower()
        if last in SCOPE_TRANSITIONS:
            return SCOPE_TRANSITIONS[last]
        return "ANY"
    if ":" in key:
        pfx = key.split(":", 1)[0].lower()
        if pfx == "mio":
            return "INDUSTRIAL_ORG"
        if pfx in ("sp", "special_project"):
            return "SPECIAL_PROJECT"
        if pfx in ("character", "char"):
            return "CHARACTER"
        if pfx in ("var", "event_target", "global_event_target", "scope"):
            return "ANY"
    return None


@lru_cache(maxsize=4096)
def definition_root(path: str, mtime_ns: int, size: int):
    # File identity invalidates cached read-only ASTs after an edit.
    return parse_pdx_file(path)[0]


def cached_definition(path: Path):
    stat = path.stat()
    return definition_root(str(path), stat.st_mtime_ns, stat.st_size)


@dataclass
class Issue:
    path: str
    line: int
    col: int
    code: str
    message: str
    severity: str = "error"  # error | warning


class GroundingContext:
    def __init__(self, api: dict, mod_root: Path, vanilla: Path | None, overlay_roots: list[Path] | None = None):
        self.api = api
        self.effects: dict[str, dict] = api["effects"]
        self.effects_lower: dict[str, dict] = {k.lower(): v for k, v in self.effects.items()}
        self.triggers: dict[str, dict] = api["triggers"]
        self.triggers_lower: dict[str, dict] = {k.lower(): v for k, v in self.triggers.items()}
        self.modifiers: dict[str, dict] = api["modifiers"]
        self.modifier_templates: list[dict] = api.get("modifier_templates", [])
        self.dynvars: dict[str, dict] = api.get("dynamic_variables", {})
        self.on_actions_all: set[str] = set(api.get("on_actions", {}).get("all", []))
        self.sgui_spec: dict = api.get("scripted_gui_spec", {})

        self.tags: set[str] = set(api.get("vanilla_db", {}).get("country_tags", []))
        self.sprites: set[str] = set(api.get("vanilla_db", {}).get("vanilla_sprites", []))
        self.mod_defs: set[str] = set(api.get("vanilla_db", {}).get("modifier_definitions", []))
        self.ideologies: set[str] = set(api.get("vanilla_db", {}).get("ideologies", {}).keys())
        self.sub_ideologies: set[str] = {
            sub for subs in api.get("vanilla_db", {}).get("ideologies", {}).values() for sub in subs
        }
        self.buildings: set[str] = set(api.get("vanilla_db", {}).get("buildings", {}).keys())
        self.resources: set[str] = set(api.get("vanilla_db", {}).get("resources", []))
        self.state_categories: set[str] = set(api.get("vanilla_db", {}).get("state_categories", {}).keys())

        self.scripted_effects: set[str] = set(api.get("vanilla_db", {}).get("vanilla_scripted_effects", []))
        self.scripted_triggers: set[str] = set(api.get("vanilla_db", {}).get("vanilla_scripted_triggers", []))
        self.scripted_effect_defs: dict[str, tuple[BlockNode, str]] = {}
        self.scripted_trigger_defs: dict[str, tuple[BlockNode, str]] = {}
        self._verified_scripted_scopes: set[tuple[str, str, str]] = set()
        self.dynamic_modifiers: set[str] = set(api.get("vanilla_db", {}).get("vanilla_dynamic_modifiers", []))
        self.events: set[str] = set()
        self.ideas: set[str] = set(api.get("vanilla_db", {}).get("vanilla_ideas", []))
        self.characters: set[str] = set(api.get("vanilla_db", {}).get("vanilla_characters", []))
        self.loc_keys: dict[str, set[str]] = {}
        self.replace_paths: set[str] = set()

        self._load_descriptor(mod_root)
        if not self._is_replaced("events"):
            self.events.update(api.get("vanilla_db", {}).get("vanilla_events", []))
        roots = [r for r in ([mod_root] + list(overlay_roots or [])) if r and r.is_dir()]
        seen_roots: set[Path] = set()
        for r in roots:
            rr = r.resolve()
            if rr in seen_roots or (vanilla and rr == vanilla.resolve()):
                continue
            seen_roots.add(rr)
            self._scan_db(r, is_vanilla=False)

        # Overlay order matters. Use the original ordered root list.
        self.database_roots = ([vanilla] if vanilla else []) + [r for r in roots if not vanilla or r.resolve() != vanilla.resolve()]
        self.has_vanilla_root = vanilla is not None
        self._gui_windows = None
        self._load_reference_definitions(vanilla)

        self.modifiers_lower: set[str] = {m.lower() for m in self.modifiers} | {m.lower() for m in self.mod_defs}
        # Build regexes for template modifiers so mod-defined ideologies/buildings/resources work
        self.template_prefixes_suffixes: list[tuple[str, str]] = [
            (t["prefix"].lower(), t["suffix"].lower()) for t in self.modifier_templates
        ]

    def _load_descriptor(self, mod_root: Path) -> None:
        desc = mod_root / "descriptor.mod"
        if desc.is_file():
            txt = desc.read_bytes().decode("utf-8-sig", errors="replace")
            for m in re.finditer(r'replace_path\s*=\s*"([^"]+)"', txt):
                self.replace_paths.add(m.group(1).strip("/"))

    def _is_replaced(self, rel_dir: str) -> bool:
        return any(rel_dir == rp or rel_dir.startswith(rp + "/") for rp in self.replace_paths)

    def _scan_db(self, root: Path, is_vanilla: bool) -> None:
        def scan_txt(subdir: str):
            if is_vanilla and self._is_replaced(subdir):
                return []
            d = root / subdir
            return sorted(d.rglob("*.txt")) if d.is_dir() else []

        for p in scan_txt("common/country_tags"):
            blk, _ = parse_pdx_file(str(p))
            for a in blk.assignments():
                if re.match(r"^[A-Z0-9]{3}$", a.key):
                    self.tags.add(a.key)

        for p in scan_txt("common/country_tag_aliases"):
            blk, _ = parse_pdx_file(str(p))
            for a in blk.assignments():
                if re.match(r"^[A-Z0-9]{3}$", a.key):
                    self.tags.add(a.key)

        for p in scan_txt("common/scripted_effects"):
            blk, _ = parse_pdx_file(str(p))
            rel = str(p.relative_to(root)).replace("\\", "/")
            for a in blk.assignments():
                self.scripted_effects.add(a.key)
                if not is_vanilla and isinstance(a.value, BlockNode):
                    self.scripted_effect_defs[a.key] = (a.value, rel)

        for p in scan_txt("common/scripted_triggers"):
            blk, _ = parse_pdx_file(str(p))
            rel = str(p.relative_to(root)).replace("\\", "/")
            for a in blk.assignments():
                self.scripted_triggers.add(a.key)
                if not is_vanilla and isinstance(a.value, BlockNode):
                    self.scripted_trigger_defs[a.key] = (a.value, rel)

        for p in scan_txt("common/dynamic_modifiers"):
            blk, _ = parse_pdx_file(str(p))
            for a in blk.assignments():
                self.dynamic_modifiers.add(a.key)

        for p in scan_txt("common/modifier_definitions"):
            blk, _ = parse_pdx_file(str(p))
            for a in blk.assignments():
                self.mod_defs.add(a.key)

        for p in scan_txt("common/ideologies"):
            blk, _ = parse_pdx_file(str(p))
            ib = blk.get("ideologies")
            if isinstance(ib, BlockNode):
                for g in ib.assignments():
                    self.ideologies.add(g.key)
                    if isinstance(g.value, BlockNode):
                        tb = g.value.get("types")
                        if isinstance(tb, BlockNode):
                            for s in tb.assignments():
                                self.sub_ideologies.add(s.key)

        for p in scan_txt("common/buildings"):
            blk, _ = parse_pdx_file(str(p))
            bb = blk.get("buildings")
            if isinstance(bb, BlockNode):
                for b in bb.assignments():
                    self.buildings.add(b.key)

        for p in scan_txt("common/ideas"):
            blk, _ = parse_pdx_file(str(p))
            ib = blk.get("ideas")
            if isinstance(ib, BlockNode):
                for cat in ib.assignments():
                    if isinstance(cat.value, BlockNode):
                        for idea in cat.value.assignments():
                            self.ideas.add(idea.key)

        for p in scan_txt("common/characters"):
            blk, _ = parse_pdx_file(str(p))
            cb = blk.get("characters")
            if isinstance(cb, BlockNode):
                for ch in cb.assignments():
                    self.characters.add(ch.key)

        for p in scan_txt("events"):
            blk, _ = parse_pdx_file(str(p))
            for a in blk.assignments():
                if a.key in ("country_event", "news_event", "state_event", "unit_leader_event") and isinstance(a.value, BlockNode):
                    eid = a.value.get("id")
                    if isinstance(eid, BareValueNode):
                        self.events.add(eid.value)

        ifdir = root / "interface"
        if ifdir.is_dir() and not (is_vanilla and self._is_replaced("interface")):
            for p in ifdir.rglob("*.gfx"):
                txt = p.read_bytes().decode("utf-8-sig", errors="replace")
                self.sprites.update(re.findall(r'name\s*=\s*"([^"]+)"', txt))

        if not is_vanilla:
            locdir = root / "localisation"
            if locdir.is_dir():
                for p in locdir.rglob("*.yml"):
                    lang, entries, _ = parse_loc_file(str(p))
                    if lang:
                        self.loc_keys.setdefault(lang, set()).update(entries.keys())

    def effective_files(self, directory: str, pattern: str):
        files = {}
        for index, root in enumerate(self.database_roots):
            if root is None or (self.has_vanilla_root and index == 0 and self._is_replaced(directory)):
                continue
            base = root / directory
            if base.is_dir():
                for path in sorted(base.rglob(pattern)):
                    files[str(path.relative_to(base))] = path
        return list(files.values())

    def _load_reference_definitions(self, vanilla):
        if vanilla and vanilla.is_dir():
            self.ideas = set()
            self.characters = set()
        for path in self.effective_files("common/ideas", "*.txt"):
            ideas = cached_definition(path).get("ideas")
            if isinstance(ideas, BlockNode):
                for category in ideas.assignments():
                    if isinstance(category.value, BlockNode):
                        self.ideas.update(item.key for item in category.value.assignments())
        for path in self.effective_files("common/characters", "*.txt"):
            characters = cached_definition(path).get("characters")
            if isinstance(characters, BlockNode):
                for character in characters.assignments():
                    self.characters.add(character.key)
                    if isinstance(character.value, BlockNode):
                        variants = [character.value] + [
                            node.value for node in character.value.get_all("instance")
                            if isinstance(node.value, BlockNode)]
                        for variant in variants:
                            for role in variant.get_all("advisor"):
                                if isinstance(role.value, BlockNode):
                                    token = role.value.get("idea_token")
                                    if isinstance(token, BareValueNode):
                                        self.ideas.add(token.value)

    def gui_windows(self):
        if self._gui_windows is not None:
            return self._gui_windows
        windows = {}
        def collect(block, kind=""):
            names = set()
            name = block.get("name")
            if isinstance(name, BareValueNode):
                names.add(name.value)
            for node in block.assignments():
                if isinstance(node.value, BlockNode):
                    names.update(collect(node.value, node.key.lower()))
            if kind == "containerwindowtype" and isinstance(name, BareValueNode):
                windows.setdefault(name.value, set()).update(names)
            return names
        for path in self.effective_files("interface", "*.gui"):
            collect(cached_definition(path))
        self._gui_windows = windows
        return windows

    def is_valid_modifier(self, key: str) -> bool:
        kl = key.lower()
        if kl in self.modifiers_lower:
            return True
        if kl.startswith(("custom_modifier_tooltip", "hidden_modifier")):
            return True
        domains = {"Ideology": self.ideologies, "Building": self.buildings,
                   "Resource": self.resources}
        for template in self.modifier_templates:
            match = re.search(r"<([^>]+)>", template["pattern"])
            values = set(template.get("modified_types", [])) | domains.get(match.group(1), set())
            if kl in {f"{template['prefix']}{value}{template['suffix']}".lower() for value in values}:
                return True
        return False


def check_fixed_point(node: BareValueNode, key: str, path: str, issues: list[Issue]) -> None:
    if key in ("id", "manpower", "days", "hours", "x", "y", "province", "provinces", "base_cost", "cost", "state", "priority", "date", "state_population", "add_manpower"):
        return
    val_s = node.value
    if re.fullmatch(r"-?\d+(?:\.\d+)?", val_s):
        try:
            v = float(val_s)
        except ValueError:
            return
        if abs(v) > FIXED_POINT_MAX:
            issues.append(
                Issue(
                    path,
                    node.line,
                    node.col,
                    "FIXED_POINT_OVERFLOW",
                    f"Numeric literal {val_s} for '{key}' exceeds project numeric budget (±{FIXED_POINT_MAX})",
                )
            )


def check_fixed_point_in_value(val, key: str, path: str, issues: list[Issue]) -> None:
    if isinstance(val, BareValueNode):
        check_fixed_point(val, key, path, issues)
    elif isinstance(val, BlockNode):
        for sub in val.assignments():
            check_fixed_point_in_value(sub.value, sub.key, path, issues)


def scope_compatible(allowed_scopes: list[str], current_scope: str) -> bool:
    if current_scope == "ANY" or not allowed_scopes:
        return True
    upper = {s.upper() for s in allowed_scopes}
    if "ANY" in upper:
        return True
    return current_scope.upper() in upper


def verify_effect_block(
    block: BlockNode,
    scope: str,
    ctx: GroundingContext,
    path: str,
    issues: list[Issue],
    in_global_on_daily: bool = False,
) -> None:
    for item in block.assignments():
        verify_effect_statement(item, scope, ctx, path, issues, in_global_on_daily)


def verify_effect_statement(
    item: AssignmentNode,
    scope: str,
    ctx: GroundingContext,
    path: str,
    issues: list[Issue],
    in_global_on_daily: bool = False,
) -> None:
    key = item.key
    low = key.lower()
    if key.startswith("@"):
        return

    # Nested container control-flow (e.g. IF inside IF/limit block)
    if low in EFFECT_CONTAINERS:
        if isinstance(item.value, BlockNode):
            body = container_body(item.value, low)
            if low in ("if", "else_if", "while_loop_effect"):
                for sub in body.assignments():
                    if sub.key.lower() == "limit" and isinstance(sub.value, BlockNode):
                        verify_trigger_block(sub.value, scope, ctx, path, issues)
                    else:
                        verify_effect_statement(sub, scope, ctx, path, issues, in_global_on_daily)
            else:
                verify_effect_block(body, scope, ctx, path, issues, in_global_on_daily)
        return

    if low == "random_list" and isinstance(item.value, BlockNode):
        for sub in item.value.assignments():
            if sub.key.lower() in {"log", "seed"}:
                continue
            if isinstance(sub.value, BlockNode):
                for child in sub.value.assignments():
                    if child.key.lower() == "modifier" and isinstance(child.value, BlockNode):
                        verify_weight_modifier(child.value, scope, ctx, path, issues)
                    elif child.key.lower() == "trigger" and isinstance(child.value, BlockNode):
                        verify_trigger_block(child.value, scope, ctx, path, issues)
                    else:
                        verify_effect_statement(child, scope, ctx, path, issues, in_global_on_daily)
        return

    if low == "custom_effect_tooltip":
        return

    # Scope transitions (built-in or dynamic TAG/state/character/mio/var/ROOT/PREV/FROM)
    if low in SCOPE_TRANSITIONS and isinstance(item.value, BlockNode):
        new_scope = SCOPE_TRANSITIONS[low]
        verify_effect_block(container_body(item.value, low), new_scope, ctx, path, issues, in_global_on_daily)
        return

    ref_scope = is_scope_ref_token(key, ctx.tags, ctx.characters)
    if ref_scope and isinstance(item.value, BlockNode):
        verify_effect_block(item.value, ref_scope, ctx, path, issues, in_global_on_daily)
        return

    # Scripted effect call
    if key in ctx.scripted_effects:
        if scope != "ANY" and key in ctx.scripted_effect_defs:
            sig = ("effect", key, scope)
            if sig not in ctx._verified_scripted_scopes:
                ctx._verified_scripted_scopes.add(sig)
                se_blk, se_rel = ctx.scripted_effect_defs[key]
                verify_effect_block(se_blk, scope, ctx, se_rel, issues, in_global_on_daily)
        return

    # Check 1.19.2 effects whitelist (case-insensitive)
    if low in ctx.effects_lower:
        for node, code, message in parameter_errors(item, ctx):
            issues.append(Issue(path, node.line, node.col, code, message,
                                "warning" if code == "UNRELIABLE_IF_ZERO" else "error"))
        for node, code, message in reference_errors(item, scope, ctx):
            issues.append(Issue(path, node.line, node.col, code, message))
        eff_info = ctx.effects_lower[low]
        if not scope_compatible(eff_info["scopes"], scope):
            issues.append(
                Issue(
                    path,
                    item.line,
                    item.col,
                    "WRONG_SCOPE_EFFECT",
                    f"Effect '{key}' requires scope {eff_info['scopes']}, but current scope is {scope}",
                )
            )
        if in_global_on_daily and low.startswith(("every_", "random_")):
            issues.append(
                Issue(
                    path,
                    item.line,
                    item.col,
                    "PERF_ON_DAILY_LOOP",
                    f"Loop '{key}' inside per-country on_daily multiplies daily work; prefer gated on_weekly/on_monthly or event-driven updates",
                    severity="warning",
                )
            )
        # If it is an iterator (every_*/random_*), recurse into its body with inferred target scope!
        iter_scope = infer_iterator_scope(key)
        if iter_scope and isinstance(item.value, BlockNode):
            for sub in item.value.assignments():
                if sub.key.lower() == "limit" and isinstance(sub.value, BlockNode):
                    verify_trigger_block(sub.value, iter_scope, ctx, path, issues)
                elif sub.key.lower() in ("tooltip", "random_select_amount", "prioritize", "original_tag_to_check"):
                    continue
                else:
                    verify_effect_statement(sub, iter_scope, ctx, path, issues, in_global_on_daily)
            return

        # Cross-reference checks for specific high-value effects
        if key in ("country_event", "news_event", "state_event"):
            eid = None
            if isinstance(item.value, BareValueNode):
                eid = item.value.value
            elif isinstance(item.value, BlockNode):
                id_node = item.value.get("id")
                if isinstance(id_node, BareValueNode):
                    eid = id_node.value
            if eid and ctx.events and eid not in ctx.events and not eid.startswith("var:"):
                issues.append(
                    Issue(path, item.line, item.col, "UNKNOWN_EVENT", f"Event '{eid}' not found in loaded events", severity="warning")
                )
        elif key == "add_dynamic_modifier" and isinstance(item.value, BlockNode):
            m_node = item.value.get("modifier")
            if isinstance(m_node, BareValueNode) and ctx.dynamic_modifiers and m_node.value not in ctx.dynamic_modifiers:
                issues.append(
                    Issue(path, m_node.line, m_node.col, "UNKNOWN_DYNAMIC_MODIFIER", f"Dynamic modifier '{m_node.value}' not found", severity="warning")
                )

        check_fixed_point_in_value(item.value, key, path, issues)
        return

    # If it is a trigger accidentally placed inside an effect block!
    if key in ctx.triggers or key in ctx.scripted_triggers:
        issues.append(
            Issue(
                path,
                item.line,
                item.col,
                "TRIGGER_IN_EFFECT",
                f"Trigger '{key}' used directly inside an effect block (did you forget 'if = {{ limit = {{ ... }} }}'?) ",
            )
        )
        return

    issues.append(
        Issue(
            path,
            item.line,
            item.col,
            "UNKNOWN_EFFECT",
            f"Unknown effect '{key}' (not in HOI4 1.19.2 effects_documentation.md or scripted_effects)",
        )
    )


def verify_trigger_block(
    block: BlockNode,
    scope: str,
    ctx: GroundingContext,
    path: str,
    issues: list[Issue],
) -> None:
    for item in block.assignments():
        verify_trigger_statement(item, scope, ctx, path, issues)


def verify_trigger_statement(
    item: AssignmentNode,
    scope: str,
    ctx: GroundingContext,
    path: str,
    issues: list[Issue],
) -> None:
    key = item.key
    low = key.lower()
    if key.startswith("@"):
        return

    if low in TRIGGER_CONTAINERS:
        if isinstance(item.value, BlockNode):
            body = container_body(item.value, low)
            if low in ("if", "else_if"):
                for sub in body.assignments():
                    if sub.key.lower() == "limit" and isinstance(sub.value, BlockNode):
                        verify_trigger_block(sub.value, scope, ctx, path, issues)
                    else:
                        verify_trigger_statement(sub, scope, ctx, path, issues)
            elif low == "count_triggers":
                for sub in body.assignments():
                    if sub.key.lower() == "amount":
                        continue
                    verify_trigger_statement(sub, scope, ctx, path, issues)
            else:
                verify_trigger_block(body, scope, ctx, path, issues)
        return

    if low == "calc_true_if" and isinstance(item.value, BlockNode):
        for sub in item.value.assignments():
            if sub.key.lower() == "amount":
                continue
            verify_trigger_statement(sub, scope, ctx, path, issues)
        return

    if low == "switch_trigger" and isinstance(item.value, BlockNode):
        for sub in item.value.assignments():
            if sub.key.lower() in ("trigger", "fallback"):
                if isinstance(sub.value, BlockNode):
                    verify_trigger_block(sub.value, scope, ctx, path, issues)
            elif isinstance(sub.value, BlockNode):
                verify_trigger_block(sub.value, scope, ctx, path, issues)
        return

    if low in SCOPE_TRANSITIONS and isinstance(item.value, BlockNode):
        verify_trigger_block(container_body(item.value, low), SCOPE_TRANSITIONS[low], ctx, path, issues)
        return

    ref_scope = is_scope_ref_token(key, ctx.tags, ctx.characters)
    if ref_scope and isinstance(item.value, BlockNode):
        verify_trigger_block(item.value, ref_scope, ctx, path, issues)
        return

    if key in ctx.scripted_triggers:
        if scope != "ANY" and key in ctx.scripted_trigger_defs:
            sig = ("trigger", key, scope)
            if sig not in ctx._verified_scripted_scopes:
                ctx._verified_scripted_scopes.add(sig)
                st_blk, st_rel = ctx.scripted_trigger_defs[key]
                verify_trigger_block(st_blk, scope, ctx, st_rel, issues)
        return

    # Dynamic variables or variable comparisons directly as trigger LHS
    if key in ctx.dynvars or key.startswith(("var:", "global.", "modifier@")):
        check_fixed_point_in_value(item.value, key, path, issues)
        return

    # Building level check in STATE or COUNTRY scope (e.g. industrial_complex > 3, naval_base > 0)
    if key in ctx.buildings and scope_compatible(["STATE", "COUNTRY"], scope):
        return

    # Ideology popularity check in COUNTRY scope (e.g. fascism > 0.2)
    if key in ctx.ideologies and scope_compatible(["COUNTRY"], scope):
        return

    if low in ("check_variable", "check_temp_variable") and isinstance(item.value, BlockNode):
        for parameter in item.value.assignments():
            if parameter.op not in {"=", ">", "<"}:
                issues.append(Issue(path, parameter.line, parameter.col, "INVALID_VARIABLE_COMPARISON",
                                    f"1.19.2 rejects '{parameter.op}' shorthand here; use var/value/compare"))

    if low in ctx.triggers_lower:
        for node, code, message in parameter_errors(item, ctx):
            issues.append(Issue(path, node.line, node.col, code, message,
                                "warning" if code == "UNRELIABLE_IF_ZERO" else "error"))
        for node, code, message in reference_errors(item, scope, ctx):
            issues.append(Issue(path, node.line, node.col, code, message))
        trig_info = ctx.triggers_lower[low]
        if not scope_compatible(trig_info["scopes"], scope):
            issues.append(
                Issue(
                    path,
                    item.line,
                    item.col,
                    "WRONG_SCOPE_TRIGGER",
                    f"Trigger '{key}' requires scope {trig_info['scopes']}, but current scope is {scope}",
                )
            )
        iter_scope = infer_iterator_scope(key)
        if iter_scope and isinstance(item.value, BlockNode):
            for sub in item.value.assignments():
                if sub.key.lower() in ("tooltip", "include_invisible", "original_tag_to_check"):
                    continue
                verify_trigger_statement(sub, iter_scope, ctx, path, issues)
            return
        check_fixed_point_in_value(item.value, key, path, issues)
        return

    if key in ctx.effects or key in ctx.scripted_effects:
        issues.append(
            Issue(
                path,
                item.line,
                item.col,
                "EFFECT_IN_TRIGGER",
                f"Effect '{key}' cannot be used inside a trigger block",
            )
        )
        return

    issues.append(
        Issue(
            path,
            item.line,
            item.col,
            "UNKNOWN_TRIGGER",
            f"Unknown trigger '{key}' (not in HOI4 1.19.2 triggers_documentation.md or scripted_triggers)",
        )
    )


def verify_modifier_block(
    block: BlockNode,
    ctx: GroundingContext,
    path: str,
    issues: list[Issue],
    skip_keys: set[str] | None = None,
) -> None:
    skips = skip_keys or set()
    for item in block.assignments():
        if item.key in skips or item.key.startswith("@"):
            continue
        if item.key in ("hidden_modifier", "custom_modifier_tooltip"):
            if isinstance(item.value, BlockNode):
                verify_modifier_block(item.value, ctx, path, issues)
            continue
        if not ctx.is_valid_modifier(item.key):
            issues.append(
                Issue(
                    path,
                    item.line,
                    item.col,
                    "UNKNOWN_MODIFIER",
                    f"Unknown modifier '{item.key}' (not in HOI4 1.19.2 modifiers_documentation.md or modifier_definitions)",
                )
            )
        if isinstance(item.value, BareValueNode):
            check_fixed_point(item.value, item.key, path, issues)


def verify_gui_bindings(gui, ctx, rel, issues):
    windows = ctx.gui_windows()
    window = gui.get("window_name")
    if not isinstance(window, BareValueNode):
        issues.append(Issue(rel, gui.line, gui.col, "MISSING_GUI_WINDOW", "scripted_gui requires window_name"))
        return
    if window.value not in windows:
        issues.append(Issue(rel, window.line, window.col, "UNKNOWN_GUI_WINDOW", f"GUI window '{window.value}' not found"))
        return
    elements = set(windows[window.value])
    lists = gui.get("dynamic_lists")
    if isinstance(lists, BlockNode):
        for entry in lists.assignments():
            if entry.key not in elements:
                issues.append(Issue(rel, entry.line, entry.col, "UNKNOWN_GUI_ELEMENT", f"Dynamic list '{entry.key}' not found in '{window.value}'"))
            if isinstance(entry.value, BlockNode):
                for field in entry.value.assignments():
                    if field.key.endswith("entry_container") and isinstance(field.value, BareValueNode):
                        name = field.value.value
                        if name in windows:
                            elements.update(windows[name])
                        elif not ("[" in name or "$" in name):
                            issues.append(Issue(rel, field.line, field.col, "UNKNOWN_GUI_WINDOW", f"List entry container '{name}' not found"))
    for field in ("properties", "effects", "triggers"):
        block = gui.get(field)
        if not isinstance(block, BlockNode):
            continue
        for entry in block.assignments():
            if field == "properties":
                found = entry.key in elements
            else:
                found = False
                for name in elements:
                    if entry.key.startswith(name + "_"):
                        suffix = entry.key[len(name) + 1:]
                        pattern = (r"(?:(?:alt|control|shift)_)*(?:right_)?click" if field == "effects"
                                   else r"(?:(?:alt|control|shift)_)*(?:right_)?click_enabled|visible|enabled")
                        if re.fullmatch(pattern, suffix):
                            found = True
                            break
            if not found:
                issues.append(Issue(rel, entry.line, entry.col, "UNKNOWN_GUI_ELEMENT",
                                    f"{field} binding '{entry.key}' has no element in '{window.value}' or its list entries"))
    parent = gui.get("parent_window_name")
    if isinstance(parent, BareValueNode) and parent.value not in windows:
        issues.append(Issue(rel, parent.line, parent.col, "UNKNOWN_GUI_PARENT", f"Parent window '{parent.value}' not found"))


def verify_pdx_semantic(rel: str, root: BlockNode, ctx: GroundingContext, issues: list[Issue]) -> None:
    norm = rel.replace("\\", "/")

    if norm.startswith("common/national_focus/"):
        for ft in root.get_all("focus_tree"):
            if not isinstance(ft.value, BlockNode):
                continue
            tree_blk = ft.value
            focus_ids: set[str] = set()
            coords: dict[tuple[int, int], tuple[str, int]] = {}
            focuses = [a.value for a in tree_blk.get_all("focus") if isinstance(a.value, BlockNode)]
            for fblk in focuses:
                id_n = fblk.get("id")
                if isinstance(id_n, BareValueNode):
                    focus_ids.add(id_n.value)

            positions = {}
            pending = list(focuses)
            for _ in focuses:
                next_pending = []
                for fblk in pending:
                    anchor = fblk.get("relative_position_id")
                    if isinstance(anchor, BareValueNode) and anchor.value not in positions:
                        next_pending.append(fblk)
                        continue
                    xn, yn = fblk.get("x"), fblk.get("y")
                    fid = fblk.get("id")
                    if isinstance(fid, BareValueNode) and isinstance(xn, BareValueNode) and isinstance(yn, BareValueNode):
                        try:
                            ax, ay = positions.get(getattr(anchor, "value", ""), (0, 0))
                            positions[fid.value] = (ax + int(xn.value), ay + int(yn.value))
                        except ValueError:
                            pass
                pending = next_pending
            # Check final positions, including relative focuses.
            for fblk in focuses:
                id_n = fblk.get("id")
                fid = id_n.value if isinstance(id_n, BareValueNode) else "?"
                icon_n = fblk.get("icon")
                if isinstance(icon_n, BareValueNode) and not icon_n.value.startswith("GFX_") and icon_n.value not in ctx.sprites:
                    pass
                elif isinstance(icon_n, BareValueNode) and icon_n.value not in ctx.sprites:
                    issues.append(
                        Issue(rel, icon_n.line, icon_n.col, "UNKNOWN_SPRITE", f"Focus '{fid}' icon '{icon_n.value}' not defined in .gfx", severity="warning")
                    )

                rel_n = fblk.get("relative_position_id")
                if isinstance(rel_n, BareValueNode) and rel_n.value not in focus_ids:
                    issues.append(
                        Issue(rel, rel_n.line, rel_n.col, "MISSING_FOCUS_REF", f"relative_position_id '{rel_n.value}' not found in focus_tree")
                    )
                if fid in positions:
                    xn, yn = fblk.get("x"), fblk.get("y")
                    if isinstance(xn, BareValueNode) and isinstance(yn, BareValueNode):
                        try:
                            xy = positions[fid]
                            if xy in coords:
                                prev_id, prev_line = coords[xy]
                                issues.append(
                                    Issue(rel, xn.line, xn.col, "DUPLICATE_FOCUS_COORD", f"Focus '{fid}' collides at ({xy[0]}, {xy[1]}) with '{prev_id}' (line {prev_line})")
                                )
                            else:
                                coords[xy] = (fid, xn.line)
                        except ValueError:
                            pass

                for p_assign in fblk.get_all("prerequisite"):
                    if isinstance(p_assign.value, BlockNode):
                        for fref in p_assign.value.get_all("focus"):
                            if isinstance(fref.value, BareValueNode) and fref.value.value not in focus_ids:
                                issues.append(
                                    Issue(rel, fref.line, fref.col, "MISSING_FOCUS_REF", f"Prerequisite focus '{fref.value.value}' not found in focus_tree")
                                )
                for m_assign in fblk.get_all("mutually_exclusive"):
                    if isinstance(m_assign.value, BlockNode):
                        for fref in m_assign.value.get_all("focus"):
                            if isinstance(fref.value, BareValueNode) and fref.value.value not in focus_ids:
                                issues.append(
                                    Issue(rel, fref.line, fref.col, "MISSING_FOCUS_REF", f"Mutually exclusive focus '{fref.value.value}' not found in focus_tree")
                                )

                for trig_k in ("available", "bypass", "allow_branch", "available_if_capitulated", "cancel"):
                    tb = fblk.get(trig_k)
                    if isinstance(tb, BlockNode):
                        verify_trigger_block(tb, "COUNTRY", ctx, rel, issues)
                for eff_k in ("completion_reward", "select_effect"):
                    eb = fblk.get(eff_k)
                    if isinstance(eb, BlockNode):
                        verify_effect_block(eb, "COUNTRY", ctx, rel, issues)
                ai_weight = fblk.get("ai_will_do")
                if isinstance(ai_weight, BlockNode):
                    for modifier in ai_weight.get_all("modifier"):
                        if isinstance(modifier.value, BlockNode):
                            verify_weight_modifier(modifier.value, "COUNTRY", ctx, rel, issues)

    elif norm.startswith("common/decisions/categories/"):
        for cat in root.assignments():
            if isinstance(cat.value, BlockNode):
                for tk in ("allowed", "visible", "available", "visible_when_empty"):
                    tb = cat.value.get(tk)
                    if isinstance(tb, BlockNode):
                        verify_trigger_block(tb, "COUNTRY", ctx, rel, issues)

    elif norm.startswith("common/decisions/"):
        for cat in root.assignments():
            if not isinstance(cat.value, BlockNode):
                continue
            for dec in cat.value.assignments():
                if not isinstance(dec.value, BlockNode):
                    continue
                for tk in ("allowed", "available", "visible", "cancel_trigger", "target_trigger", "target_root_trigger"):
                    tb = dec.value.get(tk)
                    if isinstance(tb, BlockNode):
                        verify_trigger_block(tb, "COUNTRY", ctx, rel, issues)
                for ek in ("complete_effect", "remove_effect", "timeout_effect", "cancel_effect"):
                    eb = dec.value.get(ek)
                    if isinstance(eb, BlockNode):
                        verify_effect_block(eb, "COUNTRY", ctx, rel, issues)
                mb = dec.value.get("modifier")
                if isinstance(mb, BlockNode):
                    verify_modifier_block(mb, ctx, rel, issues)
                ai_weight = dec.value.get("ai_will_do")
                if isinstance(ai_weight, BlockNode):
                    for modifier in ai_weight.get_all("modifier"):
                        if isinstance(modifier.value, BlockNode):
                            verify_weight_modifier(modifier.value, "COUNTRY", ctx, rel, issues)

    elif norm.startswith("events/"):
        declared_ns = {
            a.value.value
            for a in root.get_all("add_namespace")
            if isinstance(a.value, BareValueNode)
        }
        for ev in root.assignments():
            if ev.key not in ("country_event", "news_event", "state_event", "unit_leader_event"):
                continue
            if not isinstance(ev.value, BlockNode):
                continue
            ev_scope = "STATE" if ev.key == "state_event" else ("CHARACTER" if ev.key == "unit_leader_event" else "COUNTRY")
            id_n = ev.value.get("id")
            if isinstance(id_n, BareValueNode) and "." in id_n.value:
                ns = id_n.value.split(".", 1)[0]
                if ns not in declared_ns:
                    issues.append(
                        Issue(rel, id_n.line, id_n.col, "UNDECLARED_EVENT_NAMESPACE", f"Event '{id_n.value}' namespace '{ns}' not declared with add_namespace in this file")
                    )
            tb = ev.value.get("trigger")
            if isinstance(tb, BlockNode):
                verify_trigger_block(tb, ev_scope, ctx, rel, issues)
            imm = ev.value.get("immediate")
            if isinstance(imm, BlockNode):
                verify_effect_block(imm, ev_scope, ctx, rel, issues)
            for opt in ev.value.get_all("option"):
                if isinstance(opt.value, BlockNode):
                    ob = opt.value
                    ot = ob.get("trigger")
                    if isinstance(ot, BlockNode):
                        verify_trigger_block(ot, ev_scope, ctx, rel, issues)
                    ac = ob.get("ai_chance")
                    if isinstance(ac, BlockNode):
                        for modifier in ac.get_all("modifier"):
                            if isinstance(modifier.value, BlockNode):
                                verify_weight_modifier(modifier.value, ev_scope, ctx, rel, issues)
                    # Remaining assignments inside option (except name, ai_chance, trigger) are effects
                    eff_sub = BlockNode(
                        items=[x for x in ob.items if not (isinstance(x, AssignmentNode) and x.key in ("name", "trigger", "ai_chance", "exclusive_trigger"))],
                        line=ob.line,
                        col=ob.col,
                    )
                    verify_effect_block(eff_sub, ev_scope, ctx, rel, issues)

    elif norm.startswith("common/ideas/"):
        ib = root.get("ideas")
        if isinstance(ib, BlockNode):
            for cat in ib.assignments():
                if not isinstance(cat.value, BlockNode):
                    continue
                for idea in cat.value.assignments():
                    if not isinstance(idea.value, BlockNode):
                        continue
                    for tk in ("allowed", "available", "visible", "cancel", "allowed_civil_war"):
                        tb = idea.value.get(tk)
                        if isinstance(tb, BlockNode):
                            verify_trigger_block(tb, "COUNTRY", ctx, rel, issues)
                    mb = idea.value.get("modifier")
                    if isinstance(mb, BlockNode):
                        verify_modifier_block(mb, ctx, rel, issues)

    elif norm.startswith("common/dynamic_modifiers/"):
        for dm in root.assignments():
            if not isinstance(dm.value, BlockNode):
                continue
            for tk in ("enable", "remove_trigger"):
                tb = dm.value.get(tk)
                if isinstance(tb, BlockNode):
                    verify_trigger_block(tb, "ANY", ctx, rel, issues)
            verify_modifier_block(
                dm.value,
                ctx,
                rel,
                issues,
                skip_keys={"enable", "remove_trigger", "icon", "attacker_modifier"},
            )

    elif norm.startswith("common/on_actions/"):
        oa = root.get("on_actions")
        if isinstance(oa, BlockNode):
            for hook in oa.assignments():
                hkey = hook.key
                is_tagged = bool(re.match(r'^on_(daily|weekly|monthly)_[A-Z0-9]{3}$', hkey))
                if not is_tagged and ctx.on_actions_all and hkey not in ctx.on_actions_all:
                    issues.append(
                        Issue(rel, hook.line, hook.col, "UNKNOWN_ON_ACTION", f"Unknown on_action hook '{hkey}' (not in 1.19.2 on_actions)")
                    )
                if isinstance(hook.value, BlockNode):
                    hook_scope = ON_ACTION_SCOPE.get(hkey, "CHARACTER" if "leader" in hkey or "operative" in hkey else "COUNTRY")
                    for eff_blk in hook.value.get_all("effect"):
                        if isinstance(eff_blk.value, BlockNode):
                            verify_effect_block(eff_blk.value, hook_scope, ctx, rel, issues, in_global_on_daily=(hkey == "on_daily"))

    elif norm.startswith("common/scripted_effects/"):
        for se in root.assignments():
            if isinstance(se.value, BlockNode):
                verify_effect_block(se.value, "ANY", ctx, rel, issues)

    elif norm.startswith("common/scripted_triggers/"):
        for st in root.assignments():
            if isinstance(st.value, BlockNode):
                verify_trigger_block(st.value, "ANY", ctx, rel, issues)

    elif norm.startswith("common/scripted_guis/"):
        sg = root.get("scripted_gui")
        if isinstance(sg, BlockNode):
            valid_ctx = set(ctx.sgui_spec.get("context_types", []))
            valid_tok = set(ctx.sgui_spec.get("parent_window_tokens", []))
            for gui in sg.assignments():
                if not isinstance(gui.value, BlockNode):
                    continue
                gb = gui.value
                verify_gui_bindings(gb, ctx, rel, issues)
                ct = gb.get("context_type")
                if isinstance(ct, BareValueNode) and valid_ctx and ct.value not in valid_ctx:
                    issues.append(
                        Issue(rel, ct.line, ct.col, "INVALID_SGUI_CONTEXT", f"Invalid context_type '{ct.value}'; expected one of {sorted(valid_ctx)}")
                    )
                pt = gb.get("parent_window_token")
                if isinstance(pt, BareValueNode) and valid_tok and pt.value not in valid_tok:
                    issues.append(
                        Issue(rel, pt.line, pt.col, "INVALID_SGUI_PARENT", f"Invalid parent_window_token '{pt.value}'")
                    )
                for field in gb.get_all("ai_test_scopes"):
                    if isinstance(field.value, BareValueNode) and field.value.value not in ctx.sgui_spec.get("ai_test_scopes", []):
                        issues.append(Issue(rel, field.line, field.col, "INVALID_SGUI_AI_SCOPE",
                                            f"Unknown ai_test_scopes '{field.value.value}'"))
                if gb.get("dirty") is None:
                    issues.append(
                        Issue(rel, gui.line, gui.col, "MISSING_SGUI_DIRTY", f"scripted_gui '{gui.key}' has no 'dirty = <var>' flag (runs every tick, hurts FPS)", severity="warning")
                    )
                gscope = "STATE" if (isinstance(ct, BareValueNode) and "state" in ct.value) else "COUNTRY"
                for tk in ("visible", "ai_enabled", "ai_check", "ai_check_scope"):
                    tb = gb.get(tk)
                    if isinstance(tb, BlockNode):
                        verify_trigger_block(tb, gscope, ctx, rel, issues)
                trigs = gb.get("triggers")
                if isinstance(trigs, BlockNode):
                    for t_entry in trigs.assignments():
                        if isinstance(t_entry.value, BlockNode):
                            verify_trigger_block(t_entry.value, gscope, ctx, rel, issues)
                effs = gb.get("effects")
                if isinstance(effs, BlockNode):
                    for e_entry in effs.assignments():
                        if isinstance(e_entry.value, BlockNode):
                            verify_effect_block(e_entry.value, gscope, ctx, rel, issues)

    elif norm.startswith("history/countries/"):
        for item in root.assignments():
            if re.match(r"^\d{4}\.\d+\.\d+", item.key) and isinstance(item.value, BlockNode):
                verify_pdx_semantic(rel, item.value, ctx, issues)
            elif item.key not in HISTORY_COMMANDS:
                verify_effect_statement(item, "COUNTRY", ctx, rel, issues)

    elif norm.startswith("common/characters/"):
        cb = root.get("characters")
        if isinstance(cb, BlockNode):
            for ch in cb.assignments():
                if not isinstance(ch.value, BlockNode):
                    continue
                ports = ch.value.get("portraits")
                if isinstance(ports, BlockNode):
                    for role_p in ports.assignments():
                        if isinstance(role_p.value, BlockNode):
                            for sz in role_p.value.assignments():
                                if isinstance(sz.value, BareValueNode) and sz.value.value.startswith("GFX_"):
                                    if sz.value.value not in ctx.sprites:
                                        issues.append(
                                            Issue(rel, sz.value.line, sz.value.col, "MISSING_PORTRAIT_SPRITE", f"Portrait sprite '{sz.value.value}' not defined in .gfx", severity="warning")
                                        )


def collect_target_files(paths: list[Path], base_root: Path) -> list[tuple[Path, str]]:
    out: list[tuple[Path, str]] = []
    skip_dirs = {".git", ".modkit", "dist", "assessment", "constraints", "docs", "stages", "modkit"}
    for p in paths:
        if p.is_file():
            try:
                rel = str(p.resolve().relative_to(base_root.resolve()))
            except ValueError:
                rel = p.name
            out.append((p, rel))
        elif p.is_dir():
            for dp, dns, fns in os.walk(p):
                dns[:] = [d for d in dns if d not in skip_dirs]
                for fn in sorted(fns):
                    if fn.endswith((".txt", ".gfx", ".gui", ".yml")):
                        fp = Path(dp) / fn
                        try:
                            rel = str(fp.resolve().relative_to(base_root.resolve()))
                        except ValueError:
                            rel = str(fp.relative_to(p))
                        out.append((fp, rel))
    return out


def verify_paths(
    target_paths: list[Path],
    base_root: Path,
    mod_root: Path,
    vanilla: Path | None,
    overlay_roots: list[Path] | None = None,
) -> list[Issue]:
    if not API_JSON.is_file():
        raise SystemExit(f"Missing {API_JSON}; run `python3 tools/hoi4_grounding.py build` first.")
    api = json.loads(API_JSON.read_bytes().decode("utf-8"))
    ctx = GroundingContext(api, mod_root=mod_root, vanilla=vanilla, overlay_roots=overlay_roots)

    issues: list[Issue] = []
    files = collect_target_files(target_paths, base_root)
    for fp, rel in files:
        norm = rel.replace("\\", "/")
        if fp.suffix == ".yml":
            _, _, lerrs = parse_loc_file(str(fp))
            for e in lerrs:
                issues.append(Issue(rel, e.line, e.col, e.code, e.message, e.severity))
        elif fp.suffix in (".txt", ".gfx", ".gui"):
            # Skip non-PDX map helper files like buildings.txt/unitstacks if huge, or parse all scripts
            if norm.startswith("map/") and fp.name in ("buildings.txt", "unitstacks.txt"):
                continue
            ast_root, perrs = parse_pdx_file(str(fp))
            for e in perrs:
                issues.append(Issue(rel, e.line, e.col, e.code, e.message, e.severity))
            if fp.suffix == ".txt" and not perrs:
                verify_pdx_semantic(rel, ast_root, ctx, issues)
    return issues


def main() -> int:
    ap = argparse.ArgumentParser(description="HOI4 1.19.2 Deterministic Static Verifier CLI")
    ap.add_argument("paths", nargs="*", help="Files or directories to verify (default: full repo with --full)")
    ap.add_argument("--full", action="store_true", help="Verify all mod directories in repository")
    ap.add_argument("--root", default=str(REPO), help="Root for resolving relative paths of target files")
    ap.add_argument("--mod-root", default=str(REPO), help="Main mod root for loading descriptor/databases")
    ap.add_argument("--overlay", action="append", default=[], help="Extra overlay root(s) for scripted definitions")
    ap.add_argument("--vanilla", default=str(DEFAULT_VANILLA), help="Vanilla 1.19.2 directory")
    ap.add_argument("--json", action="store_true", help="Output JSON report")
    ap.add_argument("--strict", action="store_true", help="Exit 1 if any error is found")
    ap.add_argument("--fail-on-warn", action="store_true", help="Exit 1 on warnings too")
    ap.add_argument("--max-issues", type=int, default=80)
    args = ap.parse_args()

    base_root = Path(args.root).resolve()
    mod_root = Path(args.mod_root).resolve()
    vanilla = Path(args.vanilla) if args.vanilla else None

    if args.full or not args.paths:
        targets = [
            mod_root / d
            for d in ("common", "events", "history", "interface", "localisation")
            if (mod_root / d).exists()
        ]
        overlays = []
    else:
        targets = [Path(p).resolve() for p in args.paths]
        overlays = [Path(o).resolve() for o in args.overlay]
        if base_root != mod_root and base_root not in overlays:
            overlays.append(base_root)

    issues = verify_paths(targets, base_root=base_root, mod_root=mod_root, vanilla=vanilla, overlay_roots=overlays)
    err_cnt = sum(1 for i in issues if i.severity == "error")
    warn_cnt = sum(1 for i in issues if i.severity == "warning")

    if args.json:
        print(
            json.dumps(
                {
                    "errors": err_cnt,
                    "warnings": warn_cnt,
                    "issues": [asdict(i) for i in issues],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print(f"HOI4 1.19.2 Static Verifier: {err_cnt} error(s), {warn_cnt} warning(s)")
        for idx, iss in enumerate(issues):
            if idx >= args.max_issues:
                print(f"... ({len(issues) - args.max_issues} more issues omitted; use --json or --max-issues)")
                break
            tag = "ERR " if iss.severity == "error" else "WARN"
            print(f"  [{tag}] {iss.path}:{iss.line}:{iss.col} [{iss.code}] {iss.message}")

    if args.strict and err_cnt > 0:
        return 1
    if args.fail_on_warn and (err_cnt > 0 or warn_cnt > 0):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
