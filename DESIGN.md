# 番茄工作台架构设计（DESIGN）

本文档说明 `fanqie-workbench`（`v7.2.0`，`schema_version: "7.0"`）的三轴正交解耦哲学、四层仓库架构、12 模块无环轻引擎拓扑、工程不变量与自动化门禁。面向维护者阅读，**不参与运行时加载**。

## 一、核心设计哲学（三轴正交解耦）

长篇网文创作系统的核心矛盾在于：**写作需要高自由度与鲜明题材品味，百万字连载则需要强一致性与硬工程护栏**。本系统彻底拆解了传统系统将“通用技法、平台段长、题材风味”混为一谈的耦合，立住三条正交轴：

1. **轴 1 · 通用中立母机（全局 Skill + 轨 1 硬卫生）**：日常续写仅加载 [SKILL.md](SKILL.md) + [base.md](references/base.md) + 当章 `pack`。`base.md` 剥离所有单赛道口癖与切镜模板，专注实物压迫、本世界活人温度与嵌入式推演；所有查毒手术隔离在 [edit.md](references/edit.md)。
2. **轴 2 · 平台阅读载体（`book.yaml` `carrier` + 4 档 `register`）**：段长与砖块标尺完全归 `carrier`（`mobile` / `standard` / `wide`），语域标尺归 `register`（`plain` / `translated` / `balanced` / `archaic`），推进节奏归 `rhythm`（`fast` / `steady` / `layered` / `slow`），彻底消除“用题材硬猜段长”与对冷峻西幻/科幻畅销书的误杀。
3. **轴 3 · 单书专属风味真源（书库内 `设定/风味契约.md`）**：每本书立项时独立锻造一份 400–600 字风味契约，由 `flavor.py` 统一解析、`pack.py` 自动注入 `L0_BOOK_CONSTANTS` 最前部，并在黄金三章锁入 `## 原生样段` 后自动交棒折叠冷启动质感锚点；同时驱动 `check`/`adopt` 逐行扫查本书专属硬破味词与可选 `语境复核词`（`flavor_clash`）。

---

## 二、四层架构

### 1. 入口控制层（[SKILL.md](SKILL.md)）
- 硬门禁：`≤65` 行、`≤2,800` 字符、零破折号（`—`/`–`）、零裸 HTML 标签、直链全部 6 份核心手册与 5 篇黄金样章。
- 定义四级裁决序、6 类请求最小加载路由、三轴解耦隔离律、唯一连载主干与四条不可逆底线。

### 2. 六核正交认知层（`references/`，拓扑不变、零膨胀）
- [base.md](references/base.md)（`≤3,400` 字，负向禁令句 `<16%`）：题材中立写手底盘（实物压迫、本世界活人温度、嵌入式推演、主视角纪律、载体呼吸与 5 项人工快核）。
- [opening.md](references/opening.md)（`≤4,600` 字）：留存结构与题材色温解耦、四类进场引擎、黄金三章锁样交棒与前两万字双轴留存五硬杠。
- [plan.md](references/plan.md)（`≤7,200` 字）：产戏自检、**六维风味契约锻造协议与 6 赛道原型种子表**（含防四字八股/光污染铁律）、八类故事驱动、活设定与百章复利架构。
- [edit.md](references/edit.md)（`≤4,600` 字）：四道红线、开头救稿 6 表、**16 项诊断码定点手术（含 `flavor_clash` 分级）**、审改反面案例与防修僵三态对照（整节反面样本严禁模仿）、微创四刀、六类出戏速治与掉追读五节点。
- [production.md](references/production.md)（`≤4,000` 字）：10 键建档与风味契约落盘、L0–L4 风味注入与冷启动交棒、`adopt` 过门、双速记账清熵、旧稿接管与读回导出。
- [dispatch.md](references/dispatch.md)（`≤2,600` 字）：依赖矩阵、单线五步、候选不记账、四级真源裁决与超长篇分卷并发协议。
- `references/examples/`（5 篇异题材黄金样本）：`suspense-game.md`、`wild-comedy.md`、`epic-spark.md`、`history-intrigue.md`、`cool-mystery.md`（`standard` 载体 + `translated` 冷峻推演）。

