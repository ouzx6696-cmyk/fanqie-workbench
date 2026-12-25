# 架构与维护指南

本文面向仓库维护者，说明番茄工作台 V8.5 的整体组织方式、离线引擎模块依赖、模板解析契约以及日常验证流程。

## 整体设计原则

1. **按需加载**：[SKILL.md](SKILL.md) 保持轻巧简洁，仅根据用户当下的目标将请求路由到对应的方法或流程文档；构盘与主笔阶段不接触审改反例与对照样章，确保创作上下文纯净。
2. **维度解耦**：阅读载体（`carrier`）、兑现节奏（`rhythm`）、语言语域（`register`）与单书风味契约各自独立生效，便于适配不同题材与连载平台。
3. **单一事实源**：已经定稿的正文是唯一的故事事实，大纲只表达规划，跨幕记忆则由幕次总结与未结伏笔共同承担；任务路由表的唯一定义位于 `scripts/_wb/routes.py`，通过 `scripts/sync_entry.py` 与 `SKILL.md` 保持自动同步。
4. **清晰的工具边界**：离线脚本全部基于 Python 3.10+ 标准库编写，零网络依赖，只负责上下文编译、客观指标体检与安全文件读写，从不越界替代创作判断。

## 目录与资产

| 层级 | 路径 | 职责说明 |
|---|---|---|
| 技能入口 | `SKILL.md`、`agents/openai.yaml` | 承载十项任务路由、写作与边界底线，以及五条命令的速查说明。 |
| 方法册（7） | `references/methods/` | 涵盖 `premise`、`flavor`、`structure`、`scene`、`prose`、`opening` 与 `surgery` 七个核心创作环节。 |
| 流程册（3） | `references/flows/` | 分别覆盖 `serial`（立项与连载）、`revision`（修订与恢复）和 `library`（切分与导出）。 |
| 审改样章（5） | `references/examples/` | 收录五篇异题材对照样本，仅在审改阶段按需抽读。 |
| 作品模板（6） | `assets/templates/` | 提供 `book.yaml`、`flavor.md`、`bible.md`、`cast.md`、`outline.md` 与 `acts.md` 六份骨架。 |
| 离线引擎 | `scripts/` | 包含主入口 `workbench.py`、路由校验脚本 `sync_entry.py` 以及 `_wb/` 下的六个无环核心模块。 |

## 引擎模块依赖（`scripts/_wb/`）

```text
routes  ──► (无内部依赖)
rules   ──► (无内部依赖)
common  ──► rules
pack    ──► common, routes, rules
audit   ──► common, rules
io_ops  ──► common
workbench ──► _wb 导出与 5 个 cmd_*；sync_entry ──► common, routes
```

各核心模块的职责分工如下：

- `routes.py`：集中定义十项任务的路由表、对应角色、必读/按需/禁读路径以及 `entry_table()` 渲染函数。修改路由后，运行 `python -B scripts/sync_entry.py --write` 即可同步更新 `SKILL.md`。
- `rules.py`：维护十六项双轨诊断码（八项轨一硬卫生与八项轨二生命力指标）、载体与语域阈值，以及 `FlavorContract` 的解析与匹配逻辑。
- `common.py`：提供路径安全守卫（要求作品目录位于技能目录之外且拒绝写入符号链接）、UTF-8/GB18030/UTF-16 自动解码与稀疏坏字节恢复、原子写盘、`book.yaml` 解析、章节扫描与双口径计字。
- `pack.py`：编译五层防泄底上下文包（`L0` 常量与原生样段、`L1` 当幕计划与活伏笔及近两幕总结、`L2` 前文滑窗、`L3` 点名规则与核心人物卡/小人物表/退场表、`L4` 当章轻纲），同时生成带节奏控温的 `ENGINE_BRIEFING`；支持早章自动剥离幕末合同与人物未揭底牌、按 `< target` 过滤历史信息，以及通过 `--max-chars` 按锚点优雅降级。
- `audit.py`：执行机械硬伤检查、双轨十六码卫生体检、破味词匹配、章长偏差与未发存稿统计、章节接缝分析（包含 `ending_ai_cliche` 检测），以及跨卷章题查重（`--titles` 与 `--title-ref`）。
- `io_ops.py`：负责 `init` 的非覆写初始化建档、`split` 的只读无损切分（支持卷内重编号、卷首楔子与番外分流），以及 `export` 的纯净 TXT 导出与读回核验。

## 模板解析契约

以下标题与字段前缀会参与脚本解析，今后调整模板排版或润色提示语时，务必保持这些锚点兼容：

- `book.yaml`：包含十个配置键（`title`、`genre`、`carrier`、`rhythm`、`register`、`chapter_words`、`chapters_dir`、`daily_target`、`published_chapter`、`ignore_names`），每一个都在引擎中被实际消费。
- `设定/风味契约.md`：`## 破味词禁区`（按硬穿帮、语境复核、豁免三类前缀解析）与 `## 冷启动质感锚点`。
- `设定/作品设定.md`：`## 原生样段` 下的 `### 切片 N（来源：Cxxx）` 标题，以及供 `L3` 按名召回的常驻规则与势力三级标题（`### 标题`）。
- `设定/人物.md`：核心人物使用 `### 姓名` 标题，装包时自动剥离以 `- 远期演进` 或 `- 未揭底牌` 开头的行；`## 常驻小人物名录` 与 `## 归档与退场人物` 表格按首列姓名召回。
- `大纲/全书规划.md`：幕标题沿用 `### 第N幕 幕名（C001-C008）` 格式，早章自动剥离 `- 幕初→幕末状态变更合同` 行；章标题使用 `### C001`，点名清单识别 `- 出场人物：` 与 `- 动用规则与器物：` 前缀。
- `大纲/幕次总结.md`：顶部的 `## 未结伏笔与旧账` 自动带入 `L1`，`## 各幕总结` 下按 `### 截至 Cxxx` 标题提取最近两幕自动带入 `L1`。

## 日常验证

改动文档、模板或脚本后，运行以下两条命令完成回归验证：

```bash
python -B scripts/sync_entry.py --check
python -B -W error::SyntaxWarning -m unittest discover -s tests -v
```

测试套涵盖入口路由同步、全仓库内部相对链接可达性、角色禁读隔离、无环纯标准库模块依赖、`book.yaml` 十键校验、五层防泄底装包、十六码审计与跨卷章题查重，以及旧稿切分与纯净导出。日常维护方法文档时，保持语言流畅、凝练、通用，不混入具体外部作品的长篇案例。
