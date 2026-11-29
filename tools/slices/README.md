# 1.19.2 行为原语与 5 套 UI 黄金切片绑定清单

所有切片均已通过 `tools/hoi4_verify.py` 针对 1.19.2 `api_1.19.2.json` 与原版 `core.gfx` 的静态校验。AI 组装新系统时，**禁止从零写 `.gui` 锚点与底层算术**，只需复制对应切片并替换下表中的绑定契约。

| 目录 | 切片类型 | 核心机制 | 必须绑定的契约参数 | 刷新机制 |
|---|---|---|---|---|
| [00_primitives](00_primitives) | 行为原语库 | 定点数防溢出乘除、clamp、数组唯一增删、原子事务 `can_`/`try_`、统一 `dynamic_modifier` 桥接、`on_monthly` 调度 | `vd_treasury` / `vd_mod_*` / `vd_enable_system_flag` / `tmp_*` | `prim_mark_ui_dirty = yes` |
| [01_modal](01_modal) | ① 独立弹窗 (Modal) | `player_context` + `moveable = yes` + `GFX_tiled_window_1b_border` | 开关 flag (`vd_modal_open`)、按钮 `effects` 与 `triggers.*_enabled` | `dirty = vd_ui_dirty` |
| [02_topbar](02_topbar) | ② 顶栏常驻条 (Topbar) | `parent_window_token = top_bar` + 紧凑数值按钮 | `position` 偏移（避开原版顶栏控件）、触发打开弹窗的 flag | `dirty = vd_ui_dirty` |
| [03_gridbox](03_gridbox) | ③ 滚动动态表格 (Gridbox) | `verticalScrollbar = "right_vertical_slider"` + `gridboxtype` + `dynamic_lists` | 数据源数组 (`vd_list_array`)、`entry_container`、行按钮读写 `[?v]`/`[?i]` | `dirty = vd_ui_dirty` |
| [04_frame_gauge](04_frame_gauge) | ④ 多帧仪表盘 (Frame Gauge) | `decision_category` 嵌入 + `properties = { icon = { frame = var } }` | 多帧图集精灵（替换 `noOfFrames = N` 自定义图集）与帧变量 `vd_gauge_frame` | `dirty = vd_ui_dirty` |
| [05_xy_canvas](05_xy_canvas) | ⑤ 坐标散点画布 (XY Canvas) | `dynamic_lists (change_scope = no)` + `slotsize = {0,0}` + `properties = { x = ... y = ... }` | 节点数组 (`vd_xy_nodes_array`)，同索引平行数组 `vd_node_x_array` / `vd_node_y_array` | `dirty = vd_ui_dirty` |


## a729 真机验收

2026-11-29 在原版 1936 德国、1920×1080 的独立临时 Mod 上验收。七项结论见 [CONTRACTS 第 7 节](../../docs/hoi4-modding/CONTRACTS.md)，截图与日志在 dist/probe_evidence。

- 00_primitives 的小数百分比原始先除后乘得到 0.025；比较器使用显式 compare。扣款后仅在 tmp_tx_ok=1 时发奖励；clamp 临时结果为 tmp_out。动态修正在所属作用域强制刷新后立即生效。
- 周期钩子 on_daily/on_weekly/on_monthly 按国家触发，月度切片直接 if 检查 vd_enable_system_flag。禁止再包 every_country；on_startup 初始化才遍历国家。
- 04_frame_gauge 附带决议分类挂载，visible_when_empty=yes 保证无具体决议时仍显示。调用者初始化 vd_gauge_frame=1，更新时用 clamp_variable 的 min=1、max=21，随后增加 vd_ui_dirty。现有贴图的 21 帧显示席位填充，帧编号独立于业务百分比。
- 05_xy_canvas 的 vd_xy_nodes_array 只决定节点数；vd_node_x_array 与 vd_node_y_array 必须与它等长、同序。零宽高 slotsize 消除网格步进，properties 读取 array^i。该版本可表示不对应国家/州的抽象节点。
- 州面板读取国家数据时，properties 和 dirty 都显式使用 ROOT 前缀；全局共享数据使用 global 前缀并更新全局 dirty。具体结果依上下文验收，不应混写变量作用域。
- 顶栏 x=960 已在本轮 1080p 验证。其他分辨率仍须检查实际控件边界。
