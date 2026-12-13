# 番茄工作台架构设计（DESIGN）

本文档说明 `fanqie-workbench`（`v6.5.0`，`schema_version: "6.5"`）的四层架构、无环引擎拓扑、工程不变量与自动化门禁。面向维护者阅读，**不参与运行时加载**。

## 一、核心设计哲学

长篇网文创作系统的核心矛盾在于：**写作需要高自由度与低噪音语境，百万字连载则需要强一致性与硬工程护栏**。本系统通过“认知层极简克制 + 引擎层高度确定”解开这一矛盾：

1. **读写物理隔离**：日常续写仅加载 [SKILL.md](SKILL.md) + [base.md](references/base.md)，以正向创作心法驱动活人味与呼吸弹性；所有查毒、词表与手术动作隔离在 [edit.md](references/edit.md)，仅在轨 1 卫生码触发时介入一轮。
2. **双轨实证尺子**：区分**轨 1 硬卫生（8 项，阻断落盘）**与**轨 2 生命力提示（7 项，永不阻断）**，并以跨章 `drift_trend` 与 `library_health` 监测百章级结构退化，避免把“防 AI 味”变成“磨平活气”。
3. **唯一主干代谢闭环**：`init` 建档 → `pack --delta` 防剧透增量装包 → 草稿 + 5 项人工快核 → `adopt` 原子过门 → 双速记账与幕末清熵 → `export` 读回核验导出。

---

## 二、四层架构

### 1. 入口控制层（[SKILL.md](SKILL.md)）
- 硬门禁：`≤65` 行、`≤2,800` 字符、零破折号（`—`/`–`）、零裸 HTML 标签、直链全部 6 份核心手册与 4 篇黄金样章。
- 定义四级裁决序、6 类请求最小加载路由、唯一连载主干与四条不可逆底线。

### 2. 六核正交认知层（`references/`）
- [base.md](references/base.md)（`≤3,400` 字，负向禁令句 `<16%`）：活人现场、2–6 段短刀信息差切镜、分档呼吸弹性 `CV`、原生白话与情绪释放、5 项人工快核盲区。
- [opening.md](references/opening.md)（`≤4,600` 字）：四类进场引擎、首屏 300 字承诺、黄金三章多调性锁样与前两万字双轴留存五硬杠。
- [plan.md](references/plan.md)（`≤7,200` 字）：产戏自检、三维写法库（`8×5×4`）、活设定推演、百章纵向复利与清熵法则、三级架构与场景技法速查表。
- [edit.md](references/edit.md)（`≤4,200` 字）：四道红线、开头救稿 6 表、15 项诊断码定点手术、终审单处扫尾与长程漂移复盘、微创四刀与掉追读五节点。
- [production.md](references/production.md)（`≤4,000` 字）：9 键建档、L0–L4 隔离与 `--delta`、唯一连载闭环、双速记账清熵、旧稿接管与读回导出。
- [dispatch.md](references/dispatch.md)（`≤2,600` 字）：依赖矩阵、单线五步、候选不记账、四级真源裁决与超长篇分卷并发协议。
- `references/examples/`（4 篇异题材黄金样本）：`suspense-game.md`、`wild-comedy.md`、`epic-spark.md`、`history-intrigue.md`，供审改态跨题材对照与回归零误报标尺。

### 3. 数据契约层（`assets/templates/`）
- 5 份模板与代码解析锚点一一对应：`book.yaml`、`bible.md`、`cast.md`（含 `## 归档与退场人物`）、`outline.md`、`state.md`。
- `book.yaml` 严守 **9 键零僵尸配置契约**：`title`、`genre`、`rhythm`、`register`、`chapter_words`、`chapters_dir`、`daily_target`、`published_chapter`、`ignore_names`。

### 4. 确定性引擎层（[scripts/workbench.py](scripts/workbench.py) + `scripts/_wb/`）
纯 Python 3.10+ 标准库、`sys.dont_write_bytecode = True`、零网络依赖，按严格无环依赖（DAG）拆分为 10 个单一职责模块：

