#!/usr/bin/env python3
"""对 1947-Victory-Day 做逐文件来源分类，输出 TSV 与目录聚合。

分类依据（优先级从高到低）：
  1. 内容在某个上游里逐字节相同             -> <UP>_SAME
  2. 同路径存在于某个上游，内容不同         -> <UP>_EDIT（并给出文本行相似度）
  3. 内容相同但路径不同                     -> <UP>_RENAME
  4. 都没有                                 -> NEW
同路径在多个上游都存在时，取相似度最高者；相似度相同则按 vanilla > KX > 其他上游。

上游（全部 1.19.2）：vanilla 1.19.2、Kaiserredux（含汉化 2142407679）、
The New Order（2438003901）、The Road to 56（820260968）、Equestria at War（1826643372）、
KX 命运的歧点（3573335134）。
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME = "/mnt/windows_e/Hearts of Iron IV"
MODS = os.path.join(GAME, "Paradox Interactive/Hearts of Iron IV/mod")
UPSTREAMS = [
    ("VAN", GAME),
    ("KX", os.path.join(MODS, "2142407679")),      # Kaiserredux（含汉化）
    ("TNO", os.path.join(MODS, "2438003901")),     # The New Order
    ("RT56", os.path.join(MODS, "820260968")),     # The Road to 56
    ("EAW", os.path.join(MODS, "1826643372")),     # Equestria at War
    ("KXSUB", os.path.join(MODS, "3573335134")),   # KX 命运的歧点
]

SKIP_PREFIX = ("assessment/", "constraints/", "stages/", "docs/", "tools/", "modkit/", ".modkit/", "dist/", "__pycache__/", ".git/")
SKIP_FILES = {"现状评估.md", "架构梳理.md", "架构梳理-文件分类.tsv", "MODKIT.md", "modkit.conf.json"}
TEXT_EXT = (".txt", ".yml", ".gfx", ".gui", ".lua", ".csv", ".asset", ".shader", ".fxh", ".mod")


def md5(path: str) -> str:
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def walk(root: str):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in (".git", ".modkit", "dist", "__pycache__")]
        if os.path.abspath(dirpath) == os.path.abspath(root):
            dirnames[:] = [d for d in dirnames if d not in ("mod", "Paradox Interactive")]
        for name in filenames:
            yield os.path.join(dirpath, name)


def lineset(path: str) -> set[str]:
    try:
        with open(path, "rb") as fh:
            data = fh.read(8 << 20).decode("utf-8-sig", "replace")
    except OSError:
        return set()
    return {line.strip() for line in data.splitlines() if line.strip()}


def jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tsv", default="架构梳理-文件分类.tsv")
    parser.add_argument("--json", default="/tmp/opencode/arch.json")
    args = parser.parse_args()

    repo_files = sorted(
        rel for rel in (os.path.relpath(p, REPO) for p in walk(REPO))
        if not rel.startswith(SKIP_PREFIX) and rel not in SKIP_FILES
    )
    sizes = collections.Counter(os.path.getsize(os.path.join(REPO, f)) for f in repo_files)
    wanted = set(sizes)

    # 上游索引：只对"尺寸与仓库文件相同"的文件做哈希，避免扫 48 GB
    index: dict[tuple[str, int, str], list[str]] = {}
    up_hashes: dict[str, dict[str, str]] = {}
    for name, root in UPSTREAMS:
        if not os.path.isdir(root):
            print(f"[skip] {name} 不存在: {root}", file=sys.stderr)
            continue
        hashes: dict[str, str] = {}
        count = 0
        for path in walk(root):
            try:
                size = os.path.getsize(path)
            except OSError:
                continue
            if size not in wanted:
                continue
            rel = os.path.relpath(path, root)
            try:
                digest = md5(path)
            except OSError:
                continue
            hashes[rel] = digest
            index.setdefault((digest, size, name), []).append(rel)
            count += 1
        up_hashes[name] = hashes
        print(f"[index] {name}: {count} 个候选文件", file=sys.stderr)

    by_digest: dict[str, list[tuple[str, str]]] = collections.defaultdict(list)
    for key, rels in index.items():
        digest, _size, name = key
        for rel in rels:
            by_digest[digest].append((name, rel))

    rows = []
    repo_digests: dict[str, list[str]] = collections.defaultdict(list)
    for rel in repo_files:
        path = os.path.join(REPO, rel)
        size = os.path.getsize(path)
        digest = md5(path)
        repo_digests[digest].append(rel)
        rows.append([rel, size, digest])

    # 同内容组（仓库内部重复）
    dup_group = {}
    for i, group in enumerate(sorted((g for g in repo_digests.values() if len(g) > 1), key=len, reverse=True), 1):
        for rel in group:
            dup_group[rel] = f"D{i}"

    out = []
    for rel, size, digest in rows:
        cls, source, sim = "NEW", "", 0.0
        hits = by_digest.get(digest, [])
        if hits:
            names = {n for n, _ in hits}
            for preference in ("VAN", "KX", "TNO", "RT56", "EAW", "KXSUB"):
                if preference in names:
                    cls, source = f"{preference}_SAME", preference
                    same_path = [r for n, r in hits if n == preference and r == rel]
                    if same_path:
                        cls = f"{preference}_SAME"
                    else:
                        cls = f"{preference}_RENAME"
                    break
        elif rel in ("descriptor.mod", "thumbnail.png"):
            cls, source = "NEW", ""
        else:
            candidates = []
            for name, root in UPSTREAMS:
                if name not in up_hashes:
                    continue
                target = os.path.join(root, rel)
                if not os.path.exists(target):
                    continue
                if rel.endswith(TEXT_EXT):
                    score = jaccard(lineset(os.path.join(REPO, rel)), lineset(target))
                else:
                    score = 0.99 if os.path.getsize(target) == size else 0.0
                candidates.append((score, name))
            if candidates:
                candidates.sort(key=lambda x: (-x[0], [n for n, _ in UPSTREAMS].index(x[1])))
                sim, source = candidates[0]
                cls = f"{source}_EDIT"
            else:
                cls, source = "NEW", ""
        out.append([rel, str(size), cls, source, f"{sim:.3f}", dup_group.get(rel, "")])

    with open(os.path.join(REPO, args.tsv), "w", encoding="utf-8") as fh:
        fh.write("path\tbytes\tclass\tsource\tsimilarity\tdup_group\n")
        for row in out:
            fh.write("\t".join(row) + "\n")

    # 目录聚合（按完整目录，逐级）
    agg: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    for rel, size, cls, source, sim, dup in out:
        parts = rel.split("/")[:-1]
        for depth in range(0, len(parts) + 1):
            key = "/".join(parts[:depth]) if depth else "."
            agg[key][cls] += 1
            agg[key]["__bytes"] += int(size)
            if dup:
                agg[key]["__dup"] += 1

    top = collections.Counter(r[2] for r in out)
    print("== 分类合计 ==")
    for cls, n in top.most_common():
        print(f"{cls:14} {n}")
    print(f"仓库内重复文件    {sum(1 for r in out if r[5])}")
    print(f"零字节文件        {sum(1 for r in out if int(r[1]) == 0)}")
    print(f"目录数            {sum(1 for k in agg if k != '.')}")

    with open(args.json, "w", encoding="utf-8") as fh:
        json.dump({"dirs": {k: dict(v) for k, v in agg.items()},
                   "classes": top,
                   "files": len(out)}, fh, ensure_ascii=False, indent=1)
    print(f"写出 {args.tsv} 与 {args.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
