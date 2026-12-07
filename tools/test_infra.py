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

from pathlib import Path
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import modkit
import hoi4_map_check
import hoi4_ir_compiler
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

    # A real mod sprite must retain its artwork across repeated compilation.
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "interface").mkdir()
        sprite_file = root / "interface/existing.gfx"
        sprite_file.write_text(
            'spriteTypes = { spriteType = { name = "GFX_review_existing" '
            'texturefile = "gfx/event_pictures/existing.dds" } }')
        bundle = {"mod_prefix": "SPRITE_TEST", "events": [{
            "id": "sprite_test.1", "title": "Test", "desc": "Test",
            "picture": "GFX_review_existing", "options": [{"name": "OK"}],
        }]}
        generated = root / "interface/SPRITE_TEST_generated.gfx"
        generated.write_text('spriteTypes = { spriteType = { name = "GFX_review_existing" } }')
        compile_ir(bundle, root, api, topo, root, VANILLA)
        assert "GFX_review_existing" not in generated.read_text()
        sprite_file.unlink()
        compile_ir(bundle, root, api, topo, root, VANILLA)
        assert "GFX_review_existing" in generated.read_text()

    # Six-way choice events must preserve both their description and fourth button.
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        bundle = {"mod_prefix": "CHOICE_TEST", "events": [{
            "id": "choice_test.1", "title": "Choice", "desc": "Event description",
            "options": [{"name": f"Choice {index}"} for index in range(1, 7)],
        }]}
        compile_ir(bundle, root, api, topo, REPO, VANILLA)
        event_text = (root / "events/CHOICE_TEST_events.txt").read_text()
        localisation = (root / "localisation/simp_chinese/CHOICE_TEST_generated_l_simp_chinese.yml").read_text(encoding="utf-8-sig")
        assert "desc = choice_test.1.d" in event_text
        assert "name = choice_test.1.option_d" in event_text
        assert 'choice_test.1.d:0 "Event description"' in localisation
        assert 'choice_test.1.option_d:0 "Choice 4"' in localisation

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
    for hook in ("on_daily", "on_weekly", "on_monthly", "on_monthly_GER"):
        assert not semantic("common/on_actions/regression.txt",
                            f"on_actions = {{ {hook} = {{ effect = {{ add_political_power = 1 }} }} }}")
        assert_code(semantic("common/on_actions/regression.txt",
                            f"on_actions = {{ {hook} = {{ effect = {{ add_building_construction = {{ type = infrastructure level = 1 }} }} }} }}"),
                    "WRONG_SCOPE_EFFECT", f"{hook} rejects state effects")
    assert_code(parse_loc_yml(b'\xef\xbb\xbfl_simp_chinese: # comment\n KEY:0 "text"\n')[2],
                "MISSING_LOC_HEADER", "1.19.2 rejects header comments in engine")

    for op in (">=", "<=", "!=", "?="):
        assert_code(semantic("common/scripted_triggers/regression.txt",
                            f"test = {{ check_variable = {{ treasury {op} cost }} }}"),
                    "INVALID_VARIABLE_COMPARISON", f"engine rejected {op} shorthand")
    for op in ("=", ">", "<"):
        assert not semantic("common/scripted_triggers/regression.txt",
                            f"test = {{ check_variable = {{ treasury {op} cost }} }}")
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
        ("x = { if = { limit = { check_variable = { my_var = 10 compare = bogus } } add_political_power = 1 } }",
         {"INVALID_COMPARISON"}),
        ("x = { if = { limit = { check_variable = { var = my_var value = 10 compare = bogus } } add_political_power = 1 } }",
         {"INVALID_COMPARISON"}),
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
    assert not semantic("common/scripted_triggers/regression.txt",
                        "x = { check_variable = { my_var = 10 compare = equals } }")
    division = semantic("common/scripted_effects/regression.txt",
                        "x = { divide_temp_variable = { my_var = 0 if_zero = 7 } }")
    assert any(i.code == "UNRELIABLE_IF_ZERO" and i.severity == "warning" for i in division)
    assert not [i for i in division if i.severity == "error"], division
    assert not semantic("common/scripted_effects/regression.txt",
                        "x = { divide_temp_variable = { var = my_var value = 100 } }")

    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        # A GUI callback must exist in its own window or a bound entry template.
        (base / "interface").mkdir()
        (base / "interface/test.gui").write_text('guiTypes = { containerWindowType = { name = "test_window" buttonType = { name = "real_button" } containerWindowType = { name = "nested_window" iconType = { name = "nested_icon" } } } containerWindowType = { name = "other_window" buttonType = { name = "real_button" } } }')
        local_ctx = GroundingContext(api, base, VANILLA)
        assert "nested_window" in local_ctx.gui_windows()
        assert "nested_icon" in local_ctx.gui_windows()["test_window"]
        assert "real_button" not in local_ctx.gui_windows()
        assert "nested_icon" not in local_ctx.gui_windows()
        def gui_issues(fields):
            root, errors = parse_pdx('scripted_gui = { test = { context_type = player_context dirty = x '+fields+' } }')
            assert not errors, errors
            issues = []
            verify_pdx_semantic("common/scripted_guis/test.txt", root, local_ctx, issues)
            return issues
        assert_code(gui_issues('window_name = "real_button"'), "UNKNOWN_GUI_WINDOW", "button cannot be a GUI window")
        assert_code(gui_issues('window_name = "test_window" parent_window_name = "nested_icon"'), "UNKNOWN_GUI_PARENT", "icon cannot be a parent window")
        assert not gui_issues('window_name = "nested_window" parent_window_name = "test_window"')
        for field, suffix in (("effects", "visible"), ("effects", "click_enabled"), ("effects", "enabled"),
                              ("triggers", "click"), ("triggers", "alt_right_click")):
            assert_code(gui_issues(f'window_name = "test_window" {field} = {{ real_button_{suffix} = {{ }} }}'),
                        "UNKNOWN_GUI_ELEMENT", f"wrong {field} suffix {suffix}")
        for field, suffix in (("effects", "click"), ("effects", "alt_right_click"),
                              ("triggers", "visible"), ("triggers", "enabled"), ("triggers", "alt_right_click_enabled")):
            assert not gui_issues(f'window_name = "test_window" {field} = {{ real_button_{suffix} = {{ }} }}')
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
                        "dx": 0, "dy": 1,
                        "allow_branch": "{ has_country_flag = test_branch }",
                        "select_effect": ["@state:南京 = { add_extra_state_shared_building_slots = 1 }",
                                          "set_country_flag = test_branch"],
                        "cancel_if_invalid": True, "continue_if_invalid": False,
                        "ai_will_do": {"factor": 1, "modifier": {"factor": 0, "is_ai": True}},
                        "completion_reward": ["if = { limit = { always = yes } add_political_power = 1 }",
                                              "if = { limit = { always = yes } add_political_power = 2 }"]}]}]}
        written = compile_ir(minimal, base / "valid", api, topo)
        history = next(p for p in written if "history/countries" in str(p)).read_text()
        assert 'oob = "ZZZ_1951"' in history and "capital = 1035" in history
        tree = (base / "valid/common/national_focus/test_tree.txt").read_text()
        assert "prerequisite = { focus = a focus = b }" in tree
        assert tree.count("mutually_exclusive =") == 2
        assert tree.count("if =") == 2
        parsed_tree, parse_errors = parse_pdx(tree)
        assert not parse_errors
        child = next(n.value for n in parsed_tree.get("focus_tree").get_all("focus") if n.value.get("id").value == "c")
        assert child.get("relative_position_id").value == "a"
        assert child.get("y").value == "1"
        assert child.get("allow_branch").get("has_country_flag").value == "test_branch"
        selected = child.get("select_effect")
        assert selected.get("1035").get("add_extra_state_shared_building_slots").value == "1"
        assert selected.get("set_country_flag").value == "test_branch"
        assert child.get("cancel_if_invalid").value == "yes"
        assert child.get("continue_if_invalid").value == "no"
        assert child.get("ai_will_do").get("modifier").get("is_ai").value == "yes"
        first_focus = parsed_tree.get("focus_tree").get_all("focus")[0].value
        assert first_focus.get("cancel_if_invalid") is None
        issues = []
        bad_tree, parse_errors = parse_pdx(tree.replace("is_ai = yes", "invented_ai_weight_trigger = yes"))
        assert not parse_errors
        verify_pdx_semantic("common/national_focus/test_tree.txt", bad_tree, local_ctx, issues)
        assert_code(issues, "UNKNOWN_TRIGGER", "invalid trigger in focus AI weight")
        gfx = (base / "valid/interface/TEST_generated.gfx").read_text()
        assert "GFX_idea_test_custom_icon" in gfx
        loc = (base / "valid/localisation/simp_chinese/TEST_generated_l_simp_chinese.yml").read_text(encoding="utf-8-sig")
        assert "原样 @state:613" in loc
        for mutation in ({"scientist": {}}, {"characters": [{"id": "test", "desc": "unsupported"}]},
                {"focus_trees": [{"id": "t", "country_tag": "ZZZ", "focuses": [
                    {"id": "a", "icon": "GFX_goal_unknown", "x": 0, "y": 0, "mutually_exclusive": ["missing"]}]}]},
                {"focus_trees": [{"id": "t", "country_tag": "ZZZ", "focuses": [
                    {"id": "a", "icon": "GFX_goal_unknown", "x": 0, "y": 0},
                    {"id": "b", "icon": "GFX_goal_unknown", "parent": ["a", "missing"]}]}]}, {"focus_trees": [{"id": "t", "country_tag": "ZZZ", "focuses": [
                {"id": "a", "icon": "GFX_goal_unknown", "x": 1}]}]},
                {"focus_trees": [{"id": "t", "country_tag": "ZZZ", "focuses": [
                    {"id": "a", "icon": "GFX_goal_unknown", "cancel_if_invalid": "yes"}]}]},
                {"focus_trees": [{"id": "t", "country_tag": "ZZZ", "focuses": [
                    {"id": "a", "icon": "GFX_goal_unknown", "allow_branch": True}]}]},
                {"events": [{"id": "test.1", "options": [{"ai_chanc": {"factor": 1}}]}]},
                {"events": [{"id": "test.2", "options": [{"name": "Bad", "effect": {"if": "{ a = }"}}]}]}):
            try:
                compile_ir({"mod_prefix": "TEST", **mutation}, base / "bad", api, topo)
                raise AssertionError("Unknown/partial IR fields must be rejected")
            except IRCompileError:
                pass

        # 20-option events must not collide with .t/.d; comments must ignore @state:; hyphen/space aliases resolve.
        twenty_opts = [{"name": f"Opt {i}"} for i in range(1, 21)]
        sample_topo = {"states": {"16": {"name": "Ile-de-France", "aliases": ["Ile de France"], "coastal": False, "adjacent_states": [], "owner": "FRA"}}}
        compile_ir({
            "mod_prefix": "EDGE",
            "events": [{
                "id": "edge.1",
                "title": "Edge Title",
                "desc": "Edge Desc",
                "immediate": "# comment @state:nonexistent_comment_ref\n@state:\"Ile de France\" = { add_extra_state_shared_building_slots = 1 }",
                "options": twenty_opts,
            }],
        }, base / "edge", api, sample_topo)
        edge_ev = (base / "edge/events/EDGE_events.txt").read_text()
        edge_loc = (base / "edge/localisation/simp_chinese/EDGE_generated_l_simp_chinese.yml").read_text(encoding="utf-8-sig")
        assert "16 = { add_extra_state_shared_building_slots = 1 }" in edge_ev
        assert "name = edge.1.option_d" in edge_ev and "name = edge.1.option_t" in edge_ev
        assert 'edge.1.t:0 "Edge Title"' in edge_loc and 'edge.1.option_t:0 "Opt 20"' in edge_loc

        # Verifier catches wrong-scope inside called scripted_effects/triggers, mutually_exclusive refs, and decision/event AI weights.
        se_dir = base / "se_test"
        (se_dir / "common/scripted_effects").mkdir(parents=True)
        (se_dir / "common/scripted_triggers").mkdir(parents=True)
        (se_dir / "common/national_focus").mkdir(parents=True)
        (se_dir / "common/decisions").mkdir(parents=True)
        (se_dir / "events").mkdir(parents=True)
        (se_dir / "common/scripted_effects/bad_se.txt").write_text("bad_state_eff_in_country = { add_core_of = FRA }\n")
        (se_dir / "common/scripted_triggers/bad_st.txt").write_text("bad_state_trig_in_country = { is_coastal = yes }\n")
        (se_dir / "common/national_focus/bad_me.txt").write_text(
            "focus_tree = { id = t country = { factor = 0 } focus = { id = f1 icon = GFX_goal_unknown x = 0 y = 0 mutually_exclusive = { focus = ghost } available = { bad_state_trig_in_country = yes } completion_reward = { bad_state_eff_in_country = yes } } }\n"
        )
        (se_dir / "common/decisions/bad_dec.txt").write_text(
            "cat = { d1 = { ai_will_do = { factor = 1 modifier = { factor = 0 bogus_dec_trig = yes } } } }\n"
        )
        (se_dir / "events/bad_ev.txt").write_text(
            "add_namespace = evbad\ncountry_event = { id = evbad.1 title = a desc = b option = { name = c ai_chance = { factor = 1 modifier = { factor = 0 bogus_ev_trig = yes } } } }\n"
        )
        se_issues = verify_paths([se_dir], se_dir, se_dir, VANILLA, [se_dir])
        assert_code(se_issues, "WRONG_SCOPE_EFFECT", "call-site scripted_effect scope")
        assert_code(se_issues, "WRONG_SCOPE_TRIGGER", "call-site scripted_trigger scope")
        assert_code(se_issues, "MISSING_FOCUS_REF", "mutually_exclusive focus ref")
        assert_code(se_issues, "UNKNOWN_TRIGGER", "decision/event AI weight triggers")
        (se_dir / "common/scripted_effects/bad_flag.txt").write_text(
            "bad_flag_timer = { set_country_flag = { flag = test_timer days = 30 } }\n"
        )
        flag_issues = verify_paths([se_dir / "common/scripted_effects/bad_flag.txt"], se_dir, se_dir, VANILLA, [se_dir])
        assert_code(flag_issues, "FLAG_TIMER_MISSING_VALUE", "timed flag without value = 1")

        # The CLI override must reach the validation context as well as post-verification.
        custom_vanilla = base / "custom_vanilla"
        custom_vanilla.mkdir()
        ir_path = base / "cli.ir.json"
        ir_path.write_text('{"mod_prefix": "TEST"}')
        with patch.object(sys, "argv", ["hoi4_ir_compiler", str(ir_path), "--out-dir", str(base / "cli_out"),
                                       "--mod-root", str(base), "--vanilla", str(custom_vanilla), "--no-verify"]), \
             patch.object(hoi4_ir_compiler, "GroundingContext", wraps=GroundingContext) as context_factory, \
             contextlib.redirect_stdout(io.StringIO()):
            assert hoi4_ir_compiler.main() == 0
            assert context_factory.call_args.args[2] == custom_vanilla

    # Tiny real bitmap fixture exercises CSV -> railway checks -> exported state graph.
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        mod, vanilla = base / "mod", base / "vanilla"
        (mod / "map").mkdir(parents=True)
        (mod / "history/states").mkdir(parents=True)
        (vanilla / "history/states").mkdir(parents=True)
        image = Image.new("RGB", (6, 2))
        colors = [(255, 0, 0), (0, 255, 0), (0, 0, 255)]
        image.putdata([color for _ in range(2) for color in colors for _ in range(2)])
        image.save(mod / "map/provinces.bmp")
        (mod / "map/definition.csv").write_text("".join(
            f"{i};{r};{g};{b};land;false;plains;1\n" for i, (r, g, b) in enumerate(colors, 1)))
        for sid, pid, name, root in ((10, 1, "Poland", vanilla), (20, 2, "Beta", mod), (30, 3, "Gamma", mod)):
            (root / f"history/states/{sid}-{name}.txt").write_text(
                f'state = {{ id = {sid} name = "STATE_{sid}" provinces = {{ {pid} }} }}')
        csv_path = mod / "map/adjacencies.csv"
        csv_path.write_text("From;To;Type;Through\n1;3;sea;-1\n1;2;impassable;-1\n")
        (mod / "map/railways.txt").write_text("1 2 1 2\n1 2 1 3\n")
        topology_out = base / "topology.json"
        with patch.object(hoi4_map_check, "TOPOLOGY_OUT", topology_out):
            report = hoi4_map_check.run_map_check(mod, vanilla, write_inspector=False)
            blocked = [i for i in report["issues"] if i["code"] == "DISCONNECTED_RAILWAY"]
            assert len(blocked) == 1 and "1 -> 2" in blocked[0]["message"], blocked
            generated = json.loads(topology_out.read_text())["states"]
            assert generated["10"]["adjacent_states"] == [30]
            assert 10 in generated["30"]["adjacent_states"]
            assert generated["10"]["aliases"] == ["Poland"]
            assert SymbolResolver({"states": generated}).resolve_state("@state:Poland") == 10
            csv_path.write_text("From;To;Type;Through\n1;3;sea;-1\n")
            report = hoi4_map_check.run_map_check(mod, vanilla, write_inspector=False)
            assert not [i for i in report["issues"] if i["code"] == "DISCONNECTED_RAILWAY"]
            assert json.loads(topology_out.read_text())["states"]["10"]["adjacent_states"] == [20, 30]
        buildings = mod / "map/buildings.txt"
        valid_sites = "".join(
            f"{sid};{kind};{x};10;0;0;0\n"
            for sid, x in ((10, 0), (20, 2), (30, 4))
            for kind in ("air_base", "rocket_site_spawn")
        )
        buildings.write_text(valid_sites)
        states, province_states, _ = hoi4_map_check.parse_states(
            hoi4_map_check.load_merged_dir(mod, vanilla, "history/states"), mod)
        _, color_ids = hoi4_map_check.parse_definition_csv(mod / "map/definition.csv")
        assert not hoi4_map_check.check_required_building_sites(
            buildings, mod / "map/provinces.bmp", color_ids, states, province_states)
        buildings.write_text(valid_sites.replace("10;air_base;0;10;0;0;0\n", ""))
        missing = hoi4_map_check.check_required_building_sites(
            buildings, mod / "map/provinces.bmp", color_ids, states, province_states)
        assert len(missing) == 1 and missing[0]["code"] == "MISSING_BUILDING_SITE"
        buildings.write_text(valid_sites.replace("10;air_base;0;", "10;air_base;2;"))
        invalid = hoi4_map_check.check_required_building_sites(
            buildings, mod / "map/provinces.bmp", color_ids, states, province_states)
        assert len(invalid) == 1 and invalid[0]["code"] == "INVALID_BUILDING_SITE"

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
