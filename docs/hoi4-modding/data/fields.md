
### 国家历史（`history/countries`）

样本 352 个文件。

| 字段 | 次数 | 文件数 | 文件占比 | 取值样例 |
|---|---:|---:|---:|---|
| `recruit_character` | 3395 | 201 | 57% | `JOR_abdullah_bin_al_hussein` |
| `set_variable` | 1416 | 34 | 10% | `{ ... }` |
| `if` | 1006 | 193 | 55% | `{ ... }` |
| `set_technology` | 352 | 351 | 100% | `{ ... }` |
| `capital` | 351 | 351 | 100% | `455` |
| `set_popularities` | 343 | 343 | 97% | `{ ... }` |
| `set_politics` | 337 | 337 | 96% | `{ ... }` |
| `1939.1.1` | 331 | 252 | 72% | `{ ... }` |
| `IF` | 298 | 85 | 24% | `{ ... }` |
| `set_grand_doctrine` | 274 | 119 | 34% | `mass_assault` |
| `set_convoys` | 242 | 239 | 68% | `5` |
| `set_research_slots` | 157 | 157 | 45% | `3` |
| `oob` | 98 | 98 | 28% | `"ANG_1936"` |
| `set_stability` | 97 | 94 | 27% | `0.4` |
| `set_war_support` | 83 | 83 | 24% | `0.3` |
| `add_ideas` | 79 | 74 | 21% | `{ ... }` |
| `create_country_leader` | 76 | 35 | 10% | `{ ... }` |
| `create_equipment_variant` | 55 | 8 | 2% | `{ ... }` |
| `set_country_flag` | 30 | 25 | 7% | `monroe_doctrine` |
| `add_breakthrough_progress` | 20 | 8 | 2% | `{ ... }` |
| `add_dynamic_modifier` | 19 | 5 | 1% | `{ ... }` |
| `set_cosmetic_tag` | 13 | 13 | 4% | `JOR_emirate` |
| `add_to_faction` | 11 | 3 | 1% | `ENG` |
| `multiply_variable` | 10 | 2 | 1% | `{ ... }` |
| `add_opinion_modifier` | 6 | 4 | 1% | `{ ... }` |
| `add_equipment_to_stockpile` | 6 | 3 | 1% | `{ ... }` |
| `starting_train_buffer` | 6 | 6 | 2% | `4` |
| `every_core_state` | 5 | 5 | 1% | `{ ... }` |
| `set_party_name` | 5 | 3 | 1% | `{ ... }` |
| `add_command_power` | 4 | 4 | 1% | `20` |

### 州（`history/states` > state）

样本 1046 个文件。

| 字段 | 次数 | 文件数 | 文件占比 | 取值样例 |
|---|---:|---:|---:|---|
| `state_category` | 1050 | 1046 | 100% | `town` |
| `id` | 1046 | 1046 | 100% | `1` |
| `name` | 1046 | 1046 | 100% | `"STATE_1"` |
| `manpower` | 1046 | 1046 | 100% | `322900` |
| `history` | 1046 | 1046 | 100% | `{ ... }` |
| `provinces` | 1046 | 1046 | 100% | `{ ... }` |
| `local_supplies` | 1037 | 1037 | 99% | `0.0` |
| `resources` | 483 | 482 | 46% | `{ ... }` |
| `buildings_max_level_factor` | 334 | 334 | 32% | `1.000` |
| `impassable` | 19 | 19 | 2% | `yes` |
| `force_link_ownership_to` | 19 | 19 | 2% | `334` |

### 角色（`common/characters` > characters（块内））

样本 229 个文件。

| 字段 | 次数 | 文件数 | 文件占比 | 取值样例 |
|---|---:|---:|---:|---|
| `portraits` | 4758 | 229 | 100% | `{ ... }` |
| `advisor` | 3618 | 143 | 62% | `{ ... }` |
| `name` | 3398 | 174 | 76% | `"Kirill Bechvaya"` |
| `instance` | 776 | 36 | 16% | `{ ... }` |
| `corps_commander` | 585 | 62 | 27% | `{ ... }` |
| `country_leader` | 582 | 171 | 75% | `{ ... }` |
| `navy_leader` | 130 | 38 | 17% | `{ ... }` |
| `allowed_civil_war` | 100 | 5 | 2% | `{ ... }` |
| `scientist` | 97 | 21 | 9% | `{ ... }` |
| `field_marshal` | 95 | 50 | 22% | `{ ... }` |
| `gender` | 52 | 15 | 7% | `female` |

