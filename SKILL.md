---
name: fanqie-workbench
description: >-
  中文网络小说构思、试写、审改与长篇连载。用于脑洞、书名简介、拆书排纲、锻造单书风味、首章与黄金三章、前两万字、贴文续写、跨幕交接、去 AI 腔、掉追读复盘、旧稿接管和导出。不用于公文、论文、技术文档或单独提取外部作者量化指纹。
license: LicenseRef-MITNC-1.0
compatibility: "Optional offline CLI, Python 3.10+ standard library."
metadata:
  author: 番茄工作台
  version: "8.1.0"
---

# 番茄工作台

先认准作者要拿到什么、写到哪里、允许改动什么。按**眼下这一步**选下表一行。单项创作直接用方法页，涉及书库或多步交接时由流程页带路，只补读当前需要的小节。缺关键事实只暂停受影响部分。

## 任务入口

<!-- routes -->
| 请求 | 从这里读起 | 交付边界 |
|---|---|---|
| 脑洞、书名简介、拆书 | [premise](references/methods/premise.md) | 只交所求部分，拆书分开证据和推断 |
| 定单书风味 | [flavor](references/methods/flavor.md) | 交契约或方向，未选方案不入正文 |
| 排纲、推卷幕、伏笔 | [structure](references/methods/structure.md) | 止于指定层级，缺场面再选一法 |
| 设计单场戏 | [scene](references/methods/scene.md) | 只给本场选择和撤出点 |
| 首段、首章试写 | [prose](references/methods/prose.md) + [opening](references/methods/opening.md) | 按范围交文，零建档 |
| 贴文续段 | [prose](references/methods/prose.md) | 接给定末尾，只交续段 |
| 正式立项、三章交接 | [start](references/flows/start.md) | 按约定逐章推进，三章锁样建账 |
| 在库续写、试读、收幕 | [serial](references/flows/serial.md) | 比较止于候选，采用后记账，跨幕须授权 |
| 只诊断、去 AI 腔定位 | [surgery](references/methods/surgery.md) | 只交证据、首要问题和保留项 |
| 精修、合章、回写、掉追读 | [revision](references/flows/revision.md) | 按授权交改稿或复盘，保留改动证据 |
| 接管、统计、导出 | [library](references/flows/library.md) | 只做指定操作，接管后不自行续写 |
| 多路、批量、断点恢复 | [collaboration](references/flows/collaboration.md) | 合并候选和证据，只留一条采用线 |
<!-- /routes -->

## 怎样接着做

只要书名、片段或诊断，交到这里就停。既要排纲又要试写，把选定的主戏、目光和可揭证据交给主笔，未选方向留在构盘。已有书先核采用版和未完后果。上一步已有的材料直接沿用，不重复建档、重排或要求作者填表。流程、检查和交接说明留在正文外。

## 每次切换都要守住的边界

- **授权**：原件和参考稿只读。候选不记账，诊断不擅改。正文不留工程章号、标记、写法说明和自检。重写或改超 30% 先备旧版，长程调整先归档。已发章禁合拆改号，锁稿段不动。未发重排同步更新引用和状态。
- **事实**：采用正文为准，作者新决定按生效点执行，账与卡追溯出处，轻纲只表计划。涉及追溯先评估下游影响。区分人物亲见、转述与猜测，遵守当章揭示上限。
- **表达**：明确要求、本书风味契约与原生样段优先。段落看载体，兑现看节奏，措辞看语域。缺契约先从给定材料定目光和体温，必要时构盘只提取匹配的风味提示。主笔不看整表、审改反例、样章和未来底牌。
- **写作**：在库主笔读 prose 和当章包，前两万字加 opening 对应节。新会话、换人、审改切回或上文不确定时重装全包。五问过稿后按范围交候选。机械错误先修，轨一问题定点修一轮复检，轨二默认只提示。只有作者授权且实际采用后才能按该版记账。

## 工具可用时

作品放在技能外。流程命令接在 `python -B <技能目录>/scripts/workbench.py -C <作品目录>` 后，可加 `--json`。依赖书况时先 `status --intent <意图>`，指定章加 `--target C004`。`draft` 试读、`write` 续写准备、`adopt` 已获准定稿、`plan` 排纲、`review` 诊断、`settle` 结算、`library` 管理。核当前动作、缺口和停止点。命令建议和预演成功都不授予写入权。无工具按贴文处理，说明未核实项，不声称已保存或检查。