### 3. 数据契约层（`assets/templates/`，6 份模板）
- 6 份模板与代码解析锚点一一对应：`book.yaml`、`flavor.md`（`设定/风味契约.md`）、`bible.md`、`cast.md`、`outline.md`、`state.md`。
- `book.yaml` 严守 **10 键零僵尸配置契约**：`title`、`genre`、`carrier`、`rhythm`、`register`、`chapter_words`、`chapters_dir`、`daily_target`、`published_chapter`、`ignore_names`（向后 100% 兼容 v6.x 9 键旧书库）。

### 4. 确定性轻引擎层（[scripts/workbench.py](scripts/workbench.py) + `scripts/_wb/`）
纯 Python 3.10+ 标准库、`sys.dont_write_bytecode = True`、零网络依赖，按严格无环依赖（DAG）拆分为 **12 个单一职责模块**（新增统一门面 `engine.py` 托管阶段路由与类接口）：

| 层级 | 模块 | 核心职责 |
|---|---|---|
| 基础层 | [rules.py](scripts/_wb/rules.py) | 16 项诊断码与 `CODE_SURGERY_MAP`、`DOC_REGISTRY`、`EXAMPLE_CATALOG`、分载体阈值、色温判断与纯路由函数 SSOT |
| 基础层 | [fs.py](scripts/_wb/fs.py) | 编码探测、解析前软链校验、路径边界守卫、原子写盘与 SHA-256 |
| 基础层 | [common.py](scripts/_wb/common.py) | 中文数字、10 键 YAML 解析、章节扫描、章题拆解、双口径计字与分节 |
| 领域层 | [flavor.py](scripts/_wb/flavor.py) | `设定/风味契约.md` 唯一解析器：L0 渲染、冷启动锚点自动交棒、反模式自检与硬/复核分级 `flavor_clash` 扫描 |
| 领域层 | [audit.py](scripts/_wb/audit.py) | 单章机械检查（含 11 项排版/去呆板/专名漂移非阻断 `hints`）与 16 码双轨/破味审计纯函数（零磁盘 I/O） |
| 领域层 | [outline.py](scripts/_wb/outline.py) | 大纲/幕区/召唤清单解析、防剧透剥离、总账补捞、伏笔窗与 L0 样段体检 |
| 编排层 | [metrics.py](scripts/_wb/metrics.py) | 4 章声线与风味观测卡、书库熵值、接缝、色温感知 `drift_trend`、`cmd_stats` 与 `cmd_check` |
| 编排层 | [pack.py](scripts/_wb/pack.py) | L0 风味注入与冷启动交棒、L0–L4 单调装包、文末 `ENGINE_BRIEFING`、链式 `--delta` 折叠与预算降级 |
| 编排层 | [adopt.py](scripts/_wb/adopt.py) | `cmd_adopt` 原子过门（章题/已发锁/轨 1 校验/阻断 `revision_guide`/成功 `milestone_hints`/备份/SHA-256 回执） |
| 编排层 | [split.py](scripts/_wb/split.py) | 两遍连续性生肉解析 `parse_raw_txt_chapters` 与 `cmd_split` |
| 编排层 | [project.py](scripts/_wb/project.py) | `cmd_init` 渐进建档（含 `设定/风味契约.md`）与 `cmd_export` 流式读回校验导出 |
| 门面层 | [engine.py](scripts/_wb/engine.py) | `WorkbenchEngine` 统一类入口、纯文件实时 4 档阶段状态机 `inspect_book_status` 与只读 `cmd_status` |

---

## 三、核心工程不变量