### 国策树（`common/national_focus` > focus_tree）

样本 75 个文件。

| 字段 | 次数 | 文件数 | 文件占比 | 取值样例 |
|---|---:|---:|---:|---|
| `focus` | 9398 | 63 | 84% | `{ ... }` |
| `id` | 63 | 63 | 84% | `afghanistan_tree` |
| `country` | 63 | 63 | 84% | `{ ... }` |
| `default` | 63 | 63 | 84% | `no` |
| `shared_focus` | 58 | 30 | 40% | `SSB_the_saadabad_pact` |
| `continuous_focus_position` | 54 | 53 | 71% | `{ ... }` |
| `shortcut` | 44 | 6 | 8% | `{ ... }` |
| `initial_show_position` | 24 | 24 | 32% | `{ ... }` |
| `inlay_window` | 2 | 2 | 3% | `{ ... }` |
| `reset_on_civilwar` | 1 | 1 | 1% | `no` |
| `alternate_icon_set` | 1 | 1 | 1% | `FOCUS_ICON_SET_HISTORICAL_KEY_FOCUS` |

### 国策节点（`common/national_focus` > focus）

样本 75 个文件。

| 字段 | 次数 | 文件数 | 文件占比 | 取值样例 |
|---|---:|---:|---:|---|
| `prerequisite` | 9918 | 63 | 84% | `{ ... }` |
| `icon` | 9429 | 63 | 84% | `GFX_focus_AFG_telegraph` |
| `cost` | 9399 | 63 | 84% | `5` |
| `id` | 9398 | 63 | 84% | `AFG_expand_telegraph_network` |
| `x` | 9398 | 63 | 84% | `-21` |
| `y` | 9398 | 63 | 84% | `0` |
| `completion_reward` | 9398 | 63 | 84% | `{ ... }` |
| `relative_position_id` | 9219 | 63 | 84% | `AFG_expand_telegraph_network` |
| `available` | 8829 | 63 | 84% | `{ ... }` |
| `search_filters` | 8187 | 63 | 84% | `{ ... }` |
| `ai_will_do` | 6534 | 59 | 79% | `{ ... }` |
| `bypass` | 5560 | 62 | 83% | `{ ... }` |
| `available_if_capitulated` | 5145 | 52 | 69% | `yes` |
| `cancel_if_invalid` | 3692 | 54 | 72% | `yes` |
| `continue_if_invalid` | 3665 | 45 | 60% | `no` |
| `mutually_exclusive` | 2341 | 63 | 84% | `{ ... }` |
| `will_lead_to_war_with` | 758 | 39 | 52% | `RAJ` |
| `offset` | 546 | 32 | 43% | `{ ... }` |
| `allow_branch` | 469 | 39 | 52% | `{ ... }` |
| `complete_tooltip` | 361 | 34 | 45% | `{ ... }` |
| `dynamic` | 104 | 27 | 36% | `yes` |
| `select_effect` | 69 | 14 | 19% | `{ ... }` |
| `overlay` | 24 | 3 | 4% | `GFX_focus_fast_overlay_generic_clock` |
| `alternate_icon` | 22 | 1 | 1% | `GFX_focus_GER_the_four_year_plan_historical` |
| `cancel` | 20 | 6 | 8% | `{ ... }` |
| `text_icon` | 20 | 1 | 1% | `GER_inner_circle_focus_style` |
| `enable_automatic_bypass` | 19 | 7 | 9% | `no` |
| `historical_ai` | 10 | 6 | 8% | `{ ... }` |
| `bypass_effect` | 9 | 5 | 7% | `{ ... }` |
| `text` | 5 | 4 | 5% | `PRC_form_the_academy_of_sciences` |

### 国家事件（`events` > country_event）

样本 121 个文件。

