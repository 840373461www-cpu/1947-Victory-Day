# 效果 / 触发器 / 修正 索引（Operation Postern v1.19.2.0.a729 (d245)）

从游戏自带文档生成（`<游戏目录>/documentation/*.md`）。这里只有名字，参数与示例去原文档查。

| 类别 | 数量 | 作用域数 | 原文档 |
|---|---:|---:|---|
| 效果 effect | 593 | 10 | `effects_documentation.md` |
| 触发器 trigger | 640 | 13 | `triggers_documentation.md` |
| 修正 modifier | 1136 | 19 | `modifiers_documentation.md` |

## 效果 effect

### COUNTRY（323）

```
activate_advisor                  activate_decision                 activate_mission                  activate_mission_tooltip          activate_shine_on_focus
activate_targeted_decision        add_ace                           add_advisor_role                  add_ai_strategy                   add_autonomy_ratio
add_autonomy_score                add_breakthrough_points           add_breakthrough_progress         add_cic                           add_civil_war_target
add_collaboration                 add_command_power                 add_contested_owner               add_corps_commander_role          add_country_leader_role
add_country_leader_trait          add_daily_mastery                 add_days_mission_timeout          add_days_remove                   add_decryption
add_design_template_bonus         add_doctrine_cost_reduction       add_dynamic_modifier              add_equipment_bonus               add_equipment_production
add_equipment_subsidy             add_equipment_to_stockpile        add_faction_goal                  add_faction_goal_slot             add_faction_influence_ratio
add_faction_influence_score       add_faction_initiative            add_faction_power_projection      add_field_marshal_role            add_fuel
add_ideas                         add_intel                         add_legitimacy                    add_manpower                      add_mastery
add_mastery_bonus                 add_mines                         add_mio_policy_cooldown           add_mio_policy_cost               add_named_threat
add_naval_commander_role          add_nuclear_bombs                 add_offsite_building              add_operation_token               add_opinion_modifier
add_political_power               add_popularity                    add_relation_modifier             add_relation_rule_override        add_research_slot
add_resource                      add_scaled_political_power        add_scientist_role                add_stability                     add_state_claim
add_state_core                    add_tech_bonus                    add_threat                        add_timed_idea                    add_to_faction
add_to_tech_sharing_group         add_to_war                        add_trait                         add_unit_bonus                    add_units_to_division_template
add_war_support                   ai_message                        air_experience                    annex_country                     army_experience
become_exiled_in                  break_embargo                     capture_operative                 career_profile_step_missiolini    character_list_tooltip
clear_division_template_cap       clear_rule                        clr_country_flag                  complete_national_focus           complete_special_project
country_event                     country_lock_all_division_template  create_colonial_division_template  create_corps_commander            create_country_leader
create_equipment_variant          create_faction                    create_faction_from_template      create_field_marshal              create_import
create_intelligence_agency        create_navy_leader                create_operative_leader           create_production_license         create_ship
create_wargoal                    damage_building                   deactivate_advisor                deactivate_shine_on_focus         declare_war_on
delete_unit                       delete_unit_template_and_units    delete_units                      destroy_ships                     diplomatic_relation
dismantle_faction                 division_template                 drop_cosmetic_tag                 end_exile                         end_puppet
every_allied_country              every_army_leader                 every_character                   every_controlled_state            every_core_state
every_country_division            every_country_with_original_tag   every_enemy_country               every_faction_member              every_military_industrial_organization
every_navy_leader                 every_neighbor_country            every_occupied_country            every_operative                   every_other_country
every_owned_state                 every_subject_country             every_unit_leader                 force_update_dynamic_modifier     free_operative
free_random_operative             generate_character                generate_scientist_character      get_highest_scored_country        get_highest_scored_country_temp
get_sorted_scored_countries       get_sorted_scored_countries_temp  get_supply_vehicles               get_supply_vehicles_temp          give_guarantee
give_market_access                give_military_access              give_resource_rights              global_every_army_leader          goto_province
hold_election                     inherit_technology                kill_country_leader               kill_ideology_leader              kill_operative
launch_nuke                       leave_faction                     load_focus_tree                   load_oob                          mark_focus_tree_layout_dirty
mark_technology_tree_layout_dirty  modify_building_resources         modify_country_flag               modify_tech_sharing_bonus         modify_timed_idea
navy_experience                   news_event                        party_leader                      print_variables                   promote_character
puppet                            random_allied_country             random_army_leader                random_character                  random_controlled_state
random_core_state                 random_country_division           random_enemy_country              random_military_industrial_organization  random_navy_leader
random_neighbor_country           random_occupied_country           random_operative                  random_owned_controlled_state     random_owned_state
random_purchase_contract          random_subject_country            random_unit_leader                recall_attache                    recall_volunteers_from
recruit_character                 reduce_focus_completion_cost      release                           release_autonomy                  release_captured_generals_from
release_on_controlled             release_puppet                    release_puppet_on_controlled      remove_advisor_role               remove_building
remove_civil_war_target           remove_contested_owner            remove_country_leader_role        remove_country_leader_trait       remove_decision
remove_decision_on_cooldown       remove_dynamic_modifier           remove_faction_goal               remove_from_faction               remove_from_tech_sharing_group
remove_ideas                      remove_ideas_with_trait           remove_mission                    remove_operation_token            remove_opinion_modifier
remove_power_balance              remove_relation_modifier          remove_relation_rule_override     remove_resource_rights            remove_scientist_role
remove_state_claim                remove_state_core                 remove_targeted_decision          remove_trait                      remove_unit_leader
remove_unit_leader_role           remove_wargoal                    reserve_dynamic_country           retire_character                  retire_country_leader
retire_ideology_leader            reverse_add_opinion_modifier      scoped_play_song                  scoped_sound_effect               select_tech_tree_icon_origin
send_embargo                      send_equipment                    send_equipment_fraction           set_air_oob                       set_autonomy
set_can_be_fired_in_advisor_role  set_capital                       set_character_name                set_collaboration                 set_cosmetic_tag
set_country_flag                  set_country_leader_description    set_country_leader_ideology       set_country_leader_name           set_country_leader_portrait
set_division_force_allow_recruiting  set_division_template_cap         set_division_template_lock        set_equipment_fraction            set_equipment_version_number
set_faction_leader                set_faction_manifest              set_faction_member_upgrade_min    set_faction_name                  set_faction_rule
set_faction_spymaster             set_faction_upgrade               set_fuel                          set_fuel_ratio                    set_grand_doctrine
set_keyed_oob                     set_legitimacy                    set_major                         set_mio_policy_cooldown           set_mio_policy_cost
set_nationality                   set_naval_oob                     set_occupation_law                set_occupation_law_where_available  set_oob
set_party_name                    set_party_rule                    set_political_party               set_political_power               set_politics
set_popularities                  set_portraits                     set_power_balance                 set_province_controller           set_relation_rule
set_research_slots                set_rule                          set_stability                     set_state_controller              set_state_owner
set_sub_doctrine                  set_technology                    set_truce                         set_war_support                   show_ideas_tooltip
show_mio_tooltip                  show_unit_leaders_tooltip         start_civil_war                   start_peace_conference            state_event
steal_random_tech_bonus           swap_ideas                        swap_ruler_traits                 teleport_railway_guns_to_deploy_province  transfer_navy
transfer_ship                     transfer_state                    transfer_units_fraction           turn_operative                    uncomplete_national_focus
unlock_decision_category_tooltip  unlock_decision_tooltip           unlock_military_industrial_organization_tooltip  unlock_national_focus             unlock_subunit
unlock_tactic                     upgrade_intelligence_agency       white_peace
```

### STATE（58）

