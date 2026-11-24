# 约束清单

项目：1947-Victory-Day（HOI4 mod 仓库现状评估）

阶段：S5

## 约束

| 编号 | 约束 |
|---|---|
| C1 | 范围：把 https://github.com/840373461www-cpu/1947-Victory-Day 克隆到 /home/c6h4o2/dev/1947-Victory-Day，对该仓库现状做只读评估（结构、内容规模、可玩性缺陷、 工程流程、风险），并把评估产物提交在本地分支 assessment/S1 上。不做：修改任何 mod 内容文件、 启动或安装游戏、清理 git 历史、压缩仓库体积、推送、建 PR、改远程。 |
| C2 | 产出物：仓库根 现状评估.md（S1 评估正文）与 架构梳理.md（S2 逐目录来源梳理）； assessment/verify.py（头条指标校验）、assessment/classify.py（逐文件来源分类）； 架构梳理-文件分类.tsv（11696 行逐文件结论）；tools/modkit.py、MODKIT.md、 modkit.conf.json、modkit/pending.tsv、modkit/allow-same.tsv；docs/hoi4-modding/ 下的 开发手册（README、语法、接口、字段、配方、排错、API 索引、schema.json、templates/、data/） 与 tools/extract-schema.py；constraints/constraints.yaml 及其生成的 CONSTRAINTS.md 与 constraints.html；stages/S1.md 至 S4.md。全部只放在本地分支 assessment/S1， main 保持在 99519cf 不动。 |
| C3 | 验收标准：assessment/verify.py 退出码 0 并打印文件数、提交数、与原版逐字节相同文件数、 事件引用缺口数、CPS 注册缺口、括号失衡文件、中英文文本键数、重复省份数； 这些数字与 现状评估.md 正文一致；正文中每条缺陷都写明仓库内路径与判定方法； 阶段结束时 git status 干净，main == 99519cf。 |
| C4 | 允许执行的命令：git clone/status/log/diff/show/ls-files/branch/checkout/add/commit； python3 只读分析脚本；grep/rg、wc、du、file、od、md5sum、ls、tree；只读读取 /mnt/nvme_data/GAME/Hearts of Iron IV 下的原版文件作为比对基线； render-constraints.mjs 与 stage-close.sh。 |
| C5 | 禁止的操作：push、改 remote、改写已推送历史、force、删分支或 tag；编辑、删除、重命名 被评估仓库里的任何 mod 内容文件；写入或修改 /mnt/nvme_data/GAME 下任何文件；启动游戏或 Steam；pkill/killall 按名字杀进程；回显密钥；下载或安装第三方校验工具。 |
| C6 | 预算：单次会话；克隆与静态校验合计不超过 90 分钟；不做 git gc/repack、不做二进制资产 处理、不跑需要启动游戏的动态验证。原版基线取本机已装的 1.17.4，版本漂移造成的差异 在正文中显式标注。 |

## 范围

做：
- 克隆仓库到 /home/c6h4o2/dev/1947-Victory-Day
- 统计仓库结构、提交历史、作者、体积、文件类型
- 与本机原版 1.17.4 做逐文件比对，区分原版复制、原版改写、模组新增
- 静态校验脚本类文件：括号配平、事件/国策/肖像引用、国家标签注册、省份与州、本地化覆盖
- 评估协作与发布流程（.bat 同步脚本、提交习惯、README/许可证/CI 缺失）
- 输出分级建议

不做：
- 修改 mod 内容
- 启动游戏做动态验证
- 修复上述缺陷
- git 历史清理与体积压缩
- 推送、PR、Steam 创意工坊操作

## 产物

| 编号 | 路径 | 形态 |
|---|---|---|
| ART1 | 现状评估.md | Markdown 评估报告 |
| ART2 | assessment/verify.py | 只读校验脚本 |
| ART3 | constraints/constraints.yaml | 约束清单（含生成的 CONSTRAINTS.md 与 constraints.html） |
| ART4 | stages/S1.md | 阶段收尾文档 |
| ART5 | 架构梳理.md | Markdown 架构与来源梳理（含完整目录树） |
| ART6 | assessment/classify.py | 逐文件来源分类脚本 |
| ART7 | 架构梳理-文件分类.tsv | 逐文件分类表（path/bytes/class/source/similarity/dup_group） |
| ART8 | stages/S2.md | 阶段收尾文档 |
| ART9 | tools/modkit.py | 差异开发 CLI（index/status/mark/export/prune/check/hook） |
| ART10 | MODKIT.md | 使用说明与工作流 |
| ART11 | modkit/pending.tsv | 待改标记清单（与 allow-same.tsv 同目录） |
| ART12 | stages/S3.md | 阶段收尾文档 |
| ART13 | docs/hoi4-modding/ | mod 开发手册（8 份文档 + schema.json + api-index.md） |
| ART14 | docs/hoi4-modding/templates/ | 17 个可直接复制的模板文件 |
| ART15 | tools/extract-schema.py | 从原版重新抽取接口与字段的只读脚本 |
| ART16 | docs/hoi4-modding/data/ | 抽取产物（inventory/fields/enums） |
| ART17 | stages/S4.md | 阶段收尾文档 |
| ART18 | 现状评估.md | 1.19.2 基线评估（含与 1.17 结论的更正表） |
| ART19 | 架构梳理.md | 1.19.2 基线逐目录来源梳理 |
| ART20 | assessment/arch_report.py | 架构表的可重算脚本 |
| ART21 | tools/build-api-index.py | 从游戏自带 documentation 生成 API 索引 |
| ART22 | stages/S5.md | 阶段收尾文档 |

## 验收

入口：python3 assessment/verify.py --vanilla "/mnt/windows_e/Hearts of Iron IV"

| 检查项 | 来源 | 判定 |
|---|---|---|
| A1 | C3 | verify.py 退出码为 0，报告行数与原版一致（6353 同原版、68 个未注册历史标签、 1222 个事件引用、801 个无定义肖像）；1.19.2 基线下 CPS 已注册、省份重复归属为 0； 手册计数（建筑 55、on_action 115、标签 439）与 enums.md 一致。 |
| A2 | C2 | 现状评估.md 中出现的头条数字与 verify.py 输出逐项一致。 |
| A3 | C3 | 正文每条缺陷都给出仓库内路径与判定方式，可被独立复核。 |
| A4 | C5 | git log main 仍为 99519cf，且被评估的 mod 文件无任何改动（git diff 99519cf --stat 为空）。 |
| A5 | C2 | 收尾时 git status 干净，评估产物全部落在 assessment/S1 分支的单个提交里。 |

## 命令

允许：
- git clone / status / log / diff / show / ls-files / branch / checkout / add / commit
- python3（只读分析脚本）
- grep / rg / wc / du / file / od / md5sum / ls / tree
- render-constraints.mjs constraints/constraints.yaml
- stage-close.sh --stage S1 --entry "<入口命令>"

禁止：
- push / remote 变更 / 历史改写 / force / 删分支
- 编辑或删除 mod 内容文件
- 写入 /mnt/nvme_data/GAME 下任何文件
- 启动游戏或 Steam
- pkill -f / killall / 按名字模糊终止
- 回显密钥
- 安装第三方校验工具

## 预算

- 时间：单次会话，克隆与静态校验合计 ≤ 90 分钟
- 成本：0（只用本机已有原版基线，无外部服务）
