# 架构与维护指南

本文面向仓库维护者，说明番茄工作台 V1.0 Pro 的顶层操作系统架构、一幕一主笔（大幕拆半幕）执行粒度、六册单一事实源方法论、离线引擎模块依赖与回归验证流程。

## 整体设计原则

1. **六册正交支柱与单一事实源（SSOT）**：[SKILL.md](SKILL.md) 承载十二项无歧义任务路由，将构盘、写作、审改与书库管理收敛为**六册严格正交、零重叠核心方法**（`premise` / `flavor` / `world-cast` / `architecture` / `writing` / `surgery`）、五份纯机制题材卡与四册操作流程。每条核心创作公理全库仅在一处主定义，杜绝跨文件重复复制与单本案例堆砌；具体单书配方由外部拆书库的 `草稿/开书调用卡.md` 按需只读供应。
2. **严格角色隔离**：构盘（`planner`）与主笔（`writer`）禁读 `surgery.md` 与 `references/examples/`；主笔（`writer`）仅读 `writing.md`，同时禁读全知构盘方法（`world-cast.md` / `architecture.md`）、`references/genres/` 与 `草稿/构盘/`。同一会话完成构盘后，正式开写前须开启新会话或用 `pack` 加载干净上下文。
3. **单一事实源与三层记忆**：定稿正文是全书唯一故事事实，大纲只表达规划，百万字长篇记忆由长期母体系卡、中程 `大纲/卷次总结.md` 与近程 `大纲/幕次总结.md`＋滑窗三层接力；任务路由表唯一定义位于 `scripts/_wb/routes.py`，通过 `scripts/sync_entry.py` 与 `SKILL.md` 自动同步。
4. **清晰的工具边界**：离线脚本基于 Python 3.10+ 标准库、零网络依赖，只负责确定性结构核对、静态格式 lint、篇幅复算、防泄底装包、语境校准后的机械/双轨体检与安全文件读写；情绪振幅、主角野气与叙事呼吸一律交由 Agent 通读原文拿捏。

## 目录与资产（48 个洁净文件）

| 层级 | 路径 | 职责说明 |
|---|---|---|
| 技能入口 | `SKILL.md`、`agents/openai.yaml` | 十二项任务路由、五条底线、外部调用卡接口与七命令速查。 |
| 核心方法（6） | `references/methods/` | 构盘与定调（`premise` / `flavor` / `world-cast` / `architecture`）＋正文实战（`writing`）＋实读审改（`surgery`），严格正交零重叠。 |
| 题材机制卡（6） | `references/genres/` | `index.md` 入口及五大类纯机制推演卡（脱去单本微型剧本，仅构盘按需查阅）。 |
| 操作流程（4） | `references/flows/` | `serial`（立项与连载）、`revision`（修订与恢复）、`library`（接管与导出）、`tools`（七命令详查）。 |
| 审改样章（5） | `references/examples/` | 五篇异题材对照样章（仅审改抽读，并作 `check` 零误报回归锁）。 |
| 作品模板（6+1） | `assets/templates/`、`assets/构盘底稿.md` | 六份入库骨架（`book.yaml` / `flavor.md` / `bible.md` / `cast.md` / `outline.md` / `acts.md`）与构盘后台底稿。 |
| 离线引擎 | `scripts/` | 主入口 `workbench.py`、路由同步脚本 `sync_entry.py` 与 `_wb/` 下八个无环核心模块。 |

## 引擎模块依赖（`scripts/_wb/`）

```text
routes    ──► (无内部依赖)
rules     ──► (无内部依赖)
common    ──► rules
pack      ──► common, routes, rules
audit     ──► common, rules
io_ops    ──► common
blueprint ──► common
capacity  ──► common
workbench ──► _wb 统一导出与 7 个 cmd_*；sync_entry ──► common, routes
```

各核心模块职责：