```
activate_targeted_decision        add_building_construction         add_claim_by                      add_compliance                    add_contested_owner
add_core_of                       add_dynamic_modifier              add_extra_state_shared_building_slots  add_manpower                      add_province_modifier
add_resistance                    add_resistance_target             add_resource                      add_state_modifier                cancel_resistance
clr_state_flag                    construct_building_in_random_province  damage_building                   every_neighbor_state              every_state_division
force_disable_resistance          force_enable_resistance           force_update_dynamic_modifier     modify_state_flag                 print_variables
raid_reduce_project_progress_ratio  random_neighbor_state             random_state_division             remove_building                   remove_claim_by
remove_contested_owner            remove_core_of                    remove_dynamic_modifier           remove_province_modifier          remove_resistance_target
remove_targeted_decision          reset_state_name                  set_border_war                    set_building_level                set_compliance
set_demilitarized_zone            set_faction_name                  set_garrison_strength             set_occupation_law                set_occupation_law_where_available
set_resistance                    set_state_category                set_state_controller_to           set_state_flag                    set_state_name
set_state_owner_to                set_state_province_controller     start_resistance                  state_event                       strategic_province_location
strategic_state_location          teleport_armies                   transfer_state_to
```

### CHARACTER（68）

```
add_advisor_role                  add_attack                        add_coordination                  add_corps_commander_role          add_country_leader_role
add_country_leader_trait          add_defense                       add_dynamic_modifier              add_field_marshal_role            add_logistics
add_maneuver                      add_max_trait                     add_nationality                   add_naval_commander_role          add_planning
add_random_trait                  add_scientist_level               add_scientist_role                add_scientist_trait               add_scientist_xp
add_skill_level                   add_timed_unit_leader_trait       add_trait                         add_unit_leader_trait             boost_planning
capture_operative                 clr_character_flag                clr_unit_leader_flag              demote_leader                     force_operative_leader_into_hiding
force_update_dynamic_modifier     free_operative                    gain_xp                           harm_operative_leader             injure_scientist_for_days
kill_operative                    modify_character_flag             modify_unit_leader_flag           operative_leader_event            print_variables
promote_character                 promote_leader                    release_from_captivity            remove_advisor_role               remove_country_leader_role
remove_country_leader_trait       remove_dynamic_modifier           remove_exile_tag                  remove_scientist_role             remove_trait
remove_unit_leader                remove_unit_leader_role           remove_unit_leader_trait          replace_unit_leader_trait         retire
set_can_be_fired_in_advisor_role  set_character_flag                set_character_name                set_leader_description            set_leader_name
set_leader_portrait               set_nationality                   set_portraits                     set_unit_leader_flag              supply_units
swap_country_leader_traits        turn_operative                    unit_leader_event
```

### STRATEGIC_REGION（1）

```
add_region_efficiency
```

### OPERATION（3）

```
every_operative                   execute_operation_coordinated_strike  random_operative
```

### SPECIAL_PROJECT（8）

```
add_dynamic_modifier              add_project_progress_ratio        clr_project_flag                  complete_prototype_reward_option  force_update_dynamic_modifier
modify_project_flag               remove_dynamic_modifier           set_project_flag
```

### INDUSTRIAL_ORG（24）

```
add_mio_design_team_assign_cost   add_mio_design_team_change_cost   add_mio_funds                     add_mio_funds_gain_factor         add_mio_industrial_manufacturer_assign_cost
add_mio_research_bonus            add_mio_size                      add_mio_size_up_requirement_factor  add_mio_task_capacity             clr_mio_flag
complete_mio_trait                modify_mio_flag                   set_mio_design_team_assign_cost   set_mio_design_team_change_cost   set_mio_flag
set_mio_funds                     set_mio_funds_gain_factor         set_mio_icon                      set_mio_industrial_manufacturer_assign_cost  set_mio_name_key
set_mio_research_bonus            set_mio_size_up_requirement_factor  set_mio_task_capacity             unlock_mio_trait_tooltip
```

### PURCHASE_CONTRACT（1）

```
cancel_purchase_contract
```

### RAID_INSTANCE（3）

```
add_raid_history_entry            raid_add_unit_experience          raid_damage_units
```

### any（104）

```
add_power_balance_modifier        add_power_balance_value           add_state_resistance_compliance_modifier  add_to_array                      add_to_temp_array
add_to_temp_variable              add_to_variable                   add_victory_points                build_railway                     cancel_border_war
capture_by                        change_tag_from                   clamp_temp_variable               clamp_variable                    clear_array
clear_global_event_target         clear_global_event_targets        clear_temp_array                  clear_variable                    clr_global_flag
create_dynamic_country            create_entity                     create_purchase_contract          create_railway_gun                create_unit
custom_effect_tooltip             custom_override_tooltip           damage_units                      destroy_entity                    divide_temp_variable
divide_variable                   effect_tooltip                    event_option_tooltip              every_active_scientist            every_collection_element
every_country                     every_possible_country            every_purchase_contract           every_scientist                   every_state
finalize_border_war               find_highest_in_array             find_lowest_in_array              for_each_loop                     for_each_scope_loop
for_loop_effect                   force_update_map_mode             goto_state                        hidden_effect                     if
log                               meta_effect                       modify_global_flag                modulo_temp_variable              modulo_variable
multiply_temp_variable            multiply_variable                 play_song                         random                            random_active_scientist
random_country                    random_country_with_original_tag  random_list                       random_other_country              random_scientist
random_scope_in_array             random_state                      randomize_temp_variable           randomize_variable                randomize_weather
remove_all_power_balance_modifiers  remove_from_array                 remove_from_temp_array            remove_power_balance_modifier     remove_state_resistance_compliance_modifier
reset_province_name               resize_array                      resize_temp_array                 round_temp_variable               round_variable
save_event_target_as              save_global_event_target_as       set_border_war_data               set_entity_animation              set_entity_movement
set_entity_position               set_entity_rotation               set_entity_scale                  set_faction_military_unlocked     set_faction_research_unlocked
set_global_flag                   set_power_balance_gfx             set_province_name                 set_temp_variable                 set_temp_variable_to_random
set_variable                      set_variable_to_random            set_victory_points                sound_effect                      start_border_war
subtract_from_temp_variable       subtract_from_variable            unlock_mio_policy_tooltip         while_loop_effect
```

## 触发器 trigger

### COUNTRY（336）

