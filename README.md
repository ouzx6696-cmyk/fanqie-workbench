# 番茄工作台（Fanqie Workbench）

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE.txt)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B%20stdlib%20only-3776AB.svg)](scripts/workbench.py)
[![Skill v5.0](https://img.shields.io/badge/Skill-v5.0.0-orange.svg)](SKILL.md)

面向 AI Agent 的中文长篇网文创作、审改与百万字连载操作系统 Skill。以番茄小说快爽与完读率契约为主战场，兼容稳推、慢燃、叠档、女频、规则怪谈与黑色幽默。

核心目标只有一个：**在长程连载中，同时守住「单章活人感」与「跨章因果不崩」，且不陷入反复自改。**

---

## 核心机制

- **三态隔离（每次只读一份手册）**：把构盘、写稿、审改彻底拆开，避免规则互相打架。
  - **构盘态**（[references/serial.md](references/serial.md)）：立项定盘、活设定与人物圈、三级架构、三层记忆、旧书接管、拆书与平台红线。
  - **写手态**（[references/craft.md](references/craft.md)）：只专注把戏写活，不背禁词表；调性与人称以 `L0` 创作基因为准，**单章不卡字数**，戏收在钩子上即止。
  - **审改态**（[references/edit.md](references/edit.md)）：写后才进；12 个诊断码一一对应定点手术，**每章只修一轮**、**本书基线优先**。
- **严格单调 5 层上下文编译（`pack`）**：自动按 `L0 创作基因/边界/刻度/样段 → L1 幕合同与热态/总账/快照 → L2 本幕正文 → L3 本场召唤人物/规则/伏笔 → L4 本章轻纲` 装包，自动剔除空模板字段并检查悬空引用与空章纲。
- **纯标准库只读工具箱（`scripts/workbench.py`）**：Python 3.10+ 零外部依赖，对已有正文与原始生肉只读不改，覆盖 `init / pack / stats / check / split / export` 六条命令，全支持 `--json`。

详细架构与契约设计见 [DESIGN.md](DESIGN.md)。

---

## 安装与挂载

克隆仓库到你的 Agent 技能目录即可自动启用（无需安装任何 Python 依赖）：

```bash
# Antigravity / Gemini 全局技能目录
git clone https://github.com/ouzx6696-cmyk/fanqie-workbench.git ~/.gemini/config/skills/fanqie-workbench

# 或挂载到单个项目目录（兼容 Codex / Claude Code / 通用 Agent Skills）
git clone https://github.com/ouzx6696-cmyk/fanqie-workbench.git .agents/skills/fanqie-workbench
```

挂载后，直接用自然语言提需求即可触发（如「起一本末日囤货脑洞」「按黄金三章试写」「接管这本旧书 TXT 续写」「给第 12 章去 AI 腔精修」「拆一下这本对标书」）。

---

## 典型工作流

| 场景 | 流程 |
|---|---|
| **轻任务**（脑洞 / 书名简介 / 试写 / 润色 / 拆书） | 零建档，直接进入对应单一态直出 |
| **新书起盘** | `init --stage seed` → 填设定/人物/卷纲与首幕章纲 → 写黄金三章过 `check` → 截 2–4 段锁 `L0` → `init --stage serial` 并初填热态 |
| **旧书接管** | `init --stage serial` → `split <原件.txt> --dry-run` → `split` → 写 `published_chapter` → 反推四卡并锁 `L0` → 排下幕章纲 |
| **日常连载** | `pack Cxxx --out 草稿/pack_Cxxx.md` → 写手态存 `正文/Cxxx.md` → `check Cxxx --hygiene` → 核对事实 → 无码放行 / 亮码进审改态只修一轮 |
| **幕末与卷末** | 幕末 `check <本幕> --brief --seams --hygiene` → 刷状态账 → 排下一幕章纲；60–90 章压缩快照；卷末只信正文重构设定与 `L0`；完本 `export` |

---

## 常用 CLI 命令

Windows 环境可用 `uv run python` 或 `py -3` 替代 `python3`：

```bash
# 1. 新书渐进初始化（锁样后升级为 --stage serial）
python3 scripts/workbench.py -C 我的小说 init --stage seed

# 2. 旧书无损切分（先 init --stage serial，再预演与切分，原件只读不动）
python3 scripts/workbench.py -C 我的旧书 init --stage serial
python3 scripts/workbench.py -C 我的旧书 split 原始生肉.txt --dry-run
python3 scripts/workbench.py -C 我的旧书 split 原始生肉.txt

# 3. 写前 5 层上下文装包（无损写入 草稿/ 防终端截断）
python3 scripts/workbench.py -C 我的小说 pack C037 --out 草稿/pack_C037.md

# 4. 单章 / 整幕双轨机检（卫生硬红线 + 生命力雷达 + 跨章漂移 + 接缝预览）
python3 scripts/workbench.py -C 我的小说 check C037 --hygiene
python3 scripts/workbench.py -C 我的小说 check C001-C020 --brief --seams --hygiene

# 5. 字数统计与存稿天数推演
python3 scripts/workbench.py -C 我的小说 stats --per-chapter --published C020 --daily 6000

# 6. 纯净 TXT 完本导出
python3 scripts/workbench.py -C 我的小说 export C001-C100 --out 导出/全本成稿.txt
```

---

## 目录结构

```text
fanqie-workbench/
├── SKILL.md                # 入口总控：三态隔离、生命周期 Runbook 与四条底线
├── DESIGN.md               # 维护者架构说明（不参与运行时加载）
├── agents/openai.yaml      # 跨宿主元数据
├── assets/templates/       # 5 份零噪音骨架模板（book.yaml / bible / cast / outline / state）
├── references/
│   ├── craft.md            # 写手态唯一必读：正向生命力四引擎 + 四条叙事真实律
│   ├── serial.md           # 构盘态必读：情绪立项、活设定、三级架构、三层记忆、旧书与拆书
│   ├── edit.md             # 审改态专用：12 个诊断码定点手术 + 分级精修 + 五节点快诊
│   └── examples/           # 4 篇跨题材黄金样本（审改态呼吸对照 + 工具箱零误杀基准）
├── scripts/
│   ├── workbench.py        # 纯标准库只读 CLI（init / pack / stats / check / split / export）
│   └── _wb/                # rules(SSOT) / common / context / inspect / io_ops
└── tests/                  # 13 项架构契约与 CLI 回归测试
```

---

## 质量校验与许可

```bash
python3 -B -W error::SyntaxWarning -m unittest discover -s tests -v
```

本项目采用 [MIT License](LICENSE.txt) 开源。
