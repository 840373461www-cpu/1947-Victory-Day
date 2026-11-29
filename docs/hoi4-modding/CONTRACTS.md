# 1947-Victory-Day 声明式开发契约（CONTRACTS）

本文件是本仓库所有后续内容开发与 AI Agent 协作的**硬性约束**。所有新增或修改的脚本、UI、地图与 IR 产物必须满足以下契约并通过命令行门禁。

---

## 1. 版本与单一事实源契约

- **锁定游戏版本**：`Hearts of Iron IV — Operation Postern v1.19.2.0.a729 (d245)`（`/mnt/windows_e/Hearts of Iron IV`）。
- **禁止凭记忆编造 API**：所有 `effect`、`trigger`、`modifier`、`on_action`、`dynamic_variable` 必须存在于 [api_1.19.2.json](api_1.19.2.json) 中（可通过 `python3 tools/hoi4_grounding.py query <关键词>` 查询）。
- **地图空间事实源**：所有州的 ID、归属、沿海属性与邻接关系以 [world_topology.json](world_topology.json) 为准；每次修改 `map/` 或 `history/states/` 后必须重跑 `python3 tools/hoi4_map_check.py --strict`。

---

## 2. 命名空间与前缀规范

| 类别 | 规范 | 示例 |
|---|---|---|
| 系统/功能前缀 | 按国家或子系统使用统一短前缀（如 `VD47_` 或 `<TAG>_`） | `VD47_econ_reform` |
| 事件命名空间 | 每个事件文件顶部必须声明 `add_namespace = <ns>`，ID 为 `<ns>.<整数>` | `vd47_china.1` |
| 持久化变量 / 数组 | `<prefix>_<name>`（如 `vd_treasury`、`vd_list_array`），禁止裸用 `x`/`val`/`temp` 作为持久化变量 | `vd47_inflation_rate` |
| 栈内临时变量 | 一律使用 `set_temp_variable` / `add_to_temp_variable`，命名加 `tmp_` 前缀 | `tmp_cost`、`tmp_out` |
| UI 脏标记变量 | 每个 `scripted_gui` 必须绑定独立或模块级 `dirty = <prefix>_ui_dirty` | `vd_ui_dirty` |
| 精灵名称 | 必须以 `GFX_` 开头，且在 `interface/*.gfx` 中有定义或已存在于原版 1.19.2 | `GFX_portrait_VD47_...` |

---

## 3. 目录覆盖与 `replace_path` 铁律

1. **禁止随意新增 `replace_path`**：当前 [descriptor.mod](../../descriptor.mod) 已声明 `replace_path`：`gfx/flags`、`common/bookmarks`、`common/on_actions`、`events`。这意味着**原版 `events/` 与 `common/on_actions/` 不会加载**；任何新增通用事件或钩子需注意不破坏已有引用。
2. **禁止拷贝原版未改动文件**：新增/改动文件遵循 `modkit` 差异原则（`python3 tools/modkit.py check --staged` 拦截与原版逐字节相同的冗余文件）。
3. **同路径整文件覆写**：修改原版国家/州/战略区时，必须保持**与原版完全相同的相对路径和文件名**（例如 `history/states/613-China 12.txt` 覆写原版需同名，改名会导致双份加载与省份冲突）。

---

## 4. 数值量纲、性能与编码护栏

- **32 位定点数安全区间**：合法范围 `[-2147483.648, +2147483.647]`。
  - **量纲约定**：宏观经济/财政变量统一以 **百万（M）或十亿（B）** 为单位，单次乘法中间值禁止超过 `2,000,000`；百分比缩放优先使用 `tools/slices/00_primitives` 中的 `prim_safe_pct_of`（tmp_pct 范围为 [-100, 100]，|tmp_base| < 20000 时先乘后除，其余先除后乘；低于 0.001 的结果仍须考虑精度）。
- **周期调度护栏**：禁止在全局 `on_daily` 中遍历国家或州列表；周期逻辑统一挂载 `on_monthly` / `on_weekly` 或带 `has_country_flag` 门控。
- **UI 刷新护栏**：所有 `scripted_gui` 必须配置 `dirty = <var>`，并避免从零手写 `.gui`，优先实例化 `tools/slices/01_modal` ~ `05_xy_canvas`。
- **本地化编码铁律**：所有 `localisation/<lang>/*_l_<lang>.yml` 必须为 **UTF-8 with BOM (`EF BB BF`)**，首行为 `l_<lang>:`，键值格式 ` key:0 "text"`。

---

## 5. 交付前必跑的确定性门禁命令

1. **IR 编译（适用于 L1 数据内容）**：
   ```bash
   python3 tools/hoi4_ir_compiler.py <your.ir.json> --out-dir dist/<target>
   ```
2. **静态 AST + Scope + 1.19.2 API 白名单 + BOM 校验**：
   ```bash
   python3 tools/hoi4_verify.py --strict <changed_files_or_dirs>
   ```
3. **地图拓扑与语义导出（修改 `map/` 或 `history/states/` 时必跑）**：
   ```bash
   python3 tools/hoi4_map_check.py --strict
   ```
4. **原版冗余拦截（提交前）**：
   ```bash
   python3 tools/modkit.py check --staged
   ```

## 6. P0 门禁与地图修复记录（2026-11-29）

- Grounding 从本机随包文档抽出 **30 个 parent token、21 个 AI scope、9 个 context**，禁止空枚举静默跳过校验。原版表中的 test_contesded_states 拼写沿用引擎定义。
- 正例回归同时覆盖原版 usa.txt、afghanistan.txt、00_on_actions.txt、GER - Germany.txt 和含国家 tags 的 IR。非法 parent token、非法 AI scope、相对坐标碰撞、虚构 Modifier 模板成员、未知循环子语句与历史指令，以及 modkit 严格模式，均有对应负例。
- 全局 on_startup、on_daily、on_weekly、on_monthly 先进入国家或州作用域。on_state_control_changed 当前执行作用域为新控制国。on_naval_invasion、on_paradrop、on_units_paradropped_in_state 当前执行作用域为州，ROOT/FROM 按各钩子原版脚本解释。
- prim_try_spend_treasury 返回临时变量 tmp_tx_ok，调用者仅在值为 1 时发业务奖励。prim_clamp_scratch 返回 tmp_out。交互中改动态修正变量后，可在修正所属作用域调用 prim_refresh_dynamic_modifier。
- 地图 5 条 VP 越界源自省份已重划、记录仍留在旧州。11972/1 迁到州 1041，8018/1 迁到州 755，12732/10 迁到州 1044。4205/1 和 5193/1 已分别存在于州 1114 和 1113，删除旧州重复记录。
- 沿海标记按 Mod 现有位图修正。1148、1772、4233、11546、12040 已失去海岸，4131、8058、12650 现与海相邻。这八个定义行原先沿用原版，相关省份未配置港口设施。本次采用现有地图边界作为依据。
- 原版地图基线与修复后的 Mod 地图均为零诊断。hoi4_map_check.py --strict 在任何 error 时返回 1，诊断必须带 severity。
- 本地化小范围覆盖使用 localisation/<lang>/replace/*_l_<lang>.yml，仓库中英目录已有实例。新键仍放正常语言目录。