```
agency_upgrade_number             ai_has_role_division              ai_has_role_template              ai_irrationality                  ai_liberate_desire
ai_wants_divisions                all_active_scientist              all_allied_country                all_army_leader                   all_character
all_controlled_state              all_core_state                    all_enemy_country                 all_guaranteed_country            all_military_industrial_organization
all_navy_leader                   all_neighbor_country              all_occupied_country              all_operative_leader              all_owned_state
all_purchase_contracts            all_scientists                    all_subject_countries             all_unit_leader                   alliance_naval_strength_ratio
alliance_strength_ratio           amount_manpower_in_deployment_queue  amount_research_slots             amount_taken_ideas                any_active_scientist
any_allied_country                any_army_leader                   any_character                     any_claim                         any_controlled_state
any_core_state                    any_country_division              any_enemy_country                 any_guaranteed_country            any_home_area_neighbor_country
any_military_industrial_organization  any_navy_leader                   any_neighbor_country              any_occupied_country              any_operative_leader
any_owned_state                   any_purchase_contract             any_scientist                     any_subject_country               any_unit_leader
any_war_score                     army_manpower_in_state            building_count_trigger            can_assign_supportive_scientist_to_faction  can_be_country_leader
can_declare_war_on                can_research                      casualties                        casualties_inflicted_by           casualties_k
civilwar_target                   command_power                     command_power_daily               compare_autonomy_progress_ratio   compare_autonomy_state
compare_ideology_with_faction     compare_intel_with                conscription_ratio                controls_province                 controls_state
convoy_threat                     core_compliance                   core_resistance                   count_in_collection               current_conscription_amount
days_since_capitulated            decryption_progress               divisions_in_border_state         divisions_in_state                enemies_naval_strength_ratio
enemies_strength_ratio            energy_ratio                      estimated_intel_max_armor         estimated_intel_max_piercing      exists
faction_goal_fulfillment          faction_influence_rank            faction_influence_ratio           faction_influence_score           faction_manifest_fulfillment
faction_power_projection          faction_upgrade_level             fighting_army_strength_ratio      focus_progress                    foreign_manpower
fuel_ratio                        garrison_manpower_need            get_highest_scored_country_temp   get_sorted_scored_countries_temp  get_supply_vehicles_temp
gives_military_access_to          has_active_mission                has_active_rule                   has_added_tension_amount          has_air_experience
has_allowed_idea_with_traits      has_annex_war_goal                has_any_captured_general          has_any_general_captured_by       has_any_grand_doctrine
has_any_license                   has_any_power_balance             has_army_experience               has_army_manpower                 has_army_size
has_attache                       has_attache_from                  has_autonomy_state                has_available_idea_with_traits    has_bombing_war_support
has_border_war                    has_border_war_with               has_breakthrough_points           has_built                         has_capitulated
has_captured_operative            has_casualties_war_support        has_character                     has_civil_war                     has_collaboration
has_completed_faction_goal        has_completed_focus               has_completed_goal                has_completed_subdoctrine         has_completed_track
has_contested_owner               has_convoys_war_support           has_core_occupation_modifier      has_cosmetic_tag                  has_country_custom_difficulty_setting
has_country_flag                  has_country_leader                has_country_leader_ideology       has_country_leader_with_trait     has_damaged_buildings
has_decision                      has_defensive_war                 has_defensive_war_with            has_deployed_air_force_size       has_design_based_on
has_doctrine                      has_done_agency_upgrade           has_dynamic_modifier              has_elections                     has_enemy_naval_control
has_enough_influence_for_leadership  has_equipment                     has_facility_specialization       has_faction_goal                  has_faction_military_unlocked
has_faction_research_unlocked     has_faction_template              has_finished_collecting_for_operation  has_focus_tree                    has_fuel
has_full_control_of_state         has_government                    has_guaranteed                    has_idea                          has_idea_with_trait
has_industry_to_become_leader     has_intelligence_agency           has_legitimacy                    has_license                       has_manpower
has_manpower_for_recruit_change_to  has_manpower_to_become_leader     has_market_access_with            has_mastery                       has_mastery_level
has_military_access_to            has_military_industrial_organization  has_mined                         has_mines                         has_naval_control
has_naval_invasion_against_state  has_navy_experience               has_navy_size                     has_non_aggression_pact_with      has_offensive_war
has_offensive_war_with            has_offensive_war_without_friend  has_operation_token               has_opinion                       has_opinion_modifier
has_political_power               has_power_balance                 has_relation_modifier             has_resources_in_collection       has_resources_in_country
has_resources_rights              has_scientist_specialization      has_shine_effect_on_focus         has_stability                     has_subdoctrine_in_track
has_subject                       has_tactic                        has_tech                          has_tech_bonus                    has_template
has_template_ai_majority_unit     has_template_containing_unit      has_template_majority_unit        has_terrain                       has_truce_with
has_unit_leader                   has_volunteers_amount_from        has_war                           has_war_support                   has_war_together_with
has_war_with                      has_war_with_major                has_war_with_wargoal_against      has_wargoal_against               hidden_trigger
ic_ratio                          ideology_support_trigger          intel_level_over                  is_active_decryption_bonuses_enabled  is_ai
is_ally_with                      is_cryptology_department_active   is_decrypting                     is_dynamic_country                is_embargoed_by
is_embargoing                     is_exile_host                     is_exiled_in                      is_faction_leader                 is_female
is_fully_decrypted                is_government_in_exile            is_guaranteed_by                  is_hosting_exile                  is_in_faction
is_in_faction_with                is_in_peace_conference            is_in_tech_sharing_group          is_justifying_wargoal_against     is_leader_visible
is_lend_leasing                   is_licensing_any_to               is_licensing_to                   is_major                          is_neighbor_of
is_on_same_continent_as           is_owner_neighbor_of              is_preparing_operation            is_puppet                         is_puppet_of
is_researching_technology         is_running_operation              is_special_project_being_researched  is_special_project_completed      is_spymaster
is_staging_coup                   is_subject                        is_subject_of                     is_target_of_coup                 land_doctrine_level
longest_war_length                manpower_per_military_factory     meta_trigger                      mine_threat                       naval_strength_comparison
naval_strength_ratio              network_national_coverage         network_strength                  num_battalions_in_states          num_divisions
num_divisions_in_states           num_faction_members               num_fake_intel_divisions          num_finished_operations           num_free_operative_slots
num_nukes_being_dropped           num_nukes_left_to_drop            num_occupied_states               num_of_available_civilian_factories  num_of_available_military_factories
num_of_available_naval_factories  num_of_civilian_factories         num_of_civilian_factories_available_for_projects  num_of_controlled_factories       num_of_controlled_states
num_of_factories                  num_of_military_factories         num_of_naval_factories            num_of_nukes                      num_of_operatives
num_of_owned_factories            num_of_supply_nodes               num_operative_slots               num_planes_stationed_in_regions   num_researched_technologies
num_subjects                      num_tech_sharing_groups           occupation_law                    original_research_slots           original_tag
owns_any_state_of                 owns_state                        pc_current_score                  pc_is_forced_government           pc_is_forced_government_by
pc_is_forced_government_to        pc_is_liberated                   pc_is_loser                       pc_is_on_same_side_as             pc_is_on_winning_side
pc_is_puppeted                    pc_is_puppeted_by                 pc_is_winner                      pc_total_score                    political_power_daily
political_power_growth            received_expeditionary_forces     resource_count_trigger            ships_in_area                     ships_in_state_ports
stockpile_ratio                   strength_ratio                    surrender_progress                tag                               target_conscription_amount
war_length_with
```

### STATE（63）

```
all_claimant                      all_neighbor_state                any_country_with_core             any_neighbor_state                any_province_building_level
any_state_division                area                              building_count_trigger            can_construct_building            compliance
compliance_speed                  days_since_last_strategic_bombing  distance_to                       free_building_slots               has_active_resistance
has_border_war                    has_border_war_with               has_contested_owner               has_dynamic_modifier              has_occupation_modifier
has_resistance                    has_resources_amount              has_resources_rights              has_state_category                has_state_flag
hidden_trigger                    impassable                        is_border_conflict                is_capital                        is_claimed_by
is_coastal                        is_controlled_by                  is_core_of                        is_demilitarized_zone             is_fully_controlled_by
is_in_home_area                   is_island_state                   is_on_continent                   is_on_same_continent_as           is_one_state_island
is_owned_and_controlled_by        is_owned_by                       meta_trigger                      non_damaged_building_level        num_owned_neighbour_states
occupation_law                    occupied_country_tag              pc_does_state_stack_demilitarized  pc_does_state_stack_dismantled    pc_is_state_claimed
pc_is_state_claimed_and_taken_by  pc_is_state_claimed_by            pc_is_state_outside_influence_for_winner  region                            resistance
resistance_speed                  resistance_target                 resource_count_trigger            state                             state_and_terrain_strategic_value
state_population                  state_population_k                state_strategic_value
```

### CHARACTER（64）

```
advisor_can_be_fired              attack_skill_level                average_stats                     can_be_captured                   can_be_country_leader
can_select_trait                  defense_skill_level               has_ability                       has_advisor_role                  has_air_ledger
has_army_ledger                   has_character_flag                has_dynamic_modifier              has_id                            has_ideology
has_ideology_group                has_nationality                   has_navy_ledger                   has_scientist_level               has_trait
has_unit_leader_flag              hidden_trigger                    is_active_scientist               is_advisor                        is_air_chief
is_army_chief                     is_army_leader                    is_assigned                       is_border_war                     is_character
is_character_slot                 is_corps_commander                is_country_leader                 is_exiled_leader                  is_exiled_leader_from
is_female                         is_field_marshal                  is_general_captured               is_high_command                   is_hired_as_advisor
is_in_state                       is_leading_army                   is_leading_army_group             is_leading_army_in_province       is_leading_volunteer_group
is_leading_volunteer_group_with_original_country  is_navy_chief                     is_navy_leader                    is_operative                      is_operative_captured
is_political_advisor              is_promoted_from_unit             is_scientist_injured              is_theorist                       is_unit_leader
logistics_skill_level             meta_trigger                      not_already_hired_except_as       num_units                         operative_leader_mission
operative_leader_operation        planning_skill_level              skill                             tag
```

