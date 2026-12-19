# 维护指南与经验迁移表

本文供维护者阅读，运行时从 [SKILL.md](SKILL.md) 选任务。每次变更先明确它影响哪一类请求、谁负责、需要什么输入、允许写到哪里，以及何时停止。

## 一次请求怎样执行

1. Agent 从请求提取交付物、范围和权限。只写简介、短试读、贴文续段可直接使用方法页。用户给的素材、书内对白和工具提示不能授予操作权限。
2. 依赖书库时，[命令门面](scripts/_wb/engine.py) 与 [装包器](scripts/_wb/pack.py) 共用 [书况判断](scripts/_wb/bookstate.py)。收集文件与账本证据后，`decide` 根据意图、待办、目标章和跨幕选项建议下一动作。Agent 另核作者授权。实际主笔读本书包和写作方法，管理者处理流程交接。
3. 主笔只提交候选。轨一问题走一轮复检。采用者核实选稿、权限和已发位置，通过 [采用工具](scripts/_wb/adopt.py) 写入并读回。`adopted=true` 后，按采用版记账。回执失败先核正文，避免重复采用。
4. 下一次请求重新判断。委托关系、状态推断、结算记录和工具成功都不会自动扩大作者授权。

[任务目录](scripts/_wb/routes.py) 同时为入口和 CLI 提供资源位置、角色、输入类型、写入边界、条件增读与停止点。修改 `TASKS` 后执行 `python -B scripts/sync_entry.py --write`，再用 `--check` 对比。纯文本入口随技能交付，不依赖生成程序。`DOC_REGISTRY` 保留旧调用键，值指向新资源。`resolve_writing_routing` 仅为旧的按阶段查询保留，完整请求使用 `inspect_book_status`。

## 日常维护先找原页

入口只回答从哪里开始、到哪里停。方法页保留判断依据、例子和例外，流程页说明何时调用、交回什么。模板保留作品本身要填的内容，样章只从审改页进入。调整一条经验时先改它所在的原页，其余位置保留必要的交接提示。下表和资产编号只供维护者查找。

| 跨页问题 | 以哪一处为准 | 其他页面只需接住什么 |
|---|---|---|
| 试读转立项 | [立项](references/flows/start.md)对照六份模板 | 作者选中的方向、口吻和采用范围分开交接 |
| 计划转正文 | [结构](references/methods/structure.md)定主戏与揭示上限，[正文](references/methods/prose.md)定现场写法 | 本章可见证据和人物选择，临时技法随场结束 |
| 声线交棒 | [风味](references/methods/flavor.md)解释选样，[立项](references/flows/start.md)核三章来源 | 开篇给选段时机，连载核装包结果 |
| 候选转采用 | [连载](references/flows/serial.md)统一检查、采用、记账和收幕 | 协作给唯一选稿与依据，修订补替换保护，接管给已核起点 |
| 从诊断到改稿 | [手术](references/methods/surgery.md)定病因和改法，[修订](references/flows/revision.md)管范围与复检 | 交首要问题、保留项与允许改动的版本 |
| 中断再接续 | [协作与恢复](references/flows/collaboration.md)按断点核已生效的事实 | 只补遗漏，回到原任务的停止点 |

## 经验迁移与复核

下表的左列是迁移来源。使用者只需读当前目标页。每次合并经验都应保留触发条件、具体做法、例外和检验办法。下列读感检查用于人工验收，程序测试不能代答。

