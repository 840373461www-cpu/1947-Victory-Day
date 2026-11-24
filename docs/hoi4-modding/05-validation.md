# 05 排错与校验

## 1 唯一可靠的错误来源：error.log

```
Windows: Documents/Paradox Interactive/Hearts of Iron IV/logs/error.log
Linux:   ~/.local/share/Paradox Interactive/Hearts of Iron IV/logs/error.log
```

启动参数加 `-debug` 会写更多内容。每次改完 mod：进游戏 → 开一局 → 退出 → 从头读 error.log。
**游戏不会因为 mod 写错而崩溃或拒绝启动，它只是悄悄丢文件、丢记录、丢图标。**

常见文案与含义：

| 日志片段 | 含义 | 修法 |
|---|---|---|
| `Unexpected token: }` / `Error: unexpected end of file` | 括号不配平，整个文件被丢 | 数 `{` `}` |
| `Unknown trigger/effect: xxx` | 拼写或版本不支持 | 查 `documentation/effects_documentation.md` |
| `Unknown country tag: CPS` | 标签没注册 | 补 `common/country_tags` |
| `Country CPS has no color` | 缺国家定义 | 补 `common/countries/CPS.txt` |
| `Province 12345 not found` | 省份不在 definition.csv | 改 id 或补省份 |
| `Invalid localisation key` / 界面显示裸键 | 缺本地化 | 补键，注意 BOM |
| `sprite GFX_xxx not found` | sprite 未定义或路径错 | 补 `.gfx` 定义 |
| `Event xxx not found` | 事件 id 写错或 namespace 未声明 | 查 id 与 `add_namespace` |
| `State 1068 has no owner` | 拥有者标签无效 | 补标签或改 owner |

## 2 六条引用链（静态校验的重点）

生成任何内容后，把这六条链一次性走完；断一条就是"能启动但没效果"。

| 链 | 起点 | 终点 | 断了的症状 |
|---|---|---|---|
| 1 标签 | `common/country_tags` | `common/countries/*.txt` | 国家不存在 / 州无主 |
| 2 国家 | `history/countries/*.txt` | 州 id、科技名、理念名、角色 id | 开局空白、科技缺失 |
| 3 角色 | `characters` 里的 `GFX_portrait_*` | `interface/*.gfx` → `.dds` 文件 | 头像空白 |
| 4 国策 | `focus.id`、`icon`、`prerequisite` | 本地化键、sprite、同树 id | 国策树报错或节点消失 |
| 5 事件 | `id = ns.N` | 同文件 `add_namespace`、本地化键 | 事件触发无效 |
| 6 州/地图 | `history/states` 的 `provinces` | `map/definition.csv`、`map/strategicregions` | 省份错位、州无战略区 |

## 3 本仓库已经踩过的坑（真实案例）

| 案例 | 症状 | 根因 |
|---|---|---|
| `CPS`（占巴塞） | 州 1068 无拥有者、角色与旗帜无主 | 有 `history/countries`、`common/characters`、`colors.txt`、`gfx`，但漏了 `common/country_tags` 一行 |
| `TSR_lingguang_incident_joint_branch.txt` | 整份联合国策不生效 | 101 个 `{`、102 个 `}`，末尾多一个 |
| `336-Singapore` / `726-Samoa` | 19 个省份被两个州同时声明 | 新增马来亚州时没同步覆盖原版州文件 |
| `replace_path="events"` | 1222 个事件引用里 1205 个落空 | 替换了整个目录，但只带了 1 个事件文件 |
| `replace_path="common/on_actions"` | 原版 115 个钩子只剩 2 个 | 同上 |
| 英文缺失 | 英文客户端显示裸键 | 中文 16236 键、英文 2345 键 |
| 80 个军阀标签 | 国家历史文件全部不可达 | 合并上游 mod 时丢了 `country_tags` |

## 4 静态校验工具

### modkit：相对原版的身份

```bash
python3 tools/modkit.py status                 # 同原版 / 已改 / 改名 / 新增
python3 tools/modkit.py status <文件>           # 单文件
python3 tools/modkit.py mark <文件> --note "计划改"   # 待改，不被清理
python3 tools/modkit.py export dist/1947 --dry-run   # 只导出差异
python3 tools/modkit.py check --staged         # 提交拦截（pre-commit）
```

### verify.py：结构与引用

```bash
python3 assessment/verify.py --vanilla "<游戏目录>"
```

检查：括号配平、标签注册、事件引用是否有定义、肖像 sprite 是否存在、州与省份是否一致、本地化覆盖、重复归属省份。
它不检查：效果/触发器是否存在于当前版本（那要查 `documentation/`）、数值平衡、AI 行为。

### 原版基线

```bash
python3 tools/extract-schema.py     # 重新生成接口清单与字段统计（docs/hoi4-modding/data/）
```

## 5 进游戏前的检查顺序

1. `modkit status` 确认改动都在预期文件里；
2. `verify.py` 过一遍；
3. 启动游戏，只开本 mod + 必要前置；
4. 开一局，等 30 秒，退出；
5. 从 `error.log` 头部往下读，只处理**本次新增**的错误；
6. 检查：国家列表、旗帜、国策树、决议面板、事件触发、州归属。
