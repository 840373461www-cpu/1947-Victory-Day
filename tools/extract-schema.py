#!/usr/bin/env python3
"""从原版游戏目录重新抽取接口清单与字段统计。

输出到 docs/hoi4-modding/data/：
  inventory.md  目录清单（路径 / 文件数 / 扩展名 / 命名样例）
  fields.md     核心对象类型的字段使用率（来自原版文件）
  enums.md      枚举：意识形态、州类别、建筑、资源、on_action 钩子、国家标签

用法：
  python3 tools/extract-schema.py [--vanilla <游戏目录>]
"""
from __future__ import annotations

import argparse
import collections
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "hoi4-modding", "data")
DEFAULT_VANILLA = "/mnt/nvme_data/GAME/Hearts of Iron IV"

TOKEN = re.compile(r'"[^"\n]*"|[{}]|=|#[^\n]*|[^\s{}=#"]+')

INVENTORY_GROUPS = [
    "common", "history", "events", "localisation", "interface", "gfx",
    "map", "sound", "music",
]

TARGETS = [
    ("history/countries", None, "国家历史"),
    ("history/states", "state", "州"),
    ("common/characters", "characters>1", "角色"),
    ("common/national_focus", "focus_tree", "国策树"),
    ("common/national_focus", "focus", "国策节点"),
    ("events", "country_event", "国家事件"),
    ("events", "news_event", "新闻事件"),
    ("common/ideas", "idea", "理念"),
    ("common/on_actions", "on_actions", "on_action 集合"),
    ("common/bookmarks", "bookmark", "书签"),
    ("interface", "spriteTypes", "sprite 定义"),
]


def parse(text: str):
    tokens = [t for t in TOKEN.findall(text) if not t.startswith("#")]
    pos = 0

    def block():
        nonlocal pos
        out = []
        while pos < len(tokens):
            if tokens[pos] == "}":
                pos += 1
                return out
            key = tokens[pos]
            pos += 1
            if pos < len(tokens) and tokens[pos] in ("=", ">", "<", ">=", "<=", "!="):
                pos += 1
            if pos >= len(tokens):
                return out
            if tokens[pos] == "}":
                # 数组里的最后一个裸值，不能把块的右括号当成值吃掉
                out.append((key, ""))
                continue
            if tokens[pos] == "{":
                pos += 1
                out.append((key, block()))
            else:
                out.append((key, tokens[pos]))
                pos += 1
        return out

    return block()


def walk(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d != ".git"]
        for name in filenames:
            yield os.path.join(dirpath, name)


def collect_blocks(tree, key):
    found = []
    for k, v in tree:
        if isinstance(v, list):
            if k == key:
                found.append(v)
            else:
                found.extend(collect_blocks(v, key))
    return found