| 字段 | 次数 | 文件数 | 文件占比 | 取值样例 |
|---|---:|---:|---:|---|
| `option` | 8754 | 108 | 89% | `{ ... }` |
| `desc` | 5874 | 108 | 89% | `denmark_political_events.1.desc` |
| `id` | 5800 | 111 | 92% | `denmark_political_events.1` |
| `title` | 5683 | 108 | 89% | `denmark_political_events.1.t` |
| `picture` | 5626 | 107 | 88% | `GFX_report_event_DEN_danish_politics` |
| `is_triggered_only` | 5462 | 105 | 87% | `yes` |
| `fire_only_once` | 1314 | 72 | 60% | `yes` |
| `immediate` | 768 | 76 | 63% | `{ ... }` |
| `trigger` | 580 | 76 | 63% | `{ ... }` |
| `mean_time_to_happen` | 298 | 65 | 54% | `{ ... }` |
| `hidden` | 179 | 49 | 40% | `yes` |
| `hours` | 11 | 3 | 2% | `1` |
| `Picture` | 8 | 3 | 2% | `GFX_report_event_generic_sign_treaty2` |
| `minor_flavor` | 6 | 1 | 1% | `yes` |
| `after` | 5 | 2 | 2% | `{ ... }` |
| `days` | 4 | 3 | 2% | `8` |
| `timeout_days` | 3 | 1 | 1% | `6` |
| `random_days` | 3 | 2 | 2% | `4` |
| `major` | 2 | 1 | 1% | `yes` |
| `Hidden` | 2 | 1 | 1% | `yes` |

### 新闻事件（`events` > news_event）

样本 121 个文件。

| 字段 | 次数 | 文件数 | 文件占比 | 取值样例 |
|---|---:|---:|---:|---|
| `option` | 2032 | 32 | 26% | `{ ... }` |
| `id` | 1055 | 79 | 65% | `aat_news.120` |
| `desc` | 736 | 32 | 26% | `aat_news.1.desc` |
| `title` | 667 | 32 | 26% | `aat_news.1.t` |
| `picture` | 663 | 32 | 26% | `GFX_news_event_generic_sign_treaty3` |
| `major` | 621 | 29 | 24% | `yes` |
| `is_triggered_only` | 593 | 32 | 26% | `yes` |
| `hours` | 204 | 39 | 32% | `12` |
| `days` | 156 | 35 | 29% | `12` |
| `immediate` | 112 | 9 | 7% | `{ ... }` |
| `trigger` | 101 | 7 | 6% | `{ ... }` |
| `mean_time_to_happen` | 72 | 6 | 5% | `{ ... }` |
| `fire_for_sender` | 36 | 2 | 2% | `no` |
| `fire_only_once` | 32 | 5 | 4% | `yes` |
| `random_days` | 25 | 5 | 4% | `5` |
| `random_hours` | 21 | 5 | 4% | `2` |
| `hidden` | 8 | 4 | 3% | `no` |
| `show_major` | 5 | 1 | 1% | `{ ... }` |

### 理念（`common/ideas` > idea）

样本 209 个文件。

| 字段 | 次数 | 文件数 | 文件占比 | 取值样例 |
|---|---:|---:|---:|---|

### on_action 集合（`common/on_actions` > on_actions）

样本 15 个文件。

| 字段 | 次数 | 文件数 | 文件占比 | 取值样例 |
|---|---:|---:|---:|---|
| `on_state_control_changed` | 14 | 13 | 87% | `{ ... }` |
| `on_startup` | 13 | 12 | 80% | `{ ... }` |
| `on_declare_war` | 13 | 10 | 67% | `{ ... }` |
| `on_capitulation` | 12 | 12 | 80% | `{ ... }` |
| `on_release_as_puppet` | 11 | 8 | 53% | `{ ... }` |
| `on_war_relation_added` | 10 | 10 | 67% | `{ ... }` |
| `on_offer_join_faction` | 9 | 9 | 60% | `{ ... }` |
| `on_civil_war_end` | 9 | 9 | 60% | `{ ... }` |
| `on_puppet` | 9 | 9 | 60% | `{ ... }` |
| `on_peaceconference_ended` | 9 | 9 | 60% | `{ ... }` |
| `on_ruling_party_change` | 9 | 9 | 60% | `{ ... }` |
| `on_subject_free` | 8 | 6 | 40% | `{ ... }` |
| `on_leave_faction` | 7 | 7 | 47% | `{ ... }` |
| `on_join_faction` | 7 | 7 | 47% | `{ ... }` |
| `on_annex` | 7 | 7 | 47% | `{ ... }` |
| `on_war` | 6 | 6 | 40% | `{ ... }` |
| `on_peace` | 6 | 6 | 40% | `{ ... }` |
| `on_capitulation_immediate` | 5 | 5 | 33% | `{ ... }` |
| `on_subject_annexed` | 5 | 5 | 33% | `{ ... }` |
| `on_release_as_free` | 5 | 4 | 27% | `{ ... }` |
| `on_civil_war_end_before_annexation` | 5 | 4 | 27% | `{ ... }` |
| `on_send_volunteers` | 5 | 5 | 33% | `{ ... }` |
| `on_new_term_election` | 4 | 4 | 27% | `{ ... }` |
| `on_create_faction` | 4 | 4 | 27% | `{ ... }` |
| `on_exile_government_reinstated` | 4 | 4 | 27% | `{ ... }` |
| `on_nuke_drop` | 3 | 3 | 20% | `{ ... }` |
| `on_uncapitulation` | 3 | 3 | 20% | `{ ... }` |
| `on_government_change` | 3 | 3 | 20% | `{ ... }` |
| `on_liberate` | 3 | 3 | 20% | `{ ... }` |
| `on_unit_leader_promote_from_ranks_green` | 2 | 2 | 13% | `{ ... }` |

