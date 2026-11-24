# 03 对象字段表

每节格式：**路径 → 包装/主键 → 必填 → 可选（右侧数字是原版文件中的使用率，反映惯例而非强制）→ 最小示例**。
数据来自 `tools/extract-schema.py` 对原版 1.19.2 的统计，可直接重跑。

---

## 1 国家标签 `country_tag`

路径 `common/country_tags/*.txt`（叠加）　主键：行首标签

```txt
AFG = "countries/Afghanistan.txt"
```

| 约束 | 值 |
|---|---|
| 标签 | 3 位 `[A-Z0-9]`，全局唯一；原版已用 439 个 |
| 值 | `countries/` 下的文件名，文件必须存在于 `common/countries/` |
| 缺这行的后果 | `history/countries` 里该国家被忽略，州里 `owner = TAG` 报未知标签 |

---

## 2 国家定义 `country_definition`

路径 `common/countries/<Name>.txt`　主键：无（文件名由标签表引用）

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `color` | `{ R G B }` | 是 | 地图与界面主色，0–255 |
| `color_ui` | `{ R G B }` | 否 | 界面色，缺省用 `color` |
| `graphical_culture` | 裸词 | 是 | 3D 单位风格，如 `middle_eastern_gfx` |
| `graphical_culture_2d` | 裸词 | 否 | 2D 风格 |

```txt
graphical_culture = middle_eastern_gfx
graphical_culture_2d = middle_eastern_2d
color = { 64 160 167 }
```

---

## 3 国家开局 `country_history`

路径 `history/countries/<TAG> - <Name>.txt`（**同路径覆盖**）　主键：文件名里的 TAG

原版使用率（352 个文件）：

| 字段 | 文件占比 | 说明 |
|---|---:|---|
| `set_technology` | 100% | 开局科技块 |
| `capital` | 100% | 首都州 id |
| `set_popularities` | 98% | 四党派支持率 |
| `set_politics` | 96% | 执政党、选举 |
| `set_convoys` | 66% | 运输船 |
| `recruit_character` | 58% | 每个角色一行 |
| `set_research_slots` | 47% | 科研槽 |
| `set_grand_doctrine` | 34% | 大战略学说 |
| `oob` | 27% | 初始部队文件名，`oob = "AFG_1936"` |
| `set_stability` / `set_war_support` | 26% / 23% | 0–1 小数 |
| `add_ideas` | 22% | `{ idea_a idea_b }` |
| `create_country_leader` | 10% | 动态创建领袖 |
| `set_cosmetic_tag` | 4% | 换名换旗 |

```txt
capital = 455

set_technology = {
    infantry_weapons = 1
    tech_recon = 1
}

set_politics = {
    ruling_party = fascism
    last_election = "1933.3.5"
    election_frequency = 48
    elections_allowed = no
}

set_popularities = { neutrality = 15 fascism = 85 }

set_stability = 0.5
set_war_support = 0.5
set_research_slots = 2
set_convoys = 10

recruit_character = AFG_mohammed_zahir_shah
add_ideas = { AFG_start_idea }

oob = "AFG_1936"
```

> 这是**效果文件**，不是声明：里面的每一行都是开局执行的效果，所以可以写 `if`、`every_core_state`、`add_dynamic_modifier`。

---

## 4 州 `state`

路径 `history/states/<id>-<Name>.txt`（同路径覆盖）　包装：`state = { }`　主键：`id`

| 字段 | 位置 | 必填 | 原版占比 | 说明 |
|---|---|---|---:|---|
| `id` | 顶层 | 是 | 100% | 州 id，全局唯一 |
| `name` | 顶层 | 是 | 100% | 本地化键，惯用 `STATE_<id>` |
| `provinces` | 顶层 | 是 | 100% | 省份 id 列表（空格分隔） |
| `state_category` | 顶层 | 否 | 100% | `wasteland` `enclave` `tiny_island` `small_island` `pastoral` `rural` `town` `large_town` `city` `metropolis` `megalopolis` |
| `manpower` | 顶层 | 否 | 100% | 人力基数 |
| `local_supplies` | 顶层 | 否 | 99% | 本地补给 |
| `resources` | 顶层 | 否 | 47% | `{ steel = 6 oil = 4 }` |
| `buildings_max_level_factor` | 顶层 | 否 | 31% | 建筑上限系数 |
| `impassable` | 顶层 | 否 | 2% | `yes` |
| `history.owner` | `history` | 是 | 100% | 拥有者标签 |
| `history.add_core_of` | `history` | 否 | — | 可重复，每个核心国一行 |
| `history.buildings` | `history` | 否 | — | `infrastructure = 2` 等 |
| `history.victory_points` | `history` | 否 | — | `省份id 点数` 成对出现 |

