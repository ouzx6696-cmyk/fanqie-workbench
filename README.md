# 番茄工作台（Fanqie Workbench V1.0 Pro）

[![License: MITNC-1.0](https://img.shields.io/badge/License-MITNC--1.0-red.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B%20stdlib%20only-3776AB.svg)](scripts/workbench.py)
[![Skill V1.0 Pro](https://img.shields.io/badge/Skill-V1.0%20Pro-orange.svg)](SKILL.md)
[![Zero Network](https://img.shields.io/badge/Dependencies-Zero%20Network-2ea44f.svg)](scripts/_wb/pack.py)

**一套对抗大模型长篇原生缺陷的中文网文创作操作系统：以“一幕一主笔（大幕拆半幕）一气呵成连写 + 反平庸审美淘汰 + 创作野性保护 + 幕末双线结算与正文涌现反推大纲 + 百万字防泄底装包”为核心。零单本案例污染，纯标准库七命令离线驱动。**

短任务随叫随做、无需建库；长篇连载沿着**审美取舍与立意 → 全知构盘（滚动细化当幕章纲） → 幕/半幕防泄底打包连写（`pack C001-C008`） → 整幕审改与双线结算（故事状态 × 读者体验 × 正文涌现改道）**闭环推进。若本地已有由 `fanqie-reverse` 逆炼出的畅销书库，构盘期可只读加载其 `草稿/开书调用卡.md`（按声线找同类、按难题可跨题材）。

[30 秒安装](#30-秒安装与用法示例) · [V1.0 Pro 核心能力](#v10-pro-核心能力) · [按需求找入口](#按需求找入口) · [离线工具 7 命令](#离线工具-7-命令) · [架构指南](DESIGN.md)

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

## V1.0 Pro 核心能力

- **一幕一主笔（大幕拆半幕）连写架构**：彻底告别单章割裂流水线。`pack C001-C008`（或 `pack --act 1`）一次编译整幕/半幕防泄底五层上下文（自动汇总全轮召唤人物与规则并集、智能门控上半幕/整幕状态合同、L2 挂接前 2 章接缝），由同一主笔一气呵成写完一整幕或半幕；单章 `pack C004` 专用于试读与局部返工。
- **主笔极简减负与创作野性授权**：去除单书演戏固定顺序与大模型本就熟知的冗余说教，改为按核心乐趣分叉的条件判断（强能力三轴、知识四路径、高潮后先确认兑现）；显式保护人物偏执、越界选择与正文自然涌现。
- **幕末双线结算与正文涌现反推大纲**：主笔期零额外表格负担；每幕写完后由审改整幕实读并批量体检，在 `大纲/幕次总结.md` 同步沉淀故事硬状态、读者体验账与正文涌现改道建议，打破僵死的单向大纲流水线。
- **六册正交、零单本污染的单一事实源体系**：`premise`（含反平庸审美淘汰刀与跨题材按难题调用外部拆书卡）、`flavor`、`world-cast`、`architecture`、`writing`、`surgery` 严格角色隔离，零单本案例堆积。
- **百万字级三层记忆与离线七命令**：`init` / `capacity` / `blueprint`（含防泄底静态 lint） / `pack` / `check`（语境校准双轨 20 码） / `split` / `export` 全纯标准库实现。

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

# 4. 编译幕/半幕级五层防泄底上下文包（单章精修/试读用 pack C004）
python3 -B scripts/workbench.py -C ../我的小说 pack C001-C008 --out 草稿/pack_C001-C008.md --json
python3 -B scripts/workbench.py -C ../我的小说 pack --act 1 --out 草稿/pack_act1.md --json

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
