#!/usr/bin/env python3
"""1947-Victory-Day 只读现状校验。

用法：
    python3 assessment/verify.py [--vanilla <原版游戏目录>]

在仓库根执行。只读，不写任何文件。原版目录缺省为本机 1.17.4 安装路径；
找不到时跳过与原版的比对，其余检查照常输出。
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import os
import re
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_VANILLA = "/mnt/nvme_data/GAME/Hearts of Iron IV"


def read(path: str) -> str:
    with open(path, "rb") as fh:
        return fh.read().decode("utf-8-sig", "replace")


def walk(root: str, exts: tuple[str, ...]) -> list[str]:
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        if ".git" in dirpath.split(os.sep):
            continue
        for name in filenames:
            if name.endswith(exts):
                found.append(os.path.join(dirpath, name))
    return found


def md5(path: str) -> str:
    digest = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def git(*args: str) -> str:
    return subprocess.run(
        ["git", "-C", REPO, *args], capture_output=True, text=True, check=False
    ).stdout.strip()


def git_paths(*args: str) -> list[str]:
    out = subprocess.run(
        ["git", "-C", REPO, "-c", "core.quotepath=false", *args],
        capture_output=True, text=True, check=False,
    ).stdout
    return [line for line in out.split("\n") if line]


def loc_keys(folder: str) -> set[str]:
    keys = set()
    for path in walk(folder, (".yml",)):
        for line in read(path).splitlines():
            match = re.match(r'^\s*([A-Za-z0-9_.\-]+)\s*:\d*\s*"', line)
            if match:
                keys.add(match.group(1))
    return keys


def sprite_names(root: str) -> set[str]:
    names = set()
    for path in walk(root, (".gfx",)):
        names.update(re.findall(r'name\s*=\s*"([^"]+)"', read(path)))
    return names


def event_defs(root: str) -> set[str]:
    ids = set()
    for path in walk(root, (".txt",)):
        if "/events/" not in path.replace(os.sep, "/") + "/":
            continue
        text = read(path)
        ids.update(a + "." + b for a, b in re.findall(
            r'^\s*id\s*=\s*([A-Za-z0-9_]+)\.(\d+)', text, re.M))
    return ids


def state_provinces(root: str) -> collections.Counter:
    counter: collections.Counter = collections.Counter()
    folder = os.path.join(root, "history", "states")
    if not os.path.isdir(folder):
        return counter
    for path in walk(folder, (".txt",)):
        text = read(path)
        for match in re.finditer(r'provinces\s*=\s*\{([^}]*)\}', text, re.S):
            for value in re.findall(r'\d+', match.group(1)):
                counter[int(value)] += 1
    return counter


def strip_for_braces(text: str) -> str:
    text = re.sub(r'"[^"\n]*"', '""', text)
    return re.sub(r'#[^\n]*', "", text)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--vanilla", default=DEFAULT_VANILLA)
    args = parser.parse_args()
    vanilla = args.vanilla
    has_vanilla = os.path.isdir(os.path.join(vanilla, "common"))

    tracked = git_paths("ls-files")
    commits = git("rev-list", "--count", "HEAD")
    authors = git("shortlog", "-sne", "HEAD")

    identical = 0
    identical_bytes = 0
    if has_vanilla:
        for rel in tracked:
            local = os.path.join(REPO, rel)
            base = os.path.join(vanilla, rel)
            if not os.path.exists(base):
                continue
            if os.path.getsize(base) != os.path.getsize(local):
                continue
            if md5(base) == md5(local):
                identical += 1
                identical_bytes += os.path.getsize(local)

    # 事件引用与定义
    mod_events = event_defs(os.path.join(REPO, "events"))
    vanilla_events = event_defs(os.path.join(vanilla, "events")) if has_vanilla else set()
    refs: set[str] = set()
    for path in walk(REPO, (".txt",)):
        if "/events/" in path.replace(os.sep, "/") + "/":
            continue
        text = read(path)
        refs.update(a + "." + b for a, b in re.findall(
            r'(?:country_event|news_event|state_event)\s*=\s*\{\s*id\s*=\s*'
            r'([A-Za-z0-9_]+)\.(\d+)', text))
    dead_in_mod = sorted(refs - mod_events)

    # 国家标签注册
    tags_file = os.path.join(REPO, "common", "country_tags", "000_countries.txt")
    tags = set(re.findall(r'^\s*([A-Z0-9]{3})\s*=', read(tags_file), re.M))
    def tag_of(path: str) -> str:
        base = os.path.basename(path)[:-4]
        match = re.match(r'^([A-Z0-9]{3})\s*-', base)
        return match.group(1) if match else base.strip()

    used_tags = set()
    for path in walk(os.path.join(REPO, "history", "countries"), (".txt",)):
        used_tags.add(tag_of(path))
    state_owners = set()
    for path in walk(os.path.join(REPO, "history", "states"), (".txt",)):
        state_owners.update(re.findall(r'^\s*owner\s*=\s*([A-Z0-9]{3})', read(path), re.M))
    vanilla_tags: set[str] = set()
    if has_vanilla:
        for path in walk(os.path.join(vanilla, "common", "country_tags"), (".txt",)):
            vanilla_tags.update(re.findall(r'^\s*([A-Z0-9]{3})\s*=', read(path), re.M))

    # 标签只在 common/country_tags 里注册；颜色、国家文件都不算注册。
    unregistered = sorted(t for t in used_tags if t not in tags and t not in vanilla_tags)
    unregistered_owners = sorted(t for t in state_owners if t not in tags and t not in vanilla_tags)

    # 括号配平
    unbalanced = []
    for path in walk(REPO, (".txt", ".gfx", ".gui")):
        rel = os.path.relpath(path, REPO)
        if rel.startswith(("localisation", "map" + os.sep, "constraints" + os.sep, "assessment" + os.sep)):
            continue
        text = strip_for_braces(read(path))
        if text.count("{") != text.count("}"):
            unbalanced.append((rel, text.count("{"), text.count("}")))

    # 本地化
    en = loc_keys(os.path.join(REPO, "localisation", "english"))
    zh = loc_keys(os.path.join(REPO, "localisation", "simp_chinese"))

    # 肖像
    portraits = set()
    for path in walk(os.path.join(REPO, "common", "characters"), (".txt",)):
        portraits.update(re.findall(r'\b(GFX_portrait_[A-Za-z0-9_]+)\b', read(path)))
    known = sprite_names(os.path.join(REPO, "interface"))
    known |= sprite_names(os.path.join(REPO, "gfx"))
    if has_vanilla:
        known |= sprite_names(vanilla)
    missing_portraits = sorted(p for p in portraits if p not in known)
    todo_markers = sum(
        len(re.findall(r'TODO\[\s*PORTRAIT', read(p)))
        for p in walk(os.path.join(REPO, "common", "characters"), (".txt",)))

    # 省份归属
    repo_states = state_provinces(REPO)
    vanilla_states = state_provinces(vanilla) if has_vanilla else collections.Counter()
    mod_files = {os.path.basename(p) for p in walk(os.path.join(REPO, "history", "states"), (".txt",))}
    effective: collections.Counter = collections.Counter()
    for path in walk(os.path.join(REPO, "history", "states"), (".txt",)):
        text = read(path)
        for match in re.finditer(r'provinces\s*=\s*\{([^}]*)\}', text, re.S):
            for value in re.findall(r'\d+', match.group(1)):
                effective[int(value)] += 1
    if has_vanilla:
        for path in walk(os.path.join(vanilla, "history", "states"), (".txt",)):
            if os.path.basename(path) in mod_files:
                continue
            text = read(path)
            for match in re.finditer(r'provinces\s*=\s*\{([^}]*)\}', text, re.S):
                for value in re.findall(r'\d+', match.group(1)):
                    effective[int(value)] += 1

    print("== 1947-Victory-Day 现状校验 ==")
    print(f"仓库路径            : {REPO}")
    print(f"HEAD                : {git('rev-parse', '--short', 'HEAD')} {git('log', '-1', '--format=%s')}")
    print(f"提交数              : {commits}")
    print(f"作者                : {'; '.join(' '.join(x.split()) for x in authors.splitlines())}")
    print(f"跟踪文件            : {len(tracked)}")
    print(f"工作区体积          : {sum(os.path.getsize(os.path.join(REPO, r)) for r in tracked) / 1e6:.1f} MB")
    if has_vanilla:
        print(f"与原版逐字节相同     : {identical} 个文件 / {identical_bytes / 1e6:.1f} MB（基线 {vanilla}）")
    else:
        print("与原版逐字节相同     : 跳过（未找到原版目录）")
    print(f"模组注册标签        : {len(tags)} -> {', '.join(sorted(tags))}")
    print(f"州文件 / 州拥有者    : {len(mod_files)} / {len(state_owners)}")
    print(f"事件定义(模组)       : {len(mod_events)}")
    dead_everywhere = len(set(refs) - mod_events - vanilla_events) if has_vanilla else 0
    print(f"事件引用(去重)       : {len(refs)}，模组内无定义 {len(dead_in_mod)}，原版也没有 {dead_everywhere}")
    print(f"标签未注册(州拥有者) : {len(unregistered_owners)} {unregistered_owners}")
    print(f"标签未注册(国家历史) : {len(unregistered)} {unregistered[:10]}")
    print(f"括号失衡文件        : {len(unbalanced)} {unbalanced[:5]}")
    print(f"本地化键 english    : {len(en)}")
    print(f"本地化键 simp_chinese: {len(zh)}（英文缺失 {len(zh - en)}）")
    print(f"肖像引用 / 无定义    : {len(portraits)} / {len(missing_portraits)}")
    print(f"缺失肖像 TODO 标记   : {todo_markers}")
    print(f"重复归属省份        : {sum(1 for v in effective.values() if v > 1)}")
    print("== 校验完成：只读，未修改任何文件 ==")
    return 0


if __name__ == "__main__":
    sys.exit(main())