```txt
state = {
    id = 1000
    name = "STATE_1000"
    manpower = 715857
    state_category = town

    resources = { steel = 6 }

    provinces = { 1896 2071 4755 4825 12793 }
    local_supplies = 4.0

    history = {
        owner = PER
        add_core_of = PER
        add_core_of = KUR
        buildings = { infrastructure = 2 arms_factory = 2 }
        victory_points = { 1896 5 }
    }
}
```

---

## 5 角色 `character`

路径 `common/characters/<TAG>.txt`（同路径覆盖）　包装：`characters = { }`　主键：块名（角色 id）

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `name` | 本地化键或字符串 | 是 | 通常与角色 id 相同；原版 76% 直接写字符串 |
| `portraits.civilian.large` | sprite 名 | 是 | 领袖/顾问大头像 |
| `portraits.civilian.small` | sprite 名 | 否 | 小头像，缺省用 large |
| `portraits.army` / `navy` | 块 | 否 | 将领立绘 |
| `gender` | `male`/`female` | 否 | 影响称谓 |
| `country_leader` | 块 | 否 | `ideology` `id` `expire` `traits` |
| `advisor` | 块 | 否 | `slot` `idea_token` `ledger` `traits` `allowed` |
| `corps_commander` | 块 | 否 | `skill` `attack_skill` `defense_skill` `planning_skill` `logistics_skill` `traits` |
| `field_marshal` / `navy_leader` | 块 | 否 | 同上 |
| `instance` | 块 | 否 | 1.17 起支持、1.19 沿用：按 DLC/条件切换同一角色的不同版本 |

```txt
characters = {
    AFG_mohammed_zahir_shah = {
        name = AFG_mohammed_zahir_shah
        portraits = {
            civilian = { large = GFX_portrait_Mohammed_Zahir_Shah }
        }
        country_leader = {
            ideology = despotism
            expire = "1965.1.1.1"
            id = -1
            traits = { AFG_royalist }
        }
        advisor = {
            slot = political_advisor
            idea_token = AFG_zahir_shah_advisor
            allowed = { original_tag = AFG }
        }
    }
}
```

角色**不会自动出现**：国家历史里要写 `recruit_character = <角色 id>`（或在事件/效果里 `recruit_character`）。
头像 sprite 必须先在 `interface/*.gfx` 里定义，否则显示为空。

---

## 6 国策树 `focus_tree`

路径 `common/national_focus/<file>.txt`（叠加）　主键：`id`

| 字段 | 必填 | 说明 |
|---|---|---|
| `id` | 是 | 树 id，全局唯一 |
| `country` | 是 | 绑定条件：`factor = 0` + `modifier = { add = 10 tag = AFG }` |
| `default` | 否 | `yes` 表示默认树 |
| `reset_on_civilwar` | 否 | 内战时是否重置 |
| `continuous_focus_position` | 否 | 连续国策面板位置 `{ x = 100 y = 800 }` |
| `initial_show_position` | 否 | 初始视野 |
| `focus` | 是 | 节点，可多个 |

```txt
focus_tree = {
    id = afghanistan_tree
    country = {
        factor = 0
        modifier = { add = 10 tag = AFG }
    }
    default = no
    continuous_focus_position = { x = 100 y = 800 }
    initial_show_position = { x = -10 y = 0 }
}
```

---

## 7 国策节点 `focus`

路径 同上，`focus = { }` 内嵌　主键：`id`

