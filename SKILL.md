---
name: fanqie-workbench
description: >-
  番茄小说中文长篇网文创作、审改与长篇工作台技能，以番茄快爽与完读率契约为主战场，兼容稳推、慢燃、叠档、女频、规则怪谈与多视角。
  凡涉及网文脑洞起书、起书名简介、写黄金三章、连载续写、整卷按幕推进、旧书与生肉TXT接管、去AI腔精修、诊毒点、未发布存稿合章、完本导出或拆书换血，即使未明言调用技能也应启用。
  不用于非虚构公文、技术文档、学术写作或单纯提取外部作者量化文风指纹。
license: MIT
compatibility: "Optional read-only CLI helper (scripts/workbench.py) requires Python 3.10+ (stdlib only); no network required."
metadata:
  author: 番茄工作台
  version: "1.1.0"
---

# 番茄工作台

本技能采用**双架构 + 三级自由度**设计：**架构一「作家内核」（高自由度）唤醒顶级小说家直觉与审美洁癖，不用表单框死文笔；架构二「长篇工作台」（中/低自由度）只在长篇连载与大文本接管时托底物理短板，轻任务自动退场。**

- **轻任务快车道**（脑洞、起书名简介、人设、单段润色、诊单章毒点、短篇试写）：直接读 [作家内核](references/writer/core.md) 出手（书名简介另看深潜二节，诊毒点与精修另看 [审改诊所](references/writer/clinic.md)），不建工程目录、不套模板。
- **渐进取用**：薄参考（`genres.md`、`playbooks.md`、`clinic.md`、`platform.md`）可直接通读；长参考（`craft.md`、`techniques.md`、`system.md`）先看顶部行号索引再按板块切片读取。
- **不可逆底线**：原始输入只读不动；正文与分析分离；大改保留前版、不擅自覆写稿件；正文修改靠实读重写而非脚本盲替；已公开发布章节严禁合章、拆章或改号。新作面向番茄未定风格默认快爽，已有作品始终尊重既有事实、声线与作者决定。

## 一、架构一：作家内核（高自由度：唤醒直觉、校准品味）

| 触发时机 | 参考文档 |
|---|---|
| 日常落笔唯一必读：成瘾预期、众生算盘、活人现场与对白、限知防跳脑与二阶AI腔自觉 | [作家内核](references/writer/core.md) |
| 立项四问、书名简介、灵感拆卷幕章、卖点变奏、掉追读诊治、大场面小人物、独立分节切镜与四层知情边界（带行号索引） | [故事与人物深潜](references/writer/craft.md) |
| 开书速查目标赛道：番茄35类细分题材读者契约、首场切口与防腻雷区 | [题材契约](references/writer/genres.md) |
| 卡壳按症状速查：9大类叙事撬动机制与失效边界（带行号索引，顺手时不硬塞） | [叙事技法](references/writer/techniques.md) |
| 事后审改（写前不读）：30秒划走点盲审、四类出戏根因手术与活人对照 | [审改诊所](references/writer/clinic.md) |
| 剥壳换血迁移红黑对照与9篇王牌多声线样稿总览 | [品味导读](references/writer/examples/guide.md) |

王牌品味样稿（按赛道按需选读1篇定声线标尺）：[都市手艺](references/writer/examples/urban-craft.md)、[系统喜剧](references/writer/examples/system-humor.md)、[玄幻强对抗](references/writer/examples/xuanhuan-blade.md)、[女频快爽](references/writer/examples/female-revenge.md)、[规则微恐](references/writer/examples/weird-rules.md)、[黑幽默脑洞](references/writer/examples/dark-comedy.md)、[稳推悬疑](references/writer/examples/steady-mystery.md)、[慢燃关系](references/writer/examples/slow-burn.md)、[第一人称](references/writer/examples/first-person.md)。

## 二、架构二：长篇工作台（中/低自由度：托底物理短板，绝不绑手）

| 触发时机 | 参考文档 |
|---|---|
| 五大长篇场景作战简图：立项黄金三章 / 连写按幕推进 / 旧书生肉接管 / 改设精修完本 / 拆书换血 | [场景作战简图](references/workbench/playbooks.md) |
| 长篇工程底座（带行号索引）：渐进目录与三层隔离、卷幕章按幕验收、L0至L2装包、单一状态真源、并发默契与6命令脚本 | [工作台工程底座](references/workbench/system.md) |
| 番茄分级签约、推荐评估、核心数据节点、AI合规与已发不可改号红线 | [平台生态红线](references/workbench/platform.md) |

低自由度辅助脚本（绝不改写已有正文与原始输入）：[scripts/workbench.py](scripts/workbench.py)（`stats` / `qa` / `trace` / `audit-refs` / `export` / `split`，**直接命令行调用，不必读其源码**；文学判断与整幕验收始终由你实读完成）。