### 书签（`common/bookmarks` > bookmark）

样本 2 个文件。

| 字段 | 次数 | 文件数 | 文件占比 | 取值样例 |
|---|---:|---:|---:|---|
| `RAJ` | 4 | 2 | 100% | `{ ... }` |
| `HUN` | 4 | 2 | 100% | `{ ... }` |
| `BEL` | 4 | 2 | 100% | `{ ... }` |
| `GER` | 3 | 2 | 100% | `{ ... }` |
| `JAP` | 3 | 2 | 100% | `{ ... }` |
| `FIN` | 3 | 2 | 100% | `{ ... }` |
| `DEN` | 3 | 2 | 100% | `{ ... }` |
| `name` | 2 | 2 | 100% | `"BLITZKRIEG_NAME"` |
| `desc` | 2 | 2 | 100% | `"BLITZKRIEG_DESC"` |
| `date` | 2 | 2 | 100% | `1939.8.14.12` |
| `picture` | 2 | 2 | 100% | `"GFX_select_date_1939"` |
| `default_country` | 2 | 2 | 100% | `"GER"` |
| `"---"` | 2 | 2 | 100% | `{ ... }` |
| `"CAN"` | 2 | 2 | 100% | `{ ... }` |
| `"AST"` | 2 | 2 | 100% | `{ ... }` |
| `"NZL"` | 2 | 2 | 100% | `{ ... }` |
| `"SAF"` | 2 | 2 | 100% | `{ ... }` |
| `"ROM"` | 2 | 2 | 100% | `{ ... }` |
| `"YUG"` | 2 | 2 | 100% | `{ ... }` |
| `"CHI"` | 2 | 2 | 100% | `{ ... }` |
| `"PRC"` | 2 | 2 | 100% | `{ ... }` |
| `"MAN"` | 2 | 2 | 100% | `{ ... }` |
| `"GXC"` | 2 | 2 | 100% | `{ ... }` |
| `"YUN"` | 2 | 2 | 100% | `{ ... }` |
| `"XSM"` | 2 | 2 | 100% | `{ ... }` |
| `"SIK"` | 2 | 2 | 100% | `{ ... }` |
| `"MEX"` | 2 | 2 | 100% | `{ ... }` |
| `"HOL"` | 2 | 2 | 100% | `{ ... }` |
| `"SPR"` | 2 | 2 | 100% | `{ ... }` |
| `"POR"` | 2 | 2 | 100% | `{ ... }` |

### sprite 定义（`interface` > spriteTypes）

样本 160 个文件。

| 字段 | 次数 | 文件数 | 文件占比 | 取值样例 |
|---|---:|---:|---:|---|
| `spriteType` | 15527 | 136 | 85% | `{ ... }` |
| `SpriteType` | 8179 | 31 | 19% | `{ ... }` |
| `frameAnimatedSpriteType` | 158 | 36 | 22% | `{ ... }` |
| `corneredTileSpriteType` | 149 | 42 | 26% | `{ ... }` |
| `progressbartype` | 99 | 36 | 22% | `{ ... }` |
| `textSpriteType` | 68 | 16 | 10% | `{ ... }` |
| `maskedShieldType` | 13 | 5 | 3% | `{ ... }` |
| `pieChartType` | 5 | 3 | 2% | `{ ... }` |
| `circularProgressBarType` | 4 | 4 | 2% | `{ ... }` |
| `progressBarType` | 4 | 1 | 1% | `{ ... }` |
| `LineChartType` | 3 | 3 | 2% | `{ ... }` |
| `cursor_offset` | 1 | 1 | 1% | `{ ... }` |
| `textspriteType` | 1 | 1 | 1% | `{ ... }` |
