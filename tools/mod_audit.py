#!/usr/bin/env python3
"""1947-Victory-Day 现状整理与交互式规划工具生成器。

功能：
  1. 以"完全替换型 Mod + 1951 开局"视角，对仓库进行非哈希五类语义分类：
     - keep   : 自研与定制骨架
     - cleanup: 建议第一阶段清理（工程垃圾、清空空壳、0 字节、待确认残余）
     - fix    : 实测错误与冲突文件
     - stage1 : 第一阶段需基于其修改的底稿（停用原版国策、1936/39 国家底稿等）
     - later  : 中后期替换区（科技/编制/UI/音频/AI 等）
  2. 静态扫描 10 类实测错误与冲突，输出精确文件路径与明细。
  3. 生成自包含、可离线打标/批量标记/备注/导入导出的 HTML 工作台：
     assessment/mod-planner.html

只读扫描模组与原版目录，仅写出 --out（与可选 --json）。
"""
from __future__ import annotations

import argparse
import collections
import datetime
import html
import json
import os
import re
import subprocess
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONF_PATH = os.path.join(REPO_ROOT, "modkit.conf.json")
DEFAULT_VANILLA = "/mnt/windows_e/Hearts of Iron IV"
DEFAULT_OUT = os.path.join(REPO_ROOT, "assessment", "mod-planner.html")

TOOL_EXCLUDE_DIRS = {
    ".git", ".modkit", "dist", "tools", "modkit", "stages",
    "constraints", "assessment", "docs", "__pycache__",
}
TOOL_EXCLUDE_FILES = {
    "现状评估.md", "架构梳理.md", "架构梳理-文件分类.tsv",
    "MODKIT.md", "modkit.conf.json",
}

TNO_CLEANUP_CANDIDATES = {
    "common/decisions/GER_reichskommissariats_TNO.txt",
    "common/scripted_effects/DKXG_scriptedeffects.txt",
    "common/scripted_triggers/TNO_RUS_scripted_triggers.txt",
    "common/characters/Asia_leaders.txt",
    "common/characters/Russia_leaders.txt",
    "common/characters/ReichsKommissariat_leader.txt",
}

JUNK_FILES = {
    "上传.bat",
    "下载.bat",
    "gfx/leaders/SOV/Army/desktop.ini",
}


def read_text(path: str) -> str:
    with open(path, "rb") as fh:
        return fh.read().decode("utf-8-sig", "replace")


def strip_comments(text: str) -> str:
    return re.sub(r"#[^\n]*", "", text)


def strip_for_braces(text: str) -> str:
    text = re.sub(r'"[^"\n]*"', '""', text)
    return re.sub(r"#[^\n]*", "", text)


def git_cmd(repo: str, *args: str) -> str:
    res = subprocess.run(
        ["git", "-C", repo, *args],
        capture_output=True, text=True, check=False,
    )
    return res.stdout.strip()


def load_vanilla_path(cli_vanilla: str | None) -> str:
    if cli_vanilla:
        return cli_vanilla
    env = os.environ.get("HOI4_VANILLA")
    if env:
        return env
    if os.path.exists(CONF_PATH):
        try:
            conf = json.loads(read_text(CONF_PATH))
            if conf.get("vanilla"):
                return conf["vanilla"]
        except (OSError, json.JSONDecodeError):
            pass
    return DEFAULT_VANILLA


def load_modkit_marks(repo: str) -> dict[str, dict[str, str]]:
    """读取 modkit/pending.tsv 与 allow-same.tsv 中的已有标记。"""
    marks: dict[str, dict[str, str]] = {}
    for fname, kind in (("pending.tsv", "modkit_pending"), ("allow-same.tsv", "modkit_allow")):
        p = os.path.join(repo, "modkit", fname)
        if not os.path.isfile(p):
            continue
        for line in read_text(p).splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split("\t")
            rel = parts[0].replace("\\", "/")
            note = parts[1] if len(parts) > 1 else ""
            marks[rel] = {"kind": kind, "note": note}
    return marks


def walk_repo_files(repo: str) -> list[dict]:
    """收集仓库内模组相关文件（排除评估工具自身产物）。"""
    items = []
    for dp, dirnames, filenames in os.walk(repo):
        rel_dir = os.path.relpath(dp, repo).replace(os.sep, "/")
        if rel_dir == ".":
            dirnames[:] = sorted(d for d in dirnames if d not in TOOL_EXCLUDE_DIRS)
        else:
            top = rel_dir.split("/")[0]
            if top in TOOL_EXCLUDE_DIRS:
                dirnames[:] = []
                continue
            dirnames.sort()
        for fn in sorted(filenames):
            rel = fn if rel_dir == "." else f"{rel_dir}/{fn}"
            if rel in TOOL_EXCLUDE_FILES:
                continue
            full = os.path.join(dp, fn)
            try:
                size = os.path.getsize(full)
            except OSError:
                size = 0
            items.append({"rel": rel, "full": full, "size": size})
    return items


def walk_vanilla_files(vanilla: str) -> list[str]:
    found = []
    for dp, dirnames, filenames in os.walk(vanilla):
        if os.path.abspath(dp) == os.path.abspath(vanilla):
            dirnames[:] = [d for d in dirnames if d not in ("mod", "Paradox Interactive", ".git")]
        for fn in filenames:
            found.append(os.path.join(dp, fn))
    return found


def parse_descriptor(repo: str) -> dict:
    p = os.path.join(repo, "descriptor.mod")
    info = {
        "exists": os.path.isfile(p),
        "version": "",
        "supported_version": "",
        "path": "",
        "remote_file_id": "",
        "replace_paths": [],
        "has_dependencies": False,
        "raw": "",
    }
    if not info["exists"]:
        return info
    txt = read_text(p)
    info["raw"] = txt
    for key in ("version", "supported_version", "path", "remote_file_id"):
        m = re.search(rf'^\s*{key}\s*=\s*"([^"]*)"', txt, re.M)
        if m:
            info[key] = m.group(1)
    info["replace_paths"] = re.findall(r'^\s*replace_path\s*=\s*"([^"]*)"', txt, re.M)
    info["has_dependencies"] = bool(re.search(r'^\s*dependencies\s*=', txt, re.M))
    return info


def analyze_decisions(repo: str) -> dict:
    """识别 common/decisions 与 categories 中的整份清空空壳 vs 有效脚本。"""
    empty_files: set[str] = set()
    active_files: set[str] = set()
    for sub in ("common/decisions", "common/decisions/categories"):
        d = os.path.join(repo, sub)
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            fp = os.path.join(d, fn)
            if not os.path.isfile(fp) or not fn.endswith(".txt"):
                continue
            rel = f"{sub}/{fn}"
            stripped = strip_comments(read_text(fp)).strip()
            if not stripped:
                empty_files.add(rel)
            else:
                # 也检查是否只有空的 category = {} 壳（如 NATO.txt）
                no_empty_blocks = re.sub(r'[A-Za-z0-9_.\-]+\s*=\s*\{\s*\}', '', stripped).strip()
                if not no_empty_blocks:
                    empty_files.add(rel)
                else:
                    active_files.add(rel)
    return {"empty": empty_files, "active": active_files}


def analyze_national_focus(repo: str) -> dict:
    """区分已设 factor=0 停用的原版国策 vs 仍活跃/共享/通用国策。"""
    d = os.path.join(repo, "common/national_focus")
    disabled: set[str] = set()
    active: dict[str, str] = {}
    non_tree: set[str] = set()
    if not os.path.isdir(d):
        return {"disabled": disabled, "active": active, "non_tree": non_tree}
    for fn in sorted(os.listdir(d)):
        fp = os.path.join(d, fn)
        if not os.path.isfile(fp) or not fn.endswith(".txt"):
            continue
        rel = f"common/national_focus/{fn}"
        txt = strip_comments(read_text(fp))
        if fn == "00_titlebar_styles.txt" or ("focus_tree" not in txt and "shared_focus" not in txt):
            non_tree.add(rel)
            continue
        if "focus_tree" not in txt and "shared_focus" in txt:
            active[rel] = "shared_focus"
            continue
        hdr = txt.split("focus =")[0] if "focus =" in txt else txt
        has_default = bool(re.search(r'default\s*=\s*yes', hdr))
        has_f0 = bool(re.search(r'factor\s*=\s*0\b', hdr))
        has_fnz = bool(re.search(r'factor\s*=\s*[1-9]\d*', hdr))
        if has_default:
            active[rel] = "default_yes"
        elif has_f0 and not has_fnz:
            disabled.add(rel)
        else:
            active[rel] = "active_or_joint"
    return {"disabled": disabled, "active": active, "non_tree": non_tree}


def collect_vanilla_index(vanilla: str, has_vanilla: bool) -> dict:
    """收集原版（含 dlc）的事件、标签、GFX 精灵、OOB、州、目录计数。"""
    res = {
        "events": set(),
        "tags": set(),
        "color_tags": set(),
        "gfx_lower": set(),
        "oobs": set(),
        "dir_counts": collections.Counter(),
        "sr_files": {},
        "state_count": 0,
    }
    if not has_vanilla:
        return res

    for full in walk_vanilla_files(vanilla):
        rel = os.path.relpath(full, vanilla).replace(os.sep, "/")
        parts = rel.split("/")
        if len(parts) > 1:
            res["dir_counts"][parts[0]] += 1
        if len(parts) > 2:
            res["dir_counts"]["/".join(parts[:2])] += 1

        lower = rel.lower()
        if lower.endswith(".gfx"):
            txt = read_text(full)
            for m in re.findall(r'name\s*=\s*"([^"]+)"', txt):
                res["gfx_lower"].add(m.lower())
            for m in re.findall(r'name\s*=\s*([A-Za-z0-9_.\'-]+)', txt):
                res["gfx_lower"].add(m.lower())
        elif rel.startswith("events/") and lower.endswith(".txt"):
            txt = read_text(full)
            res["events"].update(
                f"{a}.{b}" for a, b in re.findall(r'^\s*id\s*=\s*([A-Za-z0-9_]+)\.(\d+)', txt, re.M)
            )
        elif rel.startswith("common/country_tags/") and lower.endswith(".txt"):
            res["tags"].update(re.findall(r'^\s*([A-Z0-9]{3})\s*=', read_text(full), re.M))
        elif rel == "common/countries/colors.txt":
            res["color_tags"].update(re.findall(r'^\s*([A-Z0-9]{3})\s*=\s*\{', read_text(full), re.M))
        elif (rel.startswith("history/units/") or "/history/units/" in lower) and lower.endswith(".txt"):
            res["oobs"].add(os.path.splitext(os.path.basename(rel))[0])
        elif rel.startswith("history/states/") and lower.endswith(".txt"):
            res["state_count"] += 1
        elif rel.startswith("map/strategicregions/") and lower.endswith(".txt"):
            res["sr_files"][os.path.basename(rel)] = full
    return res


