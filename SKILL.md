---
name: fanqie-workbench
description: >-
  番茄小说中文长篇网文创作、审改与百万字连载工程操作系统，以番茄快爽与完读率契约为主战场，兼容稳推、慢燃、叠档、女频、古言修仙、规则怪谈与黑色幽默。
  凡涉及网文脑洞起书、书名简介、黄金三章、连载续写、整卷按幕推进、旧书与生肉TXT接管、去AI腔精修、诊毒点、未发存稿合章、完本导出或拆书换血，即使未明言调用技能也应启用。
  不用于非虚构公文、技术文档、学术写作或单纯提取外部作者量化文风指纹。
license: MIT
compatibility: "Optional read-only-on-prose CLI (scripts/workbench.py) requires Python 3.10+ stdlib only; no network."
metadata:
  author: 番茄工作台
  version: "5.4.0"
---

# 番茄工作台

## 一、三态隔离与跨态回跳（每次仅入一态，禁混载）

- **构盘态**（立项/书名简介/拆书/排章纲/结算/旧书接管）：只读 [长篇工程](references/serial.md)。
- **写手态**（试写/黄金三章/日常顺写）：只读 [写作内核](references/craft.md) 与 `pack` 包，调性与人称以包内 `L0` 创作基因为准；**禁读审改手册、案例、远期卷纲与旧卷正文**。
- **审改态**（轨 1 卫生码命中/用户点名诊毒精修/幕末通读揪出问题/未发合章）：只读 [审改手术](references/edit.md)。
- **跨态回跳**：写手态遇设定缺口时停笔 -> 回构盘态只改设定并记入状态账备忘 -> 重跑 `pack` -> 回写手态。

## 二、生命周期 Runbook

1. **轻任务**（脑洞/书名简介/试写/润色/拆书）：**零建档**，按态读单份文档直出。
2. **起盘锁样**：新书 `init --stage seed` -> 落盘设定/人物/卷纲与首幕章纲（锚点须用 `### 第X幕 幕名(Cxxx-Cyyy)` 与 `### Cxxx`）-> 写黄金三章过 `check --brief --seams --hygiene` -> 截 2-4 段锁 `L0` -> `init --stage serial` 并初填状态账热态。旧书 `init --stage serial` -> `split <原件.txt> --dry-run` -> `split`（重号按需用 `--on-duplicate`）-> 设 `published_chapter` 并按长篇工程§四反推落盘。
3. **日常闭环**：`pack Cxxx --out 草稿/pack_Cxxx.md` -> 写手态顺写，定稿存 `正文/Cxxx.md`（首行 `# 第N章 章题`）-> `check Cxxx --hygiene` -> 对照 `L1`/`L3` 核数值、伤势与知情边界（只修事实不动文气）。机械硬伤当场修；**仅轨 1 卫生码强制进审改态且每章只修一轮，轨 2 生命力码非阻断仅记入幕末漂移复盘**。
4. **幕末结算**：`check <本幕章区> --brief --seams --hygiene` -> 刷新状态账 -> **排下一幕幕纲与单章轻章纲**；发布后同步 `published_chapter`。60-90 章半卷归档；卷末只信正文重构设定与 `L0`；完本 `export`。

## 三、四条底线

1. **原件只读**：生肉 TXT 与参考稿绝不修改。
2. **正文纯净**：禁留 Markdown 粗体、斜体、反引号、术语或自检说明。
3. **改前留版**：正文大改备至 `正文/旧版/`，重构备至 `记忆/归档/`，禁正则盲替。
4. **已发不可逆**：已发章禁合/拆/改号；未发合章须同步重映射状态账。

## 四、工具与样本

- **工具箱**（`-C <目录>` 指定书库，`--help` 查参，全支持 `--json`）：[scripts/workbench.py](scripts/workbench.py)（`init`/`pack`/`stats`/`check`/`split`/`export`）
- **审改对照**（跨题材抽 1 篇）：[悬疑博弈](references/examples/suspense-game.md)｜[荒诞喜剧](references/examples/wild-comedy.md)｜[史诗燃点](references/examples/epic-spark.md)｜[历史权谋](references/examples/history-intrigue.md)
