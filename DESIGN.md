# 番茄工作台 V6.2 架构设计（DESIGN）

本文档说明 `fanqie-workbench`（`v6.2.0`，`schema_version: "6.2"`）的四层结构、六核正交契约、工程不变量与自动化门禁。面向维护者阅读，**不参与运行时加载**。

## 一、顶层设计原则与 V6.2 重铸主线

V6.2 确立了**“先校准真爆款尺子、再重铸写作内核、最后做静默可靠工程”**的三层演进纪律（拒绝为补丁叠加复杂度或无实证的过度工程）：
1. **真爆款尺子校准与呼吸弹性回归**：移除高误报姓名（如 `老周`）并豁免合理地名复词（如 `建国路`），补入低误报纯 AI 动作套话（`喉结滚了滚/艰难滑动/眼底翻涌`），保留真实畅销书正常高频词汇与 `<30%` 强叙述流；在 `rhythm` 与声线基准卡引入段落变异系数 `para_cv`、`≤15` 字短段比例与跨章 `节奏板结` 雷达，增加终审 `--strict-single` 单处模式与 `--seams` 低误报 `ending_ai_cliche` 提示。
2. **创作减负与洁癖收口**：将 [base.md](references/base.md) 负向禁令句比例硬控在 `<20%`，以正向牵引释放 `CV` 呼吸弹性、2–6 段自然空行短刀切镜与非功利活人瞬间；[opening.md](references/opening.md) 确立四类爆款进场引擎与双轴 `1万/2万` 留存防线；[plan.md](references/plan.md) 强化脑洞产戏自检与跨幕防套娃；全部词表细则、授权边界铁律与双核交账要求收口于 [edit.md](references/edit.md)。
3. **静默可靠的只读 CLI 管线**：统一 `pack` / `check` / `stats` / `split` / `export` 的预演语义、分母口径与退出码约定，补全命令行参数错误 `--json` 化、生肉空重题折叠、后缀副章防漏导与导出读回校验。

---

## 二、四层架构与六核正交契约

1. **入口控制层（[SKILL.md](SKILL.md)）**
   - 硬门禁：`≤65` 行、`≤3,200` 字符、零破折号（`—`/`–`）、零裸 HTML 标签、精确覆盖 6 份核心参考与 4 篇异题材样章直链。
   - 定义四级裁决序、6 类请求最小加载路由、写手态与审改态物理隔离、强制 `check --hygiene` 仅轨 1 一轮止损闭环及四条不可逆底线。

2. **六核正交认知层（`references/`）**
   - [base.md](references/base.md)（写手日常必读，`≤3,400` 字，负向禁令句 `<20%`）：活人野气与梗感、2–6 段短刀信息差切镜、分档呼吸弹性锚点、原生口语与避机械动作胶水、特型赛道 dialogue 放行及 4 项人工快核盲区。
   - [opening.md](references/opening.md)（开头与前两万字专册，`≤4,600` 字）：A/B/C/D 四类进场引擎、首屏 250–300 字与 8 类承诺切口、黄金三章多调性锁样及 `C004–C010` 双轴留存五硬杠。
   - [plan.md](references/plan.md)（构盘必读，`≤7,200` 字）：脑洞/简介/拆书与产戏自检、三维写法插件库（`8` 故事类型 × `5` 叙述风格 × `4` 兑现节奏）、活设定多轮推演、跨幕防套娃、三级架构与 9 类即用即弃场景技法。
   - [edit.md](references/edit.md)（审改态必读，`≤4,200` 字）：四道红线（一轮止损、授权边界、双核内容交账、L0 优先）、开头救稿 6 表、全 16 码定点手术、`--strict-single` 与章尾 3 段人工验毒、微创四刀、四类出戏速治、掉追读五节点复盘。
   - [production.md](references/production.md)（按需运维，`≤4,000` 字）：9 键建档与 CLI 硬锚点、L0–L4 防剧透/回写隔离表、快慢双速状态账、长程压缩与卷末重校准、旧稿无损接管与读回导出校验。
   - [dispatch.md](references/dispatch.md)（按需并发，`≤2,600` 字）：前后依赖矩阵、单线五步推进、候选不记账、四级真源裁决、追溯修订与中断恢复。
   - `references/examples/`（4 篇黄金样本）：`suspense-game.md`、`wild-comedy.md`、`epic-spark.md`、`history-intrigue.md`，供审改态跨题材抽样对照，同步担任自动化回归零误报标尺。