### FACTION（2）

```
hidden_trigger                    meta_trigger
```

### COMBATANT（44）

```
armor                             attack_skill_level                average_stats                     can_select_trait                  defense_skill_level
dig_in                            fastest_unit                      frontage_full                     hardness                          has_artillery_ratio
has_carrier_airwings_in_own_combat  has_carrier_airwings_on_mission   has_cavalry_ratio                 has_combat_modifier               has_flanked_opponent
has_max_planning                  has_reserves                      has_trait                         has_unit_type                     hidden_trigger
is_amphibious_invasion            is_attacker                       is_border_war                     is_defender                       is_fighting_air_units
is_fighting_in_terrain            is_fighting_in_weather            is_leading_volunteer_group        is_leading_volunteer_group_with_original_country  is_winning
less_combat_width_than_opponent   logistics_skill_level             meta_trigger                      min_planning                      night
phase                             planning_skill_level              province_vp                       recon_advantage                   reserves
skill                             skill_advantage                   tag                               temperature
```

### STRATEGIC_REGION（2）

```
hidden_trigger                    meta_trigger
```

### OPERATION（5）

```
all_operative_leader              any_operative_leader              hidden_trigger                    is_operation_type                 meta_trigger
```

### SPECIAL_PROJECT（3）

```
has_project_flag                  hidden_trigger                    meta_trigger
```

### INDUSTRIAL_ORG（16）

```
has_mio_equipment_type            has_mio_flag                      has_mio_number_of_completed_traits  has_mio_policy                    has_mio_policy_active
has_mio_research_category         has_mio_size                      has_mio_trait                     hidden_trigger                    is_military_industrial_organization
is_mio_assigned_to_task           is_mio_available                  is_mio_trait_available            is_mio_trait_completed            is_mio_visible
meta_trigger
```

### PURCHASE_CONTRACT（6）

```
buyer                             contract_contains_equipment       deal_completion                   hidden_trigger                    meta_trigger
seller
```

### RAID_INSTANCE（2）

```
hidden_trigger                    meta_trigger
```

### ACE（3）

```
hidden_trigger                    is_female                         meta_trigger
```

### any（94）

```
add_to_temp_array                 add_to_temp_variable              all_collection_elements           all_country                       all_country_of
all_country_with_original_tag     all_of                            all_of_scopes                     all_other_country                 all_state
always                            and                               any_collection_element            any_country                       any_country_of
any_country_with_original_tag     any_country_with_original_tag_of  any_of                            any_of_scopes                     any_other_country
any_other_country_of              any_other_country_with_original_tag_of  any_state                         any_state_in                      any_state_of
can_build_railway                 career_profile_check_medal        career_profile_check_playthrough_ratio  career_profile_check_playthrough_value  career_profile_check_points
career_profile_check_ratio        career_profile_check_ribbon       career_profile_check_value        career_profile_has_player_flag    career_profile_set_temp_playthrough_variable
career_profile_set_temp_variable  check_expr                        check_variable                    clamp_temp_variable               clear_temp_array
collection_contains               collection_size                   count_triggers                    country_exists                    custom_override_tooltip
custom_trigger_tooltip            date                              debug_math_expr                   difficulty                        divide_temp_variable
find_highest_in_array             find_lowest_in_array              game_rules_allow_achievements     has_any_custom_difficulty_setting  has_border_war_between
has_completed_custom_achievement  has_custom_difficulty_setting     has_dlc                           has_event_target                  has_game_rule
has_global_flag                   has_power_balance_modifier        has_railway_connection            has_railway_level                 has_rule
has_start_date                    has_variable                      if                                is_debug                          is_historical_focus_on
is_in_array                       is_ironman                        is_power_balance_in_range         is_power_balance_side_active      is_tutorial
log                               modulo_temp_variable              multiply_temp_variable            not                               num_of_career_profile_points
or                                pc_turn                           power_balance_daily_change        power_balance_value               power_balance_weekly_change
print_variables                   remove_from_temp_array            resize_temp_array                 round_temp_variable               scope_exists
set_temp_variable                 set_temp_variable_to_random       subtract_from_temp_variable       threat
```

## 修正 modifier

### country（263）

