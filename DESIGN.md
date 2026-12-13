# 番茄工作台 V6.3 架构设计（DESIGN）

本文档说明 `fanqie-workbench`（`v6.3.0`，`schema_version: "6.3"`）的四层结构、六核正交契约、长程代谢不变量与自动化门禁。面向维护者阅读，**不参与运行时加载**。

## 一、顶层设计原则与 V6.3 长程防漂移主线

V6.3 在 V6.2**“真爆款尺子 + 六核减负 + 可靠管线”**的基础上，基于 800 章 / 211 万字真实连载实测与 6 本畅销原著 `C001–C150` 纵向基线，从 **Skill 认知操作系统整体** 补齐 30–500 章长程防漂移与书库代谢闭环（**零新增 `book.yaml` 键、零脆弱关键词黑名单、零新增手册**）：
1. **真爆款尺子校准与长程结构雷达**：在保留 `para_cv`/`≤15` 短段与 16 码低误报基线之上，V6.3 校准 `drift_trend` 三个跨题材结构盲区（新增相对 `段长膨胀`、`两极段长畸变` 与 `情绪发冷` 提示，全属轨 2 非阻断）；并在 `stats`/`check` 嵌入 `书库熵值` 监控。
2. **认知主轴置顶与书库代谢**：`bible.md` `## 创作基因` 固化「核心母题与复利主轴」与「世界观画风边界与禁区」置顶 `L0`；[base.md](references/base.md) 升级为 5 项人工快核（补入可拍电影清晰度与主轴在场、反情绪过消毒）；[plan.md](references/plan.md) 补入百章纵向复利与清熵法则；`cast.md` 增设 `## 归档与退场人物` 出口；[production.md](references/production.md) 升级幕末为「结算与清熵」。
3. **增量上下文与原生原子采用闭环**：新增 `pack Cxxx --delta`（折叠未变 `L0/L1/L3` 与已读早章 `L2`，仅完整保留紧前 1 章）与 `adopt` 原子过门原语（内嵌轨 1 `--hygiene` 检验、防覆写与 SHA-256 回执），消除百章级噪音堆积与手工外挂脚本。

---

## 二、四层架构与六核正交契约

1. **入口控制层（[SKILL.md](SKILL.md)）**
   - 硬门禁：`≤65` 行、`≤3,200` 字符、零破折号（`—`/`–`）、零裸 HTML 标签、精确覆盖 6 份核心参考与 4 篇异题材样章直链。
   - 定义四级裁决序、6 类请求最小加载路由、写手态与审改态物理隔离、强制 `check --hygiene` 仅轨 1 一轮止损闭环及四条不可逆底线。

2. **六核正交认知层（`references/`）**
   - [base.md](references/base.md)（写手日常必读，`≤3,400` 字，负向禁令句 `<20%`）：活人野气与梗感、2–6 段短刀信息差切镜、分档呼吸弹性锚点、原生口语与情绪释放、特型赛道 dialogue 放行及 5 项人工快核盲区。
   - [opening.md](references/opening.md)（开头与前两万字专册，`≤4,600` 字）：A/B/C/D 四类进场引擎、首屏 250–300 字与 8 类承诺切口、黄金三章多调性锁样及 `C004–C010` 双轴留存五硬杠。
   - [plan.md](references/plan.md)（构盘必读，`≤7,200` 字）：脑洞/简介/拆书与产戏自检、三维写法插件库（`8` 故事类型 × `5` 叙述风格 × `4` 兑现节奏）、活设定多轮推演、跨幕防套娃、三级架构与 9 类即用即弃场景技法。
   - [edit.md](references/edit.md)（审改态必读，`≤4,200` 字）：四道红线（一轮止损、授权边界、双核内容交账、L0 优先）、开头救稿 6 表、全 16 码定点手术、`--strict-single` 与章尾 3 段人工验毒、微创四刀、四类出戏速治、掉追读五节点复盘。
   - [production.md](references/production.md)（按需运维，`≤4,000` 字）：9 键建档与 CLI 硬锚点、L0–L4 防剧透/回写隔离表、双速记账与幕末清熵、`pack --delta`/`adopt`、旧稿无损接管与读回导出校验。
   - [dispatch.md](references/dispatch.md)（按需并发，`≤2,600` 字）：前后依赖矩阵、单线五步推进、候选不记账、四级真源裁决、追溯修订与中断恢复。
   - `references/examples/`（4 篇黄金样本）：`suspense-game.md`、`wild-comedy.md`、`epic-spark.md`、`history-intrigue.md`，供审改态跨题材抽样对照，同步担任自动化回归零误报标尺。

3. **数据契约层（`assets/templates/`）**
   - 5 份模板与代码解析锚点一一对应：`bible.md`、`cast.md`、`outline.md`（召唤清单仅填需调取设定 `###` 规则与器物）、`state.md`（热态/不可逆总账/伏笔台账）与 `book.yaml`。
   - `book.yaml` 严守 **9 键零僵尸配置契约**：`title`、`genre`、`rhythm`、`register`、`chapter_words`（支持单值 ±30% 或 `min-max` 区间）、`chapters_dir`、`daily_target`、`published_chapter`、`ignore_names`。