def run_audit(repo: str, vanilla: str) -> dict:
    has_vanilla = os.path.isdir(os.path.join(vanilla, "common"))
    files = walk_repo_files(repo)
    file_map = {f["rel"]: f for f in files}
    descriptor = parse_descriptor(repo)
    van = collect_vanilla_index(vanilla, has_vanilla)
    dec_info = analyze_decisions(repo)
    nf_info = analyze_national_focus(repo)
    modkit_marks = load_modkit_marks(repo)

    # ---------------- 静态检查收集 ----------------
    issues_by_file: dict[str, list[dict]] = collections.defaultdict(list)
    def add_file_issue(rel: str, issue_id: str, label: str, sev: str = "P1"):
        issues_by_file[rel].append({"id": issue_id, "label": label, "sev": sev})

    # 1. 0 字节文件 & 工程垃圾
    zero_files = [f["rel"] for f in files if f["size"] == 0]
    junk_found = [f["rel"] for f in files if f["rel"] in JUNK_FILES]
    for rel in zero_files:
        add_file_issue(rel, "D0_ZERO", "0 字节空文件", "P2")
    for rel in junk_found:
        add_file_issue(rel, "D0_JUNK", "非模组工程/系统垃圾文件", "P1")

    # 2. 括号失衡 (.txt / .gfx / .gui)
    unbalanced = []
    for f in files:
        rel = f["rel"]
        if not rel.endswith((".txt", ".gfx", ".gui")):
            continue
        if rel.startswith(("localisation/", "map/")):
            continue
        txt = strip_for_braces(read_text(f["full"]))
        lb, rb = txt.count("{"), txt.count("}")
        if lb != rb:
            unbalanced.append({"file": rel, "open": lb, "close": rb})
            add_file_issue(rel, "D6_BRACES", f"括号失衡 ({lb} 个 {{ vs {rb} 个 }})", "P0")

    # 3. 事件定义与引用
    mod_events: set[str] = set()
    for f in files:
        if f["rel"].startswith("events/") and f["rel"].endswith(".txt"):
            txt = read_text(f["full"])
            mod_events.update(
                f"{a}.{b}" for a, b in re.findall(r'^\s*id\s*=\s*([A-Za-z0-9_]+)\.(\d+)', txt, re.M)
            )

    dead_event_groups = {
        "history_countries": [],
        "active_scripts": [],
        "active_focus": [],
        "disabled_focus": [],
    }
    all_dead_event_ids: set[str] = set()
    event_ref_re = re.compile(r'(?:country_event|news_event|state_event)\s*=\s*\{\s*id\s*=\s*([A-Za-z0-9_]+)\.(\d+)')
    for f in files:
        rel = f["rel"]
        if not rel.endswith(".txt") or rel.startswith("events/"):
            continue
        txt = strip_comments(read_text(f["full"]))
        evs = sorted({f"{a}.{b}" for a, b in event_ref_re.findall(txt)})
        miss = [e for e in evs if e not in mod_events]
        if not miss:
            continue
        all_dead_event_ids.update(miss)
        in_van = sum(1 for e in miss if e in van["events"]) if has_vanilla else 0
        rec = {
            "file": rel,
            "count": len(miss),
            "in_vanilla": in_van,
            "nowhere": len(miss) - in_van if has_vanilla else None,
            "samples": miss[:12],
        }
        if rel.startswith("history/countries/"):
            dead_event_groups["history_countries"].append(rec)
            add_file_issue(rel, "D2_EVENTS_HIST", f"开局历史触发 {len(miss)} 个被屏蔽事件", "P0")
        elif rel.startswith("common/national_focus/"):
            if rel in nf_info["disabled"]:
                dead_event_groups["disabled_focus"].append(rec)
                add_file_issue(rel, "D2_EVENTS_NF_DIS", f"已停用国策残留 {len(miss)} 个失效事件引用", "P2")
            else:
                dead_event_groups["active_focus"].append(rec)
                add_file_issue(rel, "D2_EVENTS_NF_ACT", f"活跃/共享国策含 {len(miss)} 个失效事件引用", "P1")
        else:
            dead_event_groups["active_scripts"].append(rec)
            add_file_issue(rel, "D2_EVENTS_SCRIPT", f"活跃脚本含 {len(miss)} 个失效事件引用", "P0")

    # 4. 国家标签注册 & colors.txt & 历史状态
    mod_tags: set[str] = set()
    for f in files:
        if f["rel"].startswith("common/country_tags/") and f["rel"].endswith(".txt"):
            mod_tags.update(re.findall(r'^\s*([A-Z0-9]{3})\s*=', read_text(f["full"]), re.M))

    mod_color_tags: set[str] = set()
    if "common/countries/colors.txt" in file_map:
        mod_color_tags.update(
            re.findall(r'^\s*([A-Z0-9]{3})\s*=\s*\{', read_text(file_map["common/countries/colors.txt"]["full"]), re.M)
        )
    missing_colors = sorted(mod_tags - mod_color_tags - van["color_tags"]) if mod_tags else []
    if missing_colors:
        add_file_issue("common/countries/colors.txt", "D8_COLORS", f"自注册标签缺少颜色定义: {', '.join(missing_colors)}", "P2")

    state_owners: collections.Counter = collections.Counter()
    states_1939: list[str] = []
    state_provs: collections.Counter = collections.Counter()
    for f in files:
        rel = f["rel"]
        if not rel.startswith("history/states/") or not rel.endswith(".txt"):
            continue
        txt = strip_comments(read_text(f["full"]))
        for t in re.findall(r'^\s*owner\s*=\s*([A-Z0-9]{3})', txt, re.M):
            state_owners[t] += 1
        if re.search(r'\b1939\.\d+\.\d+\b', txt):
            states_1939.append(rel)
            add_file_issue(rel, "D7_1939_STATE", "州历史含 1939.x 块（1951 开局会执行）", "P2")
        for m in re.finditer(r'provinces\s*=\s*\{([^}]*)\}', txt, re.S):
            for pid in re.findall(r'\d+', m.group(1)):
                state_provs[int(pid)] += 1

    # 5. 国家历史：未注册标签、缺失 OOB、1939/195x 块
    mod_oobs = {
        os.path.splitext(os.path.basename(f["rel"]))[0]
        for f in files if f["rel"].startswith("history/units/") and f["rel"].endswith(".txt")
    }
    all_oobs = mod_oobs | van["oobs"]
    unregistered_tags: list[dict] = []
    missing_oobs: list[dict] = []
    countries_1939: list[str] = []
    countries_195x: set[str] = set()

    for f in files:
        rel = f["rel"]
        if not rel.startswith("history/countries/") or not rel.endswith(".txt"):
            continue
        base = os.path.basename(rel)[:-4]
        m = re.match(r'^([A-Z0-9]{3})\b', base)
        tag = m.group(1) if m else base.strip()
        txt = strip_comments(read_text(f["full"]))

        if tag not in mod_tags and (not has_vanilla or tag not in van["tags"]):
            owned = state_owners.get(tag, 0)
            unregistered_tags.append({"tag": tag, "file": rel, "owned_states": owned})
            add_file_issue(rel, "D3_UNREG_TAG", f"标签 {tag} 未在 country_tags 注册（拥地 {owned} 州）", "P0")

        oobs_found = re.findall(
            r'\b(?:oob|set_oob|set_naval_oob|set_air_oob|load_oob)\s*=\s*"?([A-Za-z0-9_.\'-]+)"?',
            txt,
        )
        bad_oobs = sorted({o for o in oobs_found if o not in all_oobs and o.lower() != "empty"})
        if bad_oobs:
            missing_oobs.append({"file": rel, "tag": tag, "oobs": bad_oobs})
            add_file_issue(rel, "D5_MISSING_OOB", f"引用不存在的 OOB: {', '.join(bad_oobs)}", "P1")

        if re.search(r'\b1939\.\d+\.\d+\b', txt):
            countries_1939.append(rel)
            add_file_issue(rel, "D7_1939_COUNTRY", "国家历史含 1939.x 块", "P2")
        if re.search(r'\b195\d\.\d+\.\d+\b', txt):
            countries_195x.add(rel)

    unreg_owners = sorted(t for t in state_owners if t not in mod_tags and (not has_vanilla or t not in van["tags"]))

    # 6. 肖像路径 & GFX_portrait_*
    mod_gfx_lower: set[str] = set()
    for f in files:
        if f["rel"].endswith(".gfx"):
            txt = read_text(f["full"])
            for m in re.findall(r'name\s*=\s*"([^"]+)"', txt):
                mod_gfx_lower.add(m.lower())
            for m in re.findall(r'name\s*=\s*([A-Za-z0-9_.\'-]+)', txt):
                mod_gfx_lower.add(m.lower())
    all_gfx_lower = mod_gfx_lower | van["gfx_lower"]

    bad_direct_portraits: dict[str, list[str]] = collections.defaultdict(list)
    missing_gfx_portraits: dict[str, list[str]] = collections.defaultdict(list)
    todo_portrait_files: dict[str, int] = {}

    for f in files:
        rel = f["rel"]
        if not rel.startswith("common/") or not rel.endswith(".txt"):
            continue
        raw = read_text(f["full"])
        todos = len(re.findall(r'TODO\[\s*PORTRAIT', raw))
        if todos and rel.startswith("common/characters/"):
            todo_portrait_files[rel] = todos
        txt = strip_comments(raw)
        for m in re.finditer(r'(?:large|small|portrait)\s*=\s*"?([A-Za-z0-9_.\'/-]+)"?', txt):
            val = m.group(1)
            if val.upper().startswith("GFX_"):
                if val.lower() not in all_gfx_lower:
                    missing_gfx_portraits[rel].append(val)
            elif "/" in val or val.lower().endswith((".dds", ".png", ".tga")):
                exists_mod = os.path.exists(os.path.join(repo, val))
                exists_van = has_vanilla and os.path.exists(os.path.join(vanilla, val))
                if not exists_mod and not exists_van:
                    bad_direct_portraits[rel].append(val)

    for rel, vals in bad_direct_portraits.items():
        add_file_issue(rel, "D4_PORTRAIT_PATH", f"{len(vals)} 处直接肖像文件路径不存在", "P1")
    for rel, vals in missing_gfx_portraits.items():
        uniq = sorted(set(vals))
        add_file_issue(rel, "D4_PORTRAIT_GFX", f"{len(uniq)} 个 GFX 肖像精灵未定义", "P1")

    # 7. 地图与战略区校验
    def_provs: set[int] = set()
    if "map/definition.csv" in file_map:
        for line in read_text(file_map["map/definition.csv"]["full"]).splitlines():
            parts = line.split(";")
            if parts and parts[0].isdigit() and int(parts[0]) > 0:
                def_provs.add(int(parts[0]))

    sr_mod_names = {os.path.basename(f["rel"]) for f in files if f["rel"].startswith("map/strategicregions/") and f["rel"].endswith(".txt")}
    sr_prov_map: dict[int, list[str]] = collections.defaultdict(list)
    for f in files:
        if f["rel"].startswith("map/strategicregions/") and f["rel"].endswith(".txt"):
            txt = strip_comments(read_text(f["full"]))
            for m in re.finditer(r'provinces\s*=\s*\{([^}]*)\}', txt, re.S):
                for pid in re.findall(r'\d+', m.group(1)):
                    sr_prov_map[int(pid)].append(f["rel"])
    if has_vanilla:
        for bn, full in van["sr_files"].items():
            if bn in sr_mod_names:
                continue
            txt = strip_comments(read_text(full))
            for m in re.finditer(r'provinces\s*=\s*\{([^}]*)\}', txt, re.S):
                for pid in re.findall(r'\d+', m.group(1)):
                    sr_prov_map[int(pid)].append(f"VAN:map/strategicregions/{bn}")

    sr_overlaps = {pid: srcs for pid, srcs in sr_prov_map.items() if len(srcs) > 1}
    sr_unknown_provs = sorted(pid for pid in sr_prov_map if def_provs and pid not in def_provs)
    if sr_overlaps:
        affected_sr = {s for srcs in sr_overlaps.values() for s in srcs if not s.startswith("VAN:")}
        for rel in affected_sr:
            add_file_issue(rel, "D9_SR_OVERLAP", "战略区省份与其他文件重叠", "P0")

    # 8. 本地化统计
    zh_counts: collections.Counter = collections.Counter()
    zh_key_files: dict[str, list[str]] = collections.defaultdict(list)
    en_keys: set[str] = set()
    for f in files:
        rel = f["rel"]
        if not rel.startswith("localisation/") or not rel.endswith(".yml"):
            continue
        lines = read_text(f["full"]).splitlines()
        if rel.startswith("localisation/simp_chinese/"):
            for line in lines:
                m = re.match(r'^\s*([A-Za-z0-9_.\-]+)\s*:\d*\s*"', line)
                if m:
                    k = m.group(1)
                    zh_counts[k] += 1
                    zh_key_files[k].append(rel)
        elif rel.startswith("localisation/english/"):
            for line in lines:
                m = re.match(r'^\s*([A-Za-z0-9_.\-]+)\s*:\d*\s*"', line)
                if m:
                    en_keys.add(m.group(1))

    zh_dup_keys = {k: c for k, c in zh_counts.items() if c > 1}
    zh_dup_files: collections.Counter = collections.Counter()
    for k in zh_dup_keys:
        for rf in set(zh_key_files[k]):
            zh_dup_files[rf] += 1
    for rf, cnt in zh_dup_files.items():
        if cnt >= 20:
            add_file_issue(rf, "D10_LOC_DUP", f"含 {cnt} 个同语言重复本地化键", "P2")

    # 检查关键启动键
    key_checks = ["VICTORY_DAY_1947_NAME", "VICTORY_DAY_1947_DESC", "FRA_VICTORY_DAY_1947_DESC", "GER_VICTORY_DAY_1947_DESC"]
    missing_bookmark_loc = []
    for k in key_checks:
        if k not in zh_counts or k not in en_keys:
            missing_bookmark_loc.append({"key": k, "in_zh": k in zh_counts, "in_en": k in en_keys})

    # ---------------- D1 descriptor.mod 问题 ----------------
    if descriptor["exists"]:
        if descriptor["path"]:
            add_file_issue("descriptor.mod", "D1_DESC_PATH", f"写死绝对路径: {descriptor['path']}", "P0")
        if "events" in descriptor["replace_paths"]:
            add_file_issue("descriptor.mod", "D1_DESC_RP_EVENTS", "replace_path=\"events\" 屏蔽原版事件但模组仅 1 个事件文件", "P0")
        if "common/on_actions" in descriptor["replace_paths"]:
            add_file_issue("descriptor.mod", "D1_DESC_RP_ONACT", "replace_path=\"common/on_actions\" 屏蔽原版钩子", "P1")

    # ---------------- 五类非哈希分类 ----------------
    def classify_entry(rel: str, size: int) -> tuple[str, str]:
        # 优先级 1：明确建议清理（工程垃圾、0 字节、清空空壳、TNO 残余）
        if rel in JUNK_FILES:
            return "cleanup", "工程与系统垃圾文件"
        if size == 0:
            return "cleanup", "0 字节空文件"
        if rel in dec_info["empty"]:
            return "cleanup", "整份清空的原版决议/分类空壳"
        if rel in TNO_CLEANUP_CANDIDATES:
            return "cleanup", "TNO/RK+ 残余脚本或领袖表（待确认清理）"

        # 优先级 2：实测错误与冲突文件
        if rel in issues_by_file:
            return "fix", issues_by_file[rel][0]["label"]

        # 优先级 3：第一阶段需基于其修改的底稿
        if rel in nf_info["disabled"]:
            return "stage1", "已停用(factor=0)原版国策底稿"
        if rel.startswith("common/national_focus/") and rel not in nf_info["non_tree"]:
            return "stage1", "活跃/共享国策底稿"
        if rel.startswith("history/countries/"):
            if rel in countries_195x:
                return "keep", "已含 195x 改写块的国家历史"
            return "stage1", "尚未写入 195x 块的国家历史底稿"
        if rel.startswith(("common/bookmarks/", "common/defines/")):
            return "stage1", "剧本开局或全局参数定义"
        if rel in dec_info["active"]:
            return "stage1", "保留的有效决议/分类脚本"

        # 优先级 4：中后期替换区（当前大多沿用原版体系）
        later_prefixes = (
            "common/technologies/",
            "common/technology_tags/",
            "common/doctrines/",
            "common/special_projects/",
            "common/military_industrial_organization/",
            "common/units/",
            "history/units/",
            "common/ai_",
            "common/scripted_guis/",
            "music/",
            "sound/",
            "gfx/interface/",
        )
        if rel.startswith(later_prefixes):
            return "later", "中后期按需替换的系统/装备/AI/美术音频"
        if rel.startswith("localisation/") and not rel.startswith(("localisation/simp_chinese/", "localisation/english/")):
            return "later", "其他语言本地化"

        # 优先级 5：自研与定制骨架
        return "keep", "自研骨架或已有定制内容"

    # 对 gfx/flags/ 与 gfx/leaders/ 做子目录聚合（防止 9800 个 tga 拖慢浏览器），其余全部保留文件级明细
    flag_groups: dict[str, dict] = collections.defaultdict(lambda: {"count": 0, "bytes": 0, "tags": set()})
    leader_groups: dict[str, dict] = collections.defaultdict(lambda: {"count": 0, "bytes": 0, "junk": 0})
    catalog_entries: list[dict] = []

    class_counts = collections.Counter()
    class_bytes = collections.Counter()
    dir_stats: dict[str, dict] = collections.defaultdict(
        lambda: {"files": 0, "bytes": 0, "keep": 0, "cleanup": 0, "fix": 0, "stage1": 0, "later": 0, "issues": 0}
    )

    for f in files:
        rel = f["rel"]
        size = f["size"]
        cat, reason = classify_entry(rel, size)
        class_counts[cat] += 1
        class_bytes[cat] += size

        parts = rel.split("/")
        top = parts[0] if len(parts) > 1 else "(根目录)"
        sub = "/".join(parts[:2]) if len(parts) > 2 else top
        for dkey in {top, sub}:
            ds = dir_stats[dkey]
            ds["files"] += 1
            ds["bytes"] += size
            ds[cat] += 1
            if rel in issues_by_file:
                ds["issues"] += len(issues_by_file[rel])

        if rel.startswith("gfx/flags/") and rel.lower().endswith((".tga", ".dds", ".png")):
            grp = "/".join(parts[:3]) if len(parts) > 3 else "gfx/flags/(根)"
            flag_groups[grp]["count"] += 1
            flag_groups[grp]["bytes"] += size
            tag = os.path.basename(rel).split("_")[0].split(".")[0]
            if len(tag) == 3:
                flag_groups[grp]["tags"].add(tag)
            continue

        if rel.startswith("gfx/leaders/") and rel.lower().endswith((".tga", ".dds", ".png")):
            grp = "/".join(parts[:3]) if len(parts) > 3 else "gfx/leaders/(根)"
            leader_groups[grp]["count"] += 1
            leader_groups[grp]["bytes"] += size
            continue

        mk = modkit_marks.get(rel)
        catalog_entries.append({
            "id": f"file:{rel}",
            "path": rel,
            "dir": sub,
            "top": top,
            "bytes": size,
            "cat": cat,
            "reason": reason,
            "issues": issues_by_file.get(rel, []),
            "modkit": mk["kind"] if mk else "",
            "modkit_note": mk["note"] if mk else "",
            "is_group": False,
        })

    for grp, info in sorted(flag_groups.items()):
        catalog_entries.append({
            "id": f"group:{grp}",
            "path": f"{grp}/ ({info['count']} 张国旗)",
            "dir": "gfx/flags",
            "top": "gfx",
            "bytes": info["bytes"],
            "cat": "keep",
            "reason": f"国旗图片聚合包（覆盖约 {len(info['tags'])} 个标签；若删 replace_path=\"gfx/flags\" 可大幅瘦身）",
            "issues": [],
            "modkit": "",
            "modkit_note": "",
            "is_group": True,
            "file_count": info["count"],
        })

    for grp, info in sorted(leader_groups.items()):
        catalog_entries.append({
            "id": f"group:{grp}",
            "path": f"{grp}/ ({info['count']} 张将领/领袖图)",
            "dir": "gfx/leaders",
            "top": "gfx",
            "bytes": info["bytes"],
            "cat": "keep",
            "reason": "将领/领袖肖像图片聚合包",
            "issues": [],
            "modkit": "",
            "modkit_note": "",
            "is_group": True,
            "file_count": info["count"],
        })

    # ---------------- 10 类实测问题清单汇总 ----------------
    issue_cards = [
        {
            "id": "D1",
            "sev": "P0",
            "title": "descriptor.mod 路径写死与 replace_path 配套失衡",
            "summary": (
                f"version=\"{descriptor['version']}\"、path=\"{descriptor['path']}\"；"
                f"replace_path={len(descriptor['replace_paths'])} 项（events 仅 {sum(1 for f in files if f['rel'].startswith('events/'))} 文件 vs 原版 128）。"
            ),
            "count": 1 + len(descriptor["replace_paths"]),
            "items": [
                {"target": "descriptor.mod", "detail": f"path=\"{descriptor['path']}\"（写死作者本机路径），version=\"{descriptor['version']}\""},
                *[
                    {"target": f"replace_path=\"{rp}\"", "detail": f"模组实有 {sum(1 for f in files if f['rel'].startswith(rp + '/'))} 文件"}
                    for rp in descriptor["replace_paths"]
                ],
            ],
            "advice": "去掉 path= 行、修正 version 格式；保留完全替换型 replace_path 时，需同步清理国家历史与活跃脚本中的失效引用。",
        },
        {
            "id": "D2",
            "sev": "P0",
            "title": "事件引用断链（replace_path=\"events\" 后遗症）",
            "summary": (
                f"全库 {len(all_dead_event_ids)} 个去重事件 ID 在模组 events/ 无定义；"
                f"其中开局国家历史 {len(dead_event_groups['history_countries'])} 个文件、"
                f"活跃脚本 {len(dead_event_groups['active_scripts'])} 个文件、"
                f"活跃/共享国策 {len(dead_event_groups['active_focus'])} 个文件、"
                f"已停用原版国策 {len(dead_event_groups['disabled_focus'])} 个文件。"
            ),
            "count": len(all_dead_event_ids),
            "items": [
                {"target": x["file"], "detail": f"[开局历史] {x['count']} 个事件: {', '.join(x['samples'][:6])}"}
                for x in dead_event_groups["history_countries"]
            ] + [
                {"target": x["file"], "detail": f"[活跃脚本] {x['count']} 个事件: {', '.join(x['samples'][:6])}"}
                for x in dead_event_groups["active_scripts"]
            ] + [
                {"target": x["file"], "detail": f"[活跃/共享国策] {x['count']} 个事件: {', '.join(x['samples'][:5])}"}
                for x in dead_event_groups["active_focus"][:20]
            ],
            "advice": "优先清理 history/countries/ 与 common/scripted_effects/ 中的原版事件调用；原版废弃国策文件建议整批移除或 replace_path。",
        },
        {
            "id": "D3",
            "sev": "P0",
            "title": "未注册国家标签（多来自 TNO/RK+ 残余）",
            "summary": (
                f"{len(unregistered_tags)} 个 history/countries 标签未在 country_tags 注册"
                f"（其中开局拥地 >0 的有 {sum(1 for x in unregistered_tags if x['owned_states'] > 0)} 个；"
                f"州拥有者未注册 {len(unreg_owners)} 个）。"
            ),
            "count": len(unregistered_tags),
            "items": [
                {"target": x["file"], "detail": f"标签 {x['tag']} 未注册（开局拥地 {x['owned_states']} 州）"}
                for x in unregistered_tags
            ],
            "advice": "确认是否移除 TNO/RK+ 残余剧本线；若保留则补全 common/country_tags/000_countries.txt，否则统一清理。",
        },
        {
            "id": "D4",
            "sev": "P1",
            "title": "失效肖像路径与缺失 GFX_portrait_*",
            "summary": (
                f"直接写死不存在的图片路径 {sum(len(v) for v in bad_direct_portraits.values())} 处（涉及 {len(bad_direct_portraits)} 个文件）；"
                f"大小写不敏感匹配原版+DLC 后仍缺失的 GFX_portrait_* 共 {len(missing_gfx_portraits)} 个文件 / "
                f"{len({g for v in missing_gfx_portraits.values() for g in v})} 个去重精灵；"
                f"另有 {sum(todo_portrait_files.values())} 条 TODO[PORTRAIT] 注释。"
            ),
            "count": sum(len(v) for v in bad_direct_portraits.values()) + len({g for v in missing_gfx_portraits.values() for g in v}),
            "items": [
                {"target": rel, "detail": f"[直接路径缺失 {len(vals)} 处] 示例: {', '.join(vals[:3])}"}
                for rel, vals in sorted(bad_direct_portraits.items())
            ] + [
                {"target": rel, "detail": f"[GFX 未定义 {len(set(vals))} 个] {', '.join(sorted(set(vals))[:4])}"}
                for rel, vals in sorted(missing_gfx_portraits.items())[:20]
            ],
            "advice": "Asia_leaders/Russia_leaders/ReichsKommissariat_leader 若属于废弃 TNO 线可一并清理；其余 25 个缺 GFX 的角色补回 sprite 或改用通用图。",
        },
        {
            "id": "D5",
            "sev": "P1",
            "title": "国家历史引用不存在的 OOB",
            "summary": f"{len(missing_oobs)} 个国家历史文件调用了仓库与原版(含DLC)中均不存在的 OOB。",
            "count": len(missing_oobs),
            "items": [
                {"target": x["file"], "detail": f"引用缺失 OOB: {', '.join(x['oobs'])}"}
                for x in missing_oobs
            ],
            "advice": "删除无效 oob/set_oob 行或改用空/1951 新建 OOB 文件。",
        },
        {
            "id": "D6",
            "sev": "P0",
            "title": "脚本大括号失衡",
            "summary": f"全库共 {len(unbalanced)} 个 .txt/.gfx/.gui 文件大括号不配平（会导致引擎截断后续内容）。",
            "count": len(unbalanced),
            "items": [
                {"target": x["file"], "detail": f"{{ = {x['open']}, }} = {x['close']}（差值 {x['open'] - x['close']:+d}）"}
                for x in unbalanced
            ],
            "advice": "逐个修补括号配平，尤其是国策/脚本文件中的孤立闭括号。",
        },
        {
            "id": "D7",
            "sev": "P2",
            "title": "历史文件残留 1939.x 时间块",
            "summary": (
                f"{len(states_1939)} 个州文件与 {len(countries_1939)} 个国家历史含 1939.x 块"
                f"（在 1951.1.1 开局时仍会被引擎顺序执行）；目前仅 {len(countries_195x)} 个国家历史包含 195x 块。"
            ),
            "count": len(states_1939) + len(countries_1939),
            "items": [
                {"target": r, "detail": "州历史含 1939.x 块"} for r in states_1939[:20]
            ] + [
                {"target": r, "detail": "国家历史含 1939.x 块"} for r in countries_1939[:20]
            ],
            "advice": "第一阶段改造国家/州历史时，将有效 1939 建筑/控制权合并进开局块或 1951.1.1 块并删掉 1939 历史。",
        },
        {
            "id": "D8",
            "sev": "P2",
            "title": "自注册国家标签缺失颜色定义",
            "summary": f"common/country_tags/000_countries.txt 中 {len(missing_colors)} 个标签在 colors.txt 缺少色值。",
            "count": len(missing_colors),
            "items": [
                {"target": "common/countries/colors.txt", "detail": f"缺少颜色: {', '.join(missing_colors)}"}
            ] if missing_colors else [],
            "advice": "为新增标签在 common/countries/colors.txt 补充合法颜色块。",
        },
        {
            "id": "D9",
            "sev": "P0",
            "title": "地图战略区与省份校验",
            "summary": f"战略区省份重叠 {len(sr_overlaps)} 个；战略区未知省份 {len(sr_unknown_provs)} 个；州省份重复 {sum(1 for v in state_provs.values() if v > 1)} 个。",
            "count": len(sr_overlaps) + len(sr_unknown_provs) + sum(1 for v in state_provs.values() if v > 1),
            "items": [
                {"target": f"province #{pid}", "detail": f"重叠于: {', '.join(srcs)}"}
                for pid, srcs in sorted(sr_overlaps.items())[:25]
            ] + [
                {"target": f"province #{pid}", "detail": "在战略区引用但不在 map/definition.csv"}
                for pid in sr_unknown_provs[:20]
            ],
            "advice": "若此处为 0 则当前地图静态校验通过；如新增州/改区需保持唯一归属。",
        },
        {
            "id": "D10",
            "sev": "P1",
            "title": "本地化重复键与双语缺口",
            "summary": (
                f"简中 {len(zh_counts)} 个去重键中存在 {len(zh_dup_keys)} 个重复键（多出 {sum(zh_counts.values()) - len(zh_counts)} 条覆盖）；"
                f"英文 {len(en_keys)} 键（缺 {len(set(zh_counts) - en_keys)} 条）；"
                f"启动界面关键键缺失 {len(missing_bookmark_loc)} 项。"
            ),
            "count": len(zh_dup_keys) + len(missing_bookmark_loc),
            "items": [
                {"target": x["key"], "detail": f"简中:{'有' if x['in_zh'] else '缺'} / 英文:{'有' if x['in_en'] else '缺'}"}
                for x in missing_bookmark_loc
            ] + [
                {"target": rf, "detail": f"包含 {cnt} 个在同语言内重复出现的本地化键"}
                for rf, cnt in zh_dup_files.most_common(15)
            ],
            "advice": "合并 zzzz_1947_merged 与 replace/ 下的重复键，并补齐启动界面的中英文名称与描述。",
        },
    ]

    # replace_path 对比表
    replace_table = []
    for rp in descriptor["replace_paths"]:
        mod_n = sum(1 for f in files if f["rel"] == rp or f["rel"].startswith(rp + "/"))
        van_n = van["dir_counts"].get(rp, 0)
        replace_table.append({"path": rp, "mod_files": mod_n, "vanilla_files": van_n})

    return {
        "meta": {
            "repo": repo,
            "branch": git_cmd(repo, "rev-parse", "--abbrev-ref", "HEAD"),
            "head": git_cmd(repo, "rev-parse", "--short", "HEAD"),
            "head_msg": git_cmd(repo, "log", "-1", "--format=%s"),
            "generated_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "vanilla": vanilla,
            "has_vanilla": has_vanilla,
            "total_files": len(files),
            "total_bytes": sum(f["size"] for f in files),
        },
        "descriptor": descriptor,
        "replace_table": replace_table,
        "class_summary": {
            cat: {"count": class_counts[cat], "bytes": class_bytes[cat]}
            for cat in ("keep", "cleanup", "fix", "stage1", "later")
        },
        "dir_stats": [
            {"dir": k, **v}
            for k, v in sorted(dir_stats.items(), key=lambda kv: (-kv[1]["files"], kv[0]))
        ],
        "entries": catalog_entries,
        "issues": issue_cards,
        "stats_extra": {
            "mod_tags": sorted(mod_tags),
            "unregistered_tags": len(unregistered_tags),
            "empty_decisions": len(dec_info["empty"]),
            "active_decisions": len(dec_info["active"]),
            "nf_disabled": len(nf_info["disabled"]),
            "nf_active": len(nf_info["active"]),
            "states_mod": sum(1 for f in files if f["rel"].startswith("history/states/")),
            "states_vanilla": van["state_count"],
            "zh_keys": len(zh_counts),
            "en_keys": len(en_keys),
            "countries_195x": len(countries_195x),
            "countries_total": sum(1 for f in files if f["rel"].startswith("history/countries/")),
        },
    }


