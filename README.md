# 番茄工作台（Fanqie Workbench v6.1）

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE.txt)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B%20stdlib%20only-3776AB.svg)](scripts/workbench.py)
[![Skill v6.1](https://img.shields.io/badge/Skill-v6.1.0-orange.svg)](SKILL.md)

**面向中文长篇网文创作、审改与百万字连载的系统级操作系统（V6.1 前两万字留存与闭环重铸版）。**

V6.1 延续极简六核正交拓扑，基于真实番茄爆款原版与 4 赛道 5 万字压力测试完成四支柱重铸：**前 2 万字三段留存引擎（C001–C010）+ 活人野气释放 + 防剧透滑窗装包管线 + 解耦配置与 4 章早期声线闭环**，在极低上下文负载下同时打赢「首秀留存」与「百万字长程不漂移」。

---

## 核心特性

- **六核正交最小加载（写手零噪音、低 Token）**
  将原 10 份碎片插件重构为 6 份高内聚正交手册：日常续写仅加载 `SKILL.md` + `base.md`（2 文件），首章试写仅加挂 `opening.md`（3 文件）。长期写法（`故事类型 × 叙述风格 × 兑现节奏`）由构盘态在 `plan.md` 选定并编译进 `L0 创作基因`，单场技法即用即撤，绝不让未选方向挤进正文写作。
- **开头与前两万字留存引擎（`opening.md`）**
  将首章专册升维为 C001–C010 三段破冰战法（首章极速进场 + 黄金三章多调性锁样 + C004–C010 五道防泄气硬杠：禁单机过渡、单场景 ≤3 章、1 万字必立个人硬死线、切图续接旧承诺、压迫实物立威），配套 `edit.md` 开头救稿 6 类诊断表。
- **爆款实证轻段底盘 + 反机检盲区 4 核（`base.md`）**
  对标一线原版 21–28 字轻段底盘收紧三档段长锚点，破掉“80 分端正正剧腔”，内置特型赛道微协议（无口灵兽/大时间跨度/双意识心声），并将写手人工自查聚焦于机检永远查不到的 4 项硬伤（视角守界、物理时间常识、数值微承诺闭环、野气温度）。
- **防剧透滑窗装包 + 4 章早期声线闭环（`pack` / `check` / `stats`）**
  `pack` 自动剥离早章幕末合同与人物远期演进、默认 `L2` 近 3 章滑动窗口防 Token 稀释；`book.yaml` 支持 `chapter_words` 单章字数带与 `register` 语域覆盖；满 4 章即生成声线基准卡，配合三档段长漂移、双向校准 `fourth_wall` 与 `--seams` 首尾复读检测。
- **零依赖只读 CLI + 并发交接治理**
  纯 Python 3.10+ 标准库（`init` / `pack` / `stats` / `check` / `split` / `export`），对已有正文与生肉绝对只读，全命令支持 `--json`；配套 `dispatch.md` 规范多路并发、候选不记账、追溯修订与中断恢复。

---

## 30 秒挂载开用

克隆到你的 Agent 技能目录即可启用（无需 `pip install`）：

```bash
# Antigravity / Gemini 全局技能目录
git clone https://github.com/ouzx6696-cmyk/fanqie-workbench.git ~/.gemini/config/skills/fanqie-workbench

# 或挂载到单个项目（兼容 Codex / Claude Code / 通用 Agent Skills）
git clone https://github.com/ouzx6696-cmyk/fanqie-workbench.git .agents/skills/fanqie-workbench
```

---

## 常用 CLI 命令

> Windows 可用 `uv run python` 或 `py -3` 替代 `python3`；全命令支持 `--json`。

```bash
# 新书立项建档（黄金三章锁 L0 样段后改 --stage serial）
python3 scripts/workbench.py -C 我的小说 init --stage seed

# 旧书无损切分（先 init --stage serial，已发重号优先 --on-duplicate suffix）
python3 scripts/workbench.py -C 我的旧书 init --stage serial
python3 scripts/workbench.py -C 我的旧书 split 原始生肉.txt --dry-run
python3 scripts/workbench.py -C 我的旧书 split 原始生肉.txt --on-duplicate suffix

# 写前 5 层上下文装包（L0-L4 严格单调前缀，支持 --budget-tokens 渐进降级）
python3 scripts/workbench.py -C 我的小说 pack C037 --out 草稿/pack_C037.md --budget-tokens 24000

# 单章 / 整幕双轨机检（轨 1 卫生硬红线 + 轨 2 生命力雷达 + --seams 同质检查）
python3 scripts/workbench.py -C 我的小说 check C037 --hygiene
python3 scripts/workbench.py -C 我的小说 check C001-C020 --brief --seams --hygiene

# 章节统计、近 10 章声线基准卡与存稿推演
python3 scripts/workbench.py -C 我的小说 stats --per-chapter --published C020 --daily 6000

# 完本纯净 TXT 导出
python3 scripts/workbench.py -C 我的小说 export C001-C100 --out 导出/全本成稿.txt
```

---

## 仓库结构

```text
fanqie-workbench/
├── SKILL.md                # 入口总控：裁决序、最小加载路由、强制机检闭环与四条不可逆底线
├── DESIGN.md               # 维护者架构设计说明（不参与运行时加载）
├── agents/openai.yaml      # 跨宿主元数据
├── assets/templates/       # 5 份作品骨架模板（book.yaml / bible / cast / outline / state）
├── references/
│   ├── base.md             # 写手日常必读：文学基座、原作实证轻段锚点、反泄底/留白铁律与零容忍护栏
│   ├── opening.md          # 开头与前两万字专册（首章、C004-C010 与开头救稿加读）：首章极速进场、黄金三章锁样与前2万字五道防泄气硬杠
│   ├── plan.md             # 构盘必读：脑洞简介拆书、三维写法库(类型×口吻×节奏)、三级架构与场景技法表
│   ├── edit.md             # 审改必读：开头救稿 6 表、16 诊断码定点手术、微创四刀与掉追读复盘
│   ├── production.md       # 工程运维（按需）：建档锚点、L0-L4 装包、结算、旧稿接管与导出
│   ├── dispatch.md         # 并发治理（按需）：前后依赖、单线推进、候选不记账与中断恢复
│   └── examples/           # 4 篇异题材黄金样本（仅审改态跨题材呼吸对照）
├── scripts/
│   ├── workbench.py        # 纯标准库只读 CLI
│   └── _wb/                # rules(SSOT) / common / context / inspect / io_ops
└── tests/                  # 架构契约、CLI 边界与人类低误报回归测试
```

运行全量测试：

```bash
python3 -B -W error::SyntaxWarning -m unittest discover -s tests -v
```

本项目基于 [MIT License](LICENSE.txt) 开源。
