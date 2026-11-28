# 1.19.2 行为原语与 5 套 UI 黄金切片绑定清单

所有切片均已通过 `tools/hoi4_verify.py` 针对 1.19.2 `api_1.19.2.json` 与原版 `core.gfx` 的静态校验。AI 组装新系统时，**禁止从零写 `.gui` 锚点与底层算术**，只需复制对应切片并替换下表中的绑定契约。

| 目录 | 切片类型 | 核心机制 | 必须绑定的契约参数 | 刷新机制 |
|---|---|---|---|---|
| [00_primitives](00_primitives) | 行为原语库 | 定点数防溢出乘除、clamp、数组唯一增删、原子事务 `can_`/`try_`、统一 `dynamic_modifier` 桥接、`on_monthly` 调度 | `vd_treasury` / `vd_mod_*` / `vd_enable_system_flag` / `tmp_*` | `prim_mark_ui_dirty = yes` |
| [01_modal](01_modal) | ① 独立弹窗 (Modal) | `player_context` + `moveable = yes` + `GFX_tiled_window_1b_border` | 开关 flag (`vd_modal_open`)、按钮 `effects` 与 `triggers.*_enabled` | `dirty = vd_ui_dirty` |
| [02_topbar](02_topbar) | ② 顶栏常驻条 (Topbar) | `parent_window_token = top_bar` + 紧凑数值按钮 | `position` 偏移（避开原版顶栏控件）、触发打开弹窗的 flag | `dirty = vd_ui_dirty` |
| [03_gridbox](03_gridbox) | ③ 滚动动态表格 (Gridbox) | `verticalScrollbar = "right_vertical_slider"` + `gridboxtype` + `dynamic_lists` | 数据源数组 (`vd_list_array`)、`entry_container`、行按钮读写 `[?v]`/`[?i]` | `dirty = vd_ui_dirty` |
| [04_frame_gauge](04_frame_gauge) | ④ 多帧仪表盘 (Frame Gauge) | `decision_category` 嵌入 + `properties = { icon = { frame = var } }` | 多帧图集精灵（替换 `noOfFrames = N` 自定义图集）与帧变量 `vd_gauge_frame` | `dirty = vd_ui_dirty` |
| [05_xy_canvas](05_xy_canvas) | ⑤ 坐标散点画布 (XY Canvas) | `dynamic_lists (change_scope = yes)` + `slotsize = {1,1}` + `properties = { x = ... y = ... }` | 节点作用域数组 (`vd_xy_nodes_array`)，每个作用域持有 `vd_node_x` / `vd_node_y` | `dirty = vd_ui_dirty` |
