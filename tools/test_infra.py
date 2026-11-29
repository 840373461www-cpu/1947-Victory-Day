#!/usr/bin/env python3
"""Deterministic self-test suite for Modules 1-4 infrastructure."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import contextlib
import io
from types import SimpleNamespace
from unittest.mock import patch

import modkit
import hoi4_map_check
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hoi4_ir_compiler import IRCompileError, compile_ir, SymbolResolver, format_pdx_value, format_raw_or_dict_block
from hoi4_verify import verify_paths, GroundingContext, verify_pdx_semantic
from hoi4_parser import parse_pdx, parse_loc_yml
from hoi4_grounding import parse_scripted_gui_spec

REPO = Path(__file__).resolve().parent.parent
VANILLA = Path(os.environ.get("HOI4_VANILLA", "/mnt/windows_e/Hearts of Iron IV"))
API_JSON = REPO / "docs" / "hoi4-modding" / "api_1.19.2.json"
TOPO_JSON = REPO / "docs" / "hoi4-modding" / "world_topology.json"


def assert_code(issues, expected_code: str, desc: str) -> None:
    codes = {i.code for i in issues}
    assert expected_code in codes, f"[{desc}] expected {expected_code}, got {codes}"


def main() -> int:
    api = json.loads(API_JSON.read_bytes().decode("utf-8"))
    topo = json.loads(TOPO_JSON.read_bytes().decode("utf-8"))

    with tempfile.TemporaryDirectory() as tmp:
        tdir = Path(tmp)

        # 1. Catch hallucinated effect & trigger & wrong scope
        (tdir / "common/national_focus").mkdir(parents=True)
        (tdir / "common/national_focus/bad_focus.txt").write_text(
            """focus_tree = {
    id = bad_tree
    country = { factor = 0 modifier = { add = 10 tag = NJR } }
    focus = {
        id = bad_1
        icon = GFX_focus_generic_industry_1
        x = 0
        y = 0
        cost = 5
        available = { fake_nonexistent_trigger = yes }
        completion_reward = {
            add_building_construction = { type = infrastructure level = 1 }
            totally_fake_effect = 10
            set_variable = { big_num = 99999999 }
        }
    }
    focus = {
        id = bad_2
        icon = GFX_focus_generic_industry_1
        x = 0
        y = 0
        cost = 5
        completion_reward = { add_political_power = 10 }
    }
}
""",
            encoding="utf-8",
        )
        iss = verify_paths([tdir / "common/national_focus/bad_focus.txt"], tdir, REPO, VANILLA, [tdir])
        assert_code(iss, "UNKNOWN_TRIGGER", "hallucinated trigger")
        assert_code(iss, "WRONG_SCOPE_EFFECT", "state effect in country scope")
        assert_code(iss, "UNKNOWN_EFFECT", "hallucinated effect")
        assert_code(iss, "FIXED_POINT_OVERFLOW", "fixed point overflow")
        assert_code(iss, "DUPLICATE_FOCUS_COORD", "duplicate x/y")

        # 2. Catch unknown modifier
        (tdir / "common/ideas").mkdir(parents=True)
        (tdir / "common/ideas/bad_ideas.txt").write_text(
            "ideas = { country = { bad_idea = { modifier = { fake_mod_xyz = 0.5 } } } }\n",
            encoding="utf-8",
        )
        iss2 = verify_paths([tdir / "common/ideas/bad_ideas.txt"], tdir, REPO, VANILLA, [tdir])
        assert_code(iss2, "UNKNOWN_MODIFIER", "hallucinated modifier")

        # 3. Catch missing UTF-8 BOM in .yml
        (tdir / "localisation/simp_chinese").mkdir(parents=True)
        (tdir / "localisation/simp_chinese/bad_l_simp_chinese.yml").write_text(
            'l_simp_chinese:\n KEY_1:0 "hello"\n',
            encoding="utf-8",
        )
        iss3 = verify_paths([tdir / "localisation/simp_chinese/bad_l_simp_chinese.yml"], tdir, REPO, VANILLA, [tdir])
        assert_code(iss3, "MISSING_UTF8_BOM", "missing BOM")

        # 4. Catch compile-time IR topology assertion failure
        bad_ir = {
            "mod_prefix": "TEST",
            "assertions": [{"type": "states_adjacent", "a": "@state:613", "b": "@state:598"}],
        }
        try:
            compile_ir(bad_ir, tdir / "ir_fail", api, topo)
            raise AssertionError("Expected IRCompileError for non-adjacent states 613 and 598")
        except IRCompileError:
            pass

        # 5. Positive IR compile + verify 0 errors
        sample_ir = json.loads((REPO / "tools/ir_examples/sample_1947_china.ir.json").read_bytes().decode("utf-8"))
        out_ir = tdir / "ir_ok"
        compile_ir(sample_ir, out_ir, api, topo)
        iss_ok = verify_paths([out_ir], out_ir, REPO, VANILLA, [out_ir])
        errs_ok = [i for i in iss_ok if i.severity == "error"]
        assert not errs_ok, f"Expected 0 errors on sample IR, got {errs_ok}"

    # Each false-positive repair has an independent false-negative regression.
    spec = parse_scripted_gui_spec(VANILLA)
    assert len(spec["parent_window_tokens"]) == 30
    assert spec["ai_test_scopes"]
    ctx = GroundingContext(api, REPO, VANILLA)
    def semantic(rel, source):
        root, errors = parse_pdx(source)
        assert not errors, errors
        issues = []
        verify_pdx_semantic(rel, root, ctx, issues)
        return issues

    for field, value, code in (
        ("parent_window_token", "invented_tab", "INVALID_SGUI_PARENT"),
        ("ai_test_scopes", "invented_country_scope", "INVALID_SGUI_AI_SCOPE"),
    ):
        issues = semantic("common/scripted_guis/regression.txt",
                          f"scripted_gui = {{ test = {{ context_type = player_context dirty = x {field} = {value} }} }}")
        assert_code(issues, code, field)
    issues = semantic("common/national_focus/regression.txt", """