| 字段 | 必填 | 原版占比 | 说明 |
|---|---|---:|---|
| `id` | 是 | 100% | 全局唯一 |
| `icon` | 是 | 100% | `GFX_focus_xxx` |
| `x` / `y` | 是 | 100% | 网格坐标，整数；同一树内不可重叠 |
| `cost` | 否 | 88% | 天数，默认 35 天 = 1 周 |
| `prerequisite` | 否 | 83% | `{ focus = A }`，多个 prerequisite 块 = 或 |
| `mutually_exclusive` | 否 | 83% | `{ focus = A focus = B }` |
| `relative_position_id` | 否 | 83% | 相对某节点定位 |
| `available` | 否 | 83% | 可点条件 |
| `bypass` | 否 | 81% | 满足即自动完成 |
| `cancel_if_invalid` / `continue_if_invalid` | 否 | 68% / 57% | 条件失效时的行为 |
| `allow_branch` | 否 | 53% | 整条分支的开关 |
| `search_filters` | 否 | 83% | `{ FOCUS_FILTER_POLITICAL }` |
| `ai_will_do` | 否 | 78% | `{ factor = 10 }` |
| `completion_reward` | 否 | 83% | 完成时执行的效果 |
| `dynamic` | 否 | 36% | 动态国策 |

```txt
focus = {
    id = AFG_expand_telegraph_network
    icon = GFX_focus_AFG_telegraph
    x = -21
    y = 0
    cost = 5
    prerequisite = { focus = AFG_modernize_administration }
    search_filters = { FOCUS_FILTER_INDUSTRY }
    available = { has_political_power > 50 }
    ai_will_do = { factor = 10 }
    completion_reward = {
        add_political_power = 25
        add_ideas = AFG_telegraph_idea
    }
}
```

---

## 8 决议类别 `decision_category`

路径 `common/decisions/categories/*.txt`（叠加）　主键：块名

| 字段 | 必填 | 说明 |
|---|---|---|
| `icon` | 是 | `GFX_decision_category_xxx` |
| `priority` | 否 | 面板排序 |
| `picture` | 否 | 类别大图 |
| `visible_when_empty` | 否 | 空类别是否显示 |
| `allowed` | 否 | 谁可用 |
| `visible` | 否 | 何时可见 |
| `target_root_trigger` | 否 | 目标选择 |

```txt
AFG_oil_concessions_category = {
    icon = GFX_decision_category_generic_prospect_for_resources
    priority = 50
    visible_when_empty = no
    allowed = { original_tag = AFG }
    visible = { has_government = neutrality }
}
```

---

## 9 决议 `decision`

路径 `common/decisions/<file>.txt`，放在类别块内　主键：块名

| 字段 | 必填 | 说明 |
|---|---|---|
| `icon` | 是 | 决议图标 |
| `cost` | 是 | 政治点数 |
| `allowed` / `available` / `visible` | 建议 | 权限 / 可点 / 可见 |
| `target_trigger` | 否 | 目标国条件（配合 `targets`） |
| `days_remove` | 否 | 执行后多少天移除 |
| `days_re_enable` | 否 | 冷却 |
| `fire_only_once` | 否 | 只做一次 |
| `complete_effect` | 建议 | 完成效果 |
| `remove_effect` / `cancel_effect` | 否 | 移除/取消效果 |
| `custom_cost_trigger` / `custom_cost_text` | 否 | 动态成本 |
| `ai_will_do` | 否 | AI 权重 |

```txt
AFG_oil_concessions_category = {
    icon = GFX_decision_category_generic_prospect_for_resources
    allowed = { original_tag = AFG }

    AFG_propose_oil_concession_deal = {
        icon = GFX_decision_oil
        cost = 0
        available = { has_completed_focus = AFG_75_year_oil_concessions }
        visible = { NOT = { has_country_flag = AFG_signed_oil_deal_flag } }
        complete_effect = {
            set_country_flag = AFG_signed_oil_deal_flag
            add_political_power = 25
        }
        ai_will_do = { base = 40 }
    }
}
```

---

## 10 理念 `idea`

路径 `common/ideas/<file>.txt`（叠加）　包装：`ideas = { <category> = { } }`　主键：块名

| 字段 | 必填 | 说明 |
|---|---|---|
| `picture` | 是 | `GFX_idea_xxx` |
| `modifier` | 否 | `{ stability_factor = 0.1 }` |
| `allowed` / `allowed_civil_war` | 否 | 生效条件 |
| `removal_cost` | 否 | 移除成本，`-1` = 不可移除 |
| `research_bonus` | 否 | 研究加成 |
| `equipment_bonus` | 否 | 装备加成 |
| `on_add` / `on_remove` | 否 | 添加/移除时效果 |

