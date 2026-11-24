#!/usr/bin/env python3
"""从 架构梳理-文件分类.tsv 生成 架构梳理.md 所需的全部片段（1.19.2 基线）。"""
import collections, csv, hashlib, json, os, subprocess

REPO = "/home/c6h4o2/dev/1947-Victory-Day"
VAN = "/mnt/windows_e/Hearts of Iron IV"
os.chdir(REPO)

mod_files = [f for f in subprocess.run(
    ["git", "-c", "core.quotepath=false", "ls-tree", "-r", "main", "--name-only"],
    capture_output=True, text=True).stdout.splitlines() if f]
rows = {r["path"]: r for r in csv.DictReader(open("架构梳理-文件分类.tsv", encoding="utf-8"), delimiter="\t")}
rows = {k: v for k, v in rows.items() if k in set(mod_files)}

def size(rel):
    try:
        return os.path.getsize(rel)
    except OSError:
        return 0

UP = ("KX", "TNO", "RT56", "EAW", "KXSUB")
def cls_group(c):
    if c == "VAN_SAME": return "same"
    if c == "VAN_EDIT": return "edit"
    if c == "VAN_RENAME": return "rename"
    if c == "NEW": return "new"
    if c.split("_")[0] in ("KX", "TNO", "RT56", "EAW", "KXSUB"): return "up"
    return "new"

# ---------------- 目录树 ----------------
kids = collections.defaultdict(set)
for f in mod_files:
    parts = f.split("/")
    for i in range(1, len(parts)):
        kids["/".join(parts[:i - 1]) or "."].add("/".join(parts[:i]))
count = collections.Counter()
for f in mod_files:
    parts = f.split("/")
    for i in range(1, len(parts)):
        count["/".join(parts[:i])] += 1

lines = [f"1947-Victory-Day/  [{len(mod_files)} files, {sum(size(f) for f in mod_files)/1e6:.0f} MB]"]
def emit(path, prefix):
    children = sorted(kids.get(path, []))
    for i, child in enumerate(children):
        last = i == len(children) - 1
        lines.append(f"{prefix}{'└── ' if last else '├── '}{child.split('/')[-1]}/  {count[child]}")
        emit(child, prefix + ("    " if last else "│   "))
emit(".", "")
open("/tmp/opencode/tree19.txt", "w", encoding="utf-8").write("\n".join(lines) + "\n")

# ---------------- 逐目录表 ----------------
van_files = []
for dp, dn, fn in os.walk(VAN):
    dn[:] = [d for d in dn if d not in (".git", "mod", "Paradox Interactive")]
    for f in fn:
        van_files.append(os.path.relpath(os.path.join(dp, f), VAN))
def van_count(path):
    p = path + "/"
    return sum(1 for f in van_files if f.startswith(p))

agg = collections.defaultdict(collections.Counter)
for f, r in rows.items():
    parts = f.split("/")
    g = cls_group(r["class"])
    if len(parts) == 1:
        agg["(根)"][g] += 1
        continue
    top = parts[0]
    agg[top]["__all__"] += 0
    agg[top][g] += 1
    if len(parts) > 2:
        agg["/".join(parts[:2])][g] += 1

def line(label, c, van, bold=False):
    total = sum(v for k, v in c.items() if not k.startswith("__"))
    t = f"**{total}**" if bold else str(total)
    return (f"| {label} | {t} | {c['same']} | {c['edit']} | {c['rename']} | "
            f"{c['up']} | {c['new']} | {van} |")

tables = ["| 目录 | 文件 | 原版同 | 原版改 | 原版改名 | 上游改 | 新增 | 原版同目录文件数 |",
          "|---|---:|---:|---:|---:|---:|---:|---:|"]
for top in ["common", "gfx", "history", "interface", "localisation", "map", "music", "events"]:
    if top not in agg:
        continue
    tables.append(line(f"`{top}/`", agg[top], van_count(top), bold=True))
    subs = sorted(k for k in agg if k.startswith(top + "/") and k.count("/") == 1)
    for sub in subs:
        tables.append(line(f"└ `{sub.split('/', 1)[1]}/`", agg[sub], van_count(sub)))
