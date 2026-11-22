# 钢铁雄心 IV mod 开发手册

以本机原版 **1.17.4** 的实际文件为准整理，目标是：**你（或 AI）只要按模板声明，就不需要猜**。
所有字段表都由 `tools/extract-schema.py` 从原版 362044 个文件里重新抽取，可随游戏版本重跑。

---

## 1 五分钟模型

HOI4 的 mod 不是编程，是**往四个数据库里填记录**：

| 层 | 是什么 | 写在哪 |
|---|---|---|
| 数据 | 国家、州、角色、国策、决议、理念、事件……每条记录一个块，块名/`id` 就是主键 | `common/`、`history/`、`events/`、`map/` |
| 逻辑 | 效果（effect，改变世界）与触发器（trigger，判断条件） | 嵌在上述记录里，或抽成 `common/scripted_effects` / `scripted_triggers` |
| 表现 | 图片、sprite 定义、GUI、音乐 | `gfx/`、`interface/`、`music/` |
| 文本 | 本地化键 → 字符串 | `localisation/<语言>/*.yml` |

游戏启动时把这些 `.txt` 全部解析成对象，然后：

1. **效果**在一处执行（开局按 `history/countries` 跑一遍，之后由国策/决议/事件触发）；
2. **触发器**在一处求值（`available` / `visible` / `trigger` / `limit`）；
3. 界面只认**本地化键**与**sprite 名**，缺一个就显示裸键或空白。

> 你写的每一行最终只做三件事之一：**声明一条记录**、**在一个作用域里执行效果**、**在一个作用域里判断条件**。

### 作用域（scope）

效果与触发器都有作用域，写错作用域会静默失败（控制台/error.log 里才有提示）。

| 作用域 | 典型进入方式 |
|---|---|
| `country` | 事件、国策、决议的默认作用域；`TAG = { ... }`、`owner = { ... }` |
| `state` | `every_state` / `random_state` / `state = { ... }` |
| `character` | `every_character` / `recruit_character` 之后 |
| `strategic_region` | `every_strategic_region` |
| `faction` / `combatant` / `operation` / `special_project` | 各自的效果段 |

作用域链用 `ROOT`（当前记录所属国家）、`FROM`（上一跳）、`PREV`、`THIS` 表示。这三四个词是写事件和决议时 90% 的坑。

---

## 2 加载与覆盖（决定你把文件放哪、叫什么）

| 机制 | 规则 | 后果 |
|---|---|---|
| 同相对路径 | 后加载者整文件覆盖先加载者；mod 在原版之后加载 | 想改原版某文件就**放同路径同名文件**，整份替换，不是逐行合并 |
| 数据库同 id | 不同路径、同 `id`/块名的记录都加载，后加载者覆盖 | 想改一条记录，可以新开文件重写同 id；但文件名顺序不可控时不要依赖 |
| `replace_path` | 在 `descriptor.mod` 里声明后，**原版该目录不再加载** | 目录里必须自带完整内容，否则整块功能消失（本仓库踩过：events、on_actions） |
| `dependencies` | 声明依赖的 mod 名，启动器保证加载顺序 | 子 mod 必须写，否则上游 id 可能找不到 |
| `supported_version` | 只影响启动器"版本不匹配"提示 | 不改变加载行为 |
| 本地化 | `localisation/<语言>/任意文件_l_<语言>.yml`，UTF-8 **带 BOM** | 文件名随便起，语言由后缀决定；同键后加载者覆盖 |

三条最容易被忽略的：

1. **改名 ≠ 覆盖。** `history/countries/GER - Germany.txt` 改名成 `GER.txt` 后，原版那份仍然加载，你会得到两个同名记录。
2. **`replace_path` 是"删掉原版"，不是"优先用我的"。** 只想覆盖就用同路径文件。
3. **`.txt` 里出现语法错误，整个文件被丢弃**，游戏照常启动，只在 `Documents/Paradox Interactive/Hearts of Iron IV/logs/error.log` 里留一行。

---

## 3 接口分层

