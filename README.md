# 番茄工作台（Fanqie Workbench V11.0）

[![License: MITNC-1.0](https://img.shields.io/badge/License-MITNC--1.0-red.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B%20stdlib%20only-3776AB.svg)](scripts/workbench.py)
[![Skill V11.0](https://img.shields.io/badge/Skill-V11.0-orange.svg)](SKILL.md)
[![Zero Network](https://img.shields.io/badge/Dependencies-Zero%20Network-2ea44f.svg)](scripts/_wb/pack.py)

**一套面向中文长篇网络小说的 Agent 创作技能：经 11 座真实畅销书库（9,987 章、2,800 万+ 汉字）实证淬炼与全面重构，收敛为六册严格正交的单一事实源方法论、五份纯机制题材推演卡、四册操作流程与七条纯标准库离线命令。零单本案例污染，兼顾短任务随叫随写与百万字级长期连载。**

短任务（脑洞、书名简介、开篇试写、贴文续写、审改诊断）随叫随做、无需建库；长篇连载沿着**立意定味 → 世界与群像 → 全书架构与白模联查 → 逐章防泄底装包写作 → 幕末总结与三层记忆归档**闭环推进。若本地已有由 `fanqie-reverse` 逆炼出的同类畅销书库，构盘期可直接只读加载其 `草稿/开书调用卡.md` 做机制级借骨换血。

[30 秒安装](#30-秒安装与用法示例) · [V11 核心能力](#v11-核心能力) · [按需求找入口](#按需求找入口) · [离线工具 7 命令](#离线工具-7-命令) · [架构指南](DESIGN.md)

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
1. 试写开篇：  “用 fanqie-workbench 起一个长生慢成长仙侠脑洞，按大跨度时间倍率写完黄金三章。”
2. 全书构盘：  “帮我把这个灵感从开场推到终局：测世界瓶颈、搭活人群像、算容量并做六维白模联查。”
3. 借骨开书：  “只读参考 ../拆书库/某书/草稿/开书调用卡.md 的节奏机制，帮我原创一部全新的同类长篇立项。”
4. 长期连载：  “在 ../我的新书 初始化作品，逐章装包写前三章，定稿后提取原生样段。”
5. 审改体检：  “检查 ../我的小说 第 1–10 章，先交最伤追读的首要问题、原句证据与必须留住的好戏。”
```

---

## V11 核心能力

- **六册正交、零单本案例污染的单一事实源体系**：彻底清理跨文件重复与单书补丁痕迹，收敛为 `premise`（立意卖点与外部调用）、`flavor`（单书风味与四维解耦）、`world-cast`（世界运行、群像与建卡纪律）、`architecture`（全书主线、容量、百万字续航与三级白模）、`writing`（开篇、场景调度与正文实战）、`surgery`（实读审改）六册严格正交支柱，并保持严格角色隔离。
- **经 11 本 2,800 万字顶级爆款验证的通用写书公理**：融合硬核知识冲突场化三步法、跨幕三明治冷热缓冲与大战后四拍换挡、主角焦点引力边界、反派尊严体面与多核心关系防背景板、剥洋葱式世界观升维与终局资产大合唱，以及跨 `mobile / standard / wide` 三载体的真实幕体量（`2.5–5.0 万字`）与连续展开倍率谱（`1.0×–6.0×`）。
- **纯机制化的五大题材推演卡**：彻底移除单本微型剧本与一刀切苦情反噬模板，覆盖官方体制执勤、都市轻喜错位、复合主体与克苏鲁轻喜、奇幻硬科幻混合、历史制度变法与知识降维、硬约束异能与时间循环、第四天灾幕后基建等高频赛道。
- **百万字级三层记忆与防泄底装包引擎**：`pack` 自动编排五层防泄底上下文，支持 `L0` 原生样段窗口裁剪（防超长篇挤爆滑窗）、兼容当章退场人物与当章首现规则基础信息、自动剥离隐藏底牌与 `[已收：Cxxx]` 历史伏笔，并输出各层占比与膨胀软告警。
- **实战淬炼的确定性离线工具**：`split` 支持方括号卷标、章标锁定防正文“第一回合”误切、番外子章自动分流与缺章区间压缩；`check` 对动宾“建国”、系统提示框、引号内和谐星号、对白奏疏与移动端轻喜短段完成语境防误报校准；`blueprint` 内置同行多章号/裸章号/分隔符/样段置底/召唤主名静态 lint。

---

## 按需求找入口

| 你手头有 | 你想得到 | 对应入口 |
|---|---|---|
| 一句话灵感、外部拆书调用卡或参考书 | 核心体验方向、书名简介或机制级借骨方案 | [立意与卖点](references/methods/premise.md) |
| 题材设定、人物构想或一段原稿 | 四维配置、情绪底色、主角锐度与风味契约 | [单书风味](references/methods/flavor.md) |
| 新鲜设定或人物关系 | 规则瓶颈、无主角活人群像与百万字建卡口径 | [世界与群像](references/methods/world-cast.md) · [题材入口](references/genres/index.md) |
| 开场构想、中段卡壳、目标字数或大纲 | 全书主线、容量复算、百万字续航、三级规划与六维白模 | [全书架构](references/methods/architecture.md) |
| 卡住的一场戏、首屏思路或半章正文 | 黄金三章开篇、场景调度方案或贴声线连载正文 | [正文实战](references/methods/writing.md) |
| 确定长写的新书或已有在库正文 | 建库立项、按幕连写、幕末总结与三层记忆归档 | [立项与连载](references/flows/serial.md) · [书库命令](references/flows/tools.md) |
| 待修稿件、掉追读数据或中断会话 | 质感诊断、微创精修、早章回写与断点恢复 | [实读审改](references/methods/surgery.md) · [修订与恢复](references/flows/revision.md) |
| 整本旧稿 TXT、全书盘点或完本成稿 | 无损切分入库、存稿统计或纯净 TXT 导出 | [作品管理](references/flows/library.md) |

---

## 离线工具 7 命令

统一调用格式：`python3 -B <技能目录>/scripts/workbench.py -C <作品目录> <子命令>`（Windows 用 `python -B`，`-C` 可放子命令前后；作品目录须在技能目录之外；全支持 `--json`；详见[书库命令](references/flows/tools.md)）：

```bash
# 1. 初始化六份作品骨架
python3 -B scripts/workbench.py -C ../我的新书 init --title 我的新书 --genre 东方仙侠

# 2. 复算紧凑/展开篇幅与目标字数差额
python3 -B scripts/workbench.py -C ../我的新书 capacity --target 300000 --json

# 3. 只读核对卷幕章覆盖、前置依赖、线索路径与设定/大纲静态 lint
python3 -B scripts/workbench.py -C ../我的新书 blueprint C006 --partial --threads --json

# 4. 编译当章五层防泄底上下文包（L0 样段自动窗口裁剪 + meta 占比/膨胀告警）
python3 -B scripts/workbench.py -C ../我的小说 pack C004 --out 草稿/pack_C004.md --json

# 5. 体检机械硬伤、语境校准后的双轨 20 码卫生、接缝与跨卷章题
python3 -B scripts/workbench.py -C ../我的小说 check C004 --dir 草稿/候选 --hygiene --strict --strict-flavor --json
python3 -B scripts/workbench.py -C ../我的小说 check C001-C008 --hygiene --seams --titles --title-ref 前卷.txt --brief --json

# 6. 原件只读无损切分旧书 TXT（防“第一回合”误切 + 番外自动分流 + 缺章区间压缩）
python3 -B scripts/workbench.py -C ../我的旧书 split "/路径/原始生肉.txt" --dry-run --json

# 7. 导出纯净 TXT 并读回核验
python3 -B scripts/workbench.py -C ../我的小说 export C001-C100 --out 导出/全本成稿.txt --json
```

退出码约定：`0` 通过；`1` 存在缺重号、机械硬伤、白模未过或触发 `--strict` 拦截；`2` 参数、路径、编码或覆写冲突等运行错误。

---

## 仓库结构

```text
fanqie-workbench/
├── SKILL.md                  # Agent 入口：12 项清晰路由、5 条底线与 7 命令速查
├── DESIGN.md                 # 架构与维护指南：6 册正交体系、模块依赖与解析契约
├── README.md                 # 项目主页
├── LICENSE / NOTICE.md       # 许可协议与版权声明
├── agents/openai.yaml        # 跨宿主技能元数据
├── assets/
│   ├── icon.svg              # 技能图标
│   ├── 构盘底稿.md            # 全知构盘期后台工作表（仅存 草稿/构盘/）
│   └── templates/            # 6 份作品骨架（book.yaml / flavor / bible / cast / outline / acts）
├── references/
│   ├── methods/              # 6 册严格正交核心方法（premise / flavor / world-cast / architecture / writing / surgery）
│   ├── genres/               # 5 大类纯机制题材推演卡 + index 入口
│   ├── flows/                # 4 册核心流程（serial / revision / library / tools）
│   └── examples/             # 5 篇异题材样章（仅审改抽读 + 零误报回归锁）
├── scripts/
│   ├── workbench.py          # 7 命令离线 CLI
│   ├── sync_entry.py         # 校验并同步 SKILL.md 任务路由表
│   └── _wb/                  # 无环 8 核心模块（routes / rules / common / pack / audit / io_ops / blueprint / capacity）
└── tests/
    └── test_smoke.py         # 全面契约与边界回归测试
```

---

## 验证与许可

```bash
python3 -B scripts/sync_entry.py --check
python3 -B -W error::SyntaxWarning -m unittest discover -s tests -v
```

本项目自 2026-12-20 起按 [MIT + NO CLAUDE License（MITNC-1.0）](LICENSE) 授权提供；详见 [NOTICE.md](NOTICE.md)。