focus_tree = { id = test
 focus = { id = root x = 0 y = 0 }
 focus = { id = a relative_position_id = root x = 0 y = 1 }
 focus = { id = b relative_position_id = a x = 0 y = 0 }
}
""")
    assert_code(issues, "DUPLICATE_FOCUS_COORD", "relative collision")
    assert not ctx.is_valid_modifier("xyz_fake_drift")
    assert ctx.is_valid_modifier("democratic_drift")
    assert_code(semantic("common/ideas/regression.txt",
                        "ideas = { country = { test = { modifier = { xyz_fake_drift = 1 } } } }"),
                "UNKNOWN_MODIFIER", "invented template member")

    good = """test = {
 for_each_loop = { array = test value = v index = i break = stop add_political_power = 1 }
 random = { chance = 50 add_political_power = 1 }
 custom_override_tooltip = { tooltip = LOC add_political_power = 1 }
} """
    assert not [x for x in semantic("common/scripted_effects/regression.txt", good) if x.severity == "error"]
    assert_code(semantic("common/scripted_effects/regression.txt",
                        good.replace("add_political_power = 1", "invented_effect = yes")),
                "UNKNOWN_EFFECT", "loop body still checked")
    assert_code(semantic("history/countries/ZZZ - Test.txt", "capital = 613 invented_history = yes"),
                "UNKNOWN_EFFECT", "history whitelist remains closed")
    assert not semantic("history/countries/ZZZ - Test.txt",
                        'capital = 613 1947.1.1 = { oob = "ZZZ_1947" starting_train_buffer = 2 set_convoys = 5 }')
    assert_code(semantic("history/countries/ZZZ - Test.txt",
                        '1947.1.1 = { invented_history = yes }'),
                "UNKNOWN_EFFECT", "dated history whitelist remains closed")
    assert_code(semantic("common/on_actions/regression.txt",
                        "on_actions = { on_state_control_changed = { effect = { add_building_construction = { type = infrastructure level = 1 } } } }"),
                "WRONG_SCOPE_EFFECT", "country hook rejects state effect")
    assert_code(semantic("common/on_actions/regression.txt",
                        "on_actions = { on_startup = { effect = { add_political_power = 1 } } }"),
                "WRONG_SCOPE_EFFECT", "startup has global execution scope")
    assert_code(parse_loc_yml(b'\xef\xbb\xbfl_simp_chinese: # comment\n KEY:0 "text"\n')[2],
                "MISSING_LOC_HEADER", "1.19.2 rejects header comments in engine")

    assert_code(semantic("common/scripted_triggers/regression.txt",
                        "test = { check_variable = { treasury >= cost } }"),
                "INVALID_VARIABLE_COMPARISON", "engine rejected >= shorthand")
    assert not semantic("common/scripted_triggers/regression.txt",
                        "test = { check_variable = { var = treasury value = cost compare = greater_than_or_equals } }")

    with patch.object(modkit, "pending_set", return_value={"pending"}), \
         patch.object(modkit, "allow_set", return_value={"allowed"}), \
         contextlib.redirect_stdout(io.StringIO()):
        for statuses, expected in (
            ({"pending": {"status": "same-pending"}, "allowed": {"status": "same-allowed"}}, 0),
            ({"raw": {"status": "same"}}, 1),
        ):
            with patch.object(modkit, "classify", return_value=statuses):
                assert modkit.cmd_check({}, SimpleNamespace(staged=False, strict=True)) == expected

    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)
        compile_ir({"mod_prefix": "TEST", "tags": [{"tag": "ZZZ", "capital": 613}]}, out, api, topo)
        errors = [x for x in verify_paths([out], out, REPO, VANILLA, [out]) if x.severity == "error"]
        assert not errors, errors

    with patch.object(sys, "argv", ["hoi4_map_check", "--strict", "--json", "--no-inspector", "--no-topology"]), \
         contextlib.redirect_stdout(io.StringIO()):
        for issues, expected in (([], 0), ([{"severity": "error"}], 1)):
            with patch.object(hoi4_map_check, "run_map_check", return_value={"issues": issues}):
                assert hoi4_map_check.main() == expected

    resolver = SymbolResolver(topo)
    assert resolver.resolve_state("@state:nanjing") == 1035
    assert resolver.resolve_state("@state:南京") == 1035
    assert resolver.resolve_state("@state:jiangsu") == 598
    assert resolver.resolve_state("@state:江苏") == 598
    assert not parse_pdx("name = " + format_pdx_value('a "quoted" name'))[1]
    assert not parse_pdx(format_raw_or_dict_block("{ add_political_power = 1 }", 0)[1:-1])[1]

    for source, codes in (
        ("x = { 613 = { add_building_construction = { type = infra lvl = 1 } } }",
         {"UNKNOWN_PARAMETER", "MISSING_PARAMETER", "UNKNOWN_BUILDING"}),
        ("x = { country_event = { id = vd47_sample.1 day = 3 } }", {"UNKNOWN_PARAMETER"}),
        ("x = { add_timed_idea = { idea = no_such_idea duration = 90 } }",
         {"UNKNOWN_PARAMETER", "MISSING_PARAMETER", "UNKNOWN_IDEA"}),
        ("x = { recruit_character = no_such_character }", {"UNKNOWN_CHARACTER"}),
    ):
        issues = semantic("common/scripted_effects/regression.txt", source)
        for code in codes:
            assert_code(issues, code, source)
    assert not [i for i in semantic("common/scripted_effects/regression.txt",
        "x = { country_event = { id = vd47_sample.1 months = 1 random = 5 } add_timed_idea = { idea = war_economy months = 1 } }")
        if i.severity == "error"]

    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        # A GUI callback must exist in its own window or a bound entry template.
        (base / "interface").mkdir()
        (base / "interface/test.gui").write_text('guiTypes = { containerWindowType = { name = "test_window" buttonType = { name = "real_button" } } }')
        local_ctx = GroundingContext(api, base, VANILLA)
        for button, expected in (("real_button", False), ("invented_button", True)):
            root, errors = parse_pdx('scripted_gui = { test = { context_type = player_context window_name = "test_window" parent_window_token = top_bar ai_test_scopes = test_self_country dirty = x effects = { '+button+'_click = { add_political_power = 1 } } } }')
            issues = []
            verify_pdx_semantic("common/scripted_guis/test.txt", root, local_ctx, issues)
            assert bool([i for i in issues if i.code == "UNKNOWN_GUI_ELEMENT"]) == expected
        minimal = {"mod_prefix": "TEST", "tags": [{"tag": "ZZZ", "capital": "@state:南京", "oob": "ZZZ_1951"}],
                   "ideas": [{"id": "test_idea", "picture": "test_custom_icon", "desc": "原样 @state:613"}],
                   "focus_trees": [{"id": "test_tree", "country_tag": "ZZZ", "focuses": [
                       {"id": "a", "icon": "GFX_goal_unknown", "x": 0, "y": 0, "mutually_exclusive": ["b"]},
                       {"id": "b", "icon": "GFX_goal_unknown", "x": 2, "y": 0},
                       {"id": "c", "icon": "GFX_goal_unknown", "prerequisites": [["a", "b"]],
                        "relative_position_id": "a", "dx": 0, "dy": 1,
                        "completion_reward": ["if = { limit = { always = yes } add_political_power = 1 }",
                                              "if = { limit = { always = yes } add_political_power = 2 }"]}]}]}
        written = compile_ir(minimal, base / "valid", api, topo)
        history = next(p for p in written if "history/countries" in str(p)).read_text()
        assert 'oob = "ZZZ_1951"' in history and "capital = 1035" in history
        tree = (base / "valid/common/national_focus/test_tree.txt").read_text()
        assert "prerequisite = { focus = a focus = b }" in tree
        assert tree.count("mutually_exclusive =") == 2
        assert tree.count("if =") == 2
        gfx = (base / "valid/interface/TEST_generated.gfx").read_text()
        assert "GFX_idea_test_custom_icon" in gfx
        loc = (base / "valid/localisation/simp_chinese/TEST_generated_l_simp_chinese.yml").read_text(encoding="utf-8-sig")
        assert "原样 @state:613" in loc
        for mutation in ({"scientist": {}},
                {"focus_trees": [{"id": "t", "country_tag": "ZZZ", "focuses": [
                    {"id": "a", "icon": "GFX_goal_unknown", "x": 0, "y": 0, "mutually_exclusive": ["missing"]}]}]},
                {"focus_trees": [{"id": "t", "country_tag": "ZZZ", "focuses": [
                    {"id": "a", "icon": "GFX_goal_unknown", "x": 0, "y": 0},
                    {"id": "b", "icon": "GFX_goal_unknown", "parent": ["a", "missing"]}]}]}, {"focus_trees": [{"id": "t", "country_tag": "ZZZ", "focuses": [
                {"id": "a", "icon": "GFX_goal_unknown", "x": 1}]}]},
                {"events": [{"id": "test.1", "options": [{"ai_chanc": {"factor": 1}}]}]}):
            try:
                compile_ir({"mod_prefix": "TEST", **mutation}, base / "bad", api, topo)
                raise AssertionError("Unknown/partial IR fields must be rejected")
            except IRCompileError:
                pass

    # Non-circular regression covers different original engine entry points.
    for rel in ("common/national_focus/afghanistan.txt", "common/national_focus/usa.txt",
                "common/on_actions/00_on_actions.txt", "history/countries/GER - Germany.txt"):
        source = VANILLA / rel
        assert source.is_file(), source
        errors = [x for x in verify_paths([source], VANILLA, VANILLA, VANILLA, []) if x.severity == "error"]
        assert not errors, (rel, errors[:10])

    with tempfile.TemporaryDirectory() as tmp:
        compile_ir({"mod_prefix": "FRA_TEST", "characters": [{
            "id": "FRA_test_corporatist", "tag": "FRA",
            "country_leader": {"ideology": "corporatism_subtype"}
        }]}, Path(tmp), api, topo)

    print("ALL INFRASTRUCTURE TESTS PASSED (negative + positive + vanilla 1.19.2 regression).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
