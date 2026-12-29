# 番茄工作台（Fanqie Workbench V10.0）

[![License: MITNC-1.0](https://img.shields.io/badge/License-MITNC--1.0-red.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B%20stdlib%20only-3776AB.svg)](scripts/workbench.py)
[![Skill V10.0](https://img.shields.io/badge/Skill-V10.0-orange.svg)](SKILL.md)
[![Zero Network](https://img.shields.io/badge/Dependencies-Zero%20Network-2ea44f.svg)](scripts/_wb/pack.py)

**一套面向中文长篇网络小说的 Agent 创作技能：由九册高度凝练的无重叠方法论、五大类题材推演卡、四册核心流程与七条纯标准库离线命令组成，致力于让 Agent 写出具备畅销书质感、情绪振幅与长篇续航力的中文网文。**

短任务（脑洞、书名简介、首章试写、贴文续写、审改诊断）随叫随做、无需建库；长篇连载则沿着**立意定味 → 世界与群像 → 主线与容量 → 三级规划与白模联查 → 逐章防泄底装包写作 → 幕末总结与卷末重构**的完整闭环稳步推进。配套离线 Python 工具零第三方依赖、零网络请求，只守确定性结构与硬卫生底线，把真正决定追读的文字质感与叙事呼吸交给 Agent 实读拿捏。

[30 秒安装](#30-秒安装与用法示例) · [核心能力](#核心能力) · [按需求找入口](#按需求找入口) · [离线工具 7 命令](#离线工具-7-命令) · [架构指南](DESIGN.md)

---

## 30 秒安装与用法示例

无需安装任何第三方依赖，克隆到 Agent 技能目录即可启用（兼容 Antigravity、Gemini、Codex、Claude Code 等支持 Agent Skills 规范的工具）：

```bash
# 全局安装（推荐）
git clone https://github.com/ouzx6696-cmyk/fanqie-workbench.git ~/.gemini/config/skills/fanqie-workbench

# 或项目级安装
git clone https://github.com/ouzx6696-cmyk/fanqie-workbench.git .agents/skills/fanqie-workbench
```

启用后直接用自然语言提出创作需求：

```text
1. 试写首章：  “用 fanqie-workbench 起一个长生苟道仙侠脑洞，按大跨度岁月感写完黄金三章。”
2. 全书构盘：  “帮我把这个灵感从开场推到终局：测世界瓶颈、搭活人群像、算容量并做白模联查。”
3. 开书立项：  “在 ../我的新书 初始化作品，定好情绪底色与三级规划，逐章装包写前三章。”
4. 多版比较：  “接第三章结尾给两种第四章开法，分别放进草稿/A 和草稿/B。”
5. 审改体检：  “检查 ../我的小说 第 1–10 章，先交最伤追读的首要问题、原句证据与保留项。”
```

---

## 核心能力

- **对齐畅销书的五大底层质感与技法逻辑**：摆脱机械字数指标和“端着演正剧的工科优等生腔”，把**情绪松紧振幅、时间倍率按卖点自由选择（悬疑紧咬分秒，长生慢成长敢跨数年乃至二十年）、主角人格锐度（破除合规焦虑与自限副作用）、说书人疏密语感（破除逐帧动作录像机腔）、观众席放大与留白收笔**直接熔铸进构盘、开篇、正文与审改全链路。
- **零冗余的九册精炼方法论**：将原本碎片互跳的十五册方法深度整合为九册无重叠支柱——`premise`（立意卖点）、`flavor`（单书风味）、`world-cast`（世界与群像）、`plot-arc`（主线、多线变招与容量）、`blueprint`（三级规划与六维白模联查）、`scene`（场景振幅与观众席）、`opening`（黄金开篇）、`prose`（畅销质感正文）、`surgery`（实读审改），配五大类反套路题材卡与后台[构盘底稿](assets/构盘底稿.md)。
- **四维解耦的全题材适配**：阅读载体（`carrier`）、兑现节奏（`rhythm`）、语言语域（`register`）与单书风味契约独立生效，兼顾快爽碾压、悬疑规则、都市异常、长生苟道与历史权谋。
- **百章连载的五层防泄底装包**：`pack` 自动编排风味与原生样段、当幕计划与活伏笔及近两幕总结、前文滑窗、点名人物（自动剥离核心未揭底牌与小人物第 5 列隐藏底细）与规则、当章轻纲，全模式按目标章过滤显式未来剧透，同时保护 L4 正常顺延标注不被误删。
- **确定性离线底座与实读分工**：`capacity` 复算独立主戏篇幅，`blueprint` 原生支持大卷滚动细化与 `--partial` 前缀核查，`check` 提供机械硬伤拦截（含 Markdown 残留）与双轨二十码命中词/段号定位（`ignore_names` 全词屏蔽不误杀子串），`split` 无损切分旧稿，`export` 合并导出并读回核验。

---

## 按需求找入口

| 你手头有 | 你想得到 | 对应入口 |
|---|---|---|
| 一句话灵感、参考书或备选方向 | 核心体验方向、书名简介或拆书条件提示词 | [立意与卖点](references/methods/premise.md) |
| 题材设定、人物构想或一段原稿 | 情绪底色、主角锐度、风味契约与破味词边界 | [单书风味](references/methods/flavor.md) |
| 新鲜设定或人物关系 | 世界运行瓶颈、规则压测与无主角活人群像 | [世界与群像](references/methods/world-cast.md) · [题材入口](references/genres/index.md) |
| 开场构想、中段卡壳或目标字数 | 全书正倒推主线、多线变招、卡壳试推与篇幅估算 | [主线与容量](references/methods/plot-arc.md) |
| 全书方向或待落盘的大纲 | 卷幕章三级规划、时间倍率设计与六维白模联查 | [规划与联查](references/methods/blueprint.md) |
| 卡住的一场戏 | 情绪松紧落差、观众席调度与留白收笔方案 | [场景调度](references/methods/scene.md) |
| 首屏思路或贴来的半章正文 | 畅销质感的黄金三章开篇，或贴声线续写正文 | [正文写法](references/methods/prose.md) · 首章加读[黄金开篇](references/methods/opening.md) |
| 确定长写的新书或已有在库正文 | 建库立项、按幕连写、幕末总结与卷末重构 | [立项与连载](references/flows/serial.md) · [书库命令](references/flows/tools.md) |
| 待修稿件、掉追读数据或中断会话 | 质感诊断、微创精修、早章回写与断点恢复 | [实读审改](references/methods/surgery.md) · [修订与恢复](references/flows/revision.md) |
| 整本旧稿 TXT、全书盘点或完本成稿 | 无损切分入库、存稿统计或纯净 TXT 导出 | [作品管理](references/flows/library.md) |

---

## 离线工具 7 命令

统一调用格式为 `python3 -B <技能目录>/scripts/workbench.py -C <作品目录> <子命令>`（Windows 可用 `python -B`，`-C` 支持放在子命令前后；作品目录须在技能目录之外；全部支持 `--json`；详见[书库命令](references/flows/tools.md)）：

```bash
# 1. 初始化六份作品骨架（可附带书名与题材，或加 --dry-run 预演）
python3 -B scripts/workbench.py -C ../我的新书 init --title 我的新书 --genre 东方仙侠

# 2. 按 草稿/构盘/容量.md 复算紧凑/展开篇幅与目标字数差额
python3 -B scripts/workbench.py -C ../我的新书 capacity --target 300000 --json

# 3. 只读核对卷幕章覆盖、前置章依赖与线索表（滚动排首幕加 --partial）
python3 -B scripts/workbench.py -C ../我的新书 blueprint C006 --partial --threads --json

# 4. 编译当章五层防泄底上下文包（支持 --mode write|review 与 --max-chars 降级预算）
python3 -B scripts/workbench.py -C ../我的小说 pack C004 --out 草稿/pack_C004.md --json

# 5. 体检机械硬伤、双轨 20 码卫生、章节接缝与跨卷章题查重
python3 -B scripts/workbench.py -C ../我的小说 check C004 --dir 草稿/候选 --hygiene --strict --strict-flavor --json
python3 -B scripts/workbench.py -C ../我的小说 check C001-C008 --hygiene --seams --titles --title-ref 前卷.txt --brief --json

# 6. 无损切分旧书 TXT（支持卷内重编号、--preface 楔子处理与番外分流）
python3 -B scripts/workbench.py -C ../我的旧书 split "/路径/原始生肉.txt" --dry-run --json

# 7. 导出纯净 TXT 并在写出后自动读回核验
python3 -B scripts/workbench.py -C ../我的小说 export C001-C100 --out 导出/全本成稿.txt --json
```

退出码约定：`0` 通过；`1` 存在缺重号、机械硬伤、白模未通过或触发 `--strict` 拦截；`2` 参数、路径、编码或覆写冲突等运行错误。

---

## 仓库结构

```text
fanqie-workbench/
├── SKILL.md                  # Agent 入口：13 项清晰路由、5 条底线与 7 命令速查
├── DESIGN.md                 # 架构与维护指南：模块依赖图、解析契约与回归验证
├── README.md                 # 项目主页
├── LICENSE / NOTICE.md       # 许可协议与版权声明
├── agents/openai.yaml        # 跨宿主技能元数据
├── assets/
│   ├── icon.svg              # 技能图标
│   ├── 构盘底稿.md            # 全知构盘期后台工作表（仅存 草稿/构盘/）
│   └── templates/            # 6 份作品骨架（book.yaml / flavor / bible / cast / outline / acts）
├── references/
│   ├── methods/              # 9 册无重叠核心方法（构盘 5 + 单场 1 + 写作审改 3）
│   ├── genres/               # 5 大类题材推演卡 + index 入口
│   ├── flows/                # 4 册核心流程（serial / revision / library / tools）
│   └── examples/             # 5 篇异题材样章（仅审改抽读 + 零误报回归锁）
├── scripts/
│   ├── workbench.py          # 7 命令离线 CLI
│   ├── sync_entry.py         # 校验并同步 SKILL.md 任务路由表
│   └── _wb/                  # 无环 8 核心模块（routes / rules / common / pack / audit / io_ops / blueprint / capacity）
└── tests/
    └── test_smoke.py         # 8 项核心契约与边界回归测试
```

---

## 验证与许可

```bash
python3 -B scripts/sync_entry.py --check
python3 -B -W error::SyntaxWarning -m unittest discover -s tests -v
```

本项目自 2026-12-20 起按 [MIT + NO CLAUDE License（MITNC-1.0）](LICENSE) 授权提供；详见 [NOTICE.md](NOTICE.md)。
