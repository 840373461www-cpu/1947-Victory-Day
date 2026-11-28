# HOI4 1.19.2 引擎全系统架构与能力空间讲义

> **定位**：这不是“今天建国家、明天写国策”的入门教程，也不是 A-Z 字典。它是一份**引擎系统架构讲义**，目标是让你在一小时内建立对 **Hearts of Iron IV 1.19.2 (`Operation Postern v1.19.2.0.a729`)** 全部暴露接口、机制原理与物理死墙的**全量认知地图**，从而能在约束边界内自由构思机制，并向 AI 下达精确的声明式指令。

---

## 第一讲：引擎本质与 94 个子系统全景

### 1.1 Clausewitz 引擎在启动时到底做了什么

HOI4 不是传统意义上“按顺序执行的程序”，而是一个**数据驱动的 C++ 仿真内核 + 脚本事件机**：

1. **虚拟文件系统（VFS）合并阶段**：按 `基础游戏 → DLC → 启动器排序的 Mod` 依次加载文件，存在 **4 种互斥的合并语义**：
   - **整文件同路径覆写**（如 `history/countries/GER - Germany.txt`、`history/states/613-*.txt`、`common/countries/*.txt`）：后加载者**整份替换**先加载者。改名不覆盖，反而会造成双份记录或省份重复归属。
   - **数据库按主键叠加/后写覆盖**（如 `common/national_focus/`、`common/ideas/`、`common/decisions/`、`events/`）：不同文件都会被读入同一个内存数据库，若两条记录 `id`/块名相同则后者覆盖前者。
   - **`replace_path = "目录"` 整目录屏蔽**：在 `descriptor.mod` 中声明后，引擎**彻底忽略**原版及前置 Mod 该目录下的所有文件（本仓库当前对 `events` 和 `common/on_actions` 声明了 `replace_path`，导致原版事件与钩子全部不加载）。
   - **本地化逐键覆盖**：`localisation/<语言>/*_l_<语言>.yml` 文件名任意，必须带 **UTF-8 BOM (`EF BB BF`)**，后加载的同名 Key 覆盖前者。
2. **开局初始化阶段**：加载地图拓扑 → 解析全部数据库定义 → 执行 `history/countries/*.txt` 脚本 → 触发 `on_startup` 钩子。
3. **运行态仿真主循环（按小时/日/周/月 tick）**：C++ 内核计算战斗、补给、贸易、生产、AI 决策；**脚本只在三个入口介入 C++ 内核**：
   - **被动触发**：国策完成、决议点击、事件响应、`on_actions` 生命周期钩子；
   - **持续修正叠加**：`ideas`、`triggered_modifiers`、`dynamic_modifiers` 向 C++ 公式注入乘数/加数；
   - **界面渲染与交互**：`scripted_guis` 在 `dirty` 标记变化时刷新 UI 控件与按钮状态。

### 1.2 1.19.2 的 94 个 `common/` 子系统全貌（按 7 大域归类）

本机 1.19.2 游戏目录下共暴露 **94 个 `common/` 子系统**，按功能域划分为 7 类（标 `[1.15-1.19新/重构]` 为近代版本大改系统，AI 最容易拿旧版记忆写错）：

