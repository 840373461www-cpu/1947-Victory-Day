# 01 语法与编码

HOI4 的脚本叫 PDX script（Clausewitz 格式）。它没有分号、没有逗号、没有函数，只有 **键 = 值** 和 **块**。

## 1 文件与编码

| 项 | 规则 |
|---|---|
| 编码 | UTF-8。本地化 `.yml` **必须带 BOM**（`EF BB BF`），否则中文变乱码 |
| 换行 | CRLF / LF 都可以；同一文件内混用也可以 |
| 缩进 | 无语法意义，只影响可读性；社区惯用 Tab |
| 注释 | `#` 到行尾 |
| 扩展名 | 数据文件 `.txt`，sprite `.gfx`，界面 `.gui`，本地化 `.yml`，定义常量 `.lua` |
| 文件名 | 除本地化（`*_l_<语言>.yml`）与 `map/definition.csv` 外，文件名不影响解析；但**同路径会整文件覆盖**，所以改原版文件必须同名同路径 |

## 2 值类型

| 类型 | 写法 | 例 |
|---|---|---|
| 裸词 | 不含空格、`{}`、`#`、`=` | `yes` `no` `fascism` `mass_assault` |
| 字符串 | 双引号包裹，可含空格 | `"Infantry Division"` `"1936.1.1"` |
| 整数 | 十进制，可负 | `5` `-1` |
| 小数 | 点号小数，最多 3 位有效 | `0.15` `1.000` |
| 布尔 | 就是裸词 `yes` / `no` | `impassable = yes` |
| 日期 | `年.月.日[.时]`，可加引号 | `1936.1.1` `"1965.1.1.1"` |
| 颜色 | `{ R G B }` 或 `hsv { H S V }` | `color = { 64 160 167 }` |
| 数组 | `{ a b c }`，元素空格分隔 | `traits = { trait_a trait_b }` |
| 块 | `{ key = value ... }`，可嵌套 | `modifier = { stability_factor = 0.1 }` |

> 没有 `true/false`（用 `yes/no`），没有 `[ ]` 数组字面量（`add_to_array = { global.x = TAG }` 是效果语法，不是值）。

## 3 结构

```txt
# 顶层记录：块名即主键（有些类型用块内的 id 作主键）
TAG_or_object_id = {
    field = value
    nested = {
        field = value
    }
}
```

- **块名/主键**：`common/country_tags` 用国家标签，`history/countries` 用文件名里的标签，其余多数用块名或块内 `id`。
- **同主键重复**：先加载的被后加载的覆盖（见 README 第 2 节），不报错。
- **文件级包装**：很多类型要求把所有记录包在一个固定名字的块里：

| 类型 | 包装 |
|---|---|
| `common/characters` | `characters = { ... }` |
| `common/ideas` | `ideas = { <category> = { ... } }` |
| `common/on_actions` | `on_actions = { ... }` |
| `common/bookmarks` | `bookmarks = { ... }` |
| `history/states` | `state = { ... }` |
| `map/strategicregions` | `strategic_region = { ... }` |
| `common/ideologies` | `ideologies = { ... }` |
| `interface/*.gfx` | `spriteTypes = { ... }` |
| `interface/*.gui` | `guiTypes = { ... }` |
| `common/defines` | `NDefines = { ... }`（Lua 语法，不是 PDX） |

## 4 条件与控制流

条件块本身就是逻辑与（AND）：

```txt
available = {
    has_completed_focus = AFG_x
    NOT = { has_war = yes }
    OR = {
        is_major = yes
        has_country_flag = foo
    }
}
```

| 结构 | 含义 |
|---|---|
| `OR = { ... }` / `AND = { ... }` / `NOT = { ... }` | 逻辑组合 |
| `if = { limit = { ... } ... }` | 分支 |
| `else_if = { limit = { ... } ... }` / `else = { ... }` | 接在 `if` 后 |
| `limit = { ... }` | 迭代器/事件里的过滤条件 |
| `every_*` / `random_*` / `any_*` / `all_*` | 列表迭代（`every_state`、`random_owned_state`、`any_country`……） |
| 比较 | `= > < >= <= !=`，左右都可以是值或触发器 |

作用域引用：`ROOT`（链条起点）、`FROM`（上一跳）、`PREV`（上一作用域）、`THIS`（当前）。写事件、决议、国策奖励时，先想清楚 `ROOT` 是谁。

变量：

```txt
set_variable = { my_counter = 3 }
add_to_variable = { my_counter = 1 }
check_variable = { my_counter > 2 }
set_variable = { global.shared = ROOT }        # 全局
add_to_array = { global.list = TAG }
```

## 5 命名规则（AI 生成时必须遵守）

| 对象 | 主键规则 | 例 |
|---|---|---|
| 国家标签 | 3 位大写字母或数字，全局唯一 | `AFG` `KMV` `CPS` |
| 角色 id | `TAG_描述`，小写，全局唯一 | `AFG_mohammed_zahir_shah` |
| 国策 id | `TAG_描述` | `AFG_expand_telegraph_network` |
| 事件 id | `<namespace>.<整数>`，namespace 必须在同文件 `add_namespace` 声明 | `denmark_political_events.1` |
| 决议 id / 类别 id | 全局唯一，惯用 `TAG_xxx` / `TAG_xxx_category` | `AFG_oil_concessions_category` |
| 理念 id | `TAG_xxx` | `AFG_mohammed_zahir_shah_ns` |
| 本地化键 | 任意唯一键；国家相关惯用 `TAG_xxx` | `AFG_oil_deal_title` |
| sprite 名 | `GFX_xxx`，全游戏唯一 | `GFX_portrait_AFG_x` |
| 脚本化效果/触发器 | 全局唯一 | `my_mod_do_something` |

**namespace 是事件唯一的隔离手段**：两个 mod 都写 `my_event.1` 会互相覆盖，所以 namespace 要带自己的前缀（`sea_warlords`、`fra_petain`）。

## 6 六个语法陷阱

1. **多一个 `}` 整文件失效。** 本仓库 `TSR_lingguang_incident_joint_branch.txt` 就是 101 个 `{`、102 个 `}`。
2. **字符串里不能换行。** 长文本写在本地化里，脚本里只放键。
3. **`key =` 后面必须有值。** 空块要写 `{ }`，不能只写 `key =`。
4. **块内直接写裸词是数组，不是语句。** `traits = { a b }` 合法；`completion_reward = { add_political_power 50 }` 是错的，必须 `add_political_power = 50`。
5. **`if` 不是 `IF`。** 两者都存在（`IF` 是旧别名），但同一文件里混用容易漏 `limit`。
6. **BOM 只在 `.yml` 里必须。** 把 BOM 塞进 `.txt` 不会崩，但会让某些工具把首行当成 `\ufeffstate = {`。

## 7 生成前的检查表

给 AI 的输入里带上这七条，能消掉大部分歧义：

1. 对象类型（`schema.json` 里的 `id`）；
2. 主键与 namespace；
3. 所属作用域（国家/州/角色……）；
4. 需要同时生成的引用（事件、本地化、sprite、省份）；
5. 目标游戏版本（影响可用效果/触发器）；
6. 是否覆盖原版（同路径）还是新增；
7. 文件路径（用 `04-recipes.md` 对应配方里的路径）。
