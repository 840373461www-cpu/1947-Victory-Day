#!/usr/bin/env python3
"""modkit — 1947-Victory-Day 的差异开发基础设施。

核心约定
    开发目录保持"装好之后的完整 mod 目录"，随时能进游戏试。
    每个文件相对原版有三种身份：same / modified / new。
    只有 modified 与 new 需要进 git、进发布包；same 表示"还没动过原版"。

    但 same 有两种用途不同的情况，必须区分：
      - 暂时没动、也不打算动   -> prune 可以清掉，导出时不需要
      - 现在与原版相同、但计划要改 -> mark 成 pending，prune 永不碰它

命令
    index     建立/刷新原版基线索引（大小为键，md5 按需缓存）
    status    标出每个文件相对原版的身份；可只看单个文件
    mark      把文件标为"待改"（内容仍与原版相同，但不参与清理）
    unmark    取消待改标记
    export    只把差异文件复制成可直接发布的 mod 目录
    prune     删除"与原版相同且未标记待改"的文件（默认演练）
    check     校验：新增的"与原版相同"文件必须显式接受
    hook      安装/卸载 git pre-commit 钩子
"""
from __future__ import annotations

import argparse
import collections
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONF_PATH = os.path.join(ROOT, "modkit.conf.json")
PENDING_PATH = os.path.join(ROOT, "modkit", "pending.tsv")
ALLOW_PATH = os.path.join(ROOT, "modkit", "allow-same.tsv")

DEFAULTS = {
    "vanilla": "/mnt/windows_e/Hearts of Iron IV",
    "cache_dir": ".modkit",
    "export_exclude_dirs": [
        ".git", ".modkit", "dist", "tools", "modkit", "stages",
        "constraints", "assessment", "docs",
    ],
    "export_exclude_files": [
        "现状评估.md", "架构梳理.md", "架构梳理-文件分类.tsv",
        "上传.bat", "下载.bat", ".gitignore", "constraints.html",
        "MODKIT.md", "modkit.conf.json",
    ],
    "export_include_files": ["descriptor.mod", "thumbnail.png"],
    "strip_descriptor_path": True,
}

STATUS_LABEL = {
    "same": "同原版",
    "same-pending": "同原版·待改",
    "same-allowed": "同原版·必发",
    "modified": "已改",
    "renamed": "原版素材改名",
    "new": "新增",
}


# ---------------------------------------------------------------- 基础工具

def load_conf() -> dict:
    conf = dict(DEFAULTS)
    if os.path.exists(CONF_PATH):
        conf.update(json.load(open(CONF_PATH, encoding="utf-8")))
    env = os.environ.get("HOI4_VANILLA")
    if env:
        conf["vanilla"] = env
    return conf


def md5(path: str) -> str:
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def walk_files(root: str):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in (".git", ".modkit", "dist")]
        if os.path.abspath(dirpath) == os.path.abspath(root):
            # 原版根目录下的创意工坊内容与用户文档不是原版
            dirnames[:] = [d for d in dirnames if d not in ("mod", "Paradox Interactive")]
        for name in filenames:
            yield os.path.join(dirpath, name)


def rel_to(path: str, root: str) -> str:
    return os.path.relpath(path, root).replace(os.sep, "/")


def tslist(path: str, cols: int) -> list[list[str]]:
    if not os.path.exists(path):
        return []
    rows = []
    for line in open(path, encoding="utf-8"):
        line = line.rstrip("\n")
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        parts += [""] * (cols - len(parts))
        rows.append(parts[:cols])
    return rows


def write_tslist(path: str, header: str, rows: list[list[str]]) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(header + "\n")
        for row in rows:
            fh.write("\t".join(row) + "\n")


def pending_set() -> set[str]:
    return {row[0] for row in tslist(PENDING_PATH, 2)}


def allow_set() -> set[str]:
    return {row[0] for row in tslist(ALLOW_PATH, 2)}


# ---------------------------------------------------------------- 基线索引

def cache_dir(conf: dict) -> str:
    path = os.path.join(ROOT, conf["cache_dir"])
    os.makedirs(path, exist_ok=True)
    return path


def size_index_path(conf: dict) -> str:
    return os.path.join(cache_dir(conf), "vanilla-size.json.gz")


def md5_cache_path(conf: dict) -> str:
    return os.path.join(cache_dir(conf), "vanilla-md5.json.gz")


def load_size_index(conf: dict) -> dict[str, int] | None:
    path = size_index_path(conf)
    if not os.path.exists(path):
        return None
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        return json.load(fh)


