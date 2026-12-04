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

- **脚本变量的保守数值预算**：项目护栏范围 `[-2147483.648, +2147483.647]`。
  - **量纲约定**：宏观经济/财政变量统一以 **百万（M）或十亿（B）** 为单位，单次乘法中间值禁止超过 `2,000,000`；百分比缩放优先使用 `tools/slices/00_primitives` 中的 `prim_safe_pct_of`（先除后乘；a729 实测能保留 0.05 / 100 * 50 = 0.025，精度及溢出边界应另行实测）。
- **周期调度护栏**：`on_daily`、`on_weekly`、`on_monthly` 按国家触发，直接使用国家 flag 门控；在这些钩子中再次遍历全部国家会重复结算。`on_startup` 为全局入口，需要显式进入国家作用域。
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
- on_startup 为全局入口；on_daily、on_weekly、on_monthly 为国家入口，月度切片直接 if 门控。原版 05_lar 的通用 on_weekly、08_bba 与 12_wuw 的通用 on_monthly 均直接使用国家条件；随包钩子清单分别列出通用与 _TAG 形式。on_state_control_changed 当前执行作用域为新控制国。on_naval_invasion、on_paradrop、on_units_paradropped_in_state 当前执行作用域为州，ROOT/FROM 按各钩子原版脚本解释。
- prim_try_spend_treasury 返回临时变量 tmp_tx_ok，调用者仅在值为 1 时发业务奖励。prim_clamp_scratch 返回 tmp_out。交互中改动态修正变量后，可在修正所属作用域调用 prim_refresh_dynamic_modifier。
- 地图 5 条 VP 越界源自省份已重划、记录仍留在旧州。11972/1 迁到州 1041，8018/1 迁到州 755，12732/10 迁到州 1044。4205/1 和 5193/1 已分别存在于州 1114 和 1113，删除旧州重复记录。
- 沿海标记按 Mod 现有位图修正。1148、1772、4233、11546、12040 已失去海岸，4131、8058、12650 现与海相邻。这八个定义行原先沿用原版，相关省份未配置港口设施。本次采用现有地图边界作为依据。
- 原版地图基线与修复后的 Mod 地图均为零诊断。hoi4_map_check.py --strict 在任何 error 时返回 1，诊断必须带 severity。
- 本地化小范围覆盖使用 localisation/<lang>/replace/*_l_<lang>.yml，仓库中英目录已有实例。新键仍放正常语言目录。


## 7. 1.19.2 a729 真机签收（2026-11-29）

本轮以独立临时 Mod 加载原版 1936 德国，在 1920×1080、DX11/Wine 下验收。临时包与截图、game.log、error.log 保存在 dist/runtime_probe 和 dist/probe_evidence。原版成就与 DLC 校验消息单独保留，以下结果均来自带 VDPROBE 的日志或前后画面对照。

| 探针 | 实测结论与生成约束 |
|---|---|
| check_variable 的比较符 | 引擎拒绝双等号；复核探针同时确认 >=、<=、!=、?= 报 unexpected token。保留 =、>、< 或 var/value/compare 写法，compare 枚举在完整和简写形式下均校验。 |
| 小量级百分比 | 原始先除后乘得到 0.025，先乘后除也得到 0.025。移除针对该例的量级分流。静态数值护栏是项目约定，不能用它推断所有指令的内部存储类型。 |
| 动态修正按钮刷新 | 同一按钮回调中，总 political_power_factor 依次为 0.262、未强制时 0.262、强制后 0.612，游戏日期始终停在 1936.1.1.12。force_update_dynamic_modifier 在当前作用域立即刷新。 |
| 决议仪表盘 | category 挂载成功，原版精灵确有 21 帧。帧 1 与帧 21 显示不同席位填充。初始化为 1，写入时 clamp 到 1..21，百分比值应先换算为帧值。 |
| 坐标散点 | change_scope = no、平行 x/y 数组、array^i 和零宽高 slotsize 可用。20 个点沿固定 y 排列，横向间距 25。1×1 步长对照出现横向每点额外 1 像素，本例未出现纵向漂移。 |
| 州面板 dirty | selected_state_context 可用 ROOT.vd_ui_dirty 跟踪国家变量，global.vd_ui_dirty 跟踪全局变量。写入必须对准同一作用域；控制台选中州后不带国家前缀的 set_var 会改州变量。通过显式 GER/global 写入并对照标记位置验证。 |
| 按窗口名挂载与顶栏 | parent_window_name = "topbar" 成功挂载；其实际容器名为小写 topbar。x=960 的现有顶栏切片在本次 1080p 布局可见，未压住煤炭/市场入口。自定义 parent-name 探针标签故意位于按钮区，可见其叠放，不能据此承诺任意容器均适用。 |

本地化表头行尾注释实测会报 Expected quotation mark，首行保持纯语言头。随包除法文档虽然列出 if_zero，除数为 0、if_zero=7 的样例实际仍得到 0。参数表保留其合法性并发出 UNRELIABLE_IF_ZERO 警告；需要非零除零替代值时使用显式条件判断。


## 8. P1-Must 输入与检查范围

- IR 入口使用 [ir_schema.json](ir_schema.json) 严格校验。实现过的对象、角色和选项均拒绝未知字段。脚本正文允许原始字符串、有序字符串数组或指令对象；指令对象键由生成后校验器检查。运行依赖为 Pillow 与 jsonschema。
- 国策保留旧 parent 写法。prerequisites 的外层为 AND、内层为 OR；relative_position_id 独立指定布局锚点。未指定坐标和锚点时，默认依附 prerequisites[0][0]，沿用 dx/dy 布局。互斥关系先检查目标，再补双向边。单独设置 x 或 y、重复 ID、缺失引用、前置循环都会失败。character.desc 尚未实现，Schema 明确拒绝。
- 国策的 `select_effect`、`allow_branch`、`ai_will_do` 接受脚本块正文，`cancel_if_invalid` 和 `continue_if_invalid` 接受 JSON 布尔值。西法中文内容规格维护在 [FRA_TECHNOCRAT_SPEC.md](FRA_TECHNOCRAT_SPEC.md)，其中列明了国策、事件、州引用及引擎验收条件。
- @state 支持现有本地化键、数字 ID、有效中英州名、州文件名后缀及下划线拼写。仅解析脚本和引用字段。自然语言名称和描述原样保留。重名需要改用明确 ID。当前南京为 1035、江苏为 598、上海为 613。
- 常用参数表位于 tools/hoi4_parameters.py，共 17 条。逐条核对本机 effects/triggers 文档，建筑施工的四键另对照 4,587 个原版调用。变量和数组的文档简写、事件的 months/random、限时 Idea 的 years/months/days 都保留；复杂数学表达式内部仍由引擎终审。
- Idea/角色引用按原版、Mod、overlay 的有效同路径文件与 replace_path 合并。顾问 idea_token 与 character instance 内的角色均纳入合法 Idea 来源。
- scripted_gui 的窗口和父窗口必须是 containerWindowType，子按钮与图标仅作为控件索引。effects 只接受点击回调，triggers 接受 click_enabled、visible、enabled 及对应组合键形式。动态列表条目容器也检查名称。此检查覆盖名称引用，实际布局和刷新行为按第 7 节真机验收。04_frame_gauge 的空分类显式设置 visible_when_empty = yes。
- 州拓扑与铁路使用像素邻接加 sea 海峡、再扣除 impassable 的统一图。海南 591 与广东 1033 双向邻接。此图表示潜在连通，不承诺战时海峡/运河通行权限。原版回退州文件先去除 vanilla: 来源前缀，再生成文件名别名。
- scientist、joint_focus、mean_time_to_happen 等新增 IR 字段，复杂动态作用域链推断及 default.map 细节校验留待内容需求触发。当前仅完善基础设施与临时探针；业务内容留待后续明确指令。
- 地图按需触发清单：修改地图格式时补 provinces.bmp 的 24-bit / BI_RGB 文件头校验、东西环绕邻接、definition.csv 重复 ID/RGB 与连续性、sea 省份误入 State、supply_nodes.txt 引用检查。lake 不作一律禁止，原版存在合法入州实例。本轮未实现这些检查，零诊断仅覆盖已实现规则。

修正复跑的 transaction_fail 日志中政治点数为 2.324 → 2.324，扣款失败未发奖励。复跑前 vd_probe_double_equals.txt 内比较符已改成单等号，文件中遗留的 equals_double PASS 标签不代表双等号通过；原始拒绝日志与复跑源文件分别保存在 dist/probe_evidence。
