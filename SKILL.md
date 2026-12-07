---
name: fanqie-workbench
description: >-
  番茄小说中文长篇网文创作、审改与长篇工程工作台技能，以番茄快爽与完读率契约为主战场，兼容稳推、慢燃、叠档、女频、规则怪谈与多视角。
  凡涉及网文脑洞起书、起书名简介、写黄金三章、连载续写、整卷按幕推进、旧书与生肉TXT接管、去AI腔精修、诊毒点、未发布存稿合章、完本导出或拆书换血，即使未明言调用技能也应启用。
  不用于非虚构公文、技术文档、学术写作或单纯提取外部作者量化文风指纹。
license: MIT
compatibility: "Optional read-only CLI helper (scripts/workbench.py) requires Python 3.10+ (stdlib only); no network required."
metadata:
  author: 番茄工作台
  version: "2.0.0"
---

# 番茄工作台

- **轻任务快车道**（脑洞、起书名简介、人设、单段润色、诊毒点、短篇试写）：直接读 [作家内核](references/writer/core.md) 开写（起书名简介另看 [设定层方法论](references/setting/methodology.md)，诊毒点另看 [审改诊所](references/writer/clinic.md)），不建工程目录。
- **三层记忆执行规则**：同一幕内**全量实读本幕已落稿正文**（接上幕首章含上幕终章）；**每写完一幕**更新一次动态状态；**每写完一卷**以已落稿正文为唯一真源全量重构设定集与动态状态。
- **硬底线**：原始输入只读不动；正文与分析分离；大改先留前版、靠实读重写；已发布章节严禁合章、拆章或改号。

## 一、设定层搭建

| 触发时机 | 参考文档 |
|---|---|
| 对话定方向、立项检验、卷/幕/章纲及「本场召唤清单」写法 | [设定层方法论](references/setting/methodology.md) |
| 持久化设定集规范、三层记忆、幕末结算与卷末按正文重构 | [设定与动态状态](references/setting/lore-and-state.md) |

## 二、作家写作内核

| 触发时机 | 参考文档 |
|---|---|
| 日常落笔必读：写前四件套、设定入肉四律与活人创作四钥匙 | [作家内核](references/writer/core.md) |
| 重点主戏翻转、钩子轮换、大场面控场、反应块五锁与知情边界 | [现场写戏与视角](references/writer/scene-craft.md) |
| 开书定位赛道：番茄35类题材读者期待、切口与防腻清单 | [题材契约](references/writer/genres.md) |
| 卡壳按症状查：9类叙事撬动机制与失效边界（顺手时不硬塞） | [叙事技法](references/writer/techniques.md) |
| 事后审改（写前不读）：30秒盲审、四类出戏手术与活人对照 | [审改诊所](references/writer/clinic.md) |
| 反套壳红黑对照与9篇多声线样稿索引 | [品味导读](references/writer/examples/guide.md) |

样稿标尺（按赛道选读1篇）：[都市手艺](references/writer/examples/urban-craft.md)、[系统喜剧](references/writer/examples/system-humor.md)、[玄幻强对抗](references/writer/examples/xuanhuan-blade.md)、[女频快爽](references/writer/examples/female-revenge.md)、[规则微恐](references/writer/examples/weird-rules.md)、[黑幽默脑洞](references/writer/examples/dark-comedy.md)、[稳推悬疑](references/writer/examples/steady-mystery.md)、[慢燃关系](references/writer/examples/slow-burn.md)、[第一人称](references/writer/examples/first-person.md)。

## 三、项目管理

| 触发时机 | 参考文档 |
|---|---|
| 渐进目录、五大场景作业流、多幕并发与4命令脚本速查 | [项目管理与作战流](references/project/workflow.md) |
| 番茄分级签约、8万验证与10万首秀红线、AI合规与已发边界 | [平台生态红线](references/project/platform.md) |

辅助脚本（对正文与原件只读）：[scripts/workbench.py](scripts/workbench.py)（`stats` / `check` / `export` / `split`，**直接命令行调用，不读源码**）。