| 架构域 | 包含的全部 `common/` 子系统 | 职责与核心要点 |
|---|---|---|
| **1. 世界与国家基座** | `country_tags`, `country_tag_aliases`, `countries`, `graphicalculturetype.txt`, `bookmarks`, `state_category`, `terrain`, `weather.txt`, `acclimatation.txt`, `region_colors.txt`, `names`, `generation` | 国家标签（含动态别名如 `SOU`/`SPA`/`VIC`）、地图色、剧本开局书签、州容量等级、地形/气候 |
| **2. 角色、政治与叙事** | `characters` `[现代统一系统]`, `country_leader`, `ideologies`, `ideas`, `idea_tags`, `national_focus`, `continuous_focus`, `focus_inlay_windows`, `decisions`, `bop` `[权力平衡]`, `autonomous_states`, `occupation_laws`, `resistance_activity`, `resistance_compliance_modifiers` | **所有人物统一写入 `characters`**；内政通过 `ideas` + `bop` + `decisions` + `national_focus` 驱动 |
| **3. 经济、工业与资源** | `buildings`, `resources` `[含煤 coal]`, `dynamic_modifiers`, `modifiers`, `modifier_definitions`, `event_modifiers.txt`, `triggered_modifiers.txt`, `strategic_locations` `[1.19]` | 7 种资源（油/铝/橡胶/钨/钢/铬/**煤**）；建筑分“州级共享槽建筑”与“省份建筑”；`dynamic_modifiers` 是现代自定义系统桥接核心 |
| **4. 军事、学说与装备** | `units`, `equipment_groups`, `technologies`, `technology_tags`, `technology_sharing`, `doctrines` `[新版学说树]`, `military_industrial_organization` `[MIO]`, `unit_leader`, `unit_tags`, `unit_medals`, `medals`, `ribbons`, `abilities`, `aces`, `combat_tactics.txt`, `timed_activities` | 新版学说已从旧 `technologies` 拆出至 `doctrines/`，引入 `mastery`（精通度）；MIO 独立拥有 `INDUSTRIAL_ORG` 作用域与资金/特质树 |
| **5. 外交、阵营与和会** | `factions` `[新版阵营模板/目标]`, `opinion_modifiers`, `wargoals`, `peace_conference`, `scripted_diplomatic_actions`, `scorers` | 新版阵营支持规则、目标（Goals）、影响力投影；和会拥有独立行动与 `pc_*` 状态机 |
| **6. 谍报、突袭与特种计划** | `intelligence_agencies`, `intelligence_agency_upgrades`, `operations`, `operation_phases`, `operation_tokens`, `special_projects` `[特种计划]`, `raids` `[突袭]`, `scientist_traits` | 科学家、核/超级武器等研发归入 `special_projects/`；空降/特种突袭归入 `raids/` |
| **7. 脚本元编程与规则** | `on_actions`, `scripted_effects`, `scripted_triggers`, `scripted_localisation`, `scripted_guis`, `collections` `[集合]`, `script_constants` `[常量]`, `script_enums.txt`, `defines`, `ai_*` (8 个 AI 目录), `game_rules`, `difficulty_settings`, `alerts.txt`, `map_modes`, `mtth`, `frontend`, `achievements.txt`, `synchronized_dynamic_tokens` | 元编程与调度中枢：`defines` 调 C++ 全局常数；`collections` 替代低效全图循环；`script_constants` 替代局部 `@宏` |

---

## 第二讲：Clausewitz 脚本的 4 种正交子语言与作用域代数

在 HOI4 里写脚本，**最致命的认知错误是把所有 `{ ... }` 块当成同一种语言**。引擎实际运行着 **4 套语法长相相似、但语义完全隔离的子语言**：

### 2.1 四种子语言的严格隔离

| 子语言 | 出现位置 | 允许的内容 | 常见致命混写 |
|---|---|---|---|
| **1. Effect 块（命令式写）** | `completion_reward`, `complete_effect`, `immediate`, `option`, `history/countries`, `on_actions.*.effect`, `scripted_effects`, `scripted_guis.*.effects` | 改世界状态的 **553 个 Effect**、控制流（`if`/`else_if`/`else`/`while_loop_effect`/`for_each_loop`/`random_list`/`hidden_effect`）、作用域切换 | 把 Trigger（如 `has_government = democratic`）直接裸写在 Effect 块里，必须包在 `if = { limit = { ... } }` 中 |
| **2. Trigger 块（纯读谓词）** | `available`, `visible`, `allowed`, `bypass`, `limit`, `trigger`, `scripted_triggers`, `scripted_guis.*.triggers` | **596 个 Trigger**、逻辑组合（`AND`/`OR`/`NOT`/`NAND`/`NOR`/`count_triggers`/`calc_true_if`/`all_of`/`any_of`）、变量比较（`check_variable` 或直接比较 `var > 0`）、仅读操作（`set_temp_variable` 允许在 Trigger 中做临时计算） | 在 Trigger 块里调用 `add_political_power` 等写操作 |
| **3. Modifier 块（持续声明表）** | `ideas.*.modifier`, `dynamic_modifiers.*`, `decisions.*.modifier`, `leader_traits` | **4484 个数值 Modifier**（或 `modifier_definitions` 自定义修正）。在 `dynamic_modifiers` 中**右值可以是变量名** | 在 Modifier 块里写 Effect/Trigger 或 `if = {}`（`dynamic_modifier` 仅顶层支持 `enable` 与 `remove_trigger` 两个 Trigger 块） |
| **4. 评分权重块（MTTH / AI Weight）** | `ai_will_do`, `ai_chance`, `mean_time_to_happen`, `country = { factor = ... }` | `base`/`factor` + 多个 `modifier = { add/factor = N <Trigger 条件...> }` | 在 `modifier = { ... }` 里写连续修正名而不是 Trigger 条件 |

### 2.2 13 种作用域（Scope）与全部合法跳转路径

1.19.2 引擎一共有 **13 种强类型作用域**：
- **核心三大作用域**：`COUNTRY`（国家，323 effects / 336 triggers）、`STATE`（州，58 effects / 63 triggers）、`CHARACTER`（角色，68 effects / 64 triggers，涵盖领袖/顾问/将领/特工/科学家）。
- **系统专有作用域**：`INDUSTRIAL_ORG`（MIO，24E/16T）、`SPECIAL_PROJECT`（8E/3T）、`OPERATION`（3E/5T）、`RAID_INSTANCE`（3E/2T）、`STRATEGIC_REGION`（1E/2T）、`PURCHASE_CONTRACT`（1E/6T）、`COMBATANT`（0E/44T，仅 Trigger）、`FACTION`（0E/2T，仅 Trigger）、`ACE`（0E/3T，仅 Trigger）、以及通用作用域 `any`（104E/94T）。

**从一个作用域跳到另一个作用域，引擎只认 4 类语法**：
1. **绝对对象直达**：
   - `<TAG> = { ... }`（含动态别名如 `SOU`/`SPA`）→ 进入 `COUNTRY`
   - `<state_id> = { ... }`（数字，如 `613 = { ... }`）→ 进入 `STATE`
   - `<character_id> = { ... }` → 进入 `CHARACTER`
   - 冒号命名空间：`mio:<id>` → `INDUSTRIAL_ORG`；`sp:<id>` → `SPECIAL_PROJECT`；`char:<id>` → `CHARACTER`；`var:<var_name>` / `event_target:<name>` / `global_event_target:<name>` → 进入变量所存对象
2. **相对关系链指针**：
   - `ROOT`（当前国策/事件/决议的根对象）、`THIS`（当前最内层块对象）、`PREV`（上一层块对象）、`FROM`（事件/决议触发链上一跳发起者）。
   - 关系跳转词：`owner`（州→拥有国）、`controller`（州→控制国）、`capital_scope`（国→首都州）、`overlord`（附庸→宗主）、`faction_leader`（阵营领袖）、`host`（流亡宿主）、`party_leader`（政党领袖→角色）。支持点链拼接，如 `FROM.capital_scope = { ... }`、`PREV.owner = { ... }`。
3. **四族内置迭代器**：
   - Effect 迭代器：`every_*`（遍历全部满足 `limit` 的对象）、`random_*`（随机选 1 个，支持 `prioritize = { ... }` 优先列表）。
   - Trigger 迭代器：`any_*`（存在至少 1 个为真）、`all_*`（全部为真，注意：`all_*` 在集合为空时通常返回真，稳妥写法常搭配数量检查）。
4. **数组与集合迭代器**：
   - `for_each_scope_loop = { array = ... value = v ... }`、`all_of_scopes`、`any_of_scopes`、`every_collection_element`、`any_collection_element`、`all_collection_elements`。

---

## 第三讲：全量 Effect（553）与 Trigger（596）的能力域图谱

按“**能改变什么 / 能查询什么**”将全部 553 个 Effect 与 596 个 Trigger 归并为 **10 个正交能力域**（覆盖 100% 能力边界）：

### 域 1：脚本状态机、变量、数组、集合与元编程（`any` 域核心）
- **核心能力**：
  - **Flag（布尔/计时标志）**：`set/clr/modify_<country|state|character|unit_leader|mio|project|global>_flag`（支持 `days = N` 自动过期与 `value = N` 整数载荷）；对应 `has_*_flag`。
  - **持久化与临时变量**：`set/add_to/subtract_from/multiply/divide/modulo/clamp/round/randomize/clear_[temp_]variable`；查询 `has_variable`、`check_variable`。
  - **数组与排名**：`add_to/remove_from/resize/clear_[temp_]array`、`find_highest_in_array`、`find_lowest_in_array`、`is_in_array`、`random_scope_in_array`、`get_highest_scored_country`、`get_sorted_scored_countries`。
  - **Math Expressions（1.19 内联数学引擎）**：在 `set_variable` / `add_to_variable` 等右侧直接写 `{ value = ... add/subtract/multiply/divide/mod/pow/root/log/sin/cos/tan/atan/atan2/lerp/clamp/min/max/round = ... }`（共 30 个算子，详见 `script_math_functions.md`）。
  - **Collections（集合查询）**：用 `collection_size`、`has_resources_in_collection`、`all_collection_elements`、`every_collection_element` 对 `game:all_countries` / `game:all_states` / `game:scope` 串联 `owned_states` / `controlled_states` / `faction_members` / `country_and_all_subjects` / `limit` 高效聚合。
  - **动态元编程**：`meta_effect` / `meta_trigger` 允许把变量拼接进脚本字符串在运行时执行（例如按 TAG 动态拼出 `TAG_reform_var`）。
- **边界**：变量与数组只能在脚本系统间传递，**无法直接修改 C++ 战斗伤害公式或 AI 战术寻路**。

### 域 2：国家政体、政治、稳定度与动态国家（`COUNTRY`）
- **写能力（Effect）**：
  - 政权与政党：`set_politics`、`set_popularities`、`add_popularity`、`set_party_name`、`set_party_rule`、`hold_election`、`start_civil_war`、`add_civil_war_target`。
  - 政治资源与状态：`add_political_power`、`set_political_power`、`add_command_power`、`add_stability`、`set_stability`、`add_war_support`、`set_war_support`、`add_legitimacy`、`set_major`。
  - 外观与动态建国：`set_cosmetic_tag` / `drop_cosmetic_tag`、`create_dynamic_country` / `reserve_dynamic_country`、`change_tag_from`（把玩家切到新国）。
  - 规则与内战流亡：`set_rule` / `clear_rule`、`become_exiled_in` / `end_exile`、`set_capital`。
- **读能力（Trigger）**：`tag`、`original_tag`、`has_government`、`has_ideology`、`is_major`、`is_ai`、`is_dynamic_country`、`has_stability`、`has_war_support`、`has_political_power`、`command_power`、`has_elections`、`is_government_in_exile`、`has_cosmetic_tag`、`has_rule`。

### 域 3：领土归属、州状态、核心与占领抵抗（`STATE` + `COUNTRY`）
- **写能力（Effect）**：
  - 主权与控制：`transfer_state` / `transfer_state_to`、`set_state_owner` / `set_state_owner_to`、`set_state_controller` / `set_state_controller_to`、`set_state_province_controller`、`add/remove_contested_owner`。
  - 核心与宣称：`add/remove_state_core`（Country 级）、`add/remove_core_of`（State 级）、`add/remove_state_claim`、`add/remove_claim_by`。
  - 州属性与人口：`set_state_category`、`add_manpower`、`set_state_name` / `reset_state_name`、`set_province_name` / `reset_province_name`、`set_demilitarized_zone`、`add_victory_points` / `set_victory_points`。
  - 抵抗与顺从度：`start_resistance` / `cancel_resistance`、`add/set_compliance`、`add/set_resistance`、`add/remove_resistance_target`、`set_occupation_law`、`add/remove_state_resistance_compliance_modifier`。
- **读能力（Trigger）**：`owns_state`、`controls_state`、`has_full_control_of_state`、`controls_province`、`is_owned_by`、`is_controlled_by`、`is_owned_and_controlled_by`、`is_core_of`、`is_claimed_by`、`is_coastal`、`is_island_state`、`is_one_state_island`、`impassable`、`is_demilitarized_zone`、`compliance`、`resistance`、`state_population`、`distance_to`、`is_neighbor_of` / `is_owner_neighbor_of`、`has_state_category`、`province_vp`。

### 域 4：人物统一模型（`CHARACTER`）
- **写能力（Effect）**：
  - 生命周期与国籍：`recruit_character`、`retire_character` / `retire`、`generate_character`、`generate_scientist_character`、`add_nationality` / `set_nationality`、`set_portraits`、`set_character_name`。
  - 领袖角色：`add/remove_country_leader_role`、`promote_character`、`add/remove_country_leader_trait`、`swap_country_leader_traits`、`kill_country_leader` / `kill_ideology_leader`。
  - 顾问角色：`add/remove_advisor_role`、`activate_advisor` / `deactivate_advisor`、`set_can_be_fired_in_advisor_role`。
  - 将领与科学家：`add_corps_commander_role`、`add_field_marshal_role`、`add_naval_commander_role`、`promote_leader` / `demote_leader`、`add_attack/defense/planning/logistics/coordination/maneuver/skill_level`、`add/remove/replace_unit_leader_trait`、`add_timed_unit_leader_trait`、`gain_xp`、`add_scientist_role` / `add_scientist_level` / `add_scientist_trait` / `injure_scientist_for_days`。
- **读能力（Trigger）**：`has_character`、`is_country_leader`、`is_advisor`、`is_hired_as_advisor`、`is_political_advisor` / `is_theorist` / `is_high_command` / `is_army_chief` / `is_navy_chief` / `is_air_chief`、`is_field_marshal` / `is_corps_commander` / `is_navy_leader`、`has_trait`、`skill`、`attack_skill_level` / `defense_skill_level` / `planning_skill_level` / `logistics_skill_level`、`is_leading_army`、`is_female`、`is_active_scientist`、`is_scientist_injured`。

### 域 5：经济、建筑、资源与后勤铁路（`COUNTRY` + `STATE`）
- **写能力（Effect）**：
  - 建筑与槽位：`add_extra_state_shared_building_slots`、`add_building_construction`、`set_building_level`、`remove_building`、`damage_building`、`construct_building_in_random_province`、`add_offsite_building`（地图外虚拟工厂！）。
  - 资源与能源：`add_resource`、`modify_building_resources`、`give/remove_resource_rights`、`add_fuel` / `set_fuel`、`add_cic`（民工资金池，用于国际市场购买）。
  - 铁路与战略地点：`build_railway`、`strategic_state_location`、`strategic_province_location`。
  - 民族精神与动态修正：`add_ideas` / `add_timed_idea` / `swap_ideas` / `remove_ideas`、`add/remove/force_update_dynamic_modifier`、`add_state_modifier`、`add_province_modifier`。
- **读能力（Trigger）**：
  - 直接按建筑名判断等级：`<building_id> > N`（在 `COUNTRY` 下查全国总数，在 `STATE` 下查本州等级），另有 `free_building_slots`、`non_damaged_building_level`、`has_damaged_buildings`、`any_province_building_level`、`can_construct_building`、`has_built`。
  - 工厂/资源/能源：`num_of_factories`、`num_of_civilian_factories`、`num_of_military_factories`、`num_of_naval_factories`、`num_of_available_civilian_factories`、`has_resources_amount`、`has_resources_in_country`、`energy_ratio`、`fuel_ratio`、`has_railway_connection`、`has_railway_level`、`can_build_railway`。

### 域 6：外交、战争、阵营、傀儡与和会（`COUNTRY` + `FACTION`）
- **写能力（Effect）**：
  - 战争与和平：`declare_war_on`、`create_wargoal` / `remove_wargoal`、`white_peace`、`add_to_war`、`set_truce`、`annex_country`、`start_peace_conference`。
  - 傀儡与解放：`puppet`、`end_puppet`、`set_autonomy`、`add_autonomy_ratio` / `add_autonomy_score`、`release`、`release_puppet`、`release_autonomy`。
  - 关系与协议：`add/reverse_add/remove_opinion_modifier`、`add/remove_relation_modifier`、`add/remove_relation_rule_override`、`give_guarantee`、`give_military_access`、`give_market_access`、`diplomatic_relation`、`send_embargo` / `break_embargo`、`recall_attache`、`recall_volunteers_from`。
  - 阵营（1.19 体系）：`create_faction`、`create_faction_from_template`、`add_to_faction`、`remove_from_faction`、`dismantle_faction`、`set_faction_name`、`set_faction_leader`、`set_faction_rule`、`set_faction_manifest`、`add_faction_goal` / `add_faction_goal_slot` / `add_faction_influence_score` / `add_faction_power_projection` / `add_faction_initiative`、`set_faction_upgrade`。
- **读能力（Trigger）**：`has_war`、`has_war_with`、`has_offensive_war_with`、`has_defensive_war_with`、`can_declare_war_on`、`has_wargoal_against`、`surrender_progress`、`has_capitulated`、`is_subject` / `is_subject_of` / `is_puppet_of`、`has_autonomy_state`、`is_in_faction` / `is_in_faction_with` / `is_faction_leader`、`faction_goal_fulfillment`、`faction_influence_ratio`、`has_opinion`、`gives_military_access_to`、`is_embargoing`、`has_market_access_with`、`threat`、`has_added_tension_amount`、`pc_*`（和会状态只读查询）。

### 域 7：军事编制、部队、装备、市场与战斗（`COUNTRY` + `COMBATANT` + `PURCHASE_CONTRACT`）
- **写能力（Effect）**：
  - 编制与部队：`division_template`、`add_units_to_division_template`、`delete_unit_template_and_units`、`country_lock_all_division_template`、`set_division_template_lock` / `cap`、`create_unit`、`delete_unit` / `delete_units` / `destroy_unit`、`damage_units`、`teleport_armies`、`load_oob` / `set_oob` / `set_air_oob` / `set_naval_oob`。
  - 经验与装备：`army/navy/air_experience`、`add_equipment_to_stockpile`、`create_equipment_variant`、`add_equipment_production`、`add_equipment_bonus`、`add_equipment_subsidy`、`send_equipment`、`create_production_license`、`create_purchase_contract` / `cancel_purchase_contract`、`create_ship` / `transfer_ship` / `destroy_ships` / `transfer_navy`、`create_railway_gun`。
- **读能力（Trigger）**：`num_divisions`、`has_army_size`、`has_army_manpower`、`has_navy_size`、`has_deployed_air_force_size`、`has_equipment`、`stockpile_ratio`、`has_template`、`has_template_containing_unit`、`divisions_in_state`、`strength_ratio`、`naval_strength_ratio`、`is_winning` / `is_attacker` / `is_defender` / `has_flanked_opponent` / `dig_in` / `armor` / `hardness`（后几项为 `COMBATANT` 战斗作用域）。

### 域 8：科研、学说、MIO 与特种计划（`COUNTRY` + `INDUSTRIAL_ORG` + `SPECIAL_PROJECT`）
- **写能力（Effect）**：
  - 科研与学说：`set_technology`、`add_tech_bonus`、`steal_random_tech_bonus`、`inherit_technology`、`add_research_slot` / `set_research_slots`、`set_grand_doctrine`、`set_sub_doctrine`、`add_doctrine_cost_reduction`、`add_mastery` / `add_daily_mastery` / `add_mastery_bonus`、`add_to_tech_sharing_group`。
  - MIO 军工组织（`INDUSTRIAL_ORG`）：`add/set_mio_funds`、`add/set_mio_size`、`add/set_mio_research_bonus`、`add/set_mio_task_capacity`、`complete_mio_trait`、`set_mio_icon` / `name_key`。
  - 特种计划与核武：`add_breakthrough_points`、`add_breakthrough_progress`、`complete_special_project`、`add_project_progress_ratio`、`complete_prototype_reward_option`、`add_nuclear_bombs`、`launch_nuke`。
- **读能力（Trigger）**：`has_tech`、`can_research`、`is_researching_technology`、`num_researched_technologies`、`has_doctrine`、`has_completed_subdoctrine`、`has_mastery` / `has_mastery_level`、`has_military_industrial_organization`、`is_mio_available`、`is_mio_trait_completed`、`is_special_project_completed`、`is_special_project_being_researched`、`has_breakthrough_points`、`num_of_nukes`。

### 域 9：谍报、行动、突袭与边境冲突（`COUNTRY` + `OPERATION` + `RAID_INSTANCE`）
- **写能力（Effect）**：
  - 谍报：`create_intelligence_agency`、`upgrade_intelligence_agency`、`add_intel`、`add_decryption`、`add_collaboration`、`create_operative_leader`、`capture_operative` / `free_operative` / `kill_operative` / `turn_operative`、`add_operation_token`。
  - 突袭与边境冲突：`start_border_war`、`set_border_war` / `set_border_war_data`、`finalize_border_war`、`cancel_border_war`、`raid_damage_units` / `raid_add_unit_experience` / `raid_reduce_project_progress_ratio`。
- **读能力（Trigger）**：`has_intelligence_agency`、`has_done_agency_upgrade`、`intel_level_over`、`compare_intel_with`、`network_strength`、`has_collaboration`、`is_running_operation`、`has_border_war` / `has_border_war_with`。

### 域 10：叙事流、生命周期钩子与 UI 触发（`COUNTRY` + 全局）
- **叙事触发**：`complete_national_focus` / `uncomplete_national_focus` / `unlock_national_focus`、`mark_focus_tree_layout_dirty`、`activate_decision` / `remove_decision` / `activate_mission` / `add_days_mission_timeout`、`country_event` / `news_event` / `state_event` / `unit_leader_event`、`set_power_balance` / `add_power_balance_value` / `add_power_balance_modifier`。
- **126 个 `on_actions` 钩子**：`on_startup`、`on_daily[_TAG]`、`on_weekly[_TAG]`、`on_monthly[_TAG]`、`on_state_control_changed`、`on_declare_war`、`on_war`、`on_peace`、`on_capitulation`、`on_annex`、`on_government_change`、`on_ruling_party_change`、`on_peaceconference_started/ended`、`on_army_leader_won_combat/level_up`、`on_mio_size_increased/tech_reseach_completed`、`on_operation_completed` 等。

---

## 第四讲：4484 个 Modifier 与 375 个 Dynamic Variable 的规律

### 4.1 为什么不需要背 4484 个 Modifier

`modifiers_documentation.md` 的 4484 个条目实际由两层组成：
1. **约 600 个独立核心修正**：分布在 `country`、`state`、`army`、`naval`、`air`、`politics`、`war_production`、`intelligence_agency`、`unit_leader`、`autonomy` 等 19 个分类中（如 `political_power_factor`、`consumer_goods_factor`、`industrial_capacity_factory`、`stability_factor`、`army_attack_factor`、`local_building_slots`）。
2. **42 组可预测的参数化模板**（贡献了近 3900 个条目）：
   - 建筑类：`production_speed_<Building>_factor`、`repair_speed_<Building>_factor`、`state_production_speed_<Building>_factor`、`production_cost_<Building>_factor`、`<Building>_max_level_terrain_limit`
   - 资源类（含 `coal`）：`country_resource_<Resource>`、`country_resource_cost_<Resource>`、`state_resource_<Resource>`、`temporary_state_resource_<Resource>`、`local_resources_<Resource>_factor`、`state_resources_<Resource>_factor`
   - 意识形态类：`<Ideology>_drift`、`<Ideology>_acceptance`、`<Ideology>_drift_from_guarantees`
   - 兵种与装备类：`experience_gain_<Unit>_combat_factor` / `mission_factor` / `training_factor`、`unit_<Unit>_design_cost_factor`、`<Equipment>_design_cost_factor`、`module_<EquipmentModule>_design_cost_factor`
   - 1.19 新系统类：`<Doctrine>_mastery_gain_factor`、`<Doctrine>_track_mastery_gain_factor`、`<SpecialProject>_speed_factor`、`<Operation>_cost/outcome/risk`、`trait_<Trait>_xp_gain_factor`

### 4.2 `dynamic_modifiers`：行为系统与引擎数值解耦的黄金桥梁

传统做法是用事件/决议频繁 `add_ideas` / `remove_ideas` / `swap_ideas`，既难维护又无法做连续数值。**现代做法**：
1. 在 `common/dynamic_modifiers/` 定义一个挂载到国家（或州/将领/特种计划）的 `dynamic_modifier`；
2. 修正值直接写**脚本变量名**（例如 `consumer_goods_factor = vd_mod_consumer_goods`）；
3. 开局挂载一次后，后续所有经济/内政计算只需改变量（每日自动重算，急需立即刷新时调 `force_update_dynamic_modifier = yes`）。

### 4.3 375 个只读 Dynamic Variables（直接读取 C++ 实时状态）

无需自己维护计数变量，引擎直接在 6 个作用域实时暴露了 **375 个只读动态变量**（可用于 Trigger 比较、Math Expressions 计算和本地化 `[?var]` 显示）：
- **Global (19)**：`date`、`year`、`num_days`、`difficulty`、`threat`、`countries`（数组）、`majors`（数组）、`states`（数组）、`ideology_groups`、`power_balance_value`、`pc_turn` 等。
- **Country (266)**：`political_power`、`stability`、`has_war_support`、`num_of_factories`、`num_of_civilian_factories`、`num_of_military_factories`、`manpower_k`、`fuel_k`、`command_power`、`faction_members`（数组）、`owned_states`（数组）、`controlled_states`（数组）、`subjects`（数组）、`enemies`（数组）、`ai_strategy_*@TAG`、`ai_attitude_*@TAG`、`opinion@TAG`、`modifier@<modifier_name>`（读取当前某项修正总和！）等。
- **State (22)**：`state_population`、`state_population_k`、`compliance`、`resistance`、`arms_factory_level`、`industrial_complex_level`、`infrastructure_level`、`building_level@<type>`、`owner`、`controller`、`core_countries`、`distance_to@<state_id>`。
- **Unit Leader (66) / MIO (8) / Special Project (3)**：`attack_level`、`num_battalions`、`funds`、`size`、`facility_state` 等。

---

## 第五讲：数值、性能、UI 与地图的工程硬边界

### 5.1 32 位定点数算术死墙
Clausewitz 所有变量底层是 **32 位有符号定点数（固定 3 位小数）**：
- 合法值域：**`[-2,147,483.648, +2,147,483.647]`**，最小精度 **`0.001`**。
- 若做宏观经济（如中国 GDP 或财政），直接用“元”做单位，哪怕乘以 `1.05` 也会静默溢出翻转成负数！**铁律：统一缩放到“百万/十亿”量纲，百分比计算先 `/ 100` 再 `* pct`。**

### 5.2 单线程性能模型
- `on_daily` 中遍历国家与州是帧率第一杀手；周期系统一律挂 `on_weekly` 或 `on_monthly`。
- 统计全图/阵营状态优先用 `collections`（C++ 遍历）替代 `every_country = { every_owned_state = { ... } }`。
- `scripted_gui` 必须声明 `dirty = <var>`，未声明 `dirty` 时引擎每帧重求值全部按钮/列表/属性，极易拖垮 FPS。

### 5.3 UI（`.gui` + `scripted_gui`）的真实能力与死墙
- **9 种 `context_type`**：`player_context`、`selected_country_context`、`selected_state_context`、`diplomacy_target_context`、`decision_category`、`diplomatic_action`、`national_focus_context`、`country_mapicon`、`state_mapicon`。
- **29 个原版可挂载 `parent_window_token`**：`top_bar`、`decision_tab`、`politics_tab`、`technology_tab`、`trade_tab`、`construction_tab`、`production_tab`、`deployment_tab`、`logistics_tab`、`diplomacy_tab`、`national_focus`、`selected_country_view`、`selected_state_view`、`*_ledger` 及各科技页签等。
- **可组合的 5 大黄金视图原语**（本仓库已在 `tools/slices/` 调通并校验）：
  1. 独立弹窗（`containerWindowType` + `moveable = yes`）
  2. 顶栏常驻按钮/数值条（`parent_window_token = top_bar`）
  3. 滚动动态表格（`verticalScrollbar = "right_vertical_slider"` + `gridboxtype` + `dynamic_lists`）
  4. 多帧进度条/仪表盘（`iconType` + `properties = { frame = <var> }`）
  5. 坐标散点画布（`dynamic_lists(change_scope=yes)` + `properties = { x = <var> y = <var> }`）
- **不可逾越的 UI 死墙**：**无可用自由文本/数字输入框**（数值输入用 `+1/+10/-1/-10` 按钮步进）、**无原生任意折线图/曲线**、**无拖放（Drag & Drop）**、**无鼠标悬停触发 Effect**（仅有 `pdx_tooltip` 文本提示）。

### 5.4 本地化管线（15 个对象 + 8 个 Formatter）
- 除 `KEY:0 "text"` 外，支持上下文属性读取 `[ROOT.GetName]`、`[Character.Owner.GetName]`、条件表达式 `[(OBJECT ? 'TRUE_KEY : 'FALSE_KEY)]`、变量格式化 `[?var|2Y]`（2 位小数黄色显示，支持 `+`/`-`/`%` 与颜色码 `G/R/Y/C`）、以及 8 个内置 Formatter（`advisor_desc|`、`idea_desc|`、`idea_name|`、`tech_effect|`、`character_name|`、`country_leader_desc|`、`country_culture|`、`building_state_modifier|`）。

### 5.5 地图拓扑不变式
`provinces.bmp`（必须 24 位无压缩 RGB）→ `definition.csv`（RGB 唯一映射 ID 与 `land/sea/lake`、`coastal`）→ `history/states/`（每个陆地 Province 必须且只能归属一个 State；VP 必须属于该 State）→ `map/strategicregions/`（无遗漏/无重分）→ `railways.txt`（路径在邻接图上连续）。禁止出现未注册杂色像素与四地共顶点 X-crossing。

---

## 第六讲：如何保证验证器/编译器本身是对的，以及如何使用这套体系

> **一个关键问题：自己写的校验器和编译器，凭什么保证它自己是对的？**

本仓库采用 **三层非循环校验** 来保证工具链本身不自说自话：

1. **第一层（单源抽取）**：所有白名单与 Enum 均由 [hoi4_grounding.py](file:///home/c6h4o2/dev/1947-Victory-Day/tools/hoi4_grounding.py) 直接解析游戏自带 `documentation/*.md` 与 `common/` 原版文件生成，禁止手工抄写 API 列表。
2. **第二层（对标原版 1.19.2 语料回归测试）**：用 [hoi4_verify.py](file:///home/c6h4o2/dev/1947-Victory-Day/tools/hoi4_verify.py) 直接扫描 Paradox 官方 1.19.2 原版全量脚本（`national_focus`、`dynamic_modifiers`、`scripted_guis` 等）。事实上，正是靠这一步才抓出了校验器早期漏掉的 `IF` 嵌套、`mio:` 作用域、`country_tag_aliases`（如 `SOU`）、`COUNTRY` 级建筑数量检查与 `prioritize` 语法。**对原版语料持续回归压测，是校验器唯一靠谱的“外部标尺”。**
3. **第三层（真实引擎运行态终审）**：静态检查能提前拦截 90%+ 的语法、作用域、API 幻觉、跨文件断链、BOM 与定点数溢出，但 C++ 引擎内部逻辑（如图片尺寸、GUI 坐标遮挡、运行期数值平衡）**必须由游戏 `-debug` 模式 + `error.log` 做最终签收**（即模块 5 运行态探针回路）。

### 你的日常指挥流程（不再写“许愿式 Prompt”）
1. **构思前先查边界**：读本讲义 + `python3 tools/hoi4_grounding.py query <关键词>` 确认机制是否存在于 1.19.2。
2. **下发声明式任务**：指定采用 **L1 IR 编译器**（[hoi4_ir_compiler.py](file:///home/c6h4o2/dev/1947-Victory-Day/tools/hoi4_ir_compiler.py) + [world_topology.json](file:///home/c6h4o2/dev/1947-Victory-Day/docs/hoi4-modding/world_topology.json)）或 **L2 黄金切片**（[tools/slices/](file:///home/c6h4o2/dev/1947-Victory-Day/tools/slices/README.md)），并附带 [CONTRACTS.md](file:///home/c6h4o2/dev/1947-Victory-Day/docs/hoi4-modding/CONTRACTS.md)。
3. **强制机器门禁验收**：要求 Agent 交差前运行 `hoi4_verify.py --strict`（与改地图时的 `hoi4_map_check.py`），**静态 0 报错后再开游戏实测**。
