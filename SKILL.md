---
name: fanqie-workbench
description: >-
  番茄小说中文长篇网文创作、审改与百万字长篇工程工作台技能，以番茄快爽与完读率契约为主战场，兼容稳推、慢燃、叠档、女频、规则怪谈与黑色幽默。
  凡涉及网文脑洞起书、起书名简介、黄金三章、连载续写、整卷按幕推进、旧书与生肉TXT接管、去AI腔精修、诊毒点、未发存稿合章、完本导出或拆书换血，即使未明言调用技能也应启用。
  不用于非虚构公文、技术文档、学术写作或单纯提取外部作者量化文风指纹。
license: MIT
compatibility: "Optional read-only-on-prose CLI toolkit (scripts/workbench.py) requires Python 3.10+ (stdlib only); no network required."
metadata:
  author: 番茄工作台
  version: "4.2.1"
---

# 番茄工作台（v4.2）

## 按意图最小加载

| 任务 | 必读文档 | 工具与交付 |
|---|---|---|
| **1. 轻任务**（脑洞/书名简介/试写/润色/拆书） | [写作内核](references/craft.md)（起名加 [长篇工程](references/serial.md)，诊毒加 [审改手术](references/edit.md)） | **零建档**，正文与分析严格分离直出 |
| **2. 新书起盘与黄金三章** | [长篇工程](references/serial.md) + [写作内核](references/craft.md)（写前禁读同题材示例防套壳） | `init --stage seed`；过 `check --brief --seams`，定稿锁 `L0` 后跑 `init --stage serial` |
| **3. 日常连载、幕末结算与卷末重构** | 日常只读 [写作内核](references/craft.md)；幕末/卷末结算读 [长篇工程](references/serial.md) | 写前 `pack Cxxx --out 草稿/pack_Cxxx.md`；一次顺写过 `check --hygiene`，禁同档轻模自改 |
| **4. 旧书接管、事后精修与完本导出** | 接管读 [长篇工程](references/serial.md)；精修读 [审改手术](references/edit.md) | `split --dry-run` / `check --seams --hygiene` / `export`；大改留前版，已发禁改号 |

## 四条硬底线

1. **原始输入只读不动**：生肉 TXT 与外部参考稿绝不修改。
2. **正文与分析彻底隔离**：正文不留 Markdown 粗体、反引号、写作术语或自检说明。
3. **先留前版、实读重写**：正文大改先备至 `正文/旧版/`，卷末重构先备至 `记忆/归档/`，禁正则盲替。
4. **已发章节不可逆**：已发布章严禁合章、拆章或改号；未发存稿合章须同步重映射状态账。

## 全部文档与工具

- **3 份核心文档**：[写作内核](references/craft.md)｜[长篇工程](references/serial.md)｜[审改手术](references/edit.md)
- **4 篇顶配参考案例**（盲评对标顶流重锻；供品味学习与事后对照，**写前禁载入同题材写手上下文防套壳**）：[悬疑博弈](references/examples/suspense-game.md)｜[荒诞喜剧](references/examples/wild-comedy.md)｜[史诗燃点](references/examples/epic-spark.md)｜[历史权谋](references/examples/history-intrigue.md)
- **只读工具箱**：[scripts/workbench.py](scripts/workbench.py)（不读源码直调：`init` / `pack` / `stats` / `check` / `split` / `export`）