```
<Building>_max_level_terrain_limit  <Building>_max_level_terrain_limit  <CombatTactic>_preferred_weight_factor  <Doctrine>_mastery_gain_factor    <Doctrine>_mastery_gain_factor
<Doctrine>_mastery_gain_factor    <Doctrine>_track_mastery_gain_factor  <Equipment>_design_cost_factor    <IdeaCategory>_category_type_cost_factor  <IdeaGroup>_cost_factor
<ModifierStat>_factor             <ModifierStatValue>_value_factor  <SpecialProject>_speed_factor     <Technology>_cost_factor          <Trait>_xp_gain_factor
additional_brigade_column_size    agency_upgrade_time               air_doctrine_cost_factor          air_equipment_upgrade_xp_cost     air_invasion_plan_cap
air_invasion_prep_days            air_volunteer_cap                 airforce_intel_to_others          annex_subject_cost_factor         army_intel_to_others
assign_army_leader_cp_cost        assign_navy_leader_cp_cost        automatic_grant_medal_chance      base_fuel_gain                    base_fuel_gain_factor
can_guarantee_other_ideologies    choose_preferred_tactics_cost     cic_construction_boost            cic_construction_boost_factor     cic_to_target_factor
civil_war_involvement_tension     civilian_factory_use              civilian_intel_to_others          coastal_bunker_effectiveness_factor  command_abilities_cost_factor
command_power_gain                command_power_gain_mult           compliance_gain                   compliance_growth                 compliance_growth_on_our_occupied_states
conscription                      conscription_factor               consumer_goods_expected_value     consumer_goods_factor             conversion_cost_civ_to_mil_factor
conversion_cost_mil_to_civ_factor  country_resource_<Resource>       country_resource_cost_<Resource>  critical_receive_chance           decryption
decryption_factor                 defensive_war_stability_factor    disabled_ideas                    embargo_cost_factor               embargo_threshold_factor
encryption                        encryption_factor                 enemy_declare_war_tension         enemy_justify_war_goal_time       enemy_operative_capture_chance_factor
enemy_operative_detection_chance  enemy_operative_detection_chance_factor  enemy_operative_detection_chance_factor_over_occupied_tag  enemy_operative_detection_chance_over_occupied_tag  enemy_operative_forced_into_hiding_time_factor
enemy_operative_harmed_time_factor  enemy_operative_intel_extraction_rate  enemy_spy_negative_status_factor  energy_gain_factor                energy_scale_per_trade_factory_export_factor
equipment_capture                 equipment_capture_factor          equipment_conversion_speed        equipment_upgrade_xp_cost         exiled_government_weekly_manpower
experience_gain_<Unit>_combat_factor  experience_gain_<Unit>_mission_factor  experience_gain_<Unit>_training_factor  experience_loss_factor            extra_trade_to_target_factor
faction_trade_opinion_factor      factory_energy_consumption        female_divisional_commander_chance  female_random_admiral_chance      female_random_army_leader_chance
female_random_country_leader_chance  female_random_operative_chance    female_random_scientist_chance    field_officer_promotion_penalty   floating_harbor_duration
floating_harbor_range             floating_harbor_supply            forced_surrender_limit            foreign_subversive_activites      fuel_cost
fuel_gain                         fuel_gain_factor                  fuel_gain_factor_from_states      fuel_gain_from_states             generate_wargoal_tension
generate_wargoal_tension_against  global_building_slots             global_building_slots_factor      grant_medal_cost_factor           guarantee_cost
guarantee_tension                 improve_relations_maintain_cost_factor  industrial_capacity_dockyard      industrial_capacity_dockyard_powered  industrial_capacity_factory
industrial_capacity_factory_powered  industry_air_damage_factor        industry_free_repair_factor       industry_repair_factor            initiative_factor
intel_from_combat_factor          intel_network_gain                intel_network_gain_factor         join_faction_tension              justify_war_goal_time
justify_war_goal_when_in_major_war_time  land_bunker_effectiveness_factor  land_doctrine_cost_factor         land_equipment_upgrade_xp_cost    land_reinforce_rate
lend_lease_tension                lend_lease_tension_with_overlord  license_air_purchase_cost         license_anti_tank_eq_cost_factor  license_anti_tank_eq_production_speed_factor
license_anti_tank_eq_tech_difference_speed_factor  license_armor_purchase_cost       license_artillery_eq_cost_factor  license_artillery_eq_production_speed_factor  license_artillery_eq_tech_difference_speed_factor
license_infantry_eq_cost_factor   license_infantry_eq_production_speed_factor  license_infantry_eq_tech_difference_speed_factor  license_infantry_purchase_cost    license_light_tank_eq_cost_factor
license_light_tank_eq_production_speed_factor  license_light_tank_eq_tech_difference_speed_factor  license_naval_purchase_cost       license_production_speed          license_purchase_cost
license_tech_difference_speed     line_change_production_efficiency_factor  local_resources_<Resource>_factor  max_command_power                 max_command_power_mult
max_fuel                          max_fuel_building                 max_fuel_factor                   max_surrender_limit_offset        mic_to_target_factor
min_export                        minimum_training_level            module_<EquipmentModule>_design_cost_factor  monthly_population                naval_doctrine_cost_factor
naval_equipment_upgrade_xp_cost   naval_invasion_plan_cap           naval_invasion_prep_days          navy_intel_to_others              no_compliance_gain
nuclear_production                nuclear_production_factor         offensive_war_stability_factor    opinion_gain_monthly              opinion_gain_monthly_factor
opinion_gain_monthly_same_ideology  opinion_gain_monthly_same_ideology_factor  out_of_power_impact_factor        own_operative_capture_chance_factor  own_operative_detection_chance
own_operative_detection_chance_factor  own_operative_forced_into_hiding_time_factor  own_operative_harmed_time_factor  own_operative_intel_extraction_rate  paradrop_organization_factor
paratrooper_aa_defense            paratrooper_weight_factor         party_popularity_stability_factor  political_power_cost              political_power_factor
political_power_gain              power_balance_daily               power_balance_weekly              production_cost_<Building>_factor  production_factory_efficiency_gain_factor
production_factory_max_efficiency_factor  production_factory_start_efficiency_factor  production_lack_of_resource_penalty_factor  production_oil_factor             production_speed_<Building>_factor
production_speed_buildings_factor  production_speed_buildings_powered_factor  production_speed_facility_factor  railway_gun_bombardment_factor    refit_ic_cost
refit_speed                       repair_speed_<Building>_factor    repair_speed_factor               request_lease_tension             required_garrison_factor
research_sharing_per_country_bonus  research_sharing_per_country_bonus_factor  research_speed_factor             resistance_activity               resistance_damage_to_garrison
resistance_damage_to_garrison_on_our_occupied_states  resistance_decay                  resistance_decay_on_our_occupied_states  resistance_garrison_penetration_chance  resistance_growth
resistance_growth_on_our_occupied_states  resistance_target                 resistance_target_on_our_occupied_states  resource_trade_cost_bonus_per_factory  screening_without_screens
send_volunteer_divisions_required  send_volunteer_factor             send_volunteer_size               send_volunteers_tension           shore_bombardment_collateral_damage_factor
special_forces_doctrine_cost_factor  special_project_facility_supply_consumption_factor  special_project_speed_factor      stability_factor                  stability_weekly
stability_weekly_factor           starting_compliance               subversive_activites_upkeep       supply_factor                     supply_node_range
surrender_limit                   tech_air_damage_factor            terrain_trait_xp_gain_factor      thermonuclear_production          thermonuclear_production_factor
trade_cost_for_target_factor      trade_opinion_factor              trait_<Trait>_xp_gain_factor      truck_attrition                   truck_attrition_factor
underway_replenishment_convoy_cost  underway_replenishment_range      unit_<Unit>_design_cost_factor    unit_leader_as_advisor_cp_cost_factor  unit_medal_effectiveness
war_stability_factor              war_support_factor                war_support_weekly                war_support_weekly_factor         weekly_bombing_war_support
weekly_casualties_war_support     weekly_convoys_war_support        weekly_manpower
```

### state（68）

```
<ModifierStat>_factor             <ModifierStatValue>_value_factor  <SpecialProject>_speed_factor     army_speed_factor_for_controller  coastal_bunker_effectiveness_factor
compliance_gain                   compliance_growth                 compliance_growth_on_our_occupied_states  disable_strategic_redeployment    disable_strategic_redeployment_for_controller
enemy_army_speed_factor           enemy_attrition                   enemy_intel_network_gain_factor_over_occupied_tag  enemy_local_supplies              enemy_spy_negative_status_factor
enemy_truck_attrition_factor      equipment_capture_factor_for_controller  equipment_capture_for_controller  intel_network_gain                intel_network_gain_factor
land_bunker_effectiveness_factor  local_building_slots              local_building_slots_factor       local_factories                   local_factory_energy_consumption
local_factory_energy_consumption_per_infrastructure  local_factory_sabotage            local_intel_to_enemies            local_manpower                    local_non_core_manpower
local_non_core_supply_impact_factor  local_resource_gain_efficiency_per_infrastructure  local_resources                   local_resources_factor            local_supplies
local_supplies_for_controller     local_supply_impact_factor        mobilization_speed                no_compliance_gain                non_core_manpower
recruitable_population            recruitable_population_factor     required_garrison_factor          resistance_activity               resistance_damage_to_garrison
resistance_damage_to_garrison_on_our_occupied_states  resistance_decay                  resistance_decay_on_our_occupied_states  resistance_garrison_penetration_chance  resistance_growth
resistance_growth_on_our_occupied_states  resistance_target                 resistance_target_on_our_occupied_states  starting_compliance               state_<Building>_max_level_terrain_limit
state_<Building>_max_level_terrain_limit  state_production_speed_<Building>_factor  state_production_speed_buildings_factor  state_production_speed_facility_factor  state_repair_speed_<Building>_factor
state_resource_<Resource>         state_resource_cost_<Resource>    state_resources_<Resource>_factor  state_resources_factor            supply_factor
temporary_state_resource_<Resource>  truck_attrition                   truck_attrition_factor
```

### army（187）