| 层级 | 模块 | 核心职责 |
|---|---|---|
| 基础层 | [rules.py](scripts/_wb/rules.py) | 正则、词表、漂移/熵值阈值与 15 项诊断码唯一真相源（SSOT） |
| 基础层 | [fs.py](scripts/_wb/fs.py) | 编码探测、解析前软链校验、路径边界守卫、原子写盘与 SHA-256 |
| 基础层 | [common.py](scripts/_wb/common.py) | 中文数字、YAML 配置解析、章节扫描、章题拆解、双口径计字与分节 |
| 领域层 | [audit.py](scripts/_wb/audit.py) | 单章机械检查与双轨卫生/生命力审计纯函数（零磁盘 I/O） |
| 领域层 | [outline.py](scripts/_wb/outline.py) | 大纲/幕区/召唤清单解析、防剧透剥离、总账补捞、伏笔窗与 L0 样段体检 |
| 编排层 | [metrics.py](scripts/_wb/metrics.py) | 4 章声线基准卡、书库熵值、接缝分析、长程 `drift_trend`、`cmd_stats` 与 `cmd_check` |
| 编排层 | [pack.py](scripts/_wb/pack.py) | L0–L4 单调装包、链式 `--delta` 增量折叠、滑窗与预算降级、`cmd_pack` |
| 编排层 | [adopt.py](scripts/_wb/adopt.py) | `cmd_adopt` 原子过门（章题/已发锁/轨 1 校验/备份/SHA-256 回执） |
| 编排层 | [split.py](scripts/_wb/split.py) | 两遍连续性生肉解析 `parse_raw_txt_chapters` 与 `cmd_split` |
| 编排层 | [project.py](scripts/_wb/project.py) | `cmd_init` 渐进建档与 `cmd_export` 流式读回校验导出 |

---

## 三、核心工程不变量

1. **退出码与 JSON 错误契约**：`0` 通过（可含非阻断提示）、`1` 数据或轨 1 卫生阻断（含缺章、空稿、重号、候选稿章号不符）、`2` 参数、路径越界、软链接、覆写冲突、编码或文件错误与已发章锁；`_JsonAwareParser` 保证带 `--json` 的参数错误同样输出合法 JSON。
2. **统一安全写盘与只读隔离**：`check` / `stats` / `pack` 对已有正文与生肉绝对只读；`init` / `adopt` / `split` / `export` 的写盘都先经 `fs.py` 做软链校验与目录边界守卫，其中 `adopt`、`pack --out` 与回执走 `fs.py` 原子替换，`init` 与 `export` 新建走独占创建，`split` 新目录走暂存目录整体替换、已有目录逐文件独占创建。
3. **15 项诊断码与长程雷达闭环**：`rules.ALL_DIAGNOSTIC_CODES`（8 项 `HYGIENE_CODES` + 7 项 `VITALITY_CODES`）与 [edit.md](references/edit.md) 逐项对应；`--codes` 仅过滤展示不削弱 `--strict`；`compute_drift_trend()` 联合检测绝对/相对 `段长膨胀`、`口语脱水`、`语气发干`、`节奏板结`、`两极段长畸变` 与 `情绪发冷`；`compute_library_health()` 报告书库熵值。
4. **`pack` 隔离与链式增量不变量**：严守 `L0 → L4` 单调前缀；早中段剥离幕末合同、角色远期底牌与 `## 归档与退场人物`（仅显式召唤时捞取）；历史回写自动遮蔽不可逆总账、阶段快照与伏笔实收中的未来事实（热态与人物卡不遮蔽，仅告警）；`--delta` 保留前置幕纲并以 `sha256:` 签名支撑多章连续链式折叠不震荡。
5. **切分、采用与导出安全不变量**：`split` 自动折叠假空重题、缺号默认阻断；`adopt` 锁定 `published_chapter`、拒默覆写，`--receipt` 给出时只能落盘 `草稿/`，回执写失败不掩盖已成功的采用；`export` 拦截未处理后缀副章、卷首语与问题番外，写出后读回校验章数并置 `verified: true`，校验失败时把文件改名为 `.bad`。

---

## 四、自动化契约门禁（`tests/`，按 6 大能力域分治）

1. [tests/test_skill.py](tests/test_skill.py)：入口预算（`SKILL.md ≤ 2,800` 字）、六核拓扑、`base.md` 负向句 `<16%`、15 诊断码 ↔ `edit.md` 闭环、9 键模板、4 篇黄金样章零报警、低误报回归、纯 LF/零 BOM/零化石与纯 stdlib 校验。
2. [tests/test_core.py](tests/test_core.py)：中文数字、编码检测、`book.yaml` 边界、章题/字数/后缀副章扫描、`fs.py` 安全原语与 JSON 退出码契约。
3. [tests/test_audit.py](tests/test_audit.py)：机械体检、15 码双轨审计、`--strict`/`--strict-single`/`--codes`、接缝与复读、4 章声线卡、长程 `drift_trend`、`library_health` 与 `--merge-dirs`。
4. [tests/test_pack.py](tests/test_pack.py)：冷启动、模板端到端、单调 L0–L4、防剧透与历史回写遮蔽、进窗/逾期伏笔、总账定向补捞、预算降级与链式 3 章 `--delta`。
5. [tests/test_adopt.py](tests/test_adopt.py)：`adopt` 原子过门、SHA-256 核验、已发章锁、备份覆写、`--strict-single`、中文/冒号章题、CRLF/BOM 清理与越界/软链拦截。
6. [tests/test_io.py](tests/test_io.py)：`init` 渐进非覆写、`split` 两遍解析/卷重编号/作者笔误/空重题折叠/重号与序言策略、`export` 预览/dry-run/后缀拦截/番外审核与读回 `verified` 校验。