3. **数据契约层（`assets/templates/`）**
   - 5 份模板与代码解析锚点一一对应：`bible.md`、`cast.md`、`outline.md`（召唤清单仅填需调取设定 `###` 规则与器物）、`state.md`（热态/不可逆总账/伏笔台账）与 `book.yaml`。
   - `book.yaml` 严守 **9 键零僵尸配置契约**：`title`、`genre`、`rhythm`、`register`、`chapter_words`（支持单值 ±30% 或 `min-max` 区间）、`chapters_dir`、`daily_target`、`published_chapter`、`ignore_names`。

4. **确定性只读引擎层（[scripts/workbench.py](scripts/workbench.py) + `scripts/_wb/`）**
   - 纯 Python 3.10+ 标准库，`sys.dont_write_bytecode = True`，零网络调用，对已有正文与生肉 TXT 绝对只读。
   - 模块职责：[common.py](scripts/_wb/common.py)（版本号与路径/章节解析）、[rules.py](scripts/_wb/rules.py)（全正则、词表与 16 诊断码 SSOT）、[inspect.py](scripts/_wb/inspect.py)（双轨审查、接缝与统计）、[context.py](scripts/_wb/context.py)（5 层装包、隔离与预算控制）、[io_ops.py](scripts/_wb/io_ops.py)（建档、切分与导出）。

---

## 三、核心工程不变量

1. **退出码与 JSON 错误契约**：`0` 正常通过（可含非阻断提示）、`1` 数据或 `--strict` 轨 1 卫生阻断、`2` 参数/路径越界/软链接或覆写冲突；`_JsonAwareParser` 保证带 `--json` 的 argparse 参数错误亦输出合法 JSON。
2. **双轨 16 码与统一统计口径**：
   - `rules.py` `ALL_DIAGNOSTIC_CODES`（8 项 `HYGIENE_CODES` + 8 项 `VITALITY_CODES`）与 `edit.md` 一一闭环。
   - `_iter_body_paragraphs()` 统一 `inspect` 与 `pack` 的正文段落迭代分母（排除章题与分隔线）；`--codes` 仅过滤展示不削弱 `--strict` 拦截；`drift_trend` 使用滚动 4 章窗口与 `ch_para_sd`/`avg_para_cv` 联合识别段长膨胀与 `节奏板结`。
3. **写前装包 `pack` 隔离不变量**：
   - 严守 `L0 → L4` 单调递增结构；`L0` 自动过滤 `（待填）` 冷启动占位符并在 **满 4 非空有效章且 `≥3,000` 汉字**时生成声线基准卡；
   - 早中段自动剥离 `幕末状态变更合同` 与角色 `远期演进与未揭底牌`；发生历史回写（目标章前已存在更晚正文）时预警并自动遮蔽未来章总账、快照及伏笔实收，防止反向剧透；
   - `due_foreshadowing` 在进窗前/当章主动提醒，`missing_prev_chapter` 在缺失或空置紧前章时预警；总账保留近 15 条并按召唤清单与热态词向前定向补捞旧证据；`--no-prose` 纯净禁混正文章段，`--budget-tokens` 在降级后对最终全文重算并显式标记 `over_budget`。
4. **切分与导出安全不变量**：
   - `split` 默认自动折叠仅多打一行空标题的假重号（`--keep-dup-headings` 可保留），真缺号默认返回退出码 `1` 拒绝落盘（残本需显式传 `--allow-gaps`）；安全路径校验始终优先于数据阻断；
   - `export` 扫描同目录 `Cxxx_b` 等后缀副章并默认阻断防漏导（`--ignore-suffix` 放行），`--include-extras` 一并审计楔子/番外空稿与残留，正式写出后强制读回目标文件重算章数与汉字数并置 `verified: true`。

---

## 四、自动化契约门禁（`tests/`，共 25 项）

1. [tests/test_skill.py](tests/test_skill.py)：校验 `SKILL.md` frontmatter/字数/行数/无破折号、六核拓扑与字数预算、`base.md` 负向禁令句 `<20%`、**`rules.py` 全 16 诊断码 ↔ `edit.md` 闭环**、`book.yaml` 9 键零僵尸配置、4 篇黄金样本零报警过检、人类动作与长章低误报回归、`--strict-single` 精确捕杀、纯 LF/无 BOM/零化石与纯 stdlib 约束。
2. [tests/test_workbench.py](tests/test_workbench.py)：覆盖 6 子命令安全边界与软链接拦截、`_JsonAwareParser`、连续空重题折叠与 `--allow-gaps`、单调 `L0–L4` 装包、冷启动占位符过滤、进窗伏笔、历史回写剧透遮蔽、总账关键词补捞、`--budget-tokens` 终值重算、4 章声线卡与 `CV` / `节奏板结`、`--strict` + `--codes` 防绕过、后缀副章防漏导与导出读回 `verified` 校验。