1. **退出码与 JSON 错误契约**：`0` 通过（可含非阻断提示）、`1` 数据、轨 1 卫生或显式 `--strict-flavor` 阻断、`2` 参数、路径越界、软链接、覆写冲突、编码或文件错误与已发章锁；`_JsonAwareParser` 保证带 `--json` 的参数错误同样输出合法 JSON。
2. **统一安全写盘与只读隔离**：`status` / `check` / `stats` / `pack` 对已有正文与生肉绝对只读（无隐藏状态文件）；`init` / `adopt` / `split` / `export` 经 `fs.py` 软链与边界守卫后安全落盘。
3. **16 项诊断码与色温感知雷达闭环**：`rules.ALL_DIAGNOSTIC_CODES`（8 项 `HYGIENE_CODES` + 8 项 `VITALITY_CODES`，含 `flavor_clash`）与 [edit.md](references/edit.md) 及 `rules.CODE_SURGERY_MAP` 逐项对应；`--codes` 仅过滤展示不削弱 `--strict` / `--strict-flavor`；`compute_drift_trend()` 按 `carrier` 校准段长膨胀并按色温（`expects_warm_heat`）豁免冷峻/译制/古意赛道的“情绪发冷/语气发干”误报。
4. **`pack` 单书风味注入、路由简报与链式增量不变量**：严守 `L0 → L4` 单调前缀（`L0` 始终以 `## 本书风味契约` 开头）；文末附加只读 `<!-- ENGINE_BRIEFING -->` 不污染 `L0–L4` 且被 `--delta` 解析自动跳过；冷启动锚点在锁入 `## 原生样段` 后自动交棒折叠；缺 `风味契约.md` 的旧书库平滑降级零报错；`--delta` 以 `sha256:` 签名支撑多章连续链式折叠不震荡。
5. **切分、采用与导出安全不变量**：`split` 自动折叠假空重题、缺号默认阻断；`adopt` 锁定 `published_chapter`、拒默覆写，阻断时输出含异题材样章的 `revision_guide`，通过时在 C003/幕末给出 `milestone_hints`，`--strict-flavor` 硬拦硬穿帮词而对 `语境复核词`（审词不禁用）保持非阻断提示；`export` 拦截后缀副章与卷首语，写出后读回校验并置 `verified: true`。

---

## 四、自动化契约门禁（`tests/`，7 大能力域分治）

1. [tests/test_skill.py](tests/test_skill.py)：入口预算（`SKILL.md ≤ 2,800` 字）、六核拓扑、`base.md` 题材中立与负向句 `<16%`、16 诊断码 ↔ `edit.md` ↔ `CODE_SURGERY_MAP` 闭环、10 键与 6 份模板契约、5 篇黄金样章零报警、低误报回归、纯 LF/零 BOM/零化石、纯 stdlib 与 12 模块静态 DAG 无环校验。
2. [tests/test_core.py](tests/test_core.py)：中文数字、编码检测、10 键与旧 9 键兼容 `book.yaml`、`carrier`/`register` 解析、章节扫描、`fs.py` 安全原语与 JSON 退出码契约。
3. [tests/test_audit.py](tests/test_audit.py)：机械体检、16 码双轨审计、`flavor.py` 硬破味词/语境复核词/豁免词扫描、分载体 `para_brick_wall`、`--strict`/`--strict-flavor`/`--strict-single`/`--codes`、接缝、4 章声线与风味观测卡、色温感知 `drift_trend`、`library_health` 与 `--merge-dirs`。
4. [tests/test_pack.py](tests/test_pack.py)：冷启动风味注入与锁样自动交棒、反模式风味体检、模板端到端、单调 L0–L4、防剧透与历史回写遮蔽、伏笔窗、总账补捞、预算降级与链式 `--delta`。
5. [tests/test_adopt.py](tests/test_adopt.py)：`adopt` 原子过门、SHA-256 核验、已发章锁、备份覆写、`flavor_clash` 提示与 `--strict-flavor` 阻断、`--strict-single`、CRLF/BOM 清理与越界/软链拦截。
6. [tests/test_io.py](tests/test_io.py)：`init` 渐进非覆写（含 `设定/风味契约.md`）、`split` 两遍解析与重号/序言策略、`export` 预览/dry-run/后缀拦截与读回 `verified` 校验。
7. [tests/test_engine.py](tests/test_engine.py)：`status` 四档实时阶段流转、`WorkbenchEngine` Python 类调用、异题材样章过滤、`pack` 文末 `ENGINE_BRIEFING` 与 `--delta` 兼容性、`adopt` 阻断 `revision_guide` 与 C003/幕末 `milestone_hints`。