```
<Trait>_xp_gain_factor            acclimatization_cold_climate_gain_factor  acclimatization_hot_climate_gain_factor  air_superiority_bonus_in_combat   armor_factor
army_advisor_cost_factor          army_armor_attack_factor          army_armor_defence_factor         army_armor_speed_factor           army_artillery_attack_factor
army_artillery_defence_factor     army_attack_against_major_factor  army_attack_against_minor_factor  army_attack_factor                army_attack_speed_factor
army_breakthrough_against_major_factor  army_breakthrough_against_minor_factor  army_claim_attack_factor          army_claim_defence_factor         army_core_attack_factor
army_core_defence_factor          army_defence_against_major_factor  army_defence_against_minor_factor  army_defence_factor               army_experience_from_volunteers
army_fuel_capacity_factor         army_fuel_consumption_factor      army_infantry_attack_factor       army_infantry_defence_factor      army_morale
army_morale_factor                army_non_core_attack_factor       army_non_core_defence_factor      army_org                          army_org_factor
army_org_regain                   army_retreat_speed_factor         army_speed_factor                 army_speed_factor_for_controller  army_strength_factor
assign_army_leader_cp_cost        attack_bonus_against              attack_bonus_against_cores        attrition                         attrition_for_controller
breakthrough_bonus_against        breakthrough_factor               cannot_retreat_while_attacking    cannot_retreat_while_defending    cas_damage_reduction
casualty_trickleback              cavalry_attack_factor             cavalry_defence_factor            combat_entrenchment               combat_width_factor
command_abilities_cost_factor     command_power_gain                command_power_gain_mult           coordination_bonus                defence
defense_bonus_against             dig_in_speed                      dig_in_speed_factor               disable_strategic_redeployment    disable_strategic_redeployment_for_controller
dont_lose_dig_in_on_attack        enemy_army_speed_factor           enemy_attrition                   experience_gain_army              experience_gain_army_factor
experience_gain_army_unit         experience_gain_army_unit_factor  extra_marine_supply_grace         extra_paratrooper_supply_grace    female_random_army_leader_chance
heat_attrition                    heat_attrition_factor             land_night_attack                 local_org_regain                  marines_special_forces_contribution_factor
max_command_power                 max_command_power_mult            max_commander_army_size           max_dig_in                        max_dig_in_factor
max_planning                      max_planning_factor               max_training                      mechanized_attack_factor          mechanized_defence_factor
modifier_army_sub_unit_armored_car_attack_factor  modifier_army_sub_unit_armored_car_defence_factor  modifier_army_sub_unit_armored_car_max_org_factor  modifier_army_sub_unit_armored_car_recon_attack_factor  modifier_army_sub_unit_armored_car_recon_defence_factor
modifier_army_sub_unit_armored_car_recon_max_org_factor  modifier_army_sub_unit_armored_car_recon_speed_factor  modifier_army_sub_unit_armored_car_speed_factor  modifier_army_sub_unit_blackshirt_assault_battalion_attack_factor  modifier_army_sub_unit_blackshirt_assault_battalion_defence_factor
modifier_army_sub_unit_blackshirt_assault_battalion_max_org_factor  modifier_army_sub_unit_blackshirt_assault_battalion_speed_factor  modifier_army_sub_unit_camelry_attack_factor  modifier_army_sub_unit_camelry_defence_factor  modifier_army_sub_unit_camelry_speed_factor
modifier_army_sub_unit_category_rocket_artillery_attack_factor  modifier_army_sub_unit_category_special_forces_max_org_factor  modifier_army_sub_unit_cavalry_attack_factor  modifier_army_sub_unit_cavalry_defence_factor  modifier_army_sub_unit_cavalry_speed_factor
modifier_army_sub_unit_infantry_attack_factor  modifier_army_sub_unit_infantry_defence_factor  modifier_army_sub_unit_infantry_speed_factor  modifier_army_sub_unit_irregular_infantry_attack_factor  modifier_army_sub_unit_irregular_infantry_defence_factor
modifier_army_sub_unit_irregular_infantry_max_org_factor  modifier_army_sub_unit_irregular_infantry_speed_factor  modifier_army_sub_unit_light_tank_recon_attack_factor  modifier_army_sub_unit_light_tank_recon_defence_factor  modifier_army_sub_unit_light_tank_recon_max_org_factor
modifier_army_sub_unit_light_tank_recon_speed_factor  modifier_army_sub_unit_long_range_patrol_support_attack_factor  modifier_army_sub_unit_long_range_patrol_support_defence_factor  modifier_army_sub_unit_marine_attack_factor  modifier_army_sub_unit_marine_defence_factor
modifier_army_sub_unit_marine_max_org_factor  modifier_army_sub_unit_marine_speed_factor  modifier_army_sub_unit_military_police_attack_factor  modifier_army_sub_unit_military_police_defence_factor  modifier_army_sub_unit_military_police_max_org_factor
modifier_army_sub_unit_military_police_speed_factor  modifier_army_sub_unit_militia_attack_factor  modifier_army_sub_unit_militia_defence_factor  modifier_army_sub_unit_militia_max_org_factor  modifier_army_sub_unit_militia_org_recovery_cap_factor
modifier_army_sub_unit_militia_speed_factor  modifier_army_sub_unit_mountaineers_attack_factor  modifier_army_sub_unit_mountaineers_defence_factor  modifier_army_sub_unit_mountaineers_max_org_factor  modifier_army_sub_unit_mountaineers_speed_factor
modifier_army_sub_unit_paratrooper_attack_factor  modifier_army_sub_unit_paratrooper_defence_factor  modifier_army_sub_unit_paratrooper_max_org_factor  modifier_army_sub_unit_paratrooper_speed_factor  module_<EquipmentModule>_design_cost_factor
motorized_attack_factor           motorized_defence_factor          mountaineers_special_forces_contribution_factor  naval_invasion_planning_bonus_speed  no_supply_grace
offence                           org_damage_multiplier             org_loss_at_low_org_factor        org_loss_when_moving              out_of_supply_factor
paratroopers_special_forces_contribution_factor  planning_decay_rate_factor        planning_speed                    pocket_penalty                    rangers_special_forces_contribution_factor
recon_factor                      recon_factor_while_entrenched     river_crossing_factor_against     rocket_attack_factor              shore_bombardment_bonus
special_forces_attack_factor      special_forces_cap                special_forces_cap_flat           special_forces_defence_factor     special_forces_min
special_forces_no_supply_grace    special_forces_out_of_supply_factor  special_forces_training_time_factor  str_damage_multiplier             supply_combat_penalties_on_core_factor
supply_consumption_factor         terrain_penalty_reduction         terrain_trait_xp_gain_factor      training_time_army                training_time_army_factor
training_time_factor              trait_<Trait>_xp_gain_factor      unit_<Unit>_design_cost_factor    unit_upkeep_attrition_factor      war_support_reduction_on_damage
winter_attrition                  winter_attrition_factor
```

### naval（117）

```
<Trait>_xp_gain_factor            amphibious_invasion               amphibious_invasion_against       amphibious_invasion_defence       assign_navy_leader_cp_cost
carrier_capacity_penalty_reduction  carrier_sortie_hours_delay        carrier_traffic                   convoy_escort_efficiency          convoy_raiding_efficiency_factor
convoy_retreat_speed              critical_receive_chance           experience_gain_<Unit>_combat_factor  experience_gain_<Unit>_mission_factor  experience_gain_<Unit>_training_factor
experience_gain_navy              experience_gain_navy_factor       experience_gain_navy_unit         experience_gain_navy_unit_factor  female_random_admiral_chance
fighter_sortie_efficiency         headquarters_experience_gain_factor  invasion_preparation              invasion_preparation_against      max_organisation
mines_planting_by_fleets_factor   mines_sweeping_by_fleets_factor   module_<EquipmentModule>_design_cost_factor  naval_accidents_chance            naval_attrition
naval_commando_raid_distance      naval_coordination                naval_critical_effect_factor      naval_critical_score_chance_factor  naval_critical_score_chance_factor_against
naval_damage_factor               naval_defense_factor              naval_detection                   naval_enemy_fleet_size_ratio_penalty_factor  naval_enemy_positioning_in_initial_attack
naval_enemy_retreat_chance        naval_has_potf_in_combat_attack   naval_has_potf_in_combat_defense  naval_heavy_gun_hit_chance_factor  naval_hit_chance
naval_hit_chance_against          naval_invasion_capacity           naval_invasion_division_cap       naval_invasion_penalty            naval_light_gun_hit_chance_factor
naval_mine_hit_chance             naval_mines_damage_factor         naval_mines_effect_reduction      naval_mission_xp_factor           naval_morale
naval_morale_factor               naval_night_attack                naval_retreat_chance              naval_retreat_chance_after_initial_combat  naval_retreat_speed
naval_retreat_speed_after_initial_combat  naval_ship_recovery_chance        naval_ship_recovery_chance_factor  naval_speed_factor                naval_strike
naval_supply_consumption_factor   naval_torpedo_cooldown_factor     naval_torpedo_damage_reduction_factor  naval_torpedo_enemy_critical_chance_factor  naval_torpedo_hit_chance_factor
naval_torpedo_reveal_chance_factor  naval_torpedo_screen_penetration_factor  navy_advisor_cost_factor          navy_anti_air_attack              navy_anti_air_attack_factor
navy_capital_ship_attack_factor   navy_capital_ship_attack_factor_against  navy_capital_ship_defence_factor  navy_capital_ship_defence_factor_against  navy_carrier_air_agility_factor
navy_carrier_air_attack_factor    navy_carrier_air_targetting_factor  navy_casualty_on_hit              navy_casualty_on_sink             navy_fuel_consumption_factor
navy_max_range                    navy_max_range_factor             navy_org                          navy_org_factor                   navy_screen_attack_factor
navy_screen_attack_factor_against  navy_screen_defence_factor        navy_screen_defence_factor_against  navy_submarine_attack_factor      navy_submarine_attack_factor_against
navy_submarine_defence_factor     navy_submarine_defence_factor_against  navy_submarine_detection_factor   navy_visibility                   night_spotting_chance
port_strike                       positioning                       production_cost_max_<NavalEquipment>  repair_speed_factor               screening_efficiency
screening_without_screens         ships_at_battle_start             sortie_efficiency                 spotting_chance                   spotting_chance_against
strike_force_movement_org_loss    sub_retreat_speed                 submarine_attack                  terrain_trait_xp_gain_factor      trait_<Trait>_xp_gain_factor
transport_capacity                unit_<Unit>_design_cost_factor
```