HTML_TEMPLATE = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>1947-Victory-Day · 现状整理与标记工作台</title>
<style>
:root {
  --bg: #0f172a;
  --bg-card: #1e293b;
  --bg-soft: #162033;
  --bg-hover: #273549;
  --border: #334155;
  --text: #e2e8f0;
  --muted: #94a3b8;
  --accent: #38bdf8;
  --keep: #22c55e;
  --cleanup: #f59e0b;
  --fix: #ef4444;
  --stage1: #60a5fa;
  --later: #a78bfa;
  --done: #10b981;
  --discuss: #ec4899;
  --radius: 10px;
}
body.light {
  --bg: #f8fafc;
  --bg-card: #ffffff;
  --bg-soft: #f1f5f9;
  --bg-hover: #e2e8f0;
  --border: #cbd5e1;
  --text: #0f172a;
  --muted: #475569;
  --accent: #0284c7;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  font-family: system-ui, -apple-system, "Segoe UI", Roboto, "PingFang SC", "Microsoft YaHei", sans-serif;
  background: var(--bg);
  color: var(--text);
  line-height: 1.5;
  font-size: 14px;
}
a { color: var(--accent); text-decoration: none; }
code {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 12px;
  background: var(--bg-soft);
  padding: 2px 6px;
  border-radius: 4px;
  border: 1px solid var(--border);
}
header {
  position: sticky;
  top: 0;
  z-index: 30;
  background: var(--bg-card);
  border-bottom: 1px solid var(--border);
  padding: 12px 20px;
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
}
.brand { display: flex; flex-direction: column; gap: 2px; }
.brand h1 { margin: 0; font-size: 17px; font-weight: 700; display: flex; align-items: center; gap: 8px; }
.brand .meta { font-size: 12px; color: var(--muted); }
.tabs { display: flex; gap: 6px; flex-wrap: wrap; }
.tab-btn {
  background: var(--bg-soft);
  color: var(--text);
  border: 1px solid var(--border);
  padding: 7px 14px;
  border-radius: 8px;
  cursor: pointer;
  font-weight: 600;
  font-size: 13px;
}
.tab-btn.active {
  background: var(--accent);
  color: #0b1120;
  border-color: var(--accent);
}
.header-actions { display: flex; gap: 8px; align-items: center; }
.btn {
  background: var(--bg-soft);
  color: var(--text);
  border: 1px solid var(--border);
  padding: 6px 12px;
  border-radius: 7px;
  cursor: pointer;
  font-size: 12px;
  font-weight: 600;
}
.btn:hover { background: var(--bg-hover); }
.btn-primary { background: var(--accent); color: #0b1120; border-color: var(--accent); }
.btn-primary:hover { opacity: 0.92; background: var(--accent); }
.btn-danger { border-color: rgba(239,68,68,.5); color: var(--fix); }

main { max-width: 1440px; margin: 0 auto; padding: 18px 20px 60px; }
.panel { display: none; }
.panel.active { display: block; }

.grid-4 { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 12px; margin-bottom: 16px; }
.grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(420px, 1fr)); gap: 14px; margin-bottom: 16px; }
.card {
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 14px 16px;
}
.card h2 { margin: 0 0 10px; font-size: 15px; display: flex; align-items: center; justify-content: space-between; }
.kpi-label { font-size: 12px; color: var(--muted); }
.kpi-val { font-size: 24px; font-weight: 700; margin: 4px 0 2px; }
.kpi-sub { font-size: 12px; color: var(--muted); }

