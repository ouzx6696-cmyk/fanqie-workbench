# 番茄工作台（Fanqie Workbench v6.5）

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE.txt)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B%20stdlib%20only-3776AB.svg)](scripts/workbench.py)
[![Skill v6.5](https://img.shields.io/badge/Skill-v6.5.0-orange.svg)](SKILL.md)

**面向中文长篇网文创作、审改与百万字连载的统合型操作系统。**

这套系统把“写活故事的认知心法”与“百章不崩的工程代谢管线”合为一体：日常续写仅加载 `SKILL.md` + `base.md`，让模型以最低噪音保持活人野气与畅销呼吸弹性；写前上下文、过门验收、书库熵值与长程漂移监测则交由纯 Python 标准库 CLI 确定性执行。

---

## 核心架构

- **六核正交最小加载（低噪音、读写物理隔离）**
  全书规范收束为 6 份正交手册：`base.md`（日常写手必读，负向禁令句 `<16%`）、`opening.md`（首章四引擎与前两万字双轴留存）、`plan.md`（三维写法库、活设定与百章复利架构）、`edit.md`（审改态隔离手术）、`production.md`（建档、增量装包、双速记账清熵与导出）、`dispatch.md`（多路并发与交接）。日常连载只进写手态，不读审改清单与远期谜底。
- **真爆款呼吸弹性 × 短刀信息差切镜（`base.md` / `opening.md`）**
  首章按题材分流四类进场引擎（直球脑洞段子 / 奇观反常冷切 / 极速血仇重生 / 伪日常反差铺垫），以 `stats` 实累计 1 万 / 2 万汉字双轴守住前两万字留存；正文按节奏分档控轻段主盘（`fast 17–28` / `steady&layered 22–34` / `slow 26–38`）并拉开 `CV 0.60–0.80` 呼吸落差，支持自然空行 `2–6` 段他者短刀切镜与落稿 5 项人工快核。
- **双轨 15 项全激活诊断码与长程雷达（`check --hygiene`；书库熵值 `stats` 亦有）**
  轨 1（8 项硬卫生码，仅轨 1 阻断并执行一轮止损）负责拦住套话、AI 腔、砖块墙、坍缩名与第四面墙泄漏；轨 2（7 项活气提示，永不阻断）配合跨章 `drift_trend`（绝对/相对段长膨胀、节奏板结、两极段长畸变、口语脱水、语气发干、情绪发冷）与 `library_health`（活跃规则 / 活跃人物 / 状态账熵值），守住 30–500 章不退化。
- **唯一连载主干与确定性引擎（`scripts/workbench.py`）**
  纯 Python 3.10+ 标准库、零网络依赖、`schema_version: "6.5"`，7 个子命令形成完整闭环：`init` 渐进建档 → `pack --delta` 5 层防剧透增量装包 → `adopt` 轨 1 过门与 SHA-256 原子落盘 → `stats` / `check` 统计与双轨体检 → `split` 无损生肉切分 → `export` 读回校验成稿导出。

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

> Windows 可用 `uv run python -B` 或 `py -3 -B` 替代 `python3 -B`；全命令支持 `--json`。

```bash
# 1. 新书立项建档（黄金三章锁 L0 样段后转 --stage serial）
python3 -B scripts/workbench.py -C 我的小说 init --stage seed

# 2. 旧书无损切分（原件只读；残本加 --allow-gaps；重号优先 --on-duplicate suffix）
python3 -B scripts/workbench.py -C 我的旧书 init --stage serial
python3 -B scripts/workbench.py -C 我的旧书 split 原始生肉.txt --dry-run
python3 -B scripts/workbench.py -C 我的旧书 split 原始生肉.txt --on-duplicate suffix

# 3. 写前 5 层单调装包（连载加 --delta 链式折叠未变块与已读早章）
python3 -B scripts/workbench.py -C 我的小说 pack C037 --out 草稿/pack_C037.md --delta

# 4. 原生原子过门采用（自动跑轨 1 卫生校验、守已发锁、防覆写并输出 SHA-256 回执）
python3 -B scripts/workbench.py -C 我的小说 adopt C037 --from 草稿/候选/C037.md --receipt 草稿/证据/C037.adopt.json --json

# 5. 双轨审计、接缝预览、终审单处扫尾与长程漂移/熵值监测
python3 -B scripts/workbench.py -C 我的小说 check C037 --dir 草稿/候选 --hygiene
python3 -B scripts/workbench.py -C 我的小说 check C001-C020 --brief --seams --hygiene
python3 -B scripts/workbench.py -C 我的小说 check C001-C020 --hygiene --strict-single --summary-only

# 6. 字量统计、1万/2万跨线里程碑、声线基准卡（满 4 章且累计 3,000 汉字激活）、存稿推演与书库熵值
python3 -B scripts/workbench.py -C 我的小说 stats --per-chapter --published C020 --daily 6000

# 7. 完本纯净 TXT 导出（先 --dry-run 预演，正式导出自动读回 verified 校验）
python3 -B scripts/workbench.py -C 我的小说 export C001-C100 --dry-run --json
python3 -B scripts/workbench.py -C 我的小说 export C001-C100 --out 导出/全本成稿.txt
```

---

## 仓库结构

```text
fanqie-workbench/
├── SKILL.md                # 入口总控：裁决序、最小加载路由、唯一连载主干闭环与四条底线
├── DESIGN.md               # 维护者架构设计说明（v6.5.0，不参与运行时加载）
├── README.md               # 项目总览与 CLI 速查
├── LICENSE.txt             # MIT 开源协议与样本引用声明
├── agents/openai.yaml      # 跨宿主技能元数据
├── assets/
│   ├── icon.svg            # 技能图标
│   └── templates/          # 5 份落盘骨架模板（9 键 book.yaml / 作品设定 / 人物 / 大纲 / 状态账）
├── references/
│   ├── base.md             # 写手日常必读：活人现场、短刀切镜、CV 呼吸弹性、白话气口与 5 项快核
│   ├── opening.md          # 开头与前两万字专册：四类爆款引擎、黄金三章锁样与双轴留存五硬杠
│   ├── plan.md             # 构盘必读：产戏自检、三维写法库、活设定、百章复利架构与场景技法
│   ├── edit.md             # 审改必读：四道红线、开头救稿 6 表、15 码手术、长程漂移与微创四刀
│   ├── production.md       # 工程运维（按需）：建档、L0-L4 增量装包、adopt 过门、双速清熵与导出
│   ├── dispatch.md         # 并发治理（按需）：依赖矩阵、单线五步、候选不记账与超长篇分卷并发
│   └── examples/           # 4 篇异题材黄金样本（仅审改态跨题材对照）
├── scripts/
│   ├── workbench.py        # 纯标准库 CLI 入口（check/stats/pack 只读；init/adopt/split/export 安全写盘）
│   └── _wb/                # 10 个无环职责模块：rules / fs / common / audit / metrics / outline / pack / adopt / split / project
└── tests/                  # 6 份按能力域分治的自动化契约测试套件
    ├── test_skill.py       # 文档预算、负向句占比、15 码闭环、模板、黄金样章与零化石契约
    ├── test_core.py        # 中文数字、book.yaml、编码恢复、路径安全原语与退出码契约
    ├── test_audit.py       # 机械检查、15 码双轨审计、接缝、声线卡、长程漂移雷达与书库熵值
    ├── test_pack.py        # L0-L4 单调装包、防剧透剥离、历史回写遮蔽、预算与链式 --delta
    ├── test_adopt.py       # 原子过门、已发章锁、防覆写备份、回执守卫与 --strict-single
    └── test_io.py          # 渐进建档 init、两遍生肉切分 split 与读回校验导出 export
```

运行全量测试：

```bash
python3 -B -W error::SyntaxWarning -m unittest discover -s tests -v
```

本项目基于 [MIT License](LICENSE.txt) 开源。
