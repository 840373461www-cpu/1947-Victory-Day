# 04 配方（细粒度）

每条配方 = 目标 + 要动的文件 + 内容要点 + 校验点。
路径都是相对 mod 根目录。**加粗**的是必须同时改的，其余按需。

---

## 1 新增一个国家标签

| 文件 | 内容 |
|---|---|
| **`common/country_tags/zzz_mymod.txt`** | `ZZZ = "countries/Testland.txt"` |
| **`common/countries/Testland.txt`** | `color` + `graphical_culture` |
| **`history/countries/ZZZ - Testland.txt`** | 首都、科技、政治（否则开局空白） |
| `localisation/<lang>/*_l_<lang>.yml` | `ZZZ` `ZZZ_DEF` `ZZZ_ADJ` |
| `gfx/flags/ZZZ.tga` | 82×52 32 位 TGA |

校验：标签 3 位且未与原版重复；`countries/` 文件存在；州里 `owner = ZZZ` 有归属。

## 2 新增一个国家（完整可玩）

配方 1 的全部 + 以下：

| 文件 | 内容 |
|---|---|
| `history/states/<id>-*.txt` | 至少一个州 `owner = ZZZ`、`add_core_of = ZZZ` |
| `common/characters/ZZZ.txt` | 至少一个 `country_leader` 角色 |
| `history/countries/ZZZ - Testland.txt` | `recruit_character = ZZZ_leader`、`set_politics` 的执政党必须有领袖 |
| `common/ideas/ZZZ.txt` | 可选：国家精神 |
| `common/national_focus/ZZZ.txt` | 可选：国策树 |

校验：有领袖（否则政治界面空白）、有州（否则无领土）、有旗帜、有本地化。

## 3 新增一个州

| 文件 | 内容 |
|---|---|
| `history/states/<新id>-<Name>.txt` | `state = { id name provinces state_category manpower }` + `history.owner` |
| `localisation/<lang>/*.yml` | `STATE_<id>` |
| `map/strategicregions/<已有区>.txt` | 把新省份加进 `provinces`（若用新省份） |
| `map/definition.csv` | 只有**新增省份**时才动 |

校验：`id` 不与原版重复；省份列表里的每个 id 都在 `definition.csv`；每个省份只属于一个州、一个战略区。

## 4 改一个州的归属

| 文件 | 内容 |
|---|---|
| `history/states/<id>-*.txt` | 改 `history.owner`，`add_core_of` 相应调整 |
| 可能还要 | 原拥有国的 `history/countries` 里若有引用该州的效果 |

校验：不要把省份从原州"抢"过来却不同步原州文件（本仓库 `336-Singapore` 就是这类冲突）。

## 5 加一个领袖

| 文件 | 内容 |
|---|---|
| `common/characters/<TAG>.txt` | 角色块 + `country_leader = { ideology id expire traits }` |
| `gfx/leaders/<TAG>/<Name>.dds` | 头像 |
| `interface/zzz_<TAG>_leaders.gfx` | `spriteType` 把 `GFX_portrait_...` 绑到 dds |
| `localisation/*.yml` | 角色 id 作为姓名键 |
| `history/countries/<TAG> - *.txt` | `recruit_character = <id>`（或事件里招募） |

校验：`ideology` 必须是 `common/ideologies` 里存在的流派；`expire` 格式 `年.月.日.时`。

## 6 加一个顾问 / 将领

同上，把 `country_leader` 换成：

```txt
advisor = { slot = political_advisor idea_token = TAG_advisor allowed = { original_tag = TAG } }
corps_commander = { skill = 3 attack_skill = 3 defense_skill = 2 planning_skill = 1 logistics_skill = 2 traits = { trickster } }
```

校验：`slot` 取值见原版 `common/ideas` 的 advisor 槽位；将领特质在 `common/unit_leader` 里存在。

## 7 加一棵国策树

| 文件 | 内容 |
|---|---|
| `common/national_focus/<TAG>.txt` | `focus_tree = { id country = { factor = 0 modifier = { add = 10 tag = TAG } } focus = { ... } }` |
| `localisation/*.yml` | 每个 focus id 与 `<id>_desc` |
| `gfx/interface/**` + `interface/*.gfx` | 每个 `icon = GFX_focus_xxx` 的 sprite |

校验：同一树内 `(x, y)` 不重复；`prerequisite` 指向本树已存在的 id；`icon` 的 sprite 有定义。

## 8 加一个国策节点

追加到已有 `focus_tree`：

```txt
focus = {
    id = TAG_do_something
    icon = GFX_focus_generic_industry
    x = 2
    y = 3
    cost = 5
    prerequisite = { focus = TAG_previous }
    search_filters = { FOCUS_FILTER_INDUSTRY }
    completion_reward = { add_political_power = 25 }
}
```

校验：`x`/`y` 为空位；前置存在；奖励里的效果在对应作用域合法（国策默认 `country` 作用域）。

## 9 加一个决议类别