root = agg.get("(根)")
if root:
    tables.append(line("根目录散文件", root, 0))
open("/tmp/opencode/tables19.md", "w", encoding="utf-8").write("\n".join(tables) + "\n")

# ---------------- 上游明细 ----------------
up_detail = collections.Counter()
for r in rows.values():
    kind = r["class"].split("_")[0]
    if kind in ("KX", "TNO", "RT56", "EAW", "KXSUB"):
        up_detail[kind] += 1
# ---------------- 重复与占位 ----------------
dup = collections.defaultdict(list)
for f, r in rows.items():
    if r["dup_group"]:
        dup[r["dup_group"]].append(f)
waste = sum(size(g[0]) * (len(g) - 1) for g in dup.values())
same_bytes = sum(size(f) for f, r in rows.items() if r["class"] == "VAN_SAME")
zero = [f for f, r in rows.items() if size(f) == 0]
placeholder = 0
for g in dup.values():
    if any(rows[f]["class"] == "VAN_SAME" for f in g):
        placeholder += len([f for f in g if rows[f]["class"] != "VAN_SAME"])

red = [
    f"- 与原版逐字节相同：**{sum(1 for r in rows.values() if r['class']=='VAN_SAME')}** 个，**{same_bytes/1e6:.1f} MB**",
    f"- 仓库内重复：**{len(dup)}** 组、**{sum(len(g) for g in dup.values())}** 个文件，多余副本 **{waste/1e6:.1f} MB**；其中 {placeholder} 个是用原版文件复制改名的占位副本",
    f"- 零字节文件：**{len(zero)}** 个：{'、'.join('`'+z+'`' for z in zero)}",
]
open("/tmp/opencode/redundant19.md", "w", encoding="utf-8").write("\n".join(red) + "\n")

# ---------------- 改名样例 ----------------
def md5(p):
    h = hashlib.md5()
    with open(p, "rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()
rename_rows = [(f, r) for f, r in sorted(rows.items()) if r["class"] == "VAN_RENAME" and size(f) > 0]
sizes = {size(f) for f, _ in rename_rows}
cands = collections.defaultdict(list)
for dp, dn, fn in os.walk(VAN):
    dn[:] = [d for d in dn if d not in (".git", "mod", "Paradox Interactive")]
    for f in fn:
        p = os.path.join(dp, f)
        try: s = os.path.getsize(p)
        except OSError: continue
        if s and s in sizes:
            cands[s].append(os.path.relpath(p, VAN))
out = ["| 仓库文件 | 与之逐字节相同的原版文件 |", "|---|---|"]
shown = 0
for f, r in rename_rows:
    if shown >= 10: break
    d = md5(f)
    for v in cands.get(size(f), []):
        if md5(os.path.join(VAN, v)) == d:
            out.append(f"| `{f}` | `{v}` |"); shown += 1; break
open("/tmp/opencode/rename19.md", "w", encoding="utf-8").write("\n".join(out) + "\n")

stats = {
    "files": len(mod_files),
    "bytes": sum(size(f) for f in mod_files),
    "classes": dict(collections.Counter(r["class"] for r in rows.values())),
    "bytes_by_class": {k: sum(size(f) for f, r in rows.items() if r["class"] == k)
                       for k in {r["class"] for r in rows.values()}},
    "upstream": dict(up_detail),
    "dups": {"groups": len(dup), "files": sum(len(g) for g in dup.values()),
             "waste_bytes": waste, "placeholder": placeholder},
    "zero": zero,
    "same_bytes": same_bytes,
    "van_files": len(van_files),
    "dirs": len({f.rsplit("/", 1)[0] for f in mod_files if "/" in f}),
}
json.dump(stats, open("/tmp/opencode/arch19.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps(stats, ensure_ascii=False, indent=1))
