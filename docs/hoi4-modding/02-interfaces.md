# 02 接口清单

“接口”= 引擎会去读的路径。文件放错目录就等于没写。
合并方式三选一：

- **叠加**：只新增记录，不与原版冲突；
- **同路径覆盖**：放同相对路径的文件，整文件替换原版；
- **整目录替换**：只有 `replace_path` 能做到，会**删掉原版该目录**。

主键来源：`块名` / `块内 id` / `文件名` 三种，写错会导致"记录存在但游戏不认"。

---

## 1 元数据

| 接口 | 路径 | 合并 | 内容 |
|---|---|---|---|
| mod 描述 | `descriptor.mod` | — | `name` `version` `supported_version` `tags` `picture` `path` `remote_file_id` `dependencies` `replace_path` |

`replace_path` 只用于"我要把原版这个目录整个换掉"，例如 `replace_path="events"` 会让原版 121 个事件文件全部不加载。只想改一两个文件时**不要用**。

---

## 2 国家、地图、州

| 接口 | 路径 | 合并 | 主键 | 作用 |
|---|---|---|---|---|
| 国家标签 | `common/country_tags/*.txt` | 叠加 | 标签 | `TAG = "countries/<文件>.txt"`，没有这一行国家不存在 |
| 国家定义 | `common/countries/<Name>.txt` | 同路径覆盖 | 文件名 | 颜色 `color = { R G B }`、`graphical_culture`、`graphical_culture_2d` |
| 国家开局 | `history/countries/<TAG> - <Name>.txt` | 同路径覆盖 | 文件名里的 TAG | 首都、科技、政治、理念、军队、招募角色 |
| 州 | `history/states/<id>-<Name>.txt` | 同路径覆盖 | 块内 `id` | 省份归属、州类别、人力、资源、建筑、胜利点 |
| 省份定义 | `map/definition.csv` | 同路径覆盖 | 第 1 列 | 省份 → RGB / 陆海类型 / 地形 / 大陆 |
| 地图位图 | `map/provinces.bmp` | 同路径覆盖 | — | 每像素 RGB 对应 definition.csv 的省份 |
| 战略区 | `map/strategicregions/<id>-<Name>.txt` | 同路径覆盖 | 块内 `id` | 省份分组、天气 |
| 地形 | `map/terrain/*.txt` + `gfx/` 图集 | 同路径覆盖 | — | 地形类型与移动/战斗修正 |
| 地图建筑 | `map/buildings.txt` | 同路径覆盖 | — | 胜利点、补给点、港口等地图标记 |
| 铁路/补给 | `map/railways.txt`、`map/supplyareas/` | 同路径覆盖 | — | 铁路网、补给区 |
| 阵营 | `common/factions/` | 叠加/覆盖 | 块名 | 阵营模板、规则、升级、目标 |
| 书签 | `common/bookmarks/*.txt` | 同路径覆盖 | 块名 | 开局选择界面的剧本与可选国家 |

---

## 3 角色（领袖、顾问、将领）

| 接口 | 路径 | 合并 | 主键 | 作用 |
|---|---|---|---|---|
| 角色 | `common/characters/<TAG>.txt` | 同路径覆盖 | 块名 | 姓名、头像、领袖/顾问/将领角色、特质 |
| 招募 | `history/countries/*.txt` 里的 `recruit_character = <id>` | 覆盖 | — | 开局把角色放进国家 |
| 领袖特质 | `common/country_leader/*.txt` | 叠加 | 特质名 | 国家领袖可用特质 |
| 将领特质 | `common/unit_leader/*.txt` | 叠加 | 特质名 | 陆军/海军将领技能与特质 |
| 科学家 | `common/scientist_traits/` | 叠加 | 特质名 | 特种项目科学家 |

---

## 4 国策、决议、理念