def field_stats(paths, block_key=None):
    freq = collections.Counter()
    in_files = collections.Counter()
    sample = {}
    files = 0
    for path in paths:
        try:
            tree = parse(open(path, "rb").read().decode("utf-8-sig", "replace"))
        except OSError:
            continue
        files += 1
        if block_key and block_key.endswith(">1"):
            inner = []
            for parent in collect_blocks(tree, block_key[:-2]):
                inner += [v for _, v in parent if isinstance(v, list)]
            blocks = inner
        elif block_key:
            blocks = collect_blocks(tree, block_key)
        else:
            blocks = [tree]
        if not blocks:
            continue
        seen = set()
        for block in blocks:
            for k, v in block:
                freq[k] += 1
                seen.add(k)
                sample.setdefault(k, "{ ... }" if isinstance(v, list) else v[:60])
        for k in seen:
            in_files[k] += 1
    return files, freq, in_files, sample


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--vanilla", default=os.environ.get("HOI4_VANILLA", DEFAULT_VANILLA))
    args = ap.parse_args()
    van = args.vanilla
    if not os.path.isdir(os.path.join(van, "common")):
        print(f"原版目录无效：{van}", file=sys.stderr)
        return 2
    os.makedirs(OUT, exist_ok=True)

    # 目录清单
    lines = ["| 路径 | 文件数 | 扩展名 | 命名样例 |", "|---|---:|---|---|"]
    for group in INVENTORY_GROUPS:
        base = os.path.join(van, group)
        if not os.path.isdir(base):
            continue
        buckets = collections.defaultdict(list)
        for path in walk(base):
            rel = os.path.relpath(path, base).replace(os.sep, "/").split("/")
            key = "/".join(rel[:2]) if len(rel) > 2 else ("/".join(rel[:1]) if len(rel) > 1 else ".")
            buckets[key].append(path)
        for key in sorted(buckets):
            files = buckets[key]
            exts = collections.Counter(os.path.splitext(f)[1].lower() for f in files)
            names = sorted(os.path.basename(f) for f in files)[:3]
            label = f"{group}/{key}" if key != "." else group
            ext = " ".join(f"{e or '(无)'}x{c}" for e, c in exts.most_common(3))
            lines.append(f"| `{label}/` | {len(files)} | {ext} | "
                         f"{' / '.join('`' + n + '`' for n in names)} |")
    open(os.path.join(OUT, "inventory.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")

    # 字段统计
    lines = []
    for sub, block, label in TARGETS:
        base = os.path.join(van, sub)
        if not os.path.isdir(base):
            continue
        paths = [p for p in walk(base) if p.endswith((".txt", ".gfx"))]
        files, freq, in_files, sample = field_stats(paths, block)
        shown = block[:-2] + "（块内）" if block and block.endswith(">1") else block
        lines.append(f"\n### {label}（`{sub}`{' > ' + shown if shown else ''}）\n")
        lines.append(f"样本 {files} 个文件。\n")
        lines.append("| 字段 | 次数 | 文件数 | 文件占比 | 取值样例 |")
        lines.append("|---|---:|---:|---:|---|")
        for k, c in freq.most_common(30):
            s = sample.get(k, "").replace("|", "\\|")
            lines.append(f"| `{k}` | {c} | {in_files.get(k, 0)} | "
                         f"{in_files.get(k, 0) / files * 100:.0f}% | `{s}` |")
    open(os.path.join(OUT, "fields.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")

    # 枚举
    def wrapper_keys(sub: str, wrapper: str):
        out = []
        base = os.path.join(van, sub)
        if not os.path.isdir(base):
            return out
        for path in walk(base):
            try:
                tree = parse(open(path, "rb").read().decode("utf-8-sig", "replace"))
            except OSError:
                continue
            for block in collect_blocks(tree, wrapper):
                out += [k for k, _ in block]
        return out

    tags = []
    for path in walk(os.path.join(van, "common/country_tags")):
        text = open(path, encoding="utf-8-sig", errors="replace").read()
        tags += re.findall(r'^\s*([A-Z0-9]{3})\s*=', text, re.M)

    enums = [
        ("意识形态", [k for k in wrapper_keys("common/ideologies", "ideologies") if k != "types"]),
        ("州类别", wrapper_keys("common/state_category", "state_categories")),
        ("资源", [k for k in wrapper_keys("common/resources", "resources") if k != "resources"]),
        ("建筑", [k for k in wrapper_keys("common/buildings", "buildings") if k != "buildings"]),
        ("on_action 钩子", wrapper_keys("common/on_actions", "on_actions")),
        ("国家标签", tags),
    ]
    lines = []
    for title, values in enums:
        values = sorted(set(values))
        lines.append(f"\n### {title}\n")
        lines.append(f"共 {len(values)} 个。\n")
        lines.append("```")
        for i in range(0, len(values), 6):
            lines.append("  ".join(v.ljust(28) for v in values[i:i + 6]).rstrip())
        lines.append("```")
    open(os.path.join(OUT, "enums.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")

    print(f"已写入 {os.path.relpath(OUT, ROOT)}/inventory.md fields.md enums.md")
    print(f"基线：{van}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
