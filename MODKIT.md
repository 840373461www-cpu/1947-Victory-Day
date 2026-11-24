# MODKIT — 差异开发基础设施

这套工具解决的问题只有一个：**仓库里现在混着"原封不动的原版文件"和"真正改过的文件"，两者在 git 里长得一样。**
modkit 把"与原版相同"变成一个可查询、可标记、可拦截的状态：

- 开发目录还是完整的 mod 目录，随时能进游戏试，不用改工作方式；
- 导出/发布只复制差异文件，和原版相同的一律不带；
- 计划要改、但现在还和原版相同的文件，用 `mark` 标住，永远不会被当成垃圾清掉；
- 提交时如果混进一个"和原版一样"的文件，钩子直接拦下来。

## 1 三种身份

modkit 只与原版比（默认取 `modkit.conf.json` 里的 `vanilla` 路径）：

| 身份 | 含义 | 要进发布包吗 |
|---|---|---|
| `same` 同原版 | 同路径、内容逐字节相同 | 不要 |
| `modified` 已改 | 同路径、内容不同 | 要 |
| `renamed` 原版素材改名 | 原版没有这个路径，但内容等于原版另一个文件 | 要（美术换了名字复用） |
| `new` 新增 | 原版既没有路径也没有内容 | 要 |

`same` 再分两种受保护状态：

| 状态 | 来源 | 效果 |
|---|---|---|
| `same-pending` 同原版·待改 | `modkit mark <路径>` | `prune` 永远不碰，`check` 不拦 |
| `same-allowed` 同原版·必发 | 手工写进 `modkit/allow-same.tsv` | 会进发布包（例如目录被 `replace_path` 整体替换时） |

> 与 `架构梳理.md` 的口径差异：那份文档认六个上游（原版/KR/临界坍塌/Xin Order…），
> modkit 只认原版。差额就是"来自其他 mod 的文件"，它们在这里一律算 `modified` 或 `new`，
> 不影响"要不要导出"的判断。

## 2 第一次使用

```bash
cd ~/dev/1947-Victory-Day        # 或 Windows 上的对应目录
python3 tools/modkit.py index    # 建立原版基线索引，约 18 秒，写 .modkit/
python3 tools/modkit.py status   # 标出每个文件相对原版的身份
```

`status` 输出示例（当前仓库）：

```
mod 文件         11693
与原版相同       6353
已改原版文件     1624
原版素材改名     778
新增（原版没有） 2938
需要进发布包     5340
```

明细落在 `.modkit/status.tsv`（`path / status / bytes / vanilla`），
`.modkit/` 已在 `.gitignore` 里，不进仓库。

单文件查询：

```bash
python3 tools/modkit.py status history/states/10-Poland.txt
```

## 3 把"要改但还没改"的文件标出来

这是整套流程的关键一步。**不要删它们**——删了以后你就不知道还有哪些原版文件被计划改动。

```bash
python3 tools/modkit.py mark history/states/446-Iceland.txt --note "S4 重写州界"
python3 tools/modkit.py mark common/national_focus/china_warlord_sea.txt
python3 tools/modkit.py unmark history/states/446-Iceland.txt
```

标记写在 `modkit/pending.tsv`（`path	note`，可手工编辑、可进 git）。
被标记的文件在 `status` 里显示为「同原版·待改」，`prune` 会跳过它，`check` 不会拦它。

> 为什么不用在文件里加注释来标记？因为加一个字节内容就变了，文件立刻不再是"与原版相同"，
> 整套判定就失效了。所以标记必须放在旁路清单里。

## 4 导出发布包（和原版一样就不导出）

```bash
python3 tools/modkit.py export dist/1947 --dry-run   # 先看选了哪些、多大
python3 tools/modkit.py export dist/1947 --clean     # 实际导出
```

- 只复制 `modified` / `renamed` / `new`，加 `descriptor.mod`、`thumbnail.png`；
- 默认删掉 `descriptor.mod` 里写死的 `path=`（作者机器上的 `E:/DEEP SEEK/...`）；
- 附带 `EXPORT-MANIFEST.tsv`，记录每个入选文件的身份与大小；
- `--include-same` 可以把同原版文件也带上（一般不需要）。

当前仓库实测（1.19.2 基线）：11693 个 mod 文件 → 导出 5340 个 / 273 MB（跳过 6353 个同原版文件，省 44.8 MB）。

