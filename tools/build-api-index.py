#!/usr/bin/env python3
"""从游戏自带 documentation/ 生成 docs/hoi4-modding/api-index.md。"""
from __future__ import annotations

import argparse
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "hoi4-modding", "api-index.md")
DEFAULT_VANILLA = "/mnt/windows_e/Hearts of Iron IV"

ORDER = ["COUNTRY", "STATE", "CHARACTER", "FACTION", "COMBATANT", "STRATEGIC_REGION",
         "OPERATION", "SPECIAL_PROJECT", "INDUSTRIAL_ORG", "PURCHASE_CONTRACT",
         "RAID_INSTANCE", "ACE", "any"]
MOD_ORDER = ["country", "state", "army", "naval", "air", "politics", "ai", "character",
             "unit_leader", "faction", "peace", "war_production", "intelligence_agency",
             "autonomy", "defensive", "aggressive", "government_in_exile",
             "military_advancements", "scientist"]


def parse_doc(path: str) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    scope = None
    for line in open(path, encoding="utf-8", errors="replace"):
        m = re.match(r'^## (?:Effects|Triggers|Modifiers) for scope (.+)$', line)
        if m:
            scope = m.group(1).strip()
            out[scope] = []
        elif scope and line.startswith("* ["):
            out[scope].append(line[3:line.index("]")])
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--vanilla", default=os.environ.get("HOI4_VANILLA", DEFAULT_VANILLA))
    args = ap.parse_args()
    doc = os.path.join(args.vanilla, "documentation")
    if not os.path.isdir(doc):
        print(f"找不到 {doc}", file=sys.stderr)
        return 2
    data = {
        "效果 effect": (parse_doc(os.path.join(doc, "effects_documentation.md")), "effects_documentation.md", ORDER),
        "触发器 trigger": (parse_doc(os.path.join(doc, "triggers_documentation.md")), "triggers_documentation.md", ORDER),
        "修正 modifier": (parse_doc(os.path.join(doc, "modifiers_documentation.md")), "modifiers_documentation.md", MOD_ORDER),
    }
    version = "?"
    launcher = os.path.join(args.vanilla, "launcher-settings.json")
    if os.path.exists(launcher):
        m = re.search(r'"version"\s*:\s*"([^"]+)"', open(launcher, encoding="utf-8-sig").read())
        if m:
            version = m.group(1)

    lines = [f"# 效果 / 触发器 / 修正 索引（{version}）", "",
             "从游戏自带文档生成（`<游戏目录>/documentation/*.md`）。这里只有名字，参数与示例去原文档查。", "",
             "| 类别 | 数量 | 作用域数 | 原文档 |", "|---|---:|---:|---|"]
    for title, (table, filename, _order) in data.items():
        lines.append(f"| {title} | {sum(len(v) for v in table.values())} | {len(table)} | `{filename}` |")
    lines.append("")
    for title, (table, _filename, order) in data.items():
        lines += [f"## {title}", ""]
        keys = [k for k in order if k in table] + [k for k in sorted(table) if k not in order]
        for key in keys:
            names = table[key]
            lines += [f"### {key}（{len(names)}）", "", "```"]
            for i in range(0, len(names), 5):
                lines.append("  ".join(n.ljust(32) for n in names[i:i + 5]).rstrip())
            lines += ["```", ""]
    open(OUT, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print(f"已写入 {os.path.relpath(OUT, ROOT)}（{version}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