.stacked-bar {
  height: 18px;
  border-radius: 9px;
  overflow: hidden;
  display: flex;
  background: var(--bg-soft);
  border: 1px solid var(--border);
  margin: 10px 0 12px;
}
.stacked-seg { height: 100%; transition: width .2s; }

.legend { display: flex; flex-wrap: wrap; gap: 10px 18px; font-size: 12px; }
.legend-item { display: flex; align-items: center; gap: 6px; cursor: pointer; }
.dot { width: 10px; height: 10px; border-radius: 50%; display: inline-block; }

table { width: 100%; border-collapse: collapse; font-size: 13px; }
th, td { text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--border); vertical-align: top; }
th { color: var(--muted); font-weight: 600; font-size: 12px; background: var(--bg-soft); position: sticky; top: 0; }
tr:hover td { background: rgba(148,163,184,0.06); }

.badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 600;
  border: 1px solid transparent;
  white-space: nowrap;
}
.cat-keep { background: rgba(34,197,94,.14); color: var(--keep); border-color: rgba(34,197,94,.35); }
.cat-cleanup { background: rgba(245,158,11,.14); color: var(--cleanup); border-color: rgba(245,158,11,.35); }
.cat-fix { background: rgba(239,68,68,.14); color: var(--fix); border-color: rgba(239,68,68,.35); }
.cat-stage1 { background: rgba(96,165,250,.14); color: var(--stage1); border-color: rgba(96,165,250,.35); }
.cat-later { background: rgba(167,139,250,.14); color: var(--later); border-color: rgba(167,139,250,.35); }

