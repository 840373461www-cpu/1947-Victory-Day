# HOI4 1.19.2 引擎能力地图与硬边界手册

> 单一事实源：本机 `Operation Postern v1.19.2.0.a729 (d245)`（`/mnt/windows_e/Hearts of Iron IV/documentation/*.md` 与 `common/`、`interface/`），已完整抽取为机器可读索引 [api_1.19.2.json](file:///home/c6h4o2/dev/1947-Victory-Day/docs/hoi4-modding/api_1.19.2.json)。
> 查任意接口精确参数时运行：`python3 tools/hoi4_grounding.py query <关键词> [--kind effect|trigger|modifier|dynvar|on_action|enum] [--scope COUNTRY]`。

---

## 1. 先建立全局心智：4 层动作空间

HOI4（Clausewitz 引擎）不是通用编程语言，而是**“数据库声明 + 作用域事件机 + 像素拓扑地图 + 固定控件 UI”**的组合：

| 层级 | 包含内容 | 引擎本质 | 正确开发方式 |
|---|---|---|---|
| **L1 数据声明层** | 国家定义、州、人物、民族精神、国策树、决议、事件、OOB、本地化 | 往引擎数据库填静态记录，主键跨文件耦合 | **用 IR 编译器**（`tools/hoi4_ir_compiler.py`）自动算坐标、解析 `@state:`、生成 `.gfx` 与带 BOM 的 `.yml` |
| **L2 脚本机制与 UI 层** | 自定义经济/内政/议会系统、`scripted_guis`、`dynamic_modifiers`、变量与数组、`on_actions` | 受限的状态机 + 坐标锚点 UI | **基于黄金切片 + 行为原语库**（`tools/slices/`）组合装配，不手写底层算术与 `.gui` 锚点 |
| **L3 地图与拓扑层** | `provinces.bmp`、`definition.csv`、`history/states`、`strategicregions`、`railways.txt`、`adjacencies.csv` | 24 位无压缩 BMP 像素图 + 邻接图论约束 | **图像软件/Nudge 修改 + 拓扑断言 CLI & 只读检查器**（`tools/hoi4_map_check.py`） |
| **L4 规则与 AI 调参层** | `defines`、`ai_strategy`、`ai_strategy_plans`、科技/装备数值、剧本 `bookmarks` | 全局常量表与 AI 权重修正 | 模板化配置 + `-debug` / `-hands_off` 运行态观测 |

---

## 2. 1.19.2 真实系统版图（相对旧版 1.14–1.17 的核心变化）

本机 1.19.2 实测共包含 **553 个唯一 Effect**（跨 10 个作用域）、**596 个唯一 Trigger**（跨 13 个作用域）、**4484 个具体 Modifier + 42 类模板 Modifier**、**375 个只读 Dynamic Variable**、**30 个 Math Expression 算子**、**126 个 `on_actions` 钩子**、**23058 个原版 Sprite**、**439 个原版国家标签**。

尤其注意 **1.15–1.19 已重构或新增的系统目录**（勿让 AI 沿用旧版教程写法）：
- `common/characters/`：**现代唯一推荐的角色系统**（同时承载国家领袖 `country_leader`、顾问 `advisor`、陆军将领 `corps_commander`/`field_marshal`、海军将领 `navy_leader`、特工、科学家），取代老旧 `create_country_leader` 散装写法。
- `common/doctrines/`：新版学说/子学说与精通度（Mastery）体系，对应 `<Doctrine>_mastery_gain_factor` 等新修正与 `has_doctrine` / `has_completed_subdoctrine` 等触发器。
- `common/factions/`：阵营模板、规则、目标与影响力投影（`add_faction_goal`、`faction_power_projection` 等）。
- `common/special_projects/` & `common/raids/`：特种研究计划与突袭行动（对应 `SPECIAL_PROJECT`、`RAID_INSTANCE` 作用域）。
- `common/military_industrial_organization/`（MIO）：军工组织（对应 `INDUSTRIAL_ORG` 作用域）。
- `common/resources/00_resources.txt`：1.19.2 包含 **7 种资源**（新增 **`coal` 煤炭**与能源系统 `energy_ratio` / `out_of_power_impact_factor`）。
- `common/collections/` & `common/script_constants/`：高性能集合过滤（`collection_size`、`all_collection_elements`）与全局脚本常量（`constant:...`），比手写全图数组循环快得多。
- `Math Expressions`：在 `set_variable` / `add_to_variable` 等中支持 `{ value = ... add = ... multiply = ... clamp = { min = ... max = ... } round = yes }` 内联数学表达式（30 个内置算子见 `script_math_functions.md`）。

---

## 3. 引擎的 5 道硬约束（“死墙”与必踩之坑）

在构思机制和给 AI 下约束前，必须先认清 Clausewitz 1.19.2 **做不到**或**极易隐性翻车**的边界：

1. **严格的作用域隔离（Scope）与读写隔离**
   - **Effect（写世界）**、**Trigger（读条件）**、**Modifier（持续修正）** 三者绝对隔离：不能在 `modifier = {}` 里写 `add_political_power`，也不能在 `completion_reward = {}` 里直接裸写 `has_government = democratic`（必须包在 `if = { limit = { ... } }` 中）。
   - **作用域不可错配**：`COUNTRY`、`STATE`、`CHARACTER`、`FACTION`、`INDUSTRIAL_ORG`、`SPECIAL_PROJECT`、`OPERATION`、`STRATEGIC_REGION`、`COMBATANT`、`RAID_INSTANCE`、`ACE` 各自拥有独立的 effect/trigger 集合。例如 `add_building_construction` 是 `STATE` 作用域，直接写在国策奖励（默认 `COUNTRY`）里会静默失效，必须先切进 `<state_id> = { ... }` 或 `every_owned_state = { ... }`。
   - **四跳指针链**：`ROOT`（当前记录根对象）、`THIS`（当前最内层块）、`PREV`（上一层作用域）、`FROM`（触发链上一跳事件/决议发起者）。

2. **32 位 3 位小数定点数上限（极易静默溢出）**
   - 引擎所有脚本变量均为 **带 3 位小数的 32 位有符号定点数**：合法区间 **`[-2147483.648, +2147483.647]`**。
   - 只要中间乘法超过 ~214.7 万，就会直接溢出翻转成负数！**铁律：经济/人口类机制统一缩放到“百万/十亿”量纲，先除后乘。**

3. **性能死墙：`on_daily` 循环与无 `dirty` 的 UI**
   - 脚本单线程执行。在全局 `on_daily` 里嵌套 `every_country` + `every_owned_state` 会拖垮帧率；周期结算一律用 `on_weekly` / `on_monthly` 或事件驱动。
   - `scripted_gui` 默认**每帧全量求值**，必须声明 `dirty = <var_name>`，只在状态变更时对 `<var_name>` 加 `1` 触发重绘。

4. **UI 的真实能力边界（不要用 Web 前端思维提需求）**
   - **能做的**：① 弹窗/停靠窗口（`containerWindowType`）；② 滚动动态列表（`gridboxtype` + `dynamic_lists` + 数组）；③ 图标切帧进度条/仪表盘（`iconType` + `properties.frame`）；④ 坐标散点图/议会座位图（`dynamic_lists` + `properties.x/y`）；⑤ 按钮组合键（左/右/Shift/Ctrl/Alt 点击）+ 置灰条件；⑥ 动态本地化文本与变色（`scripted_localisation` + `[?var|2Y]`）。
   - **做不到的死墙**：**没有可用的自由数字/文本输入框**（数值输入必须做成 `+1/+10/-1/-10` 按钮步进）；**没有原生任意折线图/贝塞尔曲线**；**没有拖放（Drag & Drop）**；**没有鼠标悬停触发 effect**（仅支持 `pdx_tooltip` 静态/动态提示）。

5. **本地化与虚拟文件系统覆盖铁律**
   - `.yml` 文件必须以 **UTF-8 with BOM (`EF BB BF`)** 保存且首行为 `l_<language>:`，缺 BOM 整份文本静默失效。
   - 同相对路径文件整文件覆盖；`replace_path="目录"` 会整目录屏蔽原版（本仓库 `descriptor.mod` 当前屏蔽了 `events` 与 `common/on_actions`，需特别谨慎）。

---

## 4. 按创作域分类的 1.19.2 能力地图（你能用引擎做什么）

下面按你做 Mod 时的创作视角，归纳 1.19.2 真正暴露出来的核心能力（完整清单见 `api_1.19.2.json`）：

### A. 国家、政体与领土
- **静态定义**：`common/country_tags/`（3 位 TAG）、`common/countries/`（地图颜色与文化）、`history/countries/`（开局脚本）。
- **常用 Effect（`COUNTRY`）**：`set_politics`、`set_popularities`、`add_popularity`、`add_political_power`、`add_stability`、`add_war_support`、`set_cosmetic_tag`、`drop_cosmetic_tag`、`annex_country`、`puppet`、`release`、`release_puppet`、`load_focus_tree`、`set_capital`。
- **领土与州（`STATE`）**：`transfer_state`、`set_state_owner`、`set_state_controller`、`add_core_of`、`remove_core_of`、`add_claim_by`、`set_state_category`、`add_manpower`、`set_demilitarized_zone`。
- **常用 Trigger**：`tag`、`original_tag`、`has_government`、`exists`、`is_subject`、`is_major`、`controls_state`、`owns_state`、`is_core_of`、`is_claimed_by`。

### B. 人物、领袖、顾问与将领（`CHARACTER`）
- **统一入口**：`common/characters/<TAG>.txt` + 开局 `recruit_character = <id>`。
- **能力范围**：一个角色可同时挂 `country_leader`、`advisor`（6 个合法槽位：`political_advisor` / `theorist` / `army_chief` / `navy_chief` / `air_chief` / `high_command`）、`corps_commander`、`field_marshal`、`navy_leader`、`scientist`。
- **常用 Effect**：`recruit_character`、`promote_character`、`retire_character`、`add_country_leader_trait`、`remove_country_leader_trait`、`add_advisor_role`、`activate_advisor`、`deactivate_advisor`、`set_portraits`、`add_unit_leader_trait`。

### C. 经济、建筑、资源与静态/动态修正
- **7 种资源（1.19.2）**：`oil`、`aluminium`、`rubber`、`tungsten`、`steel`、`chromium`、`coal`。
- **州级建设（`STATE`）**：`add_extra_state_shared_building_slots`、`add_building_construction`（基建/民工/军工/船坞/补给枢纽/雷达/防空/要塞/核反应堆等）、`add_resource`、`remove_building`。
- **Modifier 挂载方式**：
  - 静态民族精神：`common/ideas/*.txt`（用 `add_ideas` / `add_timed_idea` / `swap_ideas`）。
  - **推荐的动态机制桥接**：`common/dynamic_modifiers/*.txt`（用 `add_dynamic_modifier`），内部数值直接绑定国家/州变量名，算完变量即自动生效，避免增删 idea 污染。

### D. 叙事与交互驱动（国策、决议、事件、权力平衡）
- **国策树**（`common/national_focus/`）：支持 `prerequisite`、`mutually_exclusive`、`relative_position_id`、`allow_branch`、`bypass`、`select_effect`、`completion_reward`；**使用 IR 编译器自动算坐标，不再手算 x/y**。
- **决议与限时任务**（`common/decisions/`）：普通决议（一次性/可重复）、`is_good` 倒计时任务（`activate_mission`）、针对某国/某州的目标决议（`target_trigger`）。
- **事件**（`events/`）：`country_event`、`news_event`、`state_event`、`unit_leader_event`（必须配 `add_namespace`）。
- **权力平衡（BoP）**：`common/bop/` + `set_power_balance` / `add_power_balance_value`。

### E. 外交、战争、阵营、军工与特种计划
- **外交与战争**：`declare_war_on`、`create_wargoal`、`give_guarantee`、`give_military_access`、`diplomatic_relation`、`send_embargo`、`break_embargo`。
- **阵营（1.19 新版）**：`create_faction`、`create_faction_from_template`、`add_to_faction`、`dismantle_faction`、`add_faction_goal`、`add_faction_influence_score`。
- **军事与 OOB**：`load_oob`、`division_template`、`add_equipment_to_stockpile`、`army_experience` / `navy_experience` / `air_experience`、`create_unit`。
- **特种计划/突袭/MIO**：`complete_special_project`、`add_breakthrough_points`、`add_breakthrough_progress`、`launch_nuke`。

### F. 变量、数组、集合与周期引擎（自定义系统的核心）
- **变量操作**：`set_variable`、`add_to_variable`、`subtract_from_variable`、`multiply_variable`、`divide_variable`、`modulo_variable`、`clamp_variable`、`round_variable`、`clear_variable`；以及栈内临时变量 `*_temp_variable`（不进存档）。
- **数组操作**：`add_to_array`、`remove_from_array`、`clear_array`、`resize_array`、`is_in_array`、`for_each_loop`、`for_each_scope_loop`、`all_of`、`any_of`。
- **周期钩子（`common/on_actions/`）**：`on_startup`、`on_weekly`、`on_weekly_<TAG>`、`on_monthly`、`on_monthly_<TAG>`、`on_state_control_changed`、`on_declare_war`、`on_peaceconference_ended` 等 126 个钩子。

---

## 5. 如何给 Agent 下达“声明式编程”指令

不要再对 AI 说：“*帮我做一个 1947 年中国经济改革国策和通胀弹窗*”。
改用**契约 + 切片 + IR + 校验门禁**的指令格式：

1. **内容型任务（走 L1 IR 编译器）**：
   > “阅读 [CONTRACTS.md](file:///home/c6h4o2/dev/1947-Victory-Day/docs/hoi4-modding/CONTRACTS.md) 和 [world_topology.json](file:///home/c6h4o2/dev/1947-Victory-Day/docs/hoi4-modding/world_topology.json)，编写一份 IR JSON（参考 [sample_1947_china.ir.json](file:///home/c6h4o2/dev/1947-Victory-Day/tools/ir_examples/sample_1947_china.ir.json)），包含 8 个国策、2 个民族精神和 3 个事件；所有州引用使用 `@state:<id>` 并写明接壤/沿海断言；用 `python3 tools/hoi4_ir_compiler.py <ir.json> --out-dir dist/<name>` 编译并确保静态校验 0 error。”
2. **机制与 UI 任务（走 L2 原语 + 黄金切片）**：
   > “基于 [tools/slices/00_primitives](file:///home/c6h4o2/dev/1947-Victory-Day/tools/slices/00_primitives)、[01_modal](file:///home/c6h4o2/dev/1947-Victory-Day/tools/slices/01_modal) 和 [04_frame_gauge](file:///home/c6h4o2/dev/1947-Victory-Day/tools/slices/04_frame_gauge)，实现通胀率月度结算系统：数值统一以‘百分比 0-100’表示，通过 `dynamic_modifier` 桥接 `consumer_goods_factor`，通过 `dirty` 变量刷新 UI。完成后运行 `python3 tools/hoi4_verify.py --strict` 确保 0 error。”
3. **地图修改后（走 L3 拓扑检查器）**：
   > “运行 `python3 tools/hoi4_map_check.py`，清零所有 `UNREGISTERED_RGB`、`COASTAL_MISMATCH`、`VP_OUTSIDE_STATE` 和 `DISCONNECTED_RAILWAY` 后，再导出 [world_topology.json](file:///home/c6h4o2/dev/1947-Victory-Day/docs/hoi4-modding/world_topology.json) 与 [map-inspector.html](file:///home/c6h4o2/dev/1947-Victory-Day/assessment/map-inspector.html)。”
