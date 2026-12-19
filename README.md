# 番茄工作台（Fanqie Workbench）

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE.txt)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B%20stdlib%20only-3776AB.svg)](scripts/workbench.py)
[![Skill v7.2.0](https://img.shields.io/badge/Skill-v7.2.0-orange.svg)](SKILL.md)
[![Zero Network](https://img.shields.io/badge/Dependencies-Zero%20Network-2ea44f.svg)](scripts/_wb/engine.py)

**面向中文长篇网文创作、去 AI 腔精修与百万字连载的确定性 Agent 操作系统。**

把「单书风味控制」「防百章遗忘漂移」与「Agent 调用确定性」收进一套纯 Python 标准库轻引擎：**零外部依赖、零隐藏状态文件、开箱即用。**

> **快速导航**：[解决什么痛点](#解决哪-3-个痛点) · [30 秒安装开用](#30-秒安装与开场示例) · [4 类高频用法](#4-类高频使用路径) · [工作流与引擎机制](#核心工作流一图看懂) · [CLI 速查](#cli-命令速查) · [仓库结构](#仓库结构) · [测试与协议](#测试与协议)

---

## 解决哪 3 个痛点

| 常见翻车现场 | 番茄工作台的解法 |
|---|---|
| **千书一面、跨题材串味**<br>西幻冒出胡同口癖，修仙混进大厂黑话，一统改段长又误杀出版/起点中厚段 | **三轴正交解耦**：通用底盘（[`base.md`](references/base.md)）保持题材中立；阅读载体（`carrier`）与语域（`register`）在 `book.yaml` 独立配置；每本书单独锻造 `设定/风味契约.md`，自动注入装包并按行扫除破味词 |
| **写到百章后遗忘、崩账、文风退化**<br>伏笔过期没人收、未揭底牌提前漏给写手、越写越干成毛坯战报 | **5 层单调装包 + 幕末清熵**：`pack --delta` 自动遮蔽远期底牌与历史回写剧透，满 4 章激活声线与风味观测卡；幕末用 `check --seams --hygiene` 结算总账并归档退场人物 |
| **Agent 靠记忆调脚本，容易漏步或把文修僵**<br>不知道当前处于冷启动还是正常连载、漏读开篇手册、误抽同题材样章 | **轻引擎确定性路由（`status` → `pack` → `adopt`）**：引擎基于磁盘文件实时推算阶段，直接输出必读/物理禁读清单与唯一推荐命令；过门拦截自动生成含异题材样章的审改指引，轨 2 软指标不阻断以防修僵 |

---

## 30 秒安装与开场示例

无需 `pip install`，克隆到 Agent 技能目录即可启用（兼容 Antigravity、Gemini、Codex、Claude Code 等支持 Agent Skills 规范的工具）：

```bash
# 方式 A：安装到全局技能目录（推荐，所有新开小说项目共用）
git clone https://github.com/ouzx6696-cmyk/fanqie-workbench.git ~/.gemini/config/skills/fanqie-workbench

# 方式 B：安装到单个工作区（项目级挂载）
git clone https://github.com/ouzx6696-cmyk/fanqie-workbench.git .agents/skills/fanqie-workbench
```

装好后，**直接用自然语言对你的 Agent 下达需求**，工作台会自动按需加载对应手册与 CLI：

```text
1. 零建档试写首章：  “用 fanqie-workbench 帮我起一个蒸汽西幻悬疑脑洞，先写第一章前 2000 字试看。”
2. 正式开书建档：    “在 ../我的新书 初始化项目，先跟我锻造《风味契约》，再推进黄金三章。”
3. 连载续写下一章：  “检查 ../我的小说 当前状态，按流程装包并续写下一章，过门后更新状态账。”
4. 去 AI 腔精修：    “用 fanqie-workbench 扫描 ../我的小说 第 1–10 章的 AI 腔和接缝问题，先给诊断再改稿。”
```

---

## 4 类高频使用路径

| 场景 | 适合什么时候用 | 怎么起步 | 实际执行链路 |
|---|---|---|---|
| **零建档试写** | 只想先试手感、打磨脑洞或首章开头 | 直接提题材与看点，不必建目录 | 读 `plan.md` 风味种子表锚定风味 → 读 `base.md` + `opening.md` 出稿 → 可选 `check --hygiene` 体检 |
| **新书百万字连载** | 确定要长篇连载、保风味与长程一致性 | 在技能外建作品目录并跑 `init --stage seed` | 填实 `book.yaml` 与 `设定/风味契约.md` → 黄金三章逐章 `adopt` → 锁入 `## 原生样段` 转 `serial` → 每日 `status → pack --delta → adopt` |
| **旧稿无损接管** | 已有生肉 TXT 或已发布几十章的半成品 | 先建 `serial` 库，用 `split --dry-run` 预演 | 原件只读无损切分（`--allow-gaps` / `--on-duplicate suffix`）→ 填 `book.yaml` 同步 `published_chapter` → 反推四卡与风味契约 |
| **精修与完本导出** | 掉追读复盘、去 AI 腔、批量润色或导出全本 | 对单章或章区跑 `check --hygiene --seams` | 轨 1 卫生码定点修一轮；导出前先 `export --dry-run` 拦截副章与卷首语，正式导出自动读回校验 |

---

## 核心工作流一图看懂

整个系统收敛为 **1 套轻引擎（[`WorkbenchEngine`](scripts/_wb/engine.py)） + 8 个零重叠子命令**：

```text
  [1] status（只读）
       ├─ 实时推算 4 档阶段：seed（立项）→ debut（冷启动/待锁样/冲2万字）→ serial → act_end（幕末）
       └─ 确定性输出：必读手册、物理禁读（写前禁读 edit.md 与样章）、缺口预警、唯一推荐命令
           │
           ▼
  [2] pack Cxxx --out 草稿/pack_Cxxx.md --delta（只读）
       ├─ L0_BOOK_CONSTANTS：首部注入《风味契约》（锁原生样段后自动交棒折叠冷启动锚点）+ 4章声线卡
       ├─ L1–L4 单调前缀：自动剥离远期底牌与历史回写剧透，链式 --delta 折叠未变块
       └─ 文末 ENGINE_BRIEFING：锁定本章阶段、必读/禁读边界与过门命令
           │
           ▼
  [3] 写手出稿至 草稿/候选/Cxxx.md（过 base.md 5 项人工快核）
           │
           ▼
  [4] adopt Cxxx --from 草稿/候选/Cxxx.md（原子过门）
       ├─ 守 published_chapter 已发锁、章题格式与防覆写备份
       ├─ 轨 1 硬卫生阻断 → 自动生成 revision_guide（诊断码手术 + 自动排除同题材的异题材样章）
       ├─ 轨 2 生命力与 flavor_clash 语境复核词 → 默认逐行提示不阻断（硬破味可加 --strict-flavor 硬拦）
       └─ SHA-256 原子落盘 正文/Cxxx.md + 触发里程碑路标（C003 锁样 / 幕末清熵）
```

> **双轨 16 项诊断码与投稿前排版自查**：
> - **轨 1 硬卫生（8 项，阻断必改）**：`first_order_cliche`、`ai_tone_density`、`second_order_density`、`symmetric_cliche`、`dash_dense`、`para_brick_wall`（按 `mobile`/`standard`/`wide` 载体校准）、`ai_collapsed_name`、`fourth_wall`。
> - **轨 2 生命力与风味（8 项，默认仅提示防修僵）**：`para_thick`、`colloq_dehydration`、`semi_classical_hardening`（4 档 `register`）、`low_dialogue_share`、`dash_overuse`、`cliche_cross_repeat`、`excl_overuse`、`flavor_clash`（支持**硬穿帮词**与**语境复核词**分级，审词不禁用）。
> - **机械排版与连续性自查（`check` / `adopt` 非阻断 `hints` + `seams`）**：装饰符、中文行内半角标点混用、句中多余空格、同章混用分隔线、连堆裸短对话（豁免短信/弹幕/信件/口号）、连堆碎片短段、连续参数清单罗列（豁免 `【UI】` 面板）、流水账起段、单段多“他”、`不是…，是…` 变体密集、人名微漂移（对照 `设定/人物.md`）以及连章天气/时间跳转开篇。

---

## CLI 命令速查

统一命令格式：`python3 <技能目录>/scripts/workbench.py -C <作品目录> <子命令>`  
（Windows 可用 `py -3 -B` 或 `uv run python -B`；作品目录必须放在技能目录之外；全命令支持 `--json`）

### 日常高频三连
```bash
# 1. 进场查看当前阶段、缺口、必读/禁读清单与下一步建议（目录未初始化亦可安全运行）
python3 -B scripts/workbench.py -C ../我的小说 status

# 2. 写前 5 层单调增量装包（自动注入《风味契约》与文末 ENGINE_BRIEFING）
python3 -B scripts/workbench.py -C ../我的小说 pack C037 --out 草稿/pack_C037.md --delta

# 3. 候选稿过门采用（带 SHA-256 回执；加 --strict-flavor 可硬拦硬破味词）
python3 -B scripts/workbench.py -C ../我的小说 adopt C037 --from 草稿/候选/C037.md --receipt 草稿/证据/C037.adopt.json --json
```

### 立项、体检、接管与导出
```bash
# 新书立项建档（生成 10 键 book.yaml 与 设定/风味契约.md 骨架）
python3 -B scripts/workbench.py -C ../我的新书 init --stage seed

# 幕末体检：双轨 16 码审计 + 接缝预览 + 色温感知漂移雷达 + 书库熵值
python3 -B scripts/workbench.py -C ../我的小说 check C001-C020 --brief --seams --hygiene --strict-flavor

# 终审单处扫尾 / 百万字全库摘要体检
python3 -B scripts/workbench.py -C ../我的小说 check C001-C020 --hygiene --strict-single --summary-only

# 字量统计、1万/2万线里程碑、声线与风味观测卡
python3 -B scripts/workbench.py -C ../我的小说 stats --per-chapter --published C020 --daily 6000

# 旧书无损切分（原件只读；先 --dry-run 预演，重号可用 --on-duplicate suffix）
python3 -B scripts/workbench.py -C ../我的旧书 init --stage serial
python3 -B scripts/workbench.py -C ../我的旧书 split 原始生肉.txt --dry-run
python3 -B scripts/workbench.py -C ../我的旧书 split 原始生肉.txt --on-duplicate suffix

# 完本纯净 TXT 导出（先 --dry-run，正式导出自动读回核验 verified: true）
python3 -B scripts/workbench.py -C ../我的小说 export C001-C100 --dry-run --json
python3 -B scripts/workbench.py -C ../我的小说 export C001-C100 --out 导出/全本成稿.txt
```

---

## 仓库结构

```text
fanqie-workbench/
├── SKILL.md                  # Agent 入口总控：裁决序、最小加载路由、唯一主干与四条不可逆底线
├── DESIGN.md                 # 维护者架构说明：12 模块无环 DAG、工程不变量与自动化门禁
├── README.md                 # GitHub 项目主页与使用指引（即本文件）
├── LICENSE.txt               # MIT 开源协议与声明
├── agents/openai.yaml        # 跨宿主技能元数据
├── assets/
│   ├── icon.svg              # 技能图标
│   └── templates/            # 6 份落盘骨架模板（book.yaml / 风味契约 / 作品设定 / 人物 / 大纲 / 状态账）
├── references/               # 六核正交认知手册 + 5 篇异题材黄金样章
│   ├── base.md               # 写手日常必读（题材中立母机与 5 项人工快核）
│   ├── opening.md            # 首章至前两万字专册（四类引擎、锁样交棒与留存五硬杠）
│   ├── plan.md               # 构盘与风味锻造（六维风味契约协议、6 赛道种子表与百章复利）
│   ├── edit.md               # 审改手术（四道红线、16 码定点手术、反面警示三态对照与掉追读快诊）
│   ├── production.md         # 工程运维（建档、L0 注入、adopt 过门、双速清熵、接管与导出）
│   ├── dispatch.md           # 并发治理（依赖矩阵、单线五步、候选不记账与超长篇分卷并发）
│   └── examples/             # 5 篇异题材样章（含 mobile 4 篇 + standard/translated 冷峻推演 1 篇）
├── scripts/
│   ├── workbench.py          # 纯标准库 CLI 入口（status/pack/check/stats 只读；init/adopt/split/export 安全写盘）
│   └── _wb/                  # 12 模块无环引擎（含统一门面 engine.py + rules/fs/common/flavor/audit/outline/metrics/pack/adopt/split/project）
└── tests/                    # 7 份自动化契约测试套件（含 test_engine.py 与静态 DAG 无环检测）
```

- 日常供 Agent 遵循的入口规约见 [SKILL.md](SKILL.md)。
- 引擎模块拓扑、不变量与测试细节见 [DESIGN.md](DESIGN.md)。

---

## 测试与协议

运行全量单元测试与文档/DAG 契约门禁（纯 Python 标准库，无任何外部依赖）：

```bash
python3 -B -W error::SyntaxWarning -m unittest discover -s tests -v
```

本项目基于 [MIT License](LICENSE.txt) 开源。
