# 番茄工作台架构设计（DESIGN v5.0）

本文档说明 `fanqie-workbench v5.0` 的整体设计模型、模块边界、单向契约与测试门禁。面向维护者阅读，**不参与运行时加载**。

## 一、顶层命题与四层架构

`fanqie-workbench` 是面向 AI Agent 的中文长篇网文连载操作系统，围绕单一核心不变量构建：**在百万字长程连载中，同时守住「单章活人生命力」与「跨章因果一致性」，且永不失控漂移。**

系统划分为职责严格单向解耦的四层：

1. **入口层（[SKILL.md](SKILL.md)）**：生命周期 Runbook + 三态互斥隔离锁 + 四条不可逆底线，按阶段驱动最小加载。
2. **三态正交认知层（`references/`）**：
   - [craft.md](references/craft.md)（写手态，≤1,600 字）：高频日常写稿唯一必读，纯正向生命力四引擎 + 四条叙事真实律；心法为默认值，本书调性与人称以 `pack` 的 `L0` 创作基因覆盖。
   - [serial.md](references/serial.md)（构盘态，≤3,200 字）：情绪商品立项与节奏档、活设定与关系圈、三级架构与四类幕型波形、三层记忆流转（含幕末排下幕章纲）、旧书接管、拆书与平台红线。
   - [edit.md](references/edit.md)（审改态，≤1,550 字）：写后专用，以 **Code-ID 诊断码契约**直接对接 `check --hygiene` 报警输出；「每章只修一轮」与「本书基线优先」保证闸门有确定出口。
   - `references/examples/`（4 篇黄金样本）：作为「跨题材脱水复健对照」与「工具箱零误杀活体基准」，写前严禁同题材载入。
3. **结构化数据契约层（`assets/templates/`）**：5 份零注释噪音骨架模板。`book.yaml` 仅保留 7 个全部被 CLI 消费的配置键（零僵尸配置）；4 份 Markdown 模板锚点与 `pack` 编译器一一对应。
4. **确定性只读引擎层（[scripts/workbench.py](scripts/workbench.py) + `scripts/_wb/`）**：纯 Python 3.10+ 标准库、对已有正文与生肉零修改：
   - `rules.py`：唯一事实源（SSOT），集中定义词表、现代白话防误杀正则、宽松双轨阈值、12 个标准诊断码与 `book.yaml` 配置键白名单。
   - `common.py`：编码、路径/符号链接守卫、中文数字、章节扫描与双口径计字。
   - `context.py`：`pack` 编译严格单调 5 层前缀——`L0_BOOK_CONSTANTS`（创作基因/锁定边界/世界刻度/原生样段）→ `L1_ACT_STATE`（幕纲合同/热态/不可逆总账/快照）→ `L2_ACT_PROSE`（本幕连续正文）→ `L3_SUMMONED`（本场召唤人物/规则/伏笔）→ `L4_TARGET_OUTLINE`（本章轻纲），附 `L0` 体检、悬空引用与空章纲 Lint；未填模板字段自动剔除，不进包。
   - `inspect.py`：`stats` 与 `check` 双轨审计（轨 1 硬红线可由 `--strict` 阻断退出码；轨 2 非阻断生命力雷达与窗口漂移趋势，`--brief` 完整展示，兼容 `“”` 与 `「」/『』`），仅输出 8 项核心生命力指标 + 2 项硬计数 + 标准诊断码。
   - `io_ops.py`：`init`（非覆写建档）、`split`（GB18030/UTF-8 无损切分）、`export`（流式纯净导出与原子覆盖）。

## 二、自动化架构契约（`tests/`）

1. [tests/test_skill.py](tests/test_skill.py)：锁定拓扑白名单、字数预算、纯 LF/POSIX 链接、零化石、**`rules.py` 全诊断码 ↔ `edit.md` 闭环**、`book.yaml` 零僵尸键、4 篇样本零缺陷与生命力黄金带及纯标准库约束。
2. [tests/test_workbench.py](tests/test_workbench.py)：覆盖 6 命令安全边界、严格单调 `L0–L4` 装包、双轨诊断码、`--brief`、`--strict`、直角引号与窗口漂移回归。