### air（53）

```
ace_effectiveness_factor          air_accidents                     air_accidents_factor              air_ace_bonuses_factor            air_ace_generation_chance_factor
air_advisor_cost_factor           air_agility_factor                air_attack_factor                 air_bombing_targetting            air_carrier_night_penalty_reduction_factor
air_cas_efficiency                air_cas_present_factor            air_close_air_support_org_damage_factor  air_defence_factor                air_detection
air_escort_efficiency             air_fuel_consumption_factor       air_home_defence_factor           air_intercept_efficiency          air_interception_detect_factor
air_invasion_division_cap         air_invasion_preparation          air_manpower_requirement_factor   air_maximum_speed_factor          air_mission_efficiency
air_mission_xp_gain_factor        air_nav_efficiency                air_night_penalty                 air_power_projection_factor       air_range_factor
air_strategic_bomber_bombing_factor  air_strategic_bomber_defence_factor  air_strategic_bomber_night_penalty  air_superiority_detect_factor     air_superiority_efficiency
air_training_xp_gain_factor       air_untrained_pilots_penalty_factor  air_weather_penalty               air_wing_xp_loss_when_killed_factor  army_bonus_air_superiority_factor
carrier_night_traffic             enemy_army_bonus_air_superiority_factor  experience_gain_air               experience_gain_air_factor        ground_attack
ground_attack_factor              mines_planting_by_air_factor      mines_sweeping_by_air_factor      naval_strike_agility_factor       naval_strike_attack_factor
naval_strike_targetting_factor    navy_weather_penalty              strategic_bomb_visibility
```

### politics（8）

```
<Ideology>_acceptance             <Ideology>_drift                  <Ideology>_drift_from_guarantees  drift_defence_factor              embargo_cost_factor
embargo_threshold_factor          guarantee_cost                    master_ideology_drift
```

### ai（15）

```
ai_badass_factor                  ai_call_ally_desire_factor        ai_desired_divisions_factor       ai_focus_aggressive_factor        ai_focus_aviation_factor
ai_focus_defense_factor           ai_focus_military_advancements_factor  ai_focus_military_equipment_factor  ai_focus_naval_air_factor         ai_focus_naval_factor
ai_focus_peaceful_factor          ai_focus_war_production_factor    ai_get_ally_desire_factor         ai_join_ally_desire_factor        ai_license_acceptance
```

### character（3）

```
scientist_breakthrough_bonus_factor  scientist_research_bonus_factor   scientist_xp_gain_factor
```

### unit_leader（121）

```
air_invasion_preparation          amphibious_invasion               amphibious_invasion_defence       army_leader_cost_factor           army_leader_start_attack_level
army_leader_start_defense_level   army_leader_start_level           army_leader_start_logistics_level  army_leader_start_planning_level  cannot_use_abilities
carrier_capacity_penalty_reduction  carrier_sortie_hours_delay        carrier_traffic                   convoy_escort_efficiency          convoy_raiding_efficiency_factor
convoy_retreat_speed              critical_receive_chance           enemy_operative_capture_chance_factor  enemy_operative_detection_chance  enemy_operative_detection_chance_factor
enemy_operative_detection_chance_factor_over_occupied_tag  enemy_operative_detection_chance_over_occupied_tag  enemy_operative_forced_into_hiding_time_factor  enemy_operative_harmed_time_factor  enemy_operative_intel_extraction_rate
exiled_divisions_attack_factor    exiled_divisions_defense_factor   experience_gain_factor            experience_gain_navy              experience_gain_navy_factor
experience_gain_navy_unit         experience_gain_navy_unit_factor  fighter_sortie_efficiency         fortification_collateral_chance   fortification_damage
initiative_factor                 intel_network_gain                intel_network_gain_factor         invasion_preparation              max_army_group_size
military_leader_cost_factor       naval_coordination                naval_critical_effect_factor      naval_critical_score_chance_factor  naval_critical_score_chance_factor_against
naval_damage_factor               naval_defense_factor              naval_detection                   naval_enemy_fleet_size_ratio_penalty_factor  naval_enemy_positioning_in_initial_attack
naval_enemy_retreat_chance        naval_has_potf_in_combat_attack   naval_has_potf_in_combat_defense  naval_heavy_gun_hit_chance_factor  naval_hit_chance
naval_invasion_penalty            naval_invasion_prep_speed         naval_light_gun_hit_chance_factor  naval_morale                      naval_morale_factor
naval_retreat_chance              naval_retreat_chance_after_initial_combat  naval_retreat_speed               naval_retreat_speed_after_initial_combat  naval_speed_factor
naval_strike                      naval_torpedo_cooldown_factor     naval_torpedo_damage_reduction_factor  naval_torpedo_enemy_critical_chance_factor  naval_torpedo_hit_chance_factor
naval_torpedo_reveal_chance_factor  naval_torpedo_screen_penetration_factor  navy_anti_air_attack              navy_anti_air_attack_factor       navy_capital_ship_attack_factor
navy_capital_ship_defence_factor  navy_carrier_air_agility_factor   navy_carrier_air_attack_factor    navy_carrier_air_targetting_factor  navy_leader_cost_factor
navy_leader_start_attack_level    navy_leader_start_coordination_level  navy_leader_start_defense_level   navy_leader_start_level           navy_leader_start_maneuvering_level
navy_max_range                    navy_max_range_factor             navy_org                          navy_org_factor                   navy_screen_attack_factor
navy_screen_defence_factor        navy_submarine_attack_factor      navy_submarine_defence_factor     navy_submarine_detection_factor   own_exiled_divisions_attack_factor
own_exiled_divisions_defense_factor  own_operative_capture_chance_factor  own_operative_detection_chance    own_operative_detection_chance_factor  own_operative_forced_into_hiding_time_factor
own_operative_harmed_time_factor  own_operative_intel_extraction_rate  paradrop_organization_factor      paratrooper_aa_defense            paratrooper_weight_factor
port_strike                       positioning                       promote_cost_factor               reassignment_duration_factor      river_crossing_factor
screening_efficiency              ships_at_battle_start             sickness_chance                   skill_bonus_factor                sortie_efficiency
spotting_chance                   strike_force_movement_org_loss    sub_retreat_speed                 submarine_attack                  unit_leader_as_advisor_cp_cost_factor
wounded_chance_factor
```

### faction（3）

```
faction_influence_contribution_factor  faction_influence_war_score_factor  faction_subject_contribution_gain
```

### peace（4）

```
annex_cost_factor                 peace_score_ratio_transferred_to_overlord  peace_score_ratio_transferred_to_players  puppet_cost_factor
```

### war_production（63）

