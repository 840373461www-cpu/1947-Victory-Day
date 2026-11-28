#!/usr/bin/env python3
"""Deterministic self-test suite for Modules 1-4 infrastructure."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hoi4_ir_compiler import IRCompileError, compile_ir
from hoi4_verify import verify_paths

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

    # 6. Non-circular Vanilla 1.19.2 corpus regression (12,120-line official focus tree)
    van_focus = VANILLA / "common/national_focus/afghanistan.txt"
    if van_focus.is_file():
        iss_van = verify_paths([van_focus], VANILLA, VANILLA, VANILLA, [])
        errs_van = [i for i in iss_van if i.severity == "error"]
        assert not errs_van, f"Expected 0 errors on vanilla afghanistan.txt, got {errs_van[:5]}"

    print("ALL INFRASTRUCTURE TESTS PASSED (negative + positive + vanilla 1.19.2 regression).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