4. **确定性引擎层（[scripts/workbench.py](scripts/workbench.py) + `scripts/_wb/`）**
   - 纯 Python 3.10+ 标准库，`sys.dont_write_bytecode = True`，零网络调用，`check` / `stats` / `pack` 对已有正文与生肉绝对只读，`adopt` / `init` / `split` / `export` 显式写盘。
   - 模块职责：[common.py](scripts/_wb/common.py)（版本号与路径/章节解析）、[rules.py](scripts/_wb/rules.py)（全正则、词表、漂移/熵值阈值与 16 诊断码 SSOT）、[inspect.py](scripts/_wb/inspect.py)（双轨审查、书库熵值、接缝与统计）、[context.py](scripts/_wb/context.py)（5 层装包、`--delta`、隔离与预算控制）、[io_ops.py](scripts/_wb/io_ops.py)（建档、原子 `adopt`、切分与导出）。

---

## 三、核心工程不变量

1. **退出码与 JSON 错误契约**：`0` 正常通过（可含非阻断提示）、`1` 数据或 `--strict` 轨 1 卫生阻断、`2` 参数/路径越界/软链接或覆写冲突；`_JsonAwareParser` 保证带 `--json` 的 argparse 参数错误亦输出合法 JSON。
2. **双轨 16 码与统一统计口径**：
   - `rules.py` `ALL_DIAGNOSTIC_CODES`（8 项 `HYGIENE_CODES` + 8 项 `VITALITY_CODES`）与 `edit.md` 一一闭环。
   - `_iter_body_paragraphs()` 统一 `inspect` 与 `pack` 的正文段落迭代分母（排除章题与分隔线）；`--codes` 仅过滤展示不削弱 `--strict` 拦截；`drift_trend` 联合检测绝对/相对 `段长膨胀`、`两极段长畸变`、`情绪发冷` 与 `节奏板结`；`compute_library_health()` 在 `stats`/`check` 中报告活跃规则/活跃人物/状态账体积熵值（均属轨 2 非阻断）。
3. **写前装包 `pack` 隔离不变量**：
   - 严守 `L0 → L4` 单调递增结构；`L0` 自动过滤 `（待填）` 冷启动占位符并在 **满 4 非空有效章且 `≥3,000` 汉字**时生成声线基准卡；
   - 早中段自动剥离 `幕末状态变更合同`、角色 `远期演进与未揭底牌` 与 `## 归档与退场人物`（仅显式召唤时按需捞取）；支持 `--delta` 对照前包折叠未变 `L0/L1/L3` 节与已读早章，仅完整保留紧前 1 章；发生历史回写（目标章前已存在更晚正文）时预警并自动遮蔽未来章总账、快照及伏笔实收，防止反向剧透；
   - `due_foreshadowing` 在进窗前/当章主动提醒，`missing_prev_chapter` 在缺失或空置紧前章时预警；总账保留近 15 条并按召唤清单与热态词向前定向补捞旧证据；`--no-prose` 纯净禁混正文章段，`--budget-tokens` 在降级后对最终全文重算并显式标记 `over_budget`。
4. **切分与导出安全不变量**：
   - `split` 默认自动折叠仅多打一行空标题的假重号（`--keep-dup-headings` 可保留），真缺号默认返回退出码 `1` 拒绝落盘（残本需显式传 `--allow-gaps`）；安全路径校验始终优先于数据阻断；
   - `export` 扫描同目录 `Cxxx_b` 等后缀副章并默认阻断防漏导（`--ignore-suffix` 放行），`--include-extras` 一并审计楔子/番外空稿与残留，正式写出后强制读回目标文件重算章数与汉字数并置 `verified: true`。

---

## 四、自动化契约门禁（`tests/`，共 26 项）

1. [tests/test_skill.py](tests/test_skill.py)：校验 `SKILL.md` frontmatter/字数/行数/无破折号、六核拓扑与字数预算、`base.md` 负向禁令句 `<20%`、**`rules.py` 全 16 诊断码 ↔ `edit.md` 闭环**、`book.yaml` 9 键零僵尸配置、4 篇黄金样本零报警过检、人类动作与长章低误报回归、`--strict-single` 精确捕杀、纯 LF/无 BOM/零化石与纯 stdlib 约束。
2. [tests/test_workbench.py](tests/test_workbench.py)：覆盖 7 子命令安全边界与软链接拦截、`_JsonAwareParser`、连续空重题折叠与 `--allow-gaps`、单调 `L0–L4` 装包与 `--delta` 增量折叠、`adopt` 原子过门、冷启动占位符过滤、进窗伏笔、历史回写剧透遮蔽、总账关键词补捞、`--budget-tokens` 终值重算、4 章声线卡与 V6.3 `drift_trend` / `library_health`、`--strict` + `--codes` 防绕过、后缀副章防漏导与导出读回 `verified` 校验。