| 接口 | 路径 | 合并 | 主键 | 作用 |
|---|---|---|---|---|
| 国策树 | `common/national_focus/*.txt` | 叠加 | `focus_tree.id` | 一棵树绑定一个国家（或共享） |
| 国策 | 同上，`focus = { ... }` | 叠加 | `focus.id` | 节点、坐标、前置、奖励 |
| 决议类别 | `common/decisions/categories/*.txt` | 叠加 | 块名 | 决议面板上的分类 |
| 决议 | `common/decisions/*.txt` | 叠加 | 块名（在类别块内） | 条件、成本、效果、冷却 |
| 理念 | `common/ideas/*.txt` | 叠加 | 块名（在 `ideas/<category>/` 内） | 民族精神、国家特质、法案 |
| 理念标签 | `common/idea_tags/` | 叠加 | 块名 | 理念分类标签 |
| 意识形态 | `common/ideologies/*.txt` | 同路径覆盖 | 块名 | 意识形态与流派（影响政党、选举、支持率） |
| 动态修正 | `common/dynamic_modifiers/*.txt` | 叠加 | 块名 | 可挂到国家/州的动态 modifier |

---

## 5 事件与脚本

| 接口 | 路径 | 合并 | 主键 | 作用 |
|---|---|---|---|---|
| 事件 | `events/*.txt` | 叠加 | `id = ns.N`，需 `add_namespace` | 国家/新闻/将领事件 |
| 引擎钩子 | `common/on_actions/*.txt` | 叠加 | 钩子名（`on_startup` 等 115 个） | 在引擎事件点执行效果 |
| 脚本化效果 | `common/scripted_effects/*.txt` | 叠加 | 效果名 | 可复用效果宏，可带参数 |
| 脚本化触发器 | `common/scripted_triggers/*.txt` | 叠加 | 触发器名 | 可复用条件宏 |
| 脚本化本地化 | `common/scripted_localisation/*.txt` | 叠加 | 键名 | 运行时决定文本 |
| 脚本化 GUI | `common/scripted_guis/*.txt` | 叠加 | GUI 名 | 界面按钮绑定效果/触发器 |
| 脚本化外交 | `common/scripted_diplomatic_actions/` | 叠加 | 动作名 | 自定义外交动作 |
| 全局常量 | `common/defines/*.lua` | 同路径覆盖 | Lua 赋值 | 数值平衡（研究速度、战斗修正……） |
| 静态修正 | `common/modifiers/*.txt`、`common/modifier_definitions/` | 叠加 | 修正名 | 事件/决议可用的修正 |

---

## 6 单位、装备、科技、AI

| 接口 | 路径 | 合并 | 作用 |
|---|---|---|---|
| 单位 | `common/units/*.txt` | 叠加 | 师、旅、支援连定义 |
| 装备 | `common/units/equipment/*.txt` | 叠加 | 装备原型、模块 |
| 师名 | `common/units/names_divisions/*.txt` | 叠加 | 师命名池 |
| 舰名 | `common/units/names_ships/*.txt` | 叠加 | 舰船命名池 |
| 科技 | `common/technologies/*.txt` | 叠加 | 科技树节点 |
| 科技共享 | `common/technology_sharing/*.txt` | 叠加 | 科技共享组 |
| 学说 | `common/doctrines/` | 叠加 | 大战略/子学说 |
| 军工组织 | `common/military_industrial_organization/` | 叠加 | MIO 组织、政策 |
| 特种项目 | `common/special_projects/` | 叠加 | 项目、原型奖励 |
| 行动 | `common/operations/`、`operation_phases/`、`operation_tokens/` | 叠加 | 间谍行动 |
| 突袭 | `common/raids/`、`raids/categories/` | 叠加 | 突袭 |
| 和会 | `common/peace_conference/` | 叠加 | 和会 AI、成本修正 |
| AI | `common/ai_strategy/`、`ai_strategy_plans/`、`ai_focuses/`、`ai_templates/`、`ai_equipment/`、`ai_navy/` | 叠加 | AI 行为 |
| 抵抗/占领 | `common/resistance_activity/`、`resistance_compliance_modifiers/`、`occupation_laws/` | 叠加 | 抵抗与占领 |
| 平衡 | `common/bop/` | 叠加 | 权力平衡（Balance of Power） |
| 自治 | `common/autonomous_states/` | 叠加 | 自治领等级 |
| 难度 | `common/difficulty_settings/` | 同路径覆盖 | 难度修正 |
| 游戏规则 | `common/game_rules/` | 同路径覆盖 | 开局规则 |

---

## 7 界面与美术