- `routes.py`：集中定义十二项任务路由、角色与禁读清单，以及 `entry_table()`。修改后运行 `python -B scripts/sync_entry.py --write` 同步 `SKILL.md`。
- `rules.py`：维护二十项双轨诊断码（八项轨一硬卫生与十二项轨二探针）、载体/语域阈值及 `FlavorContract` 解析；轨一内置动宾“建国”、跨词“苍老许多”与系统提示框章号防误报守卫。
- `common.py`：路径安全守卫、多编码解码与坏字节恢复、原子写盘、`book.yaml` 共享解析、卷幕正则、不跨级泄漏的 `split_sections`、章节扫描与双口径计字。
- `pack.py`：编译**幕/半幕级（兼容单章）五层防泄底上下文包（`L0`–`L4`）**与 `ENGINE_BRIEFING`；支持 `pack C001-C008` 与 `--act N` 区间打包（汇总全轮召唤人物与规则并集、智能门控上半幕/整幕状态变更合同、L2 自动挂接前 2 章接缝）；对 `L0` 原生样段按窗口自动裁剪（默认开篇 2 条 + 近目标章 3 条，上限 5 条）；归档表召回兼容本轮退场人物，规则/人物卡兼容本轮首现公开信息；`meta` 输出 `is_act_pack`、`layer_chars`、`layer_ratios` 与 `bloat_warnings`。
- `audit.py`：执行机械硬伤检查（`markdown_residue` 豁免引号内 1–2 字平台星号和谐词）、语境校准后的双轨二十码体检（移动端轻喜/激战短段、对白奏疏条陈、段首吐槽破折号与对白感叹号分轨）、章长与存稿统计、接缝及跨卷章题查重（区分系列递增/首尾回环与真重名）。
- `io_ops.py`：`init` 非覆写建库；`split` 原件只读切分（方括号卷标、章标锁定防正文“第一回合”误切、番外区子章自动归 `番外XX.md`、缺章区间压缩与异常跳号提示）；`export` 纯净 TXT 导出核验。
- `blueprint.py`：只读核对卷/幕/章覆盖（兼容滚动大卷与 `--partial`）、前置章 DAG、`--trace`/`--impact`、`--threads` 线索可达，并内置轻量只读静态 lint（同行多章号、小人物裸章号、`###` 含顿号/逗号、`## 原生样段` 尾追污染、未命中召唤主名）。
- `capacity.py`：只读解析 `草稿/构盘/容量.md`，按 `book.yaml` 的 `chapter_words` 复算紧凑/展开篇幅与 `--target` 差额。

## 模板与构盘解析契约

以下锚点参与脚本解析，维护模板时保持兼容：

- `book.yaml`：十个配置键全部被引擎实际消费。
- `设定/风味契约.md`：`## 破味词禁区`（硬穿帮/语境复核/豁免）与 `## 冷启动质感锚点`。
- `设定/作品设定.md`：`## 原生样段`（必须置底）下的 `### 切片 N（来源：Cxxx）`，以及供 `L3` 按主名精确召回的规则与势力三级标题（零顿号/逗号、零终态括号，支持名称内连字符如 `A-17`，隐藏底牌放多行缩进块）。
- `设定/人物.md`：核心人物 `### 姓名`（无章号静默行锁初见态，后续变动按单章号另行追加；隐藏块自动剥离）；`## 常驻小人物名录`（第 5 列自动剥离）与 `## 归档与退场人物` 按首列分词精确召回。
- `大纲/全书规划.md`（及分卷 `大纲/第N卷.md`）：卷 `## 第1卷 卷名（C001-C080）`、幕 `### 第1幕 幕名（C001-C008）`（早章剥离状态变更合同）、章 `### C001`、必填 `- 核心主戏`、可选 `- 前置章：` 与召唤清单 `- 出场人物：` / `- 动用规则与器物：`。
- `大纲/幕次总结.md`：`## 未结伏笔与旧账`（支持行尾 `[已收：Cxxx]` 无损回收）与 `### 截至 Cxxx` 最近两幕总结；`大纲/卷次总结.md` 不参与逐章扫描，专作跨卷中程记忆总账。
- `草稿/构盘/线索.md`（四列表）与 `草稿/构盘/容量.md`（五列表），支持 HTML 注释并保留原行号。

## 日常验证

```bash
python -B scripts/sync_entry.py --check
python -B -W error::SyntaxWarning -m unittest discover -s tests -v
```