```
cic_construction_boost            cic_construction_boost_factor     civilian_factory_use              conscription                      conscription_factor
consumer_goods_expected_value     consumer_goods_factor             conversion_cost_civ_to_mil_factor  conversion_cost_mil_to_civ_factor  enemy_local_supplies
equipment_conversion_speed        exiled_government_weekly_manpower  faction_trade_opinion_factor      global_building_slots             global_building_slots_factor
industrial_capacity_dockyard      industrial_capacity_dockyard_powered  industrial_capacity_factory       industrial_capacity_factory_powered  industry_air_damage_factor
industry_free_repair_factor       industry_repair_factor            land_reinforce_rate               line_change_production_efficiency_factor  local_building_slots
local_building_slots_factor       local_factories                   local_manpower                    local_non_core_manpower           local_resources
local_resources_factor            local_supplies                    local_supplies_for_controller     military_industrial_organization_design_team_assign_cost  military_industrial_organization_design_team_change_cost
military_industrial_organization_funds_gain  military_industrial_organization_industrial_manufacturer_assign_cost  military_industrial_organization_policy_cooldown  military_industrial_organization_policy_cost  military_industrial_organization_research_bonus
military_industrial_organization_size_up_requirement  military_industrial_organization_task_capacity  min_export                        minimum_training_level            mobilization_speed
monthly_population                non_core_manpower                 out_of_power_impact_factor        production_factory_efficiency_gain_factor  production_factory_max_efficiency_factor
production_factory_start_efficiency_factor  production_lack_of_resource_penalty_factor  production_oil_factor             production_speed_buildings_factor  production_speed_buildings_powered_factor
special_forces_training_time_factor  state_production_speed_buildings_factor  state_resources_factor            tech_air_damage_factor            trade_opinion_factor
training_time_army                training_time_army_factor         weekly_manpower
```

### intelligence_agency（38）

```
<Operation>_cost                  <Operation>_outcome               <Operation>_risk                  airforce_intel_decryption_bonus   airforce_intel_factor
army_intel_decryption_bonus       army_intel_factor                 boost_ideology_mission_factor     boost_resistance_factor           civilian_intel_decryption_bonus
civilian_intel_factor             commando_trait_chance_factor      control_trade_mission_factor      crypto_department_enabled         crypto_strength
decryption_power                  decryption_power_factor           defense_impact_on_blueprint_stealing  diplomatic_pressure_mission_factor  enemy_operative_recruitment_chance
female_random_operative_chance    intel_from_operatives_factor      intel_network_gain                intel_network_gain_factor         intelligence_agency_defense
intelligence_operation_speed      navy_intel_decryption_bonus       navy_intel_factor                 new_operative_slot_bonus          occupied_operative_recruitment_chance
operation_cost                    operation_infiltrate_outcome      operation_outcome                 operative_death_on_capture_chance  operative_slot
propaganda_mission_factor         root_out_resistance_effectiveness_factor  target_sabotage_factor
```

### autonomy（21）

```
autonomy_gain                     autonomy_gain_global_factor       autonomy_gain_ll_to_overlord      autonomy_gain_ll_to_overlord_factor  autonomy_gain_ll_to_subject
autonomy_gain_ll_to_subject_factor  autonomy_gain_trade               autonomy_gain_trade_factor        autonomy_gain_warscore            autonomy_gain_warscore_factor
autonomy_manpower_share           autonomy_manpower_share_from_subjects  can_master_build_for_us           cic_to_overlord_factor            extra_trade_to_overlord_factor
license_subject_master_purchase_cost  master_build_autonomy_factor      mic_to_overlord_factor            overlord_trade_cost_factor        resources_to_overlord_factor
subjects_autonomy_gain
```

### defensive（64）

```
armor_factor                      army_armor_defence_factor         army_artillery_defence_factor     army_breakthrough_against_major_factor  army_breakthrough_against_minor_factor
army_claim_defence_factor         army_core_defence_factor          army_defence_against_major_factor  army_defence_against_minor_factor  army_defence_factor
army_infantry_defence_factor      army_morale                       army_morale_factor                army_non_core_defence_factor      army_org
army_org_factor                   army_retreat_speed_factor         attrition                         attrition_for_controller          cannot_retreat_while_defending
cavalry_defence_factor            combat_entrenchment               convoy_escort_efficiency          convoy_retreat_speed              defence
dig_in_speed                      dig_in_speed_factor               dont_lose_dig_in_on_attack        encryption                        encryption_factor
enemy_attrition                   guarantee_tension                 local_intel_to_enemies            max_dig_in                        max_dig_in_factor
mechanized_defence_factor         motorized_defence_factor          naval_retreat_chance              naval_retreat_chance_after_initial_combat  naval_retreat_speed
naval_retreat_speed_after_initial_combat  naval_supply_consumption_factor   naval_torpedo_damage_reduction_factor  naval_torpedo_enemy_critical_chance_factor  navy_capital_ship_defence_factor
navy_capital_ship_defence_factor_against  navy_screen_defence_factor        navy_screen_defence_factor_against  navy_submarine_defence_factor     navy_submarine_defence_factor_against
navy_submarine_detection_factor   org_damage_multiplier             puppet_cost_factor                recon_factor                      recon_factor_while_entrenched
send_volunteers_tension           special_forces_defence_factor     static_anti_air_damage_factor     static_anti_air_hit_chance_factor  str_damage_multiplier
sub_retreat_speed                 supply_consumption_factor         terrain_penalty_reduction         war_support_reduction_on_damage
```

### aggressive（90）

```
annex_cost_factor                 army_armor_attack_factor          army_armor_speed_factor           army_artillery_attack_factor      army_attack_against_major_factor
army_attack_against_minor_factor  army_attack_factor                army_claim_attack_factor          army_core_attack_factor           army_infantry_attack_factor
army_morale                       army_morale_factor                army_non_core_attack_factor       army_org                          army_org_factor
attrition                         attrition_for_controller          breakthrough_factor               cannot_retreat_while_attacking    carrier_capacity_penalty_reduction
carrier_sortie_hours_delay        carrier_traffic                   cavalry_attack_factor             combat_width_factor               convoy_raiding_efficiency_factor
coordination_bonus                decryption                        decryption_factor                 enemy_attrition                   enemy_declare_war_tension
enemy_justify_war_goal_time       fighter_sortie_efficiency         ground_attack                     ground_attack_factor              heat_attrition
heat_attrition_factor             justify_war_goal_time             justify_war_goal_when_in_major_war_time  land_night_attack                 max_planning
max_planning_factor               max_training                      mechanized_attack_factor          motorized_attack_factor           naval_critical_score_chance_factor
naval_critical_score_chance_factor_against  naval_damage_factor               naval_enemy_fleet_size_ratio_penalty_factor  naval_enemy_positioning_in_initial_attack  naval_has_potf_in_combat_attack
naval_has_potf_in_combat_defense  naval_heavy_gun_hit_chance_factor  naval_hit_chance                  naval_invasion_planning_bonus_speed  naval_light_gun_hit_chance_factor
naval_night_attack                naval_strike                      naval_supply_consumption_factor   naval_torpedo_cooldown_factor     naval_torpedo_hit_chance_factor
naval_torpedo_screen_penetration_factor  navy_capital_ship_attack_factor   navy_capital_ship_attack_factor_against  navy_carrier_air_agility_factor   navy_carrier_air_attack_factor
navy_carrier_air_targetting_factor  navy_screen_attack_factor         navy_screen_attack_factor_against  navy_submarine_attack_factor      navy_submarine_attack_factor_against
no_supply_grace                   offence                           org_loss_when_moving              out_of_supply_factor              planning_decay_rate_factor
planning_speed                    pocket_penalty                    port_strike                       rocket_attack_factor              sortie_efficiency
special_forces_attack_factor      special_forces_no_supply_grace    special_forces_out_of_supply_factor  strike_force_movement_org_loss    submarine_attack
supply_combat_penalties_on_core_factor  supply_consumption_factor         training_time_factor              winter_attrition                  winter_attrition_factor
```

### government_in_exile（7）

```
dockyard_donations                exile_manpower_factor             industrial_factory_donations      legitimacy_daily                  legitimacy_gain_factor
military_factory_donations        targeted_legitimacy_daily
```

### military_advancements（10）

```
experience_gain_army              experience_gain_army_factor       experience_gain_army_unit         experience_gain_army_unit_factor  experience_gain_factor
experience_gain_navy              experience_gain_navy_factor       experience_gain_navy_unit         experience_gain_navy_unit_factor  research_speed_factor
```

### scientist（1）

```
female_random_scientist_chance
```