## 5 清理（可选，先演练）

```bash
python3 tools/modkit.py prune            # 只统计，不动文件
python3 tools/modkit.py prune --list     # 列出会被删的
python3 tools/modkit.py prune --apply    # 真删；建议先 commit
```

只删 `same` 且不在 `pending.tsv` 里的文件。**`pending.tsv` 里的文件一个都不会动。**

清理完记得重跑 `status`，把已经删掉的路径从 `pending.tsv` 里去掉（`unmark` 会容忍不存在的路径）。

## 6 提交拦截

```bash
python3 tools/modkit.py hook install     # 装 .git/hooks/pre-commit
python3 tools/modkit.py check --staged   # 钩子实际执行的命令
```

钩子只检查**本次暂存**的文件：如果某个暂存文件与原版逐字节相同、且没被 `mark`、也不在
`allow-same.tsv` 里，提交失败并打印路径。这样"顺手把原版文件也提交了"这类事不会再发生，
而历史遗留的 6353 个同原版文件不会阻塞任何提交。

全仓库体检（不拦截，只报告）：

```bash
python3 tools/modkit.py check            # 报告同原版文件总数与标记情况
python3 tools/modkit.py check --strict   # 有未处理的同原版文件就返回 1（CI 用）
```

## 7 两个必须知道的场景

**`replace_path` 与"必发"文件。** 现在 `descriptor.mod` 里有 `replace_path="gfx/flags"`，
游戏会只加载模组自己的旗帜目录，所以那 6353 个同原版文件（其中 6032 张国旗）里有一部分是"不复制就丢旗"。
两条路：

1. 去掉 `replace_path="gfx/flags"`，然后 `prune --apply`，旗帜直接省 41 MB（推荐）；
2. 保留 `replace_path`，把真正必需的写进 `modkit/allow-same.tsv`，导出时带上。

**游戏升级。** 原版内容一变，判定就会变：

```bash
python3 tools/modkit.py index --refresh   # 重建基线并清空 md5 缓存
python3 tools/modkit.py status            # 原来"已改"的文件可能变回"同原版"
```

反过来的情况也要注意：你改过的文件如果和升级后的原版恰好一致，`status` 会显示 `same`，
`check --strict` 会提示，这是正常信号——说明这一处可以不再维护。

## 8 配置

`modkit.conf.json`（进仓库，跟着项目走）：

| 键 | 作用 |
|---|---|
| `vanilla` | 原版游戏目录；当前为 `/mnt/windows_e/Hearts of Iron IV`（1.19.2），也可用环境变量 `HOI4_VANILLA` 覆盖 |
| `cache_dir` | 缓存目录，默认 `.modkit` |
| `export_exclude_dirs` | 不进 status、也不进导出包的目录（工具、文档、评估产物） |
| `export_exclude_files` | 同上，按文件 |
| `export_include_files` | 无条件复制的文件（`descriptor.mod`、`thumbnail.png`） |
| `strip_descriptor_path` | 导出时是否删掉 `descriptor.mod` 的 `path=` |

## 9 命令与退出码

| 命令 | 作用 | 退出码 |
|---|---|---|
| `index [--refresh]` | 建立/刷新原版基线 | 0 / 2（原版目录无效） |
| `status [路径] [--fast] [--md]` | 标出身份 | 0 / 1（路径不在 mod 范围） |
| `mark <路径…> [--note]` | 标记待改 | 0 |
| `unmark <路径…>` | 取消标记 | 0 |
| `export <目标> [--dry-run] [--clean] [--include-same]` | 差异导出 | 0 |
| `prune [--apply] [--list]` | 清理同原版文件 | 0 |
| `check [--staged] [--strict]` | 校验 | 1 = 有未处理的同原版文件 |
| `hook install\|remove [--force]` | 安装/卸载 pre-commit | 0 / 1 |

`status --fast` 跳过"原版素材改名"识别（约 0.7 秒）；完整模式首次约 14 秒，之后约 1.6 秒。

## 10 不做的事

- 不修改任何 mod 文件内容（只读、只复制、只删除 `same` 文件）；
- 不自动提交、不自动推送；
- 不把 `pending.tsv` 里的文件当垃圾；
- 不替你判断"这个文件该不该改"——只负责把它现在的身份摆出来。
