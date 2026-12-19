# 番茄工作台（Fanqie Workbench）

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE.txt)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B%20stdlib%20only-3776AB.svg)](scripts/workbench.py)
[![Skill v8.0.0](https://img.shields.io/badge/Skill-v8.0.0-orange.svg)](SKILL.md)
[![Zero Network](https://img.shields.io/badge/Dependencies-Zero%20Network-2ea44f.svg)](scripts/_wb/engine.py)

**面向中文长篇网文构思、试写、去 AI 腔精修与百万字连载的 Agent Skill 与离线轻引擎。**

把「授权与事实边界」「单书风味控制」「防百章遗忘泄底」与「按任务最小加载」收进一套纯 Python 标准库工具箱：**零外部依赖、零网络、零隐藏状态文件，无 Python 时也可纯文本工作。**

> **快速导航**：[解决哪 4 个痛点](#解决哪-4-个痛点) · [30 秒安装开用](#30-秒安装与开场示例) · [4 类高频用法](#4-类高频使用路径) · [工作流与引擎机制](#核心工作流一图看懂) · [CLI 速查](#cli-命令速查) · [仓库结构](#仓库结构) · [测试与协议](#测试与协议)

---

## 解决哪 4 个痛点

| 常见翻车现场 | 番茄工作台的解法 |
|---|---|
| **越权误采、混淆试读与定稿**<br>只想“先出两版开法看看”，结果直接覆盖正文或把未选候选记进状态账 | **授权、事实、表达三分裁决**：`--intent`（`draft`/`write`/`adopt`/`review`/`plan`/`library`/`settle`）只收敛建议、永不授予写入权；候选、预演（`--dry-run`）、正式采用、记账与跨幕授权严格拆开 |
| **千书一面、跨题材串味**<br>西幻冒出胡同口癖，修仙混进大厂黑话，一刀切短段误杀中厚段爽感 | **三轴正交解耦**：通用技法保持题材中立；阅读载体（`carrier`）与语域（`register`）在 `book.yaml` 独立配置；单书 `设定/风味契约.md` 自动注入 `L0` 并在锁样后交棒折叠 |
| **写到百章遗忘、崩账、回写泄底**<br>伏笔过期没人收、未揭底牌漏给早章写手、机械正则漏网 AI 变体套词 | **5 层单调装包 + 历史可见性过滤**：`history.py` 按来源章号隔离早章回写，`samples_verified` 校验样段出处；审改手册沉淀“按机制挖变体与硬伤”方法论，避免把词典塞进脚本制造误报 |
| **入口与代码双份路由漂移**<br>Agent 漏步、缺纲仍盲推写手开写，或不知道何时该停 | **单源任务路由（[`routes.py`](scripts/_wb/routes.py) + [`bookstate.py`](scripts/_wb/bookstate.py)）**：`SKILL.md` 入口短表与 CLI 共享同一份任务表，统一全书坐标与目标坐标；缺章纲自动拦回 `plan/outline`，不盲推写手包 |

---

## 30 秒安装与开场示例

无需 `pip install`，克隆到 Agent 技能目录即可启用（兼容 Antigravity、Gemini、Codex、Claude Code 等支持 Agent Skills 规范的工具；同一环境只保留一个同名版本）：

```bash
# 方式 A：安装到全局技能目录（推荐，所有新开小说项目共用）
git clone https://github.com/ouzx6696-cmyk/fanqie-workbench.git ~/.gemini/config/skills/fanqie-workbench

# 方式 B：安装到单个工作区（项目级挂载）
git clone https://github.com/ouzx6696-cmyk/fanqie-workbench.git .agents/skills/fanqie-workbench
```

装好后，**直接用自然语言对你的 Agent 下达需求**，工作台会按任务最小加载对应方法/流程与 CLI：

```text
1. 零建档试写首章：  “用 fanqie-workbench 帮我起一个蒸汽西幻悬疑脑洞，先写第一章前 2000 字试看。”
2. 正式开书建档：    “在 ../我的新书 初始化项目，先定《风味契约》和近期轻纲，再逐章推进黄金三章。”
3. 试读与选稿定稿：  “按第三章末尾接两种第四章开法先给我看，不要定稿。等我选定 B 再采用并补热态。”
4. 诊断与微创精修：  “检查 ../我的小说 第 1–10 章，先交首要问题与保留项诊断，不要擅改原稿。”
```

---

## 4 类高频使用路径

| 场景 | 适合什么时候用 | 怎么起步 | 实际执行链路 |
|---|---|---|---|
| **零建档试写** | 先试手感、测脑洞、探声线 | 直接提题材或贴原稿，不必建目录 | 读 `methods/prose.md`（首章加 `opening.md`）出稿 → 交文本即停 |
| **新书百万字连载** | 确定长篇连载、保风味与一致性 | 技能外建目录，`init --stage seed` | 填 `book.yaml` / `风味契约` / 轻纲 → 黄金三章逐章 `adopt` → 锁入带出处 `## 原生样段` 并建账 → 日常 `status → pack --out → adopt` |
| **旧稿无损接管** | 已有生肉 TXT 或已发几十章半成品 | `init --stage serial`，先 `split --dry-run` | 原件只读无损切分 → 核对卷首/重缺号/已发范围 → 反推设定与风味契约，接管后不自动续写 |
| **审改精修与导出** | 去 AI 腔、历史回写、掉追读复盘或导出 | `status --intent review` / `check --hygiene` | 先交诊断与保留项 → 授权后留版微创（`--backup-existing`）→ 导出先 `--dry-run`，正式导出自动读回校验 `verified: true` |

---

## 核心工作流一图看懂

整个系统收敛为 **单源路由与共享书况（[`routes.py`](scripts/_wb/routes.py) + [`bookstate.py`](scripts/_wb/bookstate.py)） + 8 个零重叠子命令**：

```text
  [1] status --intent <意图> [--target Cxxx]（只读）
       ├─ 共享 bookstate 视图：分离全书坐标与目标前坐标、样段溯源（samples_verified）与已结算状态
       └─ 依据授权意图输出当前动作、必读/禁读清单、缺口与停止点（缺纲自动切回 plan/outline）
           │
           ▼
  [2] pack Cxxx --intent <意图> --out 草稿/pack_Cxxx.md（对正文只读）
       ├─ L0_BOOK_CONSTANTS：注入《风味契约》（锁有效样段后自动交棒折叠冷启动锚点）+ 声线观测卡
       ├─ L1–L4 单调前缀：剥离远期底牌与幕末合同；历史回写经 history.py 强制全量裁剪可见信息
       └─ 文末 ENGINE_BRIEFING：锁住本章角色、边界与停止点（--delta 仅在同写手确保持有基准时显式启用）
           │
           ▼
  [3] 写手出候选至 草稿/候选/Cxxx.md（过 prose.md 五问；未获准采用则停在候选，不记账）
           │
           ▼
  [4] check / adopt Cxxx --from 草稿/候选/Cxxx.md（预演加 --dry-run，正式采用留回执）
       ├─ 守 published_chapter 已发锁、章题格式与防覆写备份（--backup-existing）
       ├─ 轨 1 硬卫生阻断 → 输出 revision_guide（手术指引 + 自动排除同题材样章）
       ├─ 轨 2 生命力与语境复核词 → 默认非阻断防修僵（硬穿帮加 --strict-flavor 硬拦）
       └─ SHA-256 原子落盘 正文/Cxxx.md → 读回确认 adopted=true 后再按采用版记账
```

> **双轨 16 项诊断码与机械自查**：
> - **轨 1 硬卫生（8 项，阻断必改）**：`first_order_cliche`、`ai_tone_density`、`second_order_density`、`symmetric_cliche`、`dash_dense`、`para_brick_wall`（按 `mobile`/`standard`/`wide` 载体校准）、`ai_collapsed_name`、`fourth_wall`。
> - **轨 2 生命力与风味（8 项，默认仅提示防修僵）**：`para_thick`、`colloq_dehydration`、`semi_classical_hardening`（4 档 `register`）、`low_dialogue_share`、`dash_overuse`、`cliche_cross_repeat`、`excl_overuse`、`flavor_clash`（硬穿帮词与语境复核词分级）。
> - **机械排版与变体挖掘**：`check` / `adopt` 附带排版、货币词防误报与 `## 常驻小人物名录` 专名漂移提示、`adopt` 实时报 `chapter_words` 偏差；审改阶段结合 [`surgery.md`](references/methods/surgery.md) 按机制挖掘变体套词、烈度通胀、物理失真与连续性隐账。

---

## CLI 命令速查

统一命令格式：`python3 -B <技能目录>/scripts/workbench.py -C <作品目录> <子命令>`  
（Windows 可用 `py -3 -B` 或 `uv run python -B`；作品目录必须置于技能目录之外；全命令支持 `--json`）

### 日常高频操作
```bash
# 1. 按任务查询当前阶段、缺口、必读/禁读清单与停止点（不授予写入权）
python3 -B scripts/workbench.py -C ../我的小说 status --target C004 --intent draft --json

# 2. 写前 5 层装包（建议加 --out 避免长包在终端截断）
python3 -B scripts/workbench.py -C ../我的小说 pack C004 --intent draft --out 草稿/pack_C004.md --json

# 3. 候选体检（--strict 拦轨一；--strict-flavor 拦硬破味；--strict-single 仅逐处列示）
python3 -B scripts/workbench.py -C ../我的小说 check C004 --dir 草稿/候选 --hygiene --strict --strict-flavor --json

# 4. 预演与正式采用（仅获准定稿时去掉 --dry-run）
python3 -B scripts/workbench.py -C ../我的小说 adopt C004 --from 草稿/候选/C004.md --dry-run --json
python3 -B scripts/workbench.py -C ../我的小说 adopt C004 --from 草稿/候选/C004.md --receipt 草稿/证据/C004.adopt.json --json
```

### 立项、体检、接管与导出
```bash
# 新书立项建档（锁样后跑 init --stage serial 补状态账，均支持 --dry-run 且跳过已有文件）
python3 -B scripts/workbench.py -C ../我的新书 init --stage seed

# 幕末体检（审改需查看全章 rhythm 指标时去掉 --brief）
python3 -B scripts/workbench.py -C ../我的小说 check C001-C008 --brief --seams --hygiene --strict --json

# 字量统计、里程碑与声线观测卡
python3 -B scripts/workbench.py -C ../我的小说 stats --per-chapter --published C008 --daily 6000

# 旧书无损切分（原件只读；先 --dry-run 预演，核对卷首与重缺号）
python3 -B scripts/workbench.py -C ../我的旧书 init --stage serial
python3 -B scripts/workbench.py -C ../我的旧书 split 原始生肉.txt --dry-run

# 完本纯净 TXT 导出（先 --dry-run，正式导出自动读回校验 verified: true）
python3 -B scripts/workbench.py -C ../我的小说 export C001-C100 --dry-run --json
python3 -B scripts/workbench.py -C ../我的小说 export C001-C100 --out 导出/全本成稿.txt
```

退出码：`0` 成功（可能含非阻断提示或待办）｜`1` 数据问题或启用门槛未通过｜`2` 参数、路径、编码、已发锁或覆写冲突等执行错误。

---

## 仓库结构

```text
fanqie-workbench/
├── SKILL.md                  # Agent 入口总控：交付边界、任务路由短表、授权/事实/表达三守则
├── DESIGN.md                 # 维护者架构说明：执行链路、经验迁移表、兼容契约与评测方法
├── README.md                 # GitHub 项目主页与使用指引（即本文件）
├── LICENSE.txt               # MIT 开源协议与声明
├── agents/openai.yaml        # 跨宿主技能元数据
├── assets/
│   ├── icon.svg              # 技能图标
│   └── templates/            # 6 份落盘骨架模板（book.yaml / flavor / bible / cast / outline / state）
├── references/               # 按动作组织的流程册、方法册与异题材样章
│   ├── flows/                # 5 册流程：start / serial / revision / library / collaboration
│   ├── methods/              # 7 册方法：premise / flavor / structure / scene / prose / opening / surgery
│   └── examples/             # 5 篇异题材样章（仅审改态按需抽 1 篇异题材，只借方法）
├── scripts/
│   ├── workbench.py          # 纯标准库 CLI 入口（status/pack/check/stats 只读；init/adopt/split/export 安全写盘）
│   ├── sync_entry.py         # 由 routes.py 同步并校验 SKILL.md 任务短表
│   └── _wb/                  # 无环轻引擎（routes / bookstate / history / rules / fs / common / flavor / audit / outline / metrics / pack / adopt / split / project / engine）
└── tests/                    # 9 份自动化测试套件（含 test_history / test_workflow 与静态 DAG 门禁）
```

- 日常供 Agent 遵循的入口规约见 [SKILL.md](SKILL.md)。
- 各层职责、经验迁移表与兼容性约定见 [DESIGN.md](DESIGN.md)。

---

## 测试与协议

运行入口路由一致性检查与全量单元测试（纯 Python 标准库，无任何外部依赖）：

```bash
python3 -B scripts/sync_entry.py --check
python3 -B -W error::SyntaxWarning -m unittest discover -s tests -v
```

本项目基于 [MIT License](LICENSE.txt) 开源。