def save_size_index(conf: dict, index: dict[str, int]) -> None:
    with gzip.open(size_index_path(conf), "wt", encoding="utf-8") as fh:
        json.dump(index, fh)


def load_md5_cache(conf: dict) -> dict[str, str]:
    path = md5_cache_path(conf)
    if not os.path.exists(path):
        return {}
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        return json.load(fh)


def save_md5_cache(conf: dict, cache: dict[str, str]) -> None:
    with gzip.open(md5_cache_path(conf), "wt", encoding="utf-8") as fh:
        json.dump(cache, fh)


def cmd_index(conf: dict, args) -> int:
    vanilla = conf["vanilla"]
    if not os.path.isdir(os.path.join(vanilla, "common")):
        print(f"原版目录无效：{vanilla}", file=sys.stderr)
        return 2
    old = load_size_index(conf)
    if old is not None and not args.refresh:
        print(f"基线已存在：{len(old)} 个原版文件（--refresh 可重建）")
        return 0
    index: dict[str, int] = {}
    for path in walk_files(vanilla):
        try:
            index[rel_to(path, vanilla)] = os.path.getsize(path)
        except OSError:
            pass
    save_size_index(conf, index)
    if args.refresh:
        save_md5_cache(conf, {})
    print(f"基线已建立：{len(index)} 个原版文件 -> {rel_to(size_index_path(conf), ROOT)}")
    return 0


# ---------------------------------------------------------------- 状态判定

def classify(conf: dict, rename: bool = True) -> dict[str, dict]:
    """判定每个 mod 文件相对原版的身份。

    same      同路径同内容
    modified  同路径不同内容
    renamed   内容等于原版另一路径的文件（原版素材改名复用）
    new       原版没有这个路径，内容也不在基线里
    """
    vanilla = conf["vanilla"]
    sizes = load_size_index(conf)
    if sizes is None:
        print("缺少基线索引，先运行：modkit index", file=sys.stderr)
        sys.exit(2)
    cache = load_md5_cache(conf)
    dirty_cache = False

    def vanilla_md5(rel: str) -> str:
        nonlocal dirty_cache
        if rel not in cache:
            cache[rel] = md5(os.path.join(vanilla, rel))
            dirty_cache = True
        return cache[rel]

    pending = pending_set()
    allowed = allow_set()
    result: dict[str, dict] = {}
    for path in walk_files(ROOT):
        rel = rel_to(path, ROOT)
        top = rel.split("/")[0]
        if top in conf["export_exclude_dirs"] or rel in conf["export_exclude_files"]:
            continue
        size = os.path.getsize(path)
        if rel in sizes:
            if sizes[rel] != size:
                status = "modified"
            elif md5(path) == vanilla_md5(rel):
                status = "same"
            else:
                status = "modified"
        else:
            status = "new"
        result[rel] = {"status": status, "bytes": size, "vanilla": rel if rel in sizes else ""}

    if rename:
        paths_by_size: dict[int, list[str]] = collections.defaultdict(list)
        for rel, size in sizes.items():
            if size >= 1024:
                paths_by_size[size].append(rel)
        wanted = {info["bytes"] for info in result.values()
                  if info["status"] in ("modified", "new")}
        digest_index: dict[int, dict[str, str]] = {}
        for size in wanted:
            paths = paths_by_size.get(size)
            if not paths:
                continue
            table: dict[str, str] = {}
            for cand in paths:
                table.setdefault(vanilla_md5(cand), cand)
            digest_index[size] = table
        for rel, info in result.items():
            if info["status"] not in ("modified", "new"):
                continue
            hit = digest_index.get(info["bytes"], {}).get(md5(os.path.join(ROOT, rel)))
            if hit and hit != rel:
                info["status"] = "renamed"
                info["vanilla"] = hit

    if dirty_cache:
        save_md5_cache(conf, cache)
    for rel, info in result.items():
        if info["status"] == "same":
            if rel in pending:
                info["status"] = "same-pending"
            elif rel in allowed:
                info["status"] = "same-allowed"
    return result


def summarize(result: dict[str, dict]) -> collections.Counter:
    return collections.Counter(info["status"] for info in result.values())