```
descriptor.mod                  mod 身份：名字、版本、replace_path、依赖
├─ common/                      静态数据库（国家、州以外的“定义”）
│   ├─ country_tags/            标签 → 国家定义文件
│   ├─ countries/               国家颜色、图形文化
│   ├─ characters/              角色（领袖、顾问、将领）
│   ├─ national_focus/          国策树
│   ├─ decisions/ + categories/ 决议与决议类别
│   ├─ ideas/                   理念/民族精神
│   ├─ ideologies/              意识形态与流派
│   ├─ on_actions/              引擎钩子
│   ├─ scripted_effects/        可复用效果
│   ├─ scripted_triggers/       可复用条件
│   ├─ scripted_localisation/   动态文本
│   ├─ bookmarks/               开局书签
│   ├─ factions/                阵营规则与升级
│   ├─ defines/                 全局常量（数值平衡）
│   └─ 其余 40 余个系统目录    AI、科技、装备、特种项目、MIO、学说……
├─ history/                     开局状态
│   ├─ countries/               每个国家的开局（首都、科技、政治、军队）
│   ├─ states/                  每个州的归属、建筑、胜利点
│   └─ units/                   师编制与初始部队
├─ events/                      事件（需要 add_namespace）
├─ map/                         省份定义、战略区、地形、铁路
├─ interface/                   sprite 定义（.gfx）与界面（.gui）
├─ gfx/                         实际图片（旗帜 tga、肖像 dds、图标）
├─ localisation/                文本
├─ music/ sound/                音频
└─ tools/ modkit/ docs/         本仓库的开发基础设施（游戏不读）
```

完整目录清单（原版每个目录多少个文件、什么扩展名）见 `02-interfaces.md` 附录；
每个对象类型的字段表见 `03-schemas.md`。

---

## 4 文档地图

| 文件 | 内容 |
|---|---|
| `01-grammar.md` | PDX 脚本语法、值类型、作用域、控制流、编码与命名规则 |
| `02-interfaces.md` | 引擎暴露的全部接口：路径、合并方式、根键、用途 |
| `03-schemas.md` | 18 类核心对象的字段表（来自原版统计）与最小示例 |
| `04-recipes.md` | 细粒度配方：加一个国家/州/领袖/国策/决议/事件……各要动哪些文件 |
| `05-validation.md` | 排错、静态校验、本仓库踩过的真实坑 |
| `api-index.md` | 效果 590、触发器 627、修正 1113 的名称索引（按作用域） |
| `schema.json` | 机器可读的接口与对象定义（给 AI 直接消费） |
| `templates/` | 可直接复制的模板文件 |
| `data/` | 从原版重新抽取的目录清单、字段使用率、枚举（`tools/extract-schema.py` 生成） |

**游戏自带、比任何教程都权威的三份文档**（随游戏安装，勿复制进仓库）：

```
<游戏目录>/documentation/effects_documentation.md    效果 590 个，带参数与示例
<游戏目录>/documentation/triggers_documentation.md   触发器 627 个
<游戏目录>/documentation/modifiers_documentation.md  修正 1113 个
```

写效果/条件时先查这三份，再查 `api-index.md` 定位到作用域。

---

## 5 最小可玩 mod：新增一个国家

六个文件，缺一个就有一处失效：

```
descriptor.mod
common/country_tags/zzz_test.txt          ZZZ = "countries/Testland.txt"
common/countries/Testland.txt             graphical_culture + color
history/countries/ZZZ - Testland.txt      capital / 科技 / 政治
localisation/simp_chinese/zzz_test_l_simp_chinese.yml   ZZZ / ZZZ_DEF / ZZZ_ADJ
gfx/flags/ZZZ.tga                         82×52 32 位 RLE TGA
```

模板见 `templates/`，完整步骤见 `04-recipes.md` 配方 2。

---

## 6 用 AI 声明式生成的三条硬规则

1. **先说对象，再说文件。** 每次让 AI 生成前，先指明这是 `03-schemas.md` 里的哪一类对象、属于哪个作用域；产出必须落在该类对象的固定路径模式上。
2. **一个对象一个块，块名 = 主键。** 主键必须是全局唯一的 ASCII 标识（`TAG_xxx` 或 `ns.N`），生成后立刻在 `schema.json` 的 `id_rule` 上校验。
3. **引用必须同时生成。** 国策引用的事件、事件引用的本地化键、角色引用的 sprite、州引用的省份，都要在同一次生成里给出；否则游戏不报错但内容静默失效（见 `05-validation.md` 的六条引用链）。

---

## 7 校验

```bash
# 原版差异（哪些文件还没动、哪些改了）
python3 tools/modkit.py status --md

# 结构与引用（括号、标签、省份、sprite、本地化）
python3 assessment/verify.py --vanilla "<游戏目录>"
```

静态校验只能保证"不会静默失效"，不能保证平衡性。改完必须进游戏跑一次 1936/1947 开局并检查 `error.log`。