| 文件 | 内容 |
|---|---|
| `common/decisions/categories/<TAG>_categories.txt` | `<TAG>_xxx_category = { icon priority allowed visible }` |
| `localisation/*.yml` | 类别 id 作为标题键 |
| `gfx/interface/**` + sprite | `icon = GFX_decision_category_xxx` |

## 10 加一个决议

| 文件 | 内容 |
|---|---|
| `common/decisions/<TAG>.txt` | 在已有类别块内追加决议块 |
| `localisation/*.yml` | 决议 id、`<id>_desc`、`<id>_tooltip` |
| sprite | `icon` |

关键字段：`cost`、`available`、`visible`、`complete_effect`、`days_remove`、`fire_only_once`。

## 11 加一个理念

| 文件 | 内容 |
|---|---|
| `common/ideas/<TAG>.txt` | `ideas = { country = { TAG_xxx = { picture allowed modifier } } }` |
| `localisation/*.yml` | `TAG_xxx` 与 `TAG_xxx_desc` |
| sprite | `picture = GFX_idea_TAG_xxx` |

生效：`add_ideas = TAG_xxx`（国家历史、国策奖励、事件、决议都行）。

## 12 加一个事件

| 文件 | 内容 |
|---|---|
| `events/<TAG>_events.txt` | `add_namespace = <ns>` + `country_event = { id = ns.1 ... }` |
| `localisation/*.yml` | `ns.1.t`、`ns.1.desc`、`ns.1.a` 等 |
| sprite | `picture` |

触发方式二选一：`is_triggered_only = yes`（由 `country_event = { id = ns.1 }` 触发）或 `trigger` + `mean_time_to_happen`。

校验：namespace 在**同文件**声明；id 数字部分唯一；每个 `option` 有 `name` 键。

## 13 加一个引擎钩子

| 文件 | 内容 |
|---|---|
| `common/on_actions/zzz_<TAG>.txt` | `on_actions = { on_startup = { effect = { ... } } }` |

注意：同一钩子在多个文件里定义会**叠加执行**（不是覆盖），所以不要重复实现原版已有的逻辑。
若 `descriptor.mod` 里有 `replace_path="common/on_actions"`，原版 115 个钩子全部消失。

## 14 加脚本化效果 / 触发器

| 文件 | 内容 |
|---|---|
| `common/scripted_effects/zzz_<TAG>.txt` | `my_effect = { ... }` |
| `common/scripted_triggers/zzz_<TAG>.txt` | `my_trigger = { ... }` |

带参数的效果：

```txt
my_effect = {
    add_political_power = $AMOUNT$
}
# 调用：my_effect = { AMOUNT = 50 }
```

校验：名字全局唯一；调用处参数名一致。

## 15 加一个书签 / 改开局日期

| 文件 | 内容 |
|---|---|
| `common/bookmarks/<file>.txt` | `bookmarks = { bookmark = { name desc date picture default_country "TAG" = { ... } } }` |

`date` 决定开局；`replace_path="common/bookmarks"` 时原版书签全部消失。

## 16 加本地化（含覆盖原版）

| 场景 | 做法 |
|---|---|
| 新增键 | 新建 `localisation/<lang>/zzz_<mod>_l_<lang>.yml`，首行 `l_<lang>:` |
| 覆盖原版键 | 同语言任意文件写同名键，后加载者生效；1.14+ 可用 `localisation/<lang>/replace/` 子目录 |
| 只想改一个词 | 不建议整文件覆盖，直接写同名键即可 |

校验：BOM、引号、键唯一（同语言重复键取决于加载顺序）。

## 17 加旗帜

| 文件 | 规格 |
|---|---|
| `gfx/flags/ZZZ.tga` | 82×52，32 位，RLE 压缩 |
| `gfx/flags/ZZZ_<意识形态>.tga` | 同上，按意识形态 |
| `gfx/flags/medium/*.tga` | 41×26（部分界面用） |
| `gfx/flags/small/*.tga` | 10×7 |

若 `descriptor.mod` 有 `replace_path="gfx/flags"`，所有国家都必须自带旗帜，否则空白。

## 18 加领袖肖像

| 文件 | 规格 |
|---|---|
| `gfx/leaders/<TAG>/<Name>.dds` | DDS DXT5，建议 156×210 或 2 的幂尺寸 |
| `interface/zzz_<TAG>_leaders.gfx` | `spriteType` + `texturefile` |

校验：sprite 名与角色里 `portraits.civilian.large` 完全一致。

## 19 加一个 sprite（图标 / 事件图）

```txt
spriteTypes = {
    spriteType = {
        name = "GFX_decision_my_icon"
        texturefile = "gfx/interface/decisions/my_icon.dds"
    }
}
```

校验：`texturefile` 路径相对游戏根目录；`.dds` 用 DXT5；名字全局唯一。

## 20 加一个战略区 / 改天气

| 文件 | 内容 |
|---|---|
| `map/strategicregions/<id>-<Name>.txt` | `strategic_region = { id name provinces weather }` |
| `localisation/*.yml` | `STRATEGICREGION_<id>` |

校验：省份不重复归属；`id` 唯一；天气 `period.between` 覆盖 0–360 天。