def dir_table(result: dict[str, dict]) -> list[list[str]]:
    depth2: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    depth1: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    root: collections.Counter = collections.Counter()
    for rel, info in result.items():
        parts = rel.split("/")
        if len(parts) == 1:
            root[info["status"]] += 1
        else:
            depth1[parts[0]][info["status"]] += 1
            if len(parts) > 2:
                depth2["/".join(parts[:2])][info["status"]] += 1

    def row(label: str, c: collections.Counter) -> list[str]:
        same = c["same"] + c["same-pending"] + c["same-allowed"]
        return [label, str(sum(c.values())), str(same), str(c["modified"]),
                str(c["renamed"]), str(c["new"])]

    rows = []
    for top in sorted(depth1):
        kids = sorted(k for k in depth2 if k.startswith(top + "/"))
        if kids:
            for kid in kids:
                rows.append(row(kid, depth2[kid]))
        else:
            rows.append(row(top, depth1[top]))
    if root:
        rows.append(row("(根)", root))
    return rows


def cmd_status(conf: dict, args) -> int:
    if args.path:
        result = classify(conf, rename=not args.fast)
        rel = os.path.relpath(os.path.abspath(args.path), ROOT).replace(os.sep, "/")
        info = result.get(rel)
        if not info:
            print(f"{rel}: 不在 mod 范围内（被排除或不存在）")
            return 1
        print(f"{rel}\n  身份：{STATUS_LABEL[info['status']]}")
        if info["vanilla"] and info["vanilla"] != rel:
            print(f"  内容等同原版：{info['vanilla']}")
        print(f"  字节：{info['bytes']}")
        return 0

    result = classify(conf, rename=not args.fast)
    counts = summarize(result)
    total = sum(counts.values())
    same = counts["same"] + counts["same-pending"] + counts["same-allowed"]

    print("== modkit status ==")
    print(f"mod 文件         {total}")
    print(f"与原版相同       {same}")
    print(f"  └ 待改         {counts['same-pending']}")
    print(f"  └ 必发         {counts['same-allowed']}")
    print(f"已改原版文件     {counts['modified']}")
    print(f"原版素材改名     {counts['renamed']}")
    print(f"新增（原版没有） {counts['new']}")
    print(f"需要进发布包     {total - same + counts['same-allowed']}")
    print(f"待改标记         {len(pending_set())} 条（modkit/pending.tsv）")
    print("口径：只与原版比；来自 KR/临界坍塌/Xin Order 的文件计入已改或新增，来源见 架构梳理.md")

    rows = dir_table(result)
    width = max(len(r[0]) for r in rows) if rows else 10
    print()
    print(f"{'目录'.ljust(width)}  文件  同原版  已改  改名  新增")
    for row in rows:
        print(f"{row[0].ljust(width)}  {row[1]:>4}  {row[2]:>6}  {row[3]:>4}  {row[4]:>4}  {row[5]:>4}")

    out = os.path.join(cache_dir(conf), "status.tsv")
    write_tslist(
        out, "path\tstatus\tbytes\tvanilla",
        [[rel, info["status"], str(info["bytes"]), info["vanilla"]]
         for rel, info in sorted(result.items())],
    )
    print(f"\n明细：{rel_to(out, ROOT)}   （身份：{', '.join(STATUS_LABEL.values())}）")

    if args.md:
        write_markdown(conf, result, counts, args)
        print(f"报告：{rel_to(os.path.join(cache_dir(conf), 'STATUS.md'), ROOT)}")
    return 0