.sev-P0 { background: rgba(239,68,68,.18); color: #fca5a5; border-color: rgba(239,68,68,.45); }
.sev-P1 { background: rgba(245,158,11,.18); color: #fcd34d; border-color: rgba(245,158,11,.45); }
.sev-P2 { background: rgba(96,165,250,.18); color: #93c5fd; border-color: rgba(96,165,250,.45); }
body.light .sev-P0 { color: #b91c1c; }
body.light .sev-P1 { color: #b45309; }
body.light .sev-P2 { color: #1d4ed8; }

.toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  margin-bottom: 12px;
  background: var(--bg-card);
  border: 1px solid var(--border);
  padding: 10px 12px;
  border-radius: var(--radius);
}
input[type="text"], select, textarea {
  background: var(--bg-soft);
  color: var(--text);
  border: 1px solid var(--border);
  border-radius: 6px;
  padding: 6px 10px;
  font-size: 13px;
  font-family: inherit;
}
input[type="text"] { min-width: 220px; }
select.mark-sel { font-size: 12px; padding: 4px 6px; font-weight: 600; }
.note-input { width: 100%; min-width: 140px; font-size: 12px; padding: 4px 8px; }

.cat-pills { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; }
.pill {
  padding: 5px 11px;
  border-radius: 999px;
  border: 1px solid var(--border);
  background: var(--bg-card);
  color: var(--text);
  cursor: pointer;
  font-size: 12px;
  font-weight: 600;
}
.pill.active { border-color: var(--accent); background: rgba(56,189,248,.16); color: var(--accent); }

.bulk-bar {
  display: none;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  padding: 8px 12px;
  margin-bottom: 10px;
  background: rgba(56,189,248,.12);
  border: 1px solid var(--accent);
  border-radius: 8px;
}
.bulk-bar.visible { display: flex; }

.table-wrap {
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  overflow: auto;
  max-height: 68vh;
}
.issue-card {
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  margin-bottom: 12px;
  overflow: hidden;
}
.issue-head {
  padding: 12px 16px;
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
  justify-content: space-between;
  cursor: pointer;
}
.issue-head:hover { background: var(--bg-hover); }
.issue-body {
  display: none;
  border-top: 1px solid var(--border);
  padding: 12px 16px;
  background: var(--bg-soft);
}
.issue-card.open .issue-body { display: block; }
.issue-list { max-height: 280px; overflow: auto; margin: 8px 0; border: 1px solid var(--border); border-radius: 6px; background: var(--bg-card); }
.issue-row {
  display: flex;
  gap: 10px;
  justify-content: space-between;
  align-items: center;
  padding: 6px 10px;
  border-bottom: 1px solid var(--border);
  font-size: 12px;
}
.issue-row:last-child { border-bottom: none; }
.muted { color: var(--muted); }
.pager { display: flex; gap: 8px; align-items: center; justify-content: flex-end; margin-top: 10px; font-size: 12px; }
textarea.export-box {
  width: 100%;
  min-height: 320px;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 12px;
  line-height: 1.45;
}
</style>
</head>
<body>
<header>
  <div class="brand">
    <h1>1947-Victory-Day · 现状整理与标记工作台</h1>
    <div class="meta" id="headerMeta"></div>
  </div>
  <div class="tabs">
    <button class="tab-btn active" data-tab="overview">1. 总览与五类分布</button>
    <button class="tab-btn" data-tab="explorer">2. 文件分类与打标</button>
    <button class="tab-btn" data-tab="issues">3. 实测错误清单 (10 类)</button>
    <button class="tab-btn" data-tab="export">4. 导出整理清单 / 备份</button>
  </div>
  <div class="header-actions">
    <span class="badge" id="markProgressBadge" style="background:var(--bg-soft);border-color:var(--border)">已标记 0</span>
    <button class="btn" id="themeToggle">切换亮/暗色</button>
  </div>
</header>

<main>
  <!-- Tab 1: Overview -->
  <section class="panel active" id="tab-overview">
    <div class="grid-4" id="kpiGrid"></div>

    <div class="card" style="margin-bottom:16px">
      <h2>
        <span>非哈希五类结构划分（完全替换型 Mod 视角）</span>
        <span class="muted" style="font-size:12px;font-weight:400">点击类别可直接跳到对应筛选列表</span>
      </h2>
      <div class="stacked-bar" id="catBar"></div>
      <div class="legend" id="catLegend"></div>
    </div>

    <div class="grid-2">
      <div class="card">
        <h2><span>descriptor.mod 与 replace_path 实况</span></h2>
        <div id="descriptorBox"></div>
      </div>
      <div class="card">
        <h2><span>打标整理进度分布</span></h2>
        <div id="triageSummaryBox"></div>
      </div>
    </div>

    <div class="card">
      <h2><span>一级/二级目录结构总表</span><span class="muted" style="font-size:12px;font-weight:400">点击目录名进入文件列表</span></h2>
      <div class="table-wrap" style="max-height:420px">
        <table>
          <thead>
            <tr>
              <th>目录</th>
              <th>文件数</th>
              <th>体积</th>
              <th>自研骨架</th>
              <th>建议清理</th>
              <th>实测有错</th>
              <th>首阶段底稿</th>
              <th>中后期替换</th>
            </tr>
          </thead>
          <tbody id="dirTableBody"></tbody>
        </table>
      </div>
    </div>
  </section>

  <!-- Tab 2: Explorer -->
  <section class="panel" id="tab-explorer">
    <div class="cat-pills" id="catPills"></div>

    <div class="toolbar">
      <input type="text" id="searchInput" placeholder="搜索路径、原因、问题或备注...">
      <select id="dirFilter"><option value="">全部目录</option></select>
      <select id="markFilter">
        <option value="">全部标记状态</option>
        <option value="__marked">仅看已打标</option>
        <option value="__unmarked">仅看未标记</option>
      </select>
      <label style="display:flex;align-items:center;gap:5px;font-size:12px;cursor:pointer">
        <input type="checkbox" id="onlyIssuesChk"> 仅看含实测错误
      </label>
      <label style="display:flex;align-items:center;gap:5px;font-size:12px;cursor:pointer">
        <input type="checkbox" id="hideDisabledNfChk"> 隐藏已停用原版国策
      </label>
      <select id="sortSelect">
        <option value="cat">按分类优先级排序</option>
        <option value="path">按路径 A-Z 排序</option>
        <option value="bytes">按体积从大到小</option>
        <option value="issues">按错误数从多到少</option>
      </select>
      <span class="muted" id="filterCount" style="margin-left:auto;font-size:12px"></span>
    </div>

    <div class="bulk-bar" id="bulkBar">
      <strong id="bulkCount">已选 0 项</strong>
      <select id="bulkMarkSelect"></select>
      <input type="text" id="bulkNoteInput" placeholder="可选：统一追加或覆盖备注..." style="min-width:200px">
      <button class="btn btn-primary" id="bulkApplyBtn">批量打标</button>
      <button class="btn" id="selectPageBtn">全选本页</button>
      <button class="btn" id="selectAllFilteredBtn">全选当前筛选结果</button>
      <button class="btn" id="clearSelBtn">取消选择</button>
    </div>

    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th style="width:30px"><input type="checkbox" id="headCheck"></th>
            <th>文件 / 聚合包路径</th>
            <th style="width:120px">五类归属</th>
            <th>判定依据 / 实测问题</th>
            <th style="width:80px">体积</th>
            <th style="width:135px">我的标记</th>
            <th style="width:210px">备注</th>
          </tr>
        </thead>
        <tbody id="explorerBody"></tbody>
      </table>
    </div>
    <div class="pager" id="explorerPager"></div>
  </section>

  <!-- Tab 3: Issues -->
  <section class="panel" id="tab-issues">
    <div class="toolbar">
      <select id="issueSevFilter">
        <option value="">全部严重度</option>
        <option value="P0">P0 · 阻塞/严重错误</option>
        <option value="P1">P1 · 重要修复</option>
        <option value="P2">P2 · 清理与细节</option>
      </select>
      <input type="text" id="issueSearch" placeholder="过滤问题标题、文件路径或说明...">
      <button class="btn" id="expandAllIssues">全部展开</button>
      <button class="btn" id="collapseAllIssues">全部收起</button>
    </div>
    <div id="issuesContainer"></div>
  </section>

  <!-- Tab 4: Export -->
  <section class="panel" id="tab-export">
    <div class="toolbar">
      <button class="btn btn-primary" id="genMdBtn">生成整理行动清单 (Markdown)</button>
      <button class="btn" id="genTsvBtn">生成标记明细 (TSV)</button>
      <button class="btn" id="genModkitBtn">生成 modkit 路径清单</button>
      <button class="btn" id="downloadJsonBtn">下载标记备份 (.json)</button>
      <label class="btn" style="display:inline-flex;align-items:center;gap:4px">
        导入标记备份 (.json)
        <input type="file" id="importJsonInput" accept=".json" style="display:none">
      </label>
      <button class="btn" id="copyExportBtn">复制到剪贴板</button>
      <button class="btn btn-danger" id="clearAllMarksBtn" style="margin-left:auto">清空全部本地标记</button>
    </div>
    <div class="card">
      <h2><span id="exportTitle">导出预览</span><span class="muted" style="font-size:12px" id="exportHint">所有标记自动保存在浏览器 localStorage，重跑脚本不丢失。</span></h2>
      <textarea class="export-box" id="exportBox" readonly></textarea>
    </div>
  </section>
</main>

<script id="audit-data" type="application/json">__AUDIT_JSON__</script>
<script>
(function () {
  const DATA = JSON.parse(document.getElementById("audit-data").textContent);
  const STORAGE_KEY = "1947_victory_day_planner_marks_v1";

  const CATS = {
    keep:    { label: "一、自研与定制骨架", short: "自研骨架", color: "var(--keep)",    cls: "cat-keep" },
    cleanup: { label: "二、建议首阶段清理", short: "建议清理", color: "var(--cleanup)", cls: "cat-cleanup" },
    fix:     { label: "三、实测错误与冲突", short: "实测有错", color: "var(--fix)",     cls: "cat-fix" },
    stage1:  { label: "四、第一阶段底稿",   short: "首阶段底稿", color: "var(--stage1)", cls: "cat-stage1" },
    later:   { label: "五、中后期替换区",   short: "中后期替换", color: "var(--later)",  cls: "cat-later" }
  };

  const MARKS = [
    { id: "",         label: "— 未标记 —" },
    { id: "keep",     label: "保留骨架" },
    { id: "fix_p1",   label: "P1 必改" },
    { id: "cleanup",  label: "P1 删除/清理" },
    { id: "later",    label: "中后期替换" },
    { id: "discuss",  label: "待团队确认" },
    { id: "done",     label: "已处理" }
  ];

  const CAT_ORDER = { fix: 0, cleanup: 1, stage1: 2, keep: 3, later: 4 };

  let state = loadState();
  let activeCat = "all";
  let currentPage = 1;
  const PAGE_SIZE = 100;
  let selectedIds = new Set();
  let lastFiltered = [];

  function loadState() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (parsed && typeof parsed === "object") {
          return { marks: parsed.marks || {}, theme: parsed.theme || "dark" };
        }
      }
    } catch (e) {}
    return { marks: {}, theme: "dark" };
  }

  function saveState() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    } catch (e) {}
    updateProgressUI();
  }

  function getMark(id) {
    return state.marks[id] || { mark: "", note: "" };
  }

  function setMark(id, mark, note) {
    const cur = getMark(id);
    const nextMark = mark !== undefined ? mark : cur.mark;
    const nextNote = note !== undefined ? note : cur.note;
    if (!nextMark && !nextNote) {
      delete state.marks[id];
    } else {
      state.marks[id] = { mark: nextMark, note: nextNote, updated: Date.now() };
    }
    saveState();
  }

  function fmtBytes(b) {
    if (b < 1024) return b + " B";
    if (b < 1024 * 1024) return (b / 1024).toFixed(1) + " KB";
    return (b / (1024 * 1024)).toFixed(2) + " MB";
  }

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  // Theme
  if (state.theme === "light") document.body.classList.add("light");
  document.getElementById("themeToggle").onclick = () => {
    document.body.classList.toggle("light");
    state.theme = document.body.classList.contains("light") ? "light" : "dark";
    saveState();
  };

  // Tabs
  document.querySelectorAll(".tab-btn").forEach(btn => {
    btn.onclick = () => switchTab(btn.dataset.tab);
  });
  function switchTab(tab) {
    document.querySelectorAll(".tab-btn").forEach(b => b.classList.toggle("active", b.dataset.tab === tab));
    document.querySelectorAll(".panel").forEach(p => p.classList.toggle("active", p.id === "tab-" + tab));
    if (tab === "export") renderMarkdownExport();
  }

  // Header & KPI
  const m = DATA.meta;
  document.getElementById("headerMeta").textContent =
    `分支 ${m.branch} (${m.head}) · ${m.total_files.toLocaleString()} 文件 · ${fmtBytes(m.total_bytes)} · 基线 ${m.has_vanilla ? "HOI4 原版已连接" : "仅模组本地扫描"} · 生成于 ${m.generated_at}`;

  function renderOverview() {
    const ex = DATA.stats_extra;
    const totalIssues = DATA.issues.reduce((s, c) => s + c.count, 0);
    const kpis = [
      { label: "模组跟踪内容总规模", val: m.total_files.toLocaleString() + " 文件", sub: `${fmtBytes(m.total_bytes)} · 已注册 ${ex.mod_tags.length} 新/自改标签` },
      { label: "建议首阶段直接清理", val: DATA.class_summary.cleanup.count + " 项", sub: `含 ${ex.empty_decisions} 个清空决议空壳、垃圾与 TNO 残余` },
      { label: "实测错误/冲突条目", val: DATA.class_summary.fix.count + " 文件", sub: `10 类问题共 ${totalIssues.toLocaleString()} 个细节触发点` },
      { label: "本地化与开局状态", val: `${ex.zh_keys.toLocaleString()} / ${ex.en_keys.toLocaleString()}`, sub: `简中/英文键 · 含195x历史国家 ${ex.countries_195x}/${ex.countries_total}` }
    ];
    document.getElementById("kpiGrid").innerHTML = kpis.map(k =>
      `<div class="card"><div class="kpi-label">${esc(k.label)}</div><div class="kpi-val">${esc(k.val)}</div><div class="kpi-sub">${esc(k.sub)}</div></div>`
    ).join("");

    // Stacked bar
    const totalFiles = Object.values(DATA.class_summary).reduce((a, b) => a + b.count, 0) || 1;
    const order = ["keep", "cleanup", "fix", "stage1", "later"];
    document.getElementById("catBar").innerHTML = order.map(k => {
      const pct = (DATA.class_summary[k].count / totalFiles * 100).toFixed(2);
      return `<div class="stacked-seg" style="width:${pct}%;background:${CATS[k].color}" title="${CATS[k].label}: ${DATA.class_summary[k].count} 文件 (${pct}%)"></div>`;
    }).join("");

    document.getElementById("catLegend").innerHTML = order.map(k => {
      const c = DATA.class_summary[k];
      const pct = (c.count / totalFiles * 100).toFixed(1);
      return `<div class="legend-item" data-jump-cat="${k}">
        <span class="dot" style="background:${CATS[k].color}"></span>
        <strong>${CATS[k].label}</strong>
        <span>${c.count.toLocaleString()} 文件 (${pct}%, ${fmtBytes(c.bytes)})</span>
      </div>`;
    }).join("");
    document.querySelectorAll("[data-jump-cat]").forEach(el => {
      el.onclick = () => {
        activeCat = el.dataset.jumpCat;
        currentPage = 1;
        switchTab("explorer");
        renderExplorerPills();
        renderExplorer();
      };
    });

    // Descriptor box
    const d = DATA.descriptor;
    const rpRows = DATA.replace_table.map(r =>
      `<tr><td><code>replace_path="${esc(r.path)}"</code></td><td>${r.mod_files}</td><td>${r.vanilla_files || "—"}</td></tr>`
    ).join("");
    document.getElementById("descriptorBox").innerHTML = `
      <div style="font-size:13px;margin-bottom:8px">
        <div><code>supported_version</code>: <strong>${esc(d.supported_version || "未设置")}</strong>　<code>version</code>: <code>${esc(d.version || "未设置")}</code></div>
        <div style="margin-top:4px"><code>path</code>: ${d.path ? `<span style="color:var(--fix)">${esc(d.path)}（写死本地路径）</span>` : "未写死"}</div>
        <div style="margin-top:4px"><code>dependencies</code>: ${d.has_dependencies ? "已声明" : "未声明（按完全替换型 Mod 可不加，但需清掉 TNO/KX 残余标签）"}</div>
      </div>
      <table><thead><tr><th>replace_path</th><th>模组文件数</th><th>原版文件数</th></tr></thead><tbody>${rpRows}</tbody></table>
    `;

    // Dir table
    document.getElementById("dirTableBody").innerHTML = DATA.dir_stats.map(r => `
      <tr>
        <td><a href="javascript:void(0)" class="dir-jump" data-dir="${esc(r.dir)}"><code>${esc(r.dir)}</code></a></td>
        <td>${r.files.toLocaleString()}</td>
        <td>${fmtBytes(r.bytes)}</td>
        <td>${r.keep || ""}</td>
        <td style="color:var(--cleanup)">${r.cleanup || ""}</td>
        <td style="color:var(--fix)">${r.fix || ""}</td>
        <td style="color:var(--stage1)">${r.stage1 || ""}</td>
        <td style="color:var(--later)">${r.later || ""}</td>
      </tr>
    `).join("");
    document.querySelectorAll(".dir-jump").forEach(a => {
      a.onclick = () => {
        document.getElementById("dirFilter").value = a.dataset.dir;
        activeCat = "all";
        currentPage = 1;
        switchTab("explorer");
        renderExplorerPills();
        renderExplorer();
      };
    });
  }

  function updateProgressUI() {
    const counts = {};
    MARKS.forEach(m => { counts[m.id] = 0; });
    let markedTotal = 0;
    for (const [id, v] of Object.entries(state.marks)) {
      if (v.mark) {
        counts[v.mark] = (counts[v.mark] || 0) + 1;
        markedTotal++;
      }
    }
    document.getElementById("markProgressBadge").textContent = `已标记 ${markedTotal} 项`;

    const box = document.getElementById("triageSummaryBox");
    if (box) {
      const rows = MARKS.filter(m => m.id).map(m =>
        `<tr><td>${esc(m.label)}</td><td><strong>${counts[m.id] || 0}</strong></td></tr>`
      ).join("");
      box.innerHTML = `
        <p class="muted" style="margin-top:0;font-size:12px">在「文件分类与打标」或「实测错误清单」中打上的标记会实时汇总到此处，并自动保存在浏览器本地。</p>
        <table><thead><tr><th>标记状态</th><th>数量</th></tr></thead><tbody>${rows}</tbody></table>
      `;
    }
  }

  // Explorer setup
  function initControls() {
    const dirSel = document.getElementById("dirFilter");
    const dirs = Array.from(new Set(DATA.entries.map(e => e.dir))).sort();
    dirs.forEach(d => {
      const opt = document.createElement("option");
      opt.value = d;
      opt.textContent = d;
      dirSel.appendChild(opt);
    });

    const markFilter = document.getElementById("markFilter");
    const bulkSel = document.getElementById("bulkMarkSelect");
    MARKS.forEach(m => {
      if (m.id) {
        const o1 = document.createElement("option");
        o1.value = m.id;
        o1.textContent = m.label;
        markFilter.appendChild(o1);
      }
      const o2 = document.createElement("option");
      o2.value = m.id;
      o2.textContent = m.label;
      bulkSel.appendChild(o2);
    });
    bulkSel.value = "cleanup";

    ["searchInput", "dirFilter", "markFilter", "onlyIssuesChk", "hideDisabledNfChk", "sortSelect"].forEach(id => {
      document.getElementById(id).addEventListener("input", () => { currentPage = 1; renderExplorer(); });
      document.getElementById(id).addEventListener("change", () => { currentPage = 1; renderExplorer(); });
    });

    document.getElementById("headCheck").onchange = (e) => {
      const pageItems = getPageItems();
      pageItems.forEach(item => {
        if (e.target.checked) selectedIds.add(item.id);
        else selectedIds.delete(item.id);
      });
      renderExplorer();
    };

    document.getElementById("selectPageBtn").onclick = () => {
      getPageItems().forEach(i => selectedIds.add(i.id));
      renderExplorer();
    };
    document.getElementById("selectAllFilteredBtn").onclick = () => {
      lastFiltered.forEach(i => selectedIds.add(i.id));
      renderExplorer();
    };
    document.getElementById("clearSelBtn").onclick = () => {
      selectedIds.clear();
      renderExplorer();
    };
    document.getElementById("bulkApplyBtn").onclick = () => {
      const mk = document.getElementById("bulkMarkSelect").value;
      const note = document.getElementById("bulkNoteInput").value.trim();
      selectedIds.forEach(id => {
        setMark(id, mk, note ? note : undefined);
      });
      renderExplorer();
    };
  }

  function renderExplorerPills() {
    const counts = { all: DATA.entries.length, keep: 0, cleanup: 0, fix: 0, stage1: 0, later: 0 };
    DATA.entries.forEach(e => { counts[e.cat] = (counts[e.cat] || 0) + 1; });
    const defs = [
      { id: "all", label: `全部条目 (${counts.all}，含图片聚合包)` },
      { id: "fix", label: `三、实测有错 (${counts.fix})` },
      { id: "cleanup", label: `二、建议清理 (${counts.cleanup})` },
      { id: "stage1", label: `四、首阶段底稿 (${counts.stage1})` },
      { id: "keep", label: `一、自研骨架 (${counts.keep})` },
      { id: "later", label: `五、中后期替换 (${counts.later})` }
    ];
    document.getElementById("catPills").innerHTML = defs.map(d =>
      `<button class="pill ${activeCat === d.id ? "active" : ""}" data-cat="${d.id}">${d.label}</button>`
    ).join("");
    document.querySelectorAll(".pill").forEach(p => {
      p.onclick = () => {
        activeCat = p.dataset.cat;
        currentPage = 1;
        renderExplorerPills();
        renderExplorer();
      };
    });
  }

  function getFilteredEntries() {
    const q = document.getElementById("searchInput").value.trim().toLowerCase();
    const dir = document.getElementById("dirFilter").value;
    const mk = document.getElementById("markFilter").value;
    const onlyIssues = document.getElementById("onlyIssuesChk").checked;
    const hideDisabledNf = document.getElementById("hideDisabledNfChk").checked;
    const sortBy = document.getElementById("sortSelect").value;

    const list = DATA.entries.filter(e => {
      if (activeCat !== "all" && e.cat !== activeCat) return false;
      if (dir && e.dir !== dir) return false;
      if (onlyIssues && (!e.issues || e.issues.length === 0)) return false;
      if (hideDisabledNf && e.reason.includes("已停用(factor=0)")) return false;
      const st = getMark(e.id);
      if (mk === "__marked" && !st.mark) return false;
      if (mk === "__unmarked" && st.mark) return false;
      if (mk && mk !== "__marked" && mk !== "__unmarked" && st.mark !== mk) return false;
      if (q) {
        const hay = (e.path + " " + e.reason + " " + st.note + " " + (e.issues || []).map(i => i.label).join(" ")).toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    list.sort((a, b) => {
      if (sortBy === "path") return a.path.localeCompare(b.path);
      if (sortBy === "bytes") return b.bytes - a.bytes;
      if (sortBy === "issues") return (b.issues.length - a.issues.length) || a.path.localeCompare(b.path);
      return (CAT_ORDER[a.cat] - CAT_ORDER[b.cat]) || (b.issues.length - a.issues.length) || a.path.localeCompare(b.path);
    });
    return list;
  }

  function getPageItems() {
    const start = (currentPage - 1) * PAGE_SIZE;
    return lastFiltered.slice(start, start + PAGE_SIZE);
  }

  function renderExplorer() {
    lastFiltered = getFilteredEntries();
    const totalPages = Math.max(1, Math.ceil(lastFiltered.length / PAGE_SIZE));
    if (currentPage > totalPages) currentPage = totalPages;
    const pageItems = getPageItems();

    document.getElementById("filterCount").textContent = `匹配 ${lastFiltered.length.toLocaleString()} 条（每页 ${PAGE_SIZE}）`;
    const bulkBar = document.getElementById("bulkBar");
    bulkBar.classList.toggle("visible", selectedIds.size > 0 || lastFiltered.length > 0);
    document.getElementById("bulkCount").textContent = `已选 ${selectedIds.size} 项`;

    const markOptionsHtml = (cur) => MARKS.map(m =>
      `<option value="${m.id}" ${m.id === cur ? "selected" : ""}>${esc(m.label)}</option>`
    ).join("");

    document.getElementById("explorerBody").innerHTML = pageItems.map(e => {
      const st = getMark(e.id);
      const checked = selectedIds.has(e.id) ? "checked" : "";
      const c = CATS[e.cat];
      const issueTags = (e.issues || []).map(i => `<div style="margin-top:3px"><span class="badge sev-${i.sev}">${i.sev}</span> <span style="font-size:12px">${esc(i.label)}</span></div>`).join("");
      const modkitTag = e.modkit ? `<span class="badge" style="margin-left:4px;border-color:var(--border)">${esc(e.modkit)}</span>` : "";
      return `<tr data-id="${esc(e.id)}">
        <td><input type="checkbox" class="row-chk" ${checked}></td>
        <td><code>${esc(e.path)}</code>${modkitTag}</td>
        <td><span class="badge ${c.cls}">${c.short}</span></td>
        <td><div>${esc(e.reason)}</div>${issueTags}</td>
        <td>${fmtBytes(e.bytes)}</td>
        <td><select class="mark-sel">${markOptionsHtml(st.mark)}</select></td>
        <td><input type="text" class="note-input" value="${esc(st.note)}" placeholder="填写处理备注..."></td>
      </tr>`;
    }).join("");

    document.querySelectorAll("#explorerBody tr").forEach(tr => {
      const id = tr.dataset.id;
      tr.querySelector(".row-chk").onchange = (ev) => {
        if (ev.target.checked) selectedIds.add(id);
        else selectedIds.delete(id);
        document.getElementById("bulkCount").textContent = `已选 ${selectedIds.size} 项`;
      };
      tr.querySelector(".mark-sel").onchange = (ev) => {
        setMark(id, ev.target.value, undefined);
      };
      tr.querySelector(".note-input").onchange = (ev) => {
        setMark(id, undefined, ev.target.value);
      };
    });

    // Pager
    document.getElementById("explorerPager").innerHTML = `
      <span>第 ${currentPage} / ${totalPages} 页</span>
      <button class="btn" id="prevPage" ${currentPage <= 1 ? "disabled" : ""}>上一页</button>
      <button class="btn" id="nextPage" ${currentPage >= totalPages ? "disabled" : ""}>下一页</button>
    `;
    document.getElementById("prevPage").onclick = () => { if (currentPage > 1) { currentPage--; renderExplorer(); } };
    document.getElementById("nextPage").onclick = () => { if (currentPage < totalPages) { currentPage++; renderExplorer(); } };
  }

  // Issues tab
  function renderIssues() {
    const sev = document.getElementById("issueSevFilter").value;
    const q = document.getElementById("issueSearch").value.trim().toLowerCase();
    const container = document.getElementById("issuesContainer");
    const cards = DATA.issues.filter(c => {
      if (sev && c.sev !== sev) return false;
      if (q) {
        const hay = (c.id + " " + c.title + " " + c.summary + " " + c.items.map(i => i.target + " " + i.detail).join(" ")).toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    container.innerHTML = cards.map(c => {
      const issueMarkId = "issue:" + c.id;
      const st = getMark(issueMarkId);
      const markOpts = MARKS.map(m => `<option value="${m.id}" ${m.id === st.mark ? "selected" : ""}>${esc(m.label)}</option>`).join("");
      const rows = c.items.length
        ? c.items.map(it => `<div class="issue-row"><code>${esc(it.target)}</code><span class="muted">${esc(it.detail)}</span></div>`).join("")
        : `<div class="issue-row"><span class="muted">当前静态检测未发现此项异常（0 条）。</span></div>`;
      return `<div class="issue-card ${c.count > 0 ? "open" : ""}" data-issue-id="${esc(c.id)}">
        <div class="issue-head">
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
            <span class="badge sev-${c.sev}">${c.sev}</span>
            <strong>${esc(c.id)} · ${esc(c.title)}</strong>
            <span class="badge" style="background:var(--bg-soft);border-color:var(--border)">${c.count}</span>
          </div>
          <div style="display:flex;align-items:center;gap:8px" class="issue-actions">
            <select class="mark-sel issue-mark" data-mid="${esc(issueMarkId)}">${markOpts}</select>
            <input type="text" class="note-input issue-note" data-mid="${esc(issueMarkId)}" value="${esc(st.note)}" placeholder="问题处理备注..." style="width:180px">
          </div>
        </div>
        <div class="issue-body">
          <div style="margin-bottom:6px">${esc(c.summary)}</div>
          <div style="margin-bottom:8px;font-size:12px"><strong>处理建议：</strong><span class="muted">${esc(c.advice)}</span></div>
          <div class="issue-list">${rows}</div>
        </div>
      </div>`;
    }).join("");

    container.querySelectorAll(".issue-head").forEach(h => {
      h.onclick = (ev) => {
        if (ev.target.closest(".issue-actions")) return;
        h.parentElement.classList.toggle("open");
      };
    });
    container.querySelectorAll(".issue-mark").forEach(s => {
      s.onchange = (ev) => setMark(ev.target.dataset.mid, ev.target.value, undefined);
    });
    container.querySelectorAll(".issue-note").forEach(inp => {
      inp.onchange = (ev) => setMark(ev.target.dataset.mid, undefined, ev.target.value);
    });
  }

  document.getElementById("issueSevFilter").onchange = renderIssues;
  document.getElementById("issueSearch").oninput = renderIssues;
  document.getElementById("expandAllIssues").onclick = () => document.querySelectorAll(".issue-card").forEach(c => c.classList.add("open"));
  document.getElementById("collapseAllIssues").onclick = () => document.querySelectorAll(".issue-card").forEach(c => c.classList.remove("open"));

  // Export tab
  function buildMarkedRows() {
    const byId = {};
    DATA.entries.forEach(e => { byId[e.id] = e; });
    DATA.issues.forEach(c => { byId["issue:" + c.id] = { id: "issue:" + c.id, path: `[${c.id}] ${c.title}`, cat: "fix" }; });
    const rows = [];
    for (const [id, st] of Object.entries(state.marks)) {
      if (!st.mark && !st.note) continue;
      const item = byId[id] || { id, path: id.replace(/^(file:|group:|issue:)/, ""), cat: "" };
      rows.push({ id, path: item.path, cat: item.cat, mark: st.mark, note: st.note || "" });
    }
    rows.sort((a, b) => a.mark.localeCompare(b.mark) || a.path.localeCompare(b.path));
    return rows;
  }

  function renderMarkdownExport() {
    const rows = buildMarkedRows();
    const labelOf = Object.fromEntries(MARKS.map(m => [m.id, m.label]));
    const lines = [
      `# 1947-Victory-Day 现状整理行动清单`,
      ``,
      `- 仓库分支：\`${m.branch}\` (\`${m.head}\`)`,
      `- 生成时间：${m.generated_at}`,
      `- 已标记条目：${rows.length} 项`,
      ``
    ];
    if (rows.length === 0) {
      lines.push(`> 尚未打任何标记。请先在「文件分类与打标」或「实测错误清单」中勾选或标注处理方式。`);
    } else {
      const grouped = {};
      rows.forEach(r => {
        const k = r.mark || "(仅备注)";
        (grouped[k] = grouped[k] || []).push(r);
      });
      for (const [mk, list] of Object.entries(grouped)) {
        lines.push(`## ${labelOf[mk] || mk} (${list.length})`);
        list.forEach(r => {
          lines.push(`- \`${r.path}\`${r.note ? " — " + r.note : ""}`);
        });
        lines.push("");
      }
    }
    document.getElementById("exportTitle").textContent = "整理行动清单 (Markdown)";
    document.getElementById("exportBox").value = lines.join("\n");
  }

  document.getElementById("genMdBtn").onclick = renderMarkdownExport;
  document.getElementById("genTsvBtn").onclick = () => {
    const rows = buildMarkedRows();
    const lines = ["id\tpath\tcategory\tmark\tnote"];
    rows.forEach(r => lines.push([r.id, r.path, r.cat, r.mark, r.note.replace(/\t|\n/g, " ")].join("\t")));
    document.getElementById("exportTitle").textContent = "标记明细 (TSV)";
    document.getElementById("exportBox").value = lines.join("\n");
  };
  document.getElementById("genModkitBtn").onclick = () => {
    const rows = buildMarkedRows().filter(r => r.id.startsWith("file:"));
    const lines = rows.map(r => r.id.slice(5));
    document.getElementById("exportTitle").textContent = "文件路径清单（可直接喂给批处理脚本或 modkit mark）";
    document.getElementById("exportBox").value = lines.join("\n");
  };
  document.getElementById("copyExportBtn").onclick = async () => {
    const box = document.getElementById("exportBox");
    box.select();
    try { await navigator.clipboard.writeText(box.value); } catch (e) { document.execCommand("copy"); }
  };
  document.getElementById("downloadJsonBtn").onclick = () => {
    const blob = new Blob([JSON.stringify({ version: 1, exportedAt: new Date().toISOString(), marks: state.marks }, null, 2)], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "1947-mod-marks-backup.json";
    a.click();
  };
  document.getElementById("importJsonInput").onchange = (ev) => {
    const file = ev.target.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      try {
        const obj = JSON.parse(reader.result);
        const incoming = obj.marks || obj;
        if (incoming && typeof incoming === "object") {
          Object.assign(state.marks, incoming);
          saveState();
          renderExplorer();
          renderIssues();
          renderMarkdownExport();
          alert("已成功导入标记！");
        }
      } catch (e) {
        alert("JSON 格式无效：" + e.message);
      }
    };
    reader.readAsText(file);
  };
  document.getElementById("clearAllMarksBtn").onclick = () => {
    if (!confirm("确定清空所有本地标记与备注吗？建议先下载备份。")) return;
    state.marks = {};
    saveState();
    renderExplorer();
    renderIssues();
    renderMarkdownExport();
  };

  // Init
  renderOverview();
  initControls();
  renderExplorerPills();
  renderExplorer();
  renderIssues();
  updateProgressUI();
})();
</script>
</body>
</html>
"""


def build_html(audit_data: dict) -> str:
    payload = json.dumps(audit_data, ensure_ascii=False).replace("</", "<\\/")
    return HTML_TEMPLATE.replace("__AUDIT_JSON__", payload)


def main() -> int:
    parser = argparse.ArgumentParser(description="生成 1947-Victory-Day 现状整理与交互式标记工具")
    parser.add_argument("--vanilla", default=None, help="HOI4 原版根目录（默认读取 modkit.conf.json）")
    parser.add_argument("--out", default=DEFAULT_OUT, help="输出 HTML 路径")
    parser.add_argument("--json", default=None, help="可选：同时导出结构化 JSON 路径")
    args = parser.parse_args()

    vanilla = load_vanilla_path(args.vanilla)
    audit_data = run_audit(REPO_ROOT, vanilla)

    out_path = args.out if os.path.isabs(args.out) else os.path.join(REPO_ROOT, args.out)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(build_html(audit_data))

    if args.json:
        json_path = args.json if os.path.isabs(args.json) else os.path.join(REPO_ROOT, args.json)
        os.makedirs(os.path.dirname(json_path), exist_ok=True)
        with open(json_path, "w", encoding="utf-8") as fh:
            json.dump(audit_data, fh, ensure_ascii=False, indent=2)

    m = audit_data["meta"]
    cs = audit_data["class_summary"]
    print(f"已生成: {out_path}")
    print(f"扫描范围: {m['total_files']} 文件 / {m['total_bytes'] / 1e6:.1f} MB (vanilla={'OK' if m['has_vanilla'] else 'SKIP'})")
    print(
        "五类分布: "
        f"自研骨架={cs['keep']['count']}, "
        f"建议清理={cs['cleanup']['count']}, "
        f"实测有错={cs['fix']['count']}, "
        f"首阶段底稿={cs['stage1']['count']}, "
        f"中后期替换={cs['later']['count']}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