名称与描述**不写在文件里**，由本地化键 `idea_id` 与 `idea_id_desc` 提供。

```txt
ideas = {
    country = {
        AFG_mohammed_zahir_shah_ns = {
            picture = AFG_zahir_shah_idea
            removal_cost = -1
            allowed = { original_tag = AFG }
            modifier = { stability_factor = 0.1 }
        }
    }
}
```

---

## 11 事件 `event`

路径 `events/<file>.txt`（叠加）　主键：`id = <namespace>.<整数>`

文件头必须先声明命名空间：

```txt
add_namespace = sea_warlords
```

| 字段 | 必填 | 原版占比 | 说明 |
|---|---|---:|---|
| `id` | 是 | 100% | `namespace.数字` |
| `title` / `desc` | 是 | 88% | 本地化键 |
| `picture` | 建议 | 87% | `GFX_report_event_xxx` |
| `is_triggered_only` | 二选一 | 81% | `yes` = 只由效果触发；否则靠 MTTH |
| `trigger` | 否 | 32% | 自动触发条件 |
| `mean_time_to_happen` | 否 | 14% | `{ months = 6 modifier = { factor = 0.5 ... } }` |
| `immediate` | 否 | 30% | 弹出时先执行 |
| `option` | 是 | 81% | 至少一个选项 |
| `fire_only_once` | 否 | 31% | 只触发一次 |
| `major` | 新闻事件 | 23% | 是否大新闻 |
| `hidden` | 否 | 13% | 不弹窗 |

```txt
add_namespace = sea_warlords

country_event = {
    id = sea_warlords.34
    title = sea_warlords.34.t
    desc = sea_warlords.34.desc
    picture = GFX_report_event_CHI_warlords
    is_triggered_only = yes

    immediate = { add_political_power = -50 }

    option = {
        name = sea_warlords.34.a
        ai_chance = { base = 60 }
        add_stability = -0.1
    }
    option = {
        name = sea_warlords.34.b
        ai_chance = { base = 40 }
        add_war_support = 0.1
    }
}
```

事件 id 里的小数点是**命名空间分隔符**，不是小数。

---

## 12 引擎钩子 `on_action`

路径 `common/on_actions/*.txt`（叠加）　包装：`on_actions = { }`　主键：钩子名

原版去重后 115 个钩子（完整列表见 `api-index.md` 末尾或原版 `00_on_actions.txt`）。常用：

| 钩子 | 时机 |
|---|---|
| `on_startup` | 游戏开局，所有国家历史执行完之后 |
| `on_daily` / `on_weekly` / `on_monthly` | 周期 |
| `on_civil_war_start` / `on_civil_war_end` | 内战 |
| `on_annex` / `on_capitulation` | 吞并 / 投降 |
| `on_declare_war` / `on_peace` | 宣战 / 和平 |
| `on_government_change` | 政体变化 |
| `on_add_history` | 国家历史加载时 |

```txt
on_actions = {
    on_startup = {
        effect = {
            every_country = {
                limit = { has_idea = my_start_idea }
                add_political_power = 10
            }
        }
    }
}
```

---

## 13 书签 `bookmark`

路径 `common/bookmarks/*.txt`（**同路径覆盖**）　包装：`bookmarks = { }`

| 字段 | 必填 | 说明 |
|---|---|---|
| `name` / `desc` | 是 | 本地化键 |
| `date` | 是 | 开局日期 `1951.1.1.12` |
| `picture` | 是 | 选择界面大图 |
| `default_country` | 否 | 默认选中 |
| `default` | 否 | `yes` = 默认剧本 |
| `filters` | 否 | `{ new_content continent }` |
| `"TAG"` | 否 | 该剧本可选国家及描述，可同标签多次（按意识形态区分） |

```txt
bookmarks = {
    bookmark = {
        name = "VICTORY_DAY_1947_NAME"
        desc = "VICTORY_DAY_1947_DESC"
        date = 1951.1.1.12
        picture = "GFX_select_date_1936"
        default_country = "GER"
        default = yes
        filters = { new_content continent }

        "GER" = {
            history = "GER_VICTORY_DAY_1947_DESC"
            ideology = fascism
        }
    }
}
```