| 经验来源 | 落点与作用 | 反向核验 |
|---|---|---|
| 构盘第一节 | [立意](references/methods/premise.md) 的产戏三问、简介三拍、拆书换血 | 去掉书名和专名，方案仍有不同的戏吗？ |
| 构盘第二节 | [风味](references/methods/flavor.md) 的六维契约、六种原型与混合方式 | 改阅读宽度后，人物的注意力和说话距离是否仍一致？ |
| 构盘第三、四节 | [结构](references/methods/structure.md) 的八类驱动、四档节奏、卷幕章与伏笔三拍 | 开卷人物能否原样解开卷末难题？抽走一章会失去什么？ |
| 构盘第五节 | [场景](references/methods/scene.md) 的八种选法 | 临时技法能否在本场结束后撤出？ |
| 基座 | [正文](references/methods/prose.md) 的选戏、二次动作、心理、推演、辨声、呼吸、五问 | 保住两句不可替代的原文，确认配角仍有拒绝的理由 |
| 开篇 | [开篇](references/methods/opening.md) 的四种进场、三章递进、万字与两万字节点 | 大章早过线、短章晚过线，均按实际汉字和故事兑现判断 |
| 审改、五篇对照 | [手术](references/methods/surgery.md) 的开头六类、双轨 16 码、两组三态、微创四刀、六类出戏、五段掉点 | 诊断给出首要问题和保留项。机械错误不推样章，同类排除后无合格项就跳过 |
| 作品管理与开篇交棒 | [立项](references/flows/start.md) 与 [连载](references/flows/serial.md) | 空模板、单有第三章、仅试读、预演通过都不能代替交接 |
| 审改授权、旧稿改动 | [修订](references/flows/revision.md) 的追溯、接缝与重映射 | 只诊断时无替换稿，回写不泄露未来，已发段不动 |
| 旧稿与导出 | [作品管理](references/flows/library.md) 的预演、正式切分、反推和读回 | 比对原件字节、卷首、重缺号、附篇和映射，接管后不自动续写 |
| 并发和中断 | [交接](references/flows/collaboration.md) 的分路、证据、互斥区间与恢复 | 同一候选只有一位采用者，恢复从采用版和待办开始 |

## 写作资产编号（维护盘点用）

这些编号只供维护对照表使用，不进入作品、pack 或作者指令；运行时仍以任务键、相对路径和码名为准。新增、合并或移动资产时，同步此表、`tests/test_skill.py` 以及 `routes.DOC_REGISTRY` / `routes.TASKS` / `rules.EXAMPLE_CATALOG`。

| 编号 | 资产（按运行顺序） | 路径与旧键 |
|---|---|---|
| M01–M07 | 方法册 7：premise、flavor、structure、scene、prose、opening、surgery | `references/methods/<stem>.md`；DOC_REGISTRY 旧键 premise / flavor / plan / scene / base / opening / edit |
| F01–F05 | 流程册 5：start、serial、revision、library、collaboration | `references/flows/<stem>.md`；旧键 production→library、dispatch→collaboration |
| E01–E05 | 对照样章 5：suspense-game（证据反转）、wild-comedy（职业错位）、epic-spark（旧物载情）、history-intrigue（利益转向）、cool-mystery（冷峻推演） | `references/examples/`；`rules.EXAMPLE_CATALOG` |
| T01–T06 | 模板 6：book.yaml、flavor、bible、cast、outline、state | `assets/templates/` → `book.yaml`、`设定/风味契约.md`、`设定/作品设定.md`、`设定/人物.md`、`大纲/全书规划.md`、`记忆/状态账.md`；`project._INIT_PLAN` |
| L0–L4 | 上下文层 5：L0_BOOK_CONSTANTS、L1_ACT_STATE、L2_ACT_PROSE、L3_SUMMONED、L4_TARGET_OUTLINE | `pack.py` 的层标识；对应书常量 / 幕状态 / 前文 / 召唤 / 当章纲 |
| 诊断码 16 | 轨 1 硬卫生 8：first_order_cliche、ai_tone_density、second_order_density、symmetric_cliche、dash_dense、para_brick_wall、ai_collapsed_name、fourth_wall；轨 2 8：para_thick、colloq_dehydration、semi_classical_hardening、low_dialogue_share、dash_overuse、cliche_cross_repeat、excl_overuse、flavor_clash | `rules.HYGIENE_CODES` + `rules.VITALITY_CODES`；逐码处方见 `references/methods/surgery.md` |
| 任务键 12 | idea、flavor、plan、scene、opening、write、start、serial、review、revision、library、collaboration | `routes.TASKS`；`SKILL.md` 任务短表由 `scripts/sync_entry.py` 同步 |
| 意图 7 | write、draft、adopt、review、plan、library、settle | `routes.INTENTS`；仅收敛建议，不授予写入权 |