def write_markdown(conf: dict, result: dict[str, dict], counts, args) -> None:
    lines = ["# modkit 状态报告", ""]
    lines.append("| 身份 | 文件数 |")
    lines.append("|---|---:|")
    for key in ("same", "same-pending", "same-allowed", "modified", "renamed", "new"):
        if counts[key] or key in ("same", "modified", "new"):
            lines.append(f"| {STATUS_LABEL[key]} | {counts[key]} |")
    lines += ["", "## 逐目录", "", "| 目录 | 文件 | 同原版 | 已改 | 改名 | 新增 |", "|---|---:|---:|---:|---:|---:|"]
    for row in dir_table(result):
        lines.append(f"| `{row[0].strip()}` | {row[1]} | {row[2]} | {row[3]} | {row[4]} | {row[5]} |")
    same_rows = [rel for rel, info in sorted(result.items()) if info["status"] == "same"]
    lines += ["", f"## 仍与原版相同（{len(same_rows)}）", "",
              "这些文件没有进发布包的必要；要改的先用 `modkit mark` 标出来。", ""]
    for rel in same_rows[:200]:
        lines.append(f"- `{rel}`")
    if len(same_rows) > 200:
        lines.append(f"- …另有 {len(same_rows) - 200} 个，见 `.modkit/status.tsv`")
    lines += ["", "## 待改标记", ""]
    pending = sorted(pending_set())
    lines += [f"- `{p}`" for p in pending] or ["（空）"]
    open(os.path.join(cache_dir(conf), "STATUS.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")


# ---------------------------------------------------------------- 标记

def cmd_mark(conf: dict, args) -> int:
    rows = tslist(PENDING_PATH, 2)
    have = {r[0] for r in rows}
    added = 0
    for target in args.paths:
        rel = os.path.relpath(os.path.abspath(target), ROOT).replace(os.sep, "/")
        if rel in have:
            continue
        rows.append([rel, args.note or "待改"])
        have.add(rel)
        added += 1
    write_tslist(PENDING_PATH, "# path\tnote", rows)
    print(f"已标记 {added} 个待改文件，共 {len(rows)} 条：{rel_to(PENDING_PATH, ROOT)}")
    return 0


def cmd_unmark(conf: dict, args) -> int:
    rows = tslist(PENDING_PATH, 2)
    drop = {os.path.relpath(os.path.abspath(p), ROOT).replace(os.sep, "/") for p in args.paths}
    kept = [r for r in rows if r[0] not in drop]
    write_tslist(PENDING_PATH, "# path\tnote", kept)
    print(f"已取消 {len(rows) - len(kept)} 条，剩 {len(kept)} 条")
    return 0


# ---------------------------------------------------------------- 导出

def cmd_export(conf: dict, args) -> int:
    result = classify(conf, rename=True)
    dest = os.path.abspath(args.dest)
    include_same = args.include_same
    selected = []
    for rel, info in sorted(result.items()):
        status = info["status"]
        if status in ("modified", "new", "renamed") or (
                status.startswith("same") and (include_same or status == "same-allowed")):
            selected.append(rel)
    for extra in conf["export_include_files"]:
        if os.path.exists(os.path.join(ROOT, extra)) and extra not in selected:
            selected.append(extra)

    payload = sum(result[r]["bytes"] for r in selected if r in result)
    print(f"导出目标：{dest}")
    print(f"入选文件：{len(selected)}（mod 共 {len(result)}，跳过与原版相同的 "
          f"{sum(1 for i in result.values() if i['status'].startswith('same'))}）")
    print(f"预估体积：{payload / 1e6:.1f} MB")
    if args.dry_run:
        print("演练模式，不写盘。")
        for rel in selected[:20]:
            print(f"  + {rel}")
        if len(selected) > 20:
            print(f"  … 其余 {len(selected) - 20} 个")
        return 0

    if args.clean and os.path.isdir(dest):
        shutil.rmtree(dest)
    for rel in selected:
        src = os.path.join(ROOT, rel)
        dst = os.path.join(dest, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
    if conf.get("strip_descriptor_path"):
        desc = os.path.join(dest, "descriptor.mod")
        if os.path.exists(desc):
            kept = [ln for ln in open(desc, encoding="utf-8-sig").read().splitlines()
                    if not ln.strip().startswith("path=")]
            open(desc, "w", encoding="utf-8").write("\n".join(kept) + "\n")
    write_tslist(os.path.join(dest, "EXPORT-MANIFEST.tsv"), "path\tstatus\tbytes",
                 [[rel, result[rel]["status"], str(result[rel]["bytes"])]
                  for rel in selected if rel in result])
    print(f"完成：{len(selected)} 个文件 -> {dest}")
    return 0


# ---------------------------------------------------------------- 清理

def cmd_prune(conf: dict, args) -> int:
    result = classify(conf, rename=False)
    pending = pending_set()
    targets = [rel for rel, info in sorted(result.items())
               if info["status"] == "same" and rel not in pending]
    waste = sum(result[r]["bytes"] for r in targets)
    print(f"可清理：{len(targets)} 个与原版相同、且未标记待改的文件，{waste / 1e6:.1f} MB")
    print(f"受保护：{len(pending)} 个待改标记文件不会被清理")
    if args.list:
        for rel in targets:
            print(f"  - {rel}")
    if not args.apply:
        print("演练模式。确认后加 --apply（建议先 git commit 一次）")
        return 0
    for rel in targets:
        os.remove(os.path.join(ROOT, rel))
    print(f"已删除 {len(targets)} 个文件")
    return 0


# ---------------------------------------------------------------- 校验与钩子

def staged_paths() -> list[str]:
    out = subprocess.run(
        ["git", "-C", ROOT, "-c", "core.quotepath=false",
         "diff", "--cached", "--name-only", "--diff-filter=AM"],
        capture_output=True, text=True).stdout
    return [line for line in out.splitlines() if line]


def cmd_check(conf: dict, args) -> int:
    result = classify(conf, rename=False)
    pending = pending_set()
    allowed = allow_set()
    same_all = [rel for rel, info in sorted(result.items()) if info["status"] == "same"]
    n_pending = sum(1 for info in result.values() if info["status"] == "same-pending")
    n_allowed = sum(1 for info in result.values() if info["status"] == "same-allowed")

    if args.staged:
        scope = [rel for rel in staged_paths() if rel in result]
        offenders = [rel for rel in scope
                     if result[rel]["status"] == "same"
                     and rel not in pending and rel not in allowed]
        print(f"本次提交的文件 {len(scope)} 个；其中与原版相同且未标记的 {len(offenders)} 个")
        for rel in offenders:
            print(f"  ! {rel}")
        if offenders:
            print("处理：modkit mark <路径> 表示计划要改；或从本次提交里撤掉（它和原版一样，")
            print("      没有导出价值）；或加入 modkit/allow-same.tsv 说明必须随包发布的原因。")
            return 1
        print("校验通过")
        return 0

    print(f"全仓库未处理的同原版文件：{len(same_all)}")
    print(f"  已标记待改：{n_pending}")
    print(f"  已声明必发：{n_allowed}")
    if args.strict and same_all:
        print("严格模式下这算失败；先 prune 掉或用 mark 标出来。")
        return 1
    print("提示：提交前钩子只检查本次暂存的文件（modkit check --staged）")
    return 0


HOOK = """#!/usr/bin/env bash
# 由 modkit hook install 安装：提交前拦截"新增的与原版相同"文件
root="$(git rev-parse --show-toplevel)"
py="$(command -v python3 || command -v python)"
exec "$py" "$root/tools/modkit.py" check --staged
"""


def cmd_hook(conf: dict, args) -> int:
    hooks = os.path.join(ROOT, ".git", "hooks")
    path = os.path.join(hooks, "pre-commit")
    if args.action == "install":
        os.makedirs(hooks, exist_ok=True)
        if os.path.exists(path) and not args.force:
            print(f"已存在 {path}，加 --force 覆盖")
            return 1
        open(path, "w", encoding="utf-8").write(HOOK)
        os.chmod(path, 0o755)
        print(f"已安装 pre-commit：{rel_to(path, ROOT)}")
        return 0
    if os.path.exists(path):
        os.remove(path)
        print("已卸载 pre-commit")
    else:
        print("没有已安装的钩子")
    return 0


# ---------------------------------------------------------------- 入口

def main() -> int:
    conf = load_conf()
    parser = argparse.ArgumentParser(prog="modkit", description="1947-Victory-Day 差异开发工具")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("index", help="建立/刷新原版基线索引")
    p.add_argument("--refresh", action="store_true")
    p.set_defaults(func=cmd_index)

    p = sub.add_parser("status", help="标出每个文件相对原版的身份")
    p.add_argument("path", nargs="?")
    p.add_argument("--fast", action="store_true", help="跳过原版素材改名识别（更快）")
    p.add_argument("--md", action="store_true", help="另写 .modkit/STATUS.md")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("mark", help="标为待改（清理时保护）")
    p.add_argument("paths", nargs="+")
    p.add_argument("--note", default="")
    p.set_defaults(func=cmd_mark)

    p = sub.add_parser("unmark", help="取消待改")
    p.add_argument("paths", nargs="+")
    p.set_defaults(func=cmd_unmark)

    p = sub.add_parser("export", help="只导出差异文件")
    p.add_argument("dest")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--include-same", action="store_true")
    p.add_argument("--clean", action="store_true")
    p.set_defaults(func=cmd_export)

    p = sub.add_parser("prune", help="删除与原版相同且未标记待改的文件")
    p.add_argument("--apply", action="store_true")
    p.add_argument("--list", action="store_true")
    p.set_defaults(func=cmd_prune)

    p = sub.add_parser("check", help="校验新增的同原版文件")
    p.add_argument("--staged", action="store_true", help="只检查本次暂存的文件（钩子用）")
    p.add_argument("--strict", action="store_true", help="全仓库存在同原版文件即失败")
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("hook", help="安装/卸载 git pre-commit")
    p.add_argument("action", choices=["install", "remove"])
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_hook)

    args = parser.parse_args()
    return args.func(conf, args)


if __name__ == "__main__":
    sys.exit(main())
