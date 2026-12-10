---
name: fanqie-workbench
description: >-
  番茄小说中文长篇网文创作、审改与百万字连载工程操作系统，以番茄快爽与完读率契约为主战场，兼容稳推、慢燃、叠档、女频、规则怪谈与黑色幽默。
  凡涉及网文脑洞起书、书名简介、黄金三章、连载续写、整卷按幕推进、旧书与生肉TXT接管、去AI腔精修、诊毒点、未发存稿合章、完本导出或拆书换血，即使未明言调用技能也应启用。
  不用于非虚构公文、技术文档、学术写作或单纯提取外部作者量化文风指纹。
license: MIT
compatibility: "Optional read-only-on-prose CLI (scripts/workbench.py) requires Python 3.10+ stdlib only; no network."
metadata:
  author: 番茄工作台
  version: "5.0.0"
---

# 番茄工作台

## 一、三态隔离（每次仅入一态，禁混载）

- **构盘态**（立项/分卷/结算/旧书接管）：只读 [长篇工程](references/serial.md)。
- **写手态**（试写/黄金三章/日常顺写）：只读 [写作内核](references/craft.md)；**写前禁读审改手册或同题材案例**。
- **审改态**（`check` 亮码/诊毒/精修合章）：只读 [审改手术](references/edit.md)；脱水复健可跨题材抽读 1 篇案例对照。

## 二、生命周期 Runbook

1. **轻任务**（脑洞/书名简介/试写/润色/拆书）：**零建档**，按态读单份文档直出。
2. **起盘锁样**：`init --stage seed`（旧书先 `split <原件.txt> --dry-run`）→ 落盘设定/人物/卷纲 → 写黄金三章过 `check --brief --seams --hygiene` → 截 2-4 段锁 `L0` → `init --stage serial`。
3. **日常闭环**：`pack Cxxx --out 草稿/pack_Cxxx.md` → 仅读 [写作内核](references/craft.md) 顺写 → `check Cxxx --hygiene`；**无诊断码直接入库，亮码才进审改态，禁同档循环自改**。
4. **结算完本**：幕末 `check <章区> --brief --seams --hygiene` 刷新状态账；60-90 章半卷归档；卷末归档后只信正文重构设定与 `L0`；完本 `export`。

## 三、四条底线

1. **原件只读**：生肉 TXT 与参考稿绝不修改。
2. **正文纯净**：禁留 Markdown 粗体、反引号、术语或自检说明。
3. **改前留版**：正文大改备至 `正文/旧版/`，重构备至 `记忆/归档/`，禁正则盲替。
4. **已发不可逆**：已发章禁合/拆/改号；未发合章须同步重映射状态账。

## 四、工具与样本

- **工具箱**（`--help` 查参，全支持 `--json`）：[scripts/workbench.py](scripts/workbench.py)（`init`/`pack`/`stats`/`check`/`split`/`export`）
- **跨题材呼吸对照**：[悬疑博弈](references/examples/suspense-game.md)｜[荒诞喜剧](references/examples/wild-comedy.md)｜[史诗燃点](references/examples/epic-spark.md)｜[历史权谋](references/examples/history-intrigue.md)