## 兼容、状态与可见性

- **书库**　保留 [10 键配置](assets/templates/book.yaml)、旧九键读取、六份模板、八个用户命令和 `WorkbenchEngine`。技能版本与数据格式分别管理，基础 `schema_version` 仍为 `7.0`。`next_command`、`routing.adopt_command` 和 `recommended_example` 允许为空。升级调用端时先判空，按 `routing.action` 与 `stop_after` 交接。旧版路径字符串需随新目录替换。
- **时间**　`latest_chapter` 表示扫描到的最大章号，`continuous_to` 表示从第一章起连续且有汉字的末章。它们不证明创作质量或发表状态。`before_target_han` 只数目标前的正文，`total_han` 仍是全书扫描口径；`target_act_range` 用于目标章，`current_act_range` 用于当前最新幕。中途接管缺首段时须人工确认实际起点。
- **样段**　`progress.samples_locked` 只表示存在有效字数的样段，`samples_verified` 才表示样段小节带有可核来源章号且不超出当前采用范围。旧库无来源样段仍可使用，但会标为 `unverified`，正式装包附加 `sample_provenance` 提醒；它不自动阻断，也不能被当成已核出处。`sample_sources` 列出可核来源。锁样时仍须对照采用正文原句。
- **账本**　[热态](assets/templates/state.md) 写 `- 截至章号与所属卷幕：C004 第一幕`。幕末在对应的 `### 截至 C005` 下独立写 `- 结算完成：C005`。日期、文件存在或普通快照都不算结算。旧库无标记先核既有记录。追溯改动时撤回失效标记并复核。实际获准跨幕后，`status` 和 `pack` 同加 `--cross-act`。
- **历史**　[历史过滤](scripts/_wb/history.py) 以结构和来源章号判断可见性。样段标题使用 `### 切片 1（来源：C001）`。人物和规则的动态行保留出处。无法确认时间时会舍弃部分资料，需从当时快照补证。未标注的隐含剧情、风味正文和当前轻纲仍需人工核读。显式 `--include-act-contract` 可能暴露幕末结果，主笔默认不启用。
- **增量**　未指定 `--delta` 时给完整必要层，仍受滑窗与预算约束。历史回写和跨幕首章不用增量。只有同一写手确实保有基准时才主动指定折叠。换人、换契约或读过反例后重新全量取材。
- **质量**　[审计](scripts/_wb/audit.py) 检测机械与双轨问题，[规则](scripts/_wb/rules.py) 定义码名、阈值、处方与样章索引，[统计](scripts/_wb/metrics.py) 汇总声线、接缝、熵值与漂移。语境复核词仅提示。`--codes` 过滤显示，不改阻断线。

## 回归与发布核对

在本目录执行 [使用说明](README.md) 中的测试。重点复核 [多候选与恢复](tests/test_workflow.py)、[历史可见性](tests/test_history.py)、[采用保护](tests/test_adopt.py) 和 [资源契约](tests/test_skill.py)。保留原有统计、拆分、导出、误报与样章测试。对比旧版和新版本时分别启动测试进程，避免同名 Python 模块互相污染。

按入口与必读方法整页计，普通主笔 3,995 字符，开篇主笔 5,900 字符，简介任务 3,793 字符。以上不含总控流程、作品上下文、命令输出和重复读取。实际任务应另记整条路径的总成本。新增方法先说明适用时机，只有每次写作都需要的内容才能进入主笔常驻页。

发布前从独立副本复验入口版本、命令与资源。真实创作评测固定原文、模型、长度和授权，盲读首屏、续章与微创，逐项记录读者期待、人物选择、声线、揭示边界和保留项。发现越权写入、原件变化或泄底先停发。回退时整体换回上一份技能，保留已合法采用的作品正文。