| 接口 | 路径 | 合并 | 主键 | 说明 |
|---|---|---|---|---|
| sprite 定义 | `interface/*.gfx` | 叠加 | `spriteType.name` | 把 `GFX_xxx` 绑到图片路径 |
| 界面布局 | `interface/*.gui` | 叠加/同路径覆盖 | `containerWindowType.name` | 界面结构，改原版界面要同路径 |
| 界面逻辑 | `interface/*.txt` | 同路径覆盖 | — | 少量界面参数（如 `countryview.txt`） |
| 旗帜 | `gfx/flags/*.tga` | 同路径覆盖 | 文件名 | `TAG.tga` 与 `TAG_<意识形态>.tga`，82×52 32 位 |
| 领袖肖像 | `gfx/leaders/<TAG>/*.dds` | 同路径覆盖 | 文件名 | 由 sprite 引用 |
| 图标 | `gfx/interface/**/*.dds` | 同路径覆盖 | 文件名 | 国策/理念/决议/装备图标 |
| 事件图 | `gfx/event_pictures/*.dds` | 同路径覆盖 | 文件名 | 事件配图 |
| 字体图集 | `gfx/fonts/*.dds` | 同路径覆盖 | 文件名 | 中文需要额外字体图集 |
| 模型 | `gfx/models/` | 同路径覆盖 | `.mesh` + `.gfx` | 3D 模型 |

---

## 8 音频

| 接口 | 路径 | 合并 | 说明 |
|---|---|---|---|
| 音乐 | `music/*.asset` | 叠加 | `music = { name file volume }`，文件放同目录 |
| 音效 | `sound/*.asset` | 叠加 | 音效组与文件名 |

---

## 9 本地化

| 接口 | 路径 | 说明 |
|---|---|---|
| 文本 | `localisation/<语言>/*_l_<语言>.yml` | UTF-8 **带 BOM**；首行 `l_<语言>:`；每行 ` 键:0 "文本"` |
| 语言清单 | `localisation/languages.yml` | 语言代码与字体 |
| 动态文本 | `common/scripted_localisation/` | 运行时按条件选择文本 |
| 文本内插入 | `[This.GetName]`、`$VAR$`、`£icon`、`§Y...§!` | 见游戏自带 `loc_objects_documentation.md`、`loc_formatter_documentation.md` |

---

## 10 附录：原版目录规模（1.19.2）

用来判断"这个接口值不值得碰"：

| 目录 | 文件数 | 说明 |
|---|---:|---|
| `common/characters/` | 233 | 每个国家一个文件 |
| `history/countries/` | 364 | 每个国家一个文件 |
| `history/states/` | 1081 | 每个州一个文件 |
| `history/units/` | 609 | 每个国家每个剧本一个 OOB |
| `common/national_focus/` | 81 | 一个国家或多国共享一文件 |
| `common/decisions/` | 89 + 57 类别 | 决议与类别分开 |
| `common/ideas/` | 213 | 按国家/系统分文件 |
| `common/on_actions/` | 18 | 115 个钩子 |
| `events/` | 128 | 事件与命名空间 |
| `common/units/` | 45 + 52 装备 + 100 师名 | 单位与装备 |
| `common/technologies/` | 13 | 科技树 |
| `common/ai_strategy_plans/` | 128 | AI 剧本 |
| `common/military_industrial_organization/` | 56 组织 + 5 政策 | MIO |
| `interface/` | 620 | `.gfx` 145、`.gui` 130 等 |
| `localisation/english/` | 206 | 每种语言 200 余个文件 |
| `map/strategicregions/` | 304 | 战略区 |

其余 `common/` 子目录（`abilities` `aces` `bop` `collections` `continuous_focus` `country_leader` `country_tag_aliases` `dynamic_modifiers` `equipment_groups` `focus_inlay_windows` `frontend` `generation` `idea_tags` `intelligence_agencies` `map_modes` `medals` `names` `operation_tokens` `opinion_modifiers` `profile_backgrounds` `profile_pictures` `resources` `ribbons` `scientist_traits` `script_constants` `scorers` `state_category` `strategic_locations` `terrain` `timed_activities` `unit_medals` `unit_tags` `wargoals`）都是可选系统，没写就沿用原版；需要时按 `03-schemas.md` 的同类对象结构仿写。