---

## 14 sprite 定义 `sprite`

路径 `interface/*.gfx`（叠加）　包装：`spriteTypes = { }`　主键：`name`

| 字段 | 必填 | 说明 |
|---|---|---|
| `name` | 是 | 全局唯一，惯用 `GFX_xxx` |
| `texturefile` | 是 | 相对游戏根目录的图片路径，用 `/` |

```txt
spriteTypes = {
    spriteType = {
        name = "GFX_portrait_AFG_mohammed_zahir_shah"
        texturefile = "gfx/leaders/AFG/Mohammed_Zahir_Shah.dds"
    }
}
```

---

## 15 本地化 `localisation`

路径 `localisation/<语言>/<任意名>_l_<语言>.yml`　编码：UTF-8 **带 BOM**

```txt
l_simp_chinese:
 AFG:0 "阿富汗"
 AFG_DEF:0 "阿富汗"
 AFG_ADJ:0 "阿富汗的"
 AFG_expand_telegraph_network:0 "扩建电报网"
 AFG_expand_telegraph_network_desc:0 "我们需要把电报线铺到每一个山口。"
```

| 规则 | 说明 |
|---|---|
| 首行 | `l_<语言>:`，语言代码见 `localisation/languages.yml` |
| 每行 | 空格 + 键 + `:` + 可选数字（版本号，习惯写 0）+ 空格 + `"文本"` |
| 引号 | 必须；文本内的 `"` 用 `\"` |
| 换行 | 文本内用 `\n` |
| 图标 | `£political_power` 等 |
| 颜色 | `§Y黄色§!` |
| 动态 | `[This.GetName]`、`$COUNTRY$`、`$VALUE$` |

---

## 16 师模板与初始部队 `oob`

路径 `history/units/<TAG>_<年份>.txt`　根键：`division_template`（可多个）、`units`

```txt
division_template = {
    name = "Infantry Division"
    division_names_group = AFG_INF_01
    regiments = {
        infantry = { x = 0 y = 0 }
        infantry = { x = 0 y = 1 }
        infantry = { x = 1 y = 0 }
    }
    support = {
        engineer = { x = 0 y = 0 }
        artillery = { x = 0 y = 1 }
    }
}

units = {
    division = {
        division_name = { is_name_ordered = yes name_order = 1 }
        location = 9458
        division_template = "Infantry Division"
        start_experience_factor = 0.3
    }
}
```

国家历史里用 `oob = "AFG_1936"` 引用（不带 `.txt`）。

---

## 17 战略区 `strategic_region`

路径 `map/strategicregions/<id>-<Name>.txt`（同路径覆盖）　包装：`strategic_region = { }`　主键：`id`

```txt
strategic_region = {
    id = 100
    name = "STRATEGICREGION_100"
    provinces = { 2753 2776 2800 2825 }
    weather = {
        period = {
            between = { 0.0 30.0 }
            temperature = { 5.0 30.0 }
            no_phenomenon = 0.5
            rain_light = 0.4
            rain_heavy = 0.3
            snow = 0.0
            blizzard = 0.0
            arctic_water = 0.0
            mud = 1.0
        }
    }
}
```

每个省份必须且只能属于一个战略区，否则会出现"无战略区"警告与 AI 异常。

---

## 18 省份定义 `definition.csv`

路径 `map/definition.csv`（同路径覆盖）。8 列，`;` 分隔：

```
省份id;R;G;B;类型;沿海;地形;大陆
1;230;81;119;lake;false;lakes;7
```

| 列 | 含义 | 取值 |
|---|---|---|
| 1 | 省份 id | 0–13413（1.19.2） |
| 2–4 | `provinces.bmp` 里的 RGB | 0–255，全局唯一 |
| 5 | 类型 | `land` `sea` `lake` |
| 6 | 是否沿海 | `true` / `false` |
| 7 | 地形 | `forest` `plains` `hills` `mountain` `desert` `marsh` `urban` `ocean` … |
| 8 | 大陆/区域编号 | 整数 |

新增省份必须同时改 `provinces.bmp`（画像素）、`definition.csv`、州文件、战略区文件；改地图是最重的一类改动，没有工具不要轻易做。
