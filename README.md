# 番茄工作台（Fanqie Workbench V8.6）

[![License: MITNC-1.0](https://img.shields.io/badge/License-MITNC--1.0-red.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B%20stdlib%20only-3776AB.svg)](scripts/workbench.py)
[![Skill V8.6](https://img.shields.io/badge/Skill-V8.6-orange.svg)](SKILL.md)
[![Zero Network](https://img.shields.io/badge/Dependencies-Zero%20Network-2ea44f.svg)](scripts/_wb/pack.py)

**一套面向中文长篇网络小说的 Agent 创作技能，由七册精炼方法论、三册核心流程与五条离线辅助命令组成。**

日常的脑洞构思、书名简介、首章试写、贴文续写与局部诊断，都可以在对话中直接完成，无需建库。决定写长篇时，则沿着**卷纲 → 幕纲 → 章纲**的三级规划稳步推进：幕内顺畅连写，幕末写一段总结并维护未结伏笔，卷末归档旧卷并重构设定。配套的离线 Python 工具仅依赖标准库且零网络请求，负责防泄底上下文装包、双轨文本体检、旧稿无损切分与纯净 TXT 导出。

[30 秒安装](#30-秒安装与用法示例) · [核心能力](#核心能力) · [按需求找入口](#按需求找入口) · [离线工具 5 命令](#离线工具-5-命令) · [架构指南](DESIGN.md)

---

## 30 秒安装与用法示例

本技能不需要安装任何第三方依赖，直接克隆到 Agent 的技能目录即可启用（兼容 Antigravity、Gemini、Codex、Claude Code 等支持 Agent Skills 规范的工具）：

```bash
# 全局安装（推荐）
git clone https://github.com/ouzx6696-cmyk/fanqie-workbench.git ~/.gemini/config/skills/fanqie-workbench

# 或项目级安装
git clone https://github.com/ouzx6696-cmyk/fanqie-workbench.git .agents/skills/fanqie-workbench
```

启用之后，直接用自然语言提出创作需求即可：

```text
1. 试写首章：  “用 fanqie-workbench 起一个蒸汽西幻悬疑脑洞，先写第一章前 2000 字。”
2. 开书立项：  “在 ../我的新书 初始化作品，定好风味契约和卷幕章三级规划，再推进黄金三章。”
3. 多版比较：  “接第三章结尾给两种第四章开法，分别放进草稿/A 和草稿/B。”
4. 审改体检：  “检查 ../我的小说 第 1–10 章，先交首要问题、原句证据与保留项。”
```

---

## 核心能力

- **贯通全书的追读方法**：七册方法以“期待 → 阻力 → 选择 → 兑现 → 新问题”贯穿立意、定味、结构、场景、正文、开篇与审改；拆书结果沉淀为带有适用边界的条件提示词，落稿前则通过五问核对主戏闭合与人物活人感。
- **全题材的风味解耦**：将阅读载体（`carrier`）、兑现节奏（`rhythm`）、语言语域（`register`）与单书风味契约彼此拆开，既能胜任快爽打脸，也能稳稳托住考据稳推、慢燃世情与叠档长篇。
- **轻量的百章连载记忆**：仅用六份模板承载全书核心记忆。`pack` 自动组装五层防泄底上下文（风味与原生样段、当幕计划与活伏笔及近两幕总结、前文滑窗、点名人物含小人物与退场表、当章轻纲），并在早章自动剥离幕末合同与人物未揭底牌。
- **客观机检与实读分工**：`check` 负责检查机械错漏、双轨二十码卫生红线、破味词、章长与未发存稿统计、章节衔接以及跨卷章题查重；对白气口、叙述体温、礼法分寸与冲突戏肉等需要结合上下文判断的细节，则由七册方法论明确取舍尺度，交由 Agent 通读原文拿捏。`split` 无损切分旧稿生肉，`export` 合并导出纯净 TXT 并自动读回核验。

---

## 按需求找入口

| 你手头有 | 你想得到 | 对应入口 |
|---|---|---|
| 一句话灵感、参考书或备选方向 | 脑洞方案、书名简介或拆书条件提示词 | [立意与卖点](references/methods/premise.md) |
| 题材设定、人物构想或一段原稿 | 单书风味契约与破味词边界 | [单书风味](references/methods/flavor.md) |
| 结局构想、一卷想法或卡住的一场戏 | 卷幕章三级规划，或具体的单场写法 | [故事结构](references/methods/structure.md) · [场景选法](references/methods/scene.md) |
| 首屏思路或贴来的半章正文 | 抓人的开篇正文，或顺着原声线往下续写 | [正文写法](references/methods/prose.md) · 首章加读[开篇](references/methods/opening.md) |
| 确定长写的新书或已有在库正文 | 建库立项、三级规划、连载写稿与收幕重构 | [立项与连载](references/flows/serial.md) |
| 待修稿件、掉追读数据或中断的会话 | 问题诊断、微创精修、早章回写与断点恢复 | [审改方法](references/methods/surgery.md) · [修订与恢复](references/flows/revision.md) |
| 整本旧稿 TXT、全书盘点或完本成稿 | 无损切分入库、存稿统计或纯净 TXT 导出 | [作品管理](references/flows/library.md) |

---

## 离线工具 5 命令

统一命令格式为 `python3 -B <技能目录>/scripts/workbench.py -C <作品目录> <子命令>`（在 Windows 环境下可使用 `python -B`；作品目录应放在技能目录之外；所有命令均支持 `--json` 输出）：

```bash
# 1. 初始化六份作品骨架（可先加 --dry-run 预演）
python3 -B scripts/workbench.py -C ../我的新书 init

# 2. 编译当章五层防泄底上下文包（支持 --mode write|review 与 --max-chars 降级上限）
python3 -B scripts/workbench.py -C ../我的小说 pack C004 --out 草稿/pack_C004.md --json

# 3. 体检卫生红线、章节接缝、跨卷章题查重与存稿统计（加 --brief 输出紧凑总览）
python3 -B scripts/workbench.py -C ../我的小说 check C004 --dir 草稿/候选 --hygiene --strict --strict-flavor --json
python3 -B scripts/workbench.py -C ../我的小说 check C001-C008 --hygiene --seams --titles --title-ref 前卷.txt --brief --json

# 4. 无损切分旧书 TXT（支持卷内重编号、--preface 楔子处理与番外分流）
python3 -B scripts/workbench.py -C ../我的旧书 split "/路径/原始生肉.txt" --dry-run --json

# 5. 导出纯净 TXT 并在写出后自动读回核验
python3 -B scripts/workbench.py -C ../我的小说 export C001-C100 --out 导出/全本成稿.txt --json
```

命令退出码约定：`0` 表示执行成功；`1` 表示存在缺重号、机械硬伤或触发了 `--strict` 拦截；`2` 表示参数、路径、编码或覆写冲突等运行错误。

---

## 仓库结构

```text
fanqie-workbench/
├── SKILL.md                  # Agent 入口：10 项任务路由、写作底线与 5 命令速查
├── DESIGN.md                 # 架构与维护指南：模块依赖图、模板解析契约与测试说明
├── README.md                 # 项目主页
├── LICENSE / NOTICE.md       # 许可协议与版权声明
├── agents/openai.yaml        # 跨宿主技能元数据
├── assets/
│   ├── icon.svg              # 技能图标
│   └── templates/            # 6 份作品骨架（book.yaml / flavor / bible / cast / outline / acts）
├── references/
│   ├── methods/              # 7 册方法：premise / flavor / structure / scene / prose / opening / surgery
│   ├── flows/                # 3 册流程：serial / revision / library
│   └── examples/             # 5 篇异题材样章（仅在审改时按需查阅）
├── scripts/
│   ├── workbench.py          # 5 命令离线 CLI（init / pack / check / split / export）
│   ├── sync_entry.py         # 校验并同步 SKILL.md 中的任务路由表
│   └── _wb/                  # 无环 6 核心模块（routes / rules / common / pack / audit / io_ops）
└── tests/
    └── test_smoke.py         # 7 项核心契约与烟雾测试（含 5 篇标杆样章零误报锁）
```

---

## 验证与许可

在仓库根目录运行下面两条命令即可完成全部契约与烟雾验证：

```bash
python3 -B scripts/sync_entry.py --check
python3 -B -W error::SyntaxWarning -m unittest discover -s tests -v
```

本项目自 2026-12-20 起按 [MIT + NO CLAUDE License（MITNC-1.0）](LICENSE) 授权提供；更多来源与版权说明请参阅 [NOTICE.md](NOTICE.md)。
