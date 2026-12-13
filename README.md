# 番茄工作台（Fanqie Workbench v6.3）

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE.txt)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B%20stdlib%20only-3776AB.svg)](scripts/workbench.py)
[![Skill v6.3](https://img.shields.io/badge/Skill-v6.3.0-orange.svg)](SKILL.md)

**面向中文长篇网文创作、审改与百万字连载的系统级操作系统（V6.3 长程防漂移与真爆款对标版）。**

V6.3 在 V6.2“真爆款呼吸弹性（`CV`）+ 四类开篇引擎 + 短刀切镜 + 双轨机检”之上，基于 **800 章 / 211 万字真实连载测试与 6 本畅销原著 `C001–C150` 纵向基线**，补齐 30–500 章长程重力与书库代谢闭环：**`L0` 母题与画风边界锚定 + 退场人物与微尘态清熵 + `pack --delta` 增量装包 + 漂移雷达二次校准 + 原生 `adopt` 原子过门**。

---

## 核心特性

- **六核正交最小加载（为创作减负、零噪音上下文）**
  全书规范收敛为 6 份高内聚正交手册：日常续写仅加载 `SKILL.md` + `base.md`（2 文件），首章试写与冲刺前 2 万字按路由加挂 `opening.md`。`base.md` 严控负向禁令句占比 `<20%`，长期写法（`故事类型 × 叙述风格 × 兑现节奏`）由构盘态在 `plan.md` 选定并编译进 `L0 创作基因`，单场技法用完即撤，审改洁癖词表与授权边界统一收口于 `edit.md`。
- **真爆款四引擎开篇与前两万字双轴留存（`opening.md`）**
  将第一章分流为四类真爆款进场引擎（**引擎 A 直球脑洞段子开 / B 奇观反常冷切 / C 极速血仇重生 / D 伪日常反差铺垫**），并以 `stats` 实累计汉字 1 万 / 2 万双轴推进 `C001–C010`：黄金三章多调性锁样 `L0`、单章“单一可复述递增回报”、三层期待不断档、1 万字前落定硬死线、切图回收旧账与实物压迫立威。
- **爆款呼吸弹性（`CV`）× 短刀信息差切镜（`base.md`）**
  打破“30 字均匀切菜”，主盘按节奏分档轻盈推进（`fast 17–28` / `steady&layered 22–34` / `slow 26–38`），同时靠 `2–12` 字短刀断句与情绪爆发连吐拉开 `CV 0.60–0.80` 呼吸落差；支持自然空行 `2–6` 段他者短刀切镜拉满信息差与迪化，真实对话比例允许 `10%–25%` 系统/强叙述流按戏走，搭配反机检盲区 5 项人工快核（视角、物理常识、数值微承诺、活人瞬间、清晰度与主轴在场）。
- **低误报双轨 16 码机检与呼吸雷达（`check` / `stats`）**
  实证清理高误报常用词与重名源（移除“老周”并豁免“建国路”等），补入纯 AI 高频动作词（`喉结滚了滚/艰难滑动/眼底翻涌`）；`rhythm` 与满 4 章声线基准卡新增 `para_cv`、`le15_para_pct` 与跨章 `节奏板结` 雷达；支持 `--strict-single` 终审单处逐行扫尾与 `--seams` 低误报 `ending_ai_cliche` 章尾提示，统一全链路正文段落分母。
- **原生增量装包与长程雷达（`pack --delta` / `adopt` / `check` / `stats`）**
  纯 Python 3.10+ 标准库、零网络依赖、`check`/`stats`/`pack` 对已有正文与生肉绝对只读（`schema_version: "6.3"`）：
  - `pack`：早中段剥离幕末合同、人物远期底牌与 `## 归档与退场人物`，支持 `--delta` 折叠未变 `L0/L1/L3` 与已读早章，仅完整保留紧前 1 章；
  - `adopt`：一行命令对候选稿跑轨 1 验核、锁定 `published_chapter`、拒默覆写并原子写入 `正文/Cxxx.md` 输出 SHA-256 回执；
  - `check` / `stats`：长程 `drift_trend` 升级相对 `段长膨胀`、`两极段长畸变` 与 `情绪发冷` 雷达，并内建 `书库熵值`（活跃规则/人物/状态账体积）提醒；
  - `split` / `export`：无损切分生肉（自动折叠假空重题、防漏导后缀副章）与导出读回 `verified: true` 校验。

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
# 新书立项建档（黄金三章锁 L0 样段后转 --stage serial；支持 chapter_words 区间与 register 语域覆盖）
python3 -B scripts/workbench.py -C 我的小说 init --stage seed

# 旧书无损切分（先 init --stage serial；缺号默认阻断，残本加 --allow-gaps；重号优先 --on-duplicate suffix）
python3 -B scripts/workbench.py -C 我的旧书 init --stage serial
python3 -B scripts/workbench.py -C 我的旧书 split 原始生肉.txt --dry-run
python3 -B scripts/workbench.py -C 我的旧书 split 原始生肉.txt --on-duplicate suffix

# 写前 5 层上下文装包（连载可加 --delta 折叠未变块）
python3 -B scripts/workbench.py -C 我的小说 pack C037 --out 草稿/pack_C037.md --delta

# 原生原子过门采用（跑轨 1 --hygiene、防覆写并写入 正文/C037.md）
python3 -B scripts/workbench.py -C 我的小说 adopt C037 --from 草稿/候选/C037.md --receipt 草稿/证据/C037.adopt.json --json

# 单章 / 整幕双轨机检（轨 1 卫生红线 + 轨 2 生命力与节奏板结雷达 + --seams 章尾提示 + --strict-single 终审）
python3 -B scripts/workbench.py -C 我的小说 check C037 --dir 草稿 --hygiene
python3 -B scripts/workbench.py -C 我的小说 check C001-C020 --brief --seams --hygiene
python3 -B scripts/workbench.py -C 我的小说 check C001-C020 --hygiene --strict-single --summary-only

# 章节统计、1万/2万跨线里程碑、声线基准卡（满 4 章激活）与存稿推演
python3 -B scripts/workbench.py -C 我的小说 stats --per-chapter --published C020 --daily 6000

# 完本纯净 TXT 导出（先 --dry-run 查后缀副章与番外残留，正式导出自动读回 verified 校验）
python3 -B scripts/workbench.py -C 我的小说 export C001-C100 --dry-run --json
python3 -B scripts/workbench.py -C 我的小说 export C001-C100 --out 导出/全本成稿.txt
```

---

## 仓库结构

```text
fanqie-workbench/
├── SKILL.md                # 入口总控：裁决序、最小加载路由、双轨一轮止损闭环与四条不可逆底线
├── DESIGN.md               # 维护者架构设计说明（v6.3.0 工程契约，不参与运行时加载）
├── README.md               # 项目总览与 CLI 速查
├── LICENSE.txt             # MIT 开源协议与跨题材样本引用声明
├── agents/openai.yaml      # 跨宿主技能元数据
├── assets/
│   ├── icon.svg            # 技能图标
│   └── templates/          # 5 份落盘骨架模板（9 键 book.yaml / 作品设定 / 人物 / 大纲 / 状态账）
├── references/
│   ├── base.md             # 写手日常必读：活人味与短刀切镜、CV 呼吸弹性锚点、原生口语与 5 项人工快核
│   ├── opening.md          # 开头与前两万字专册：4 类爆款开篇引擎、黄金三章锁样与双轴留存五硬杠
│   ├── plan.md             # 构盘必读：脑洞产戏自检、三维写法插件库、活设定推演、三级架构与场景技法
│   ├── edit.md             # 审改必读：四道红线、开头救稿 6 表、16 码手术、--strict-single/章尾验毒与微创四刀
│   ├── production.md       # 工程运维（按需）：9 键建档、L0-L4 装包与 --delta、双速记账清熵、adopt 过门与导出
│   ├── dispatch.md         # 并发治理（按需）：前后依赖、单线推进、候选不记账与中断恢复
│   └── examples/           # 4 篇异题材黄金样本（仅审改态跨题材呼吸对照）
├── scripts/
│   ├── workbench.py        # 纯标准库确定性 CLI 入口（check/stats/pack 只读；init/adopt/split/export 安全写盘）
│   └── _wb/                # rules(SSOT) / common / context / inspect / io_ops
└── tests/
    ├── test_skill.py       # 架构契约、预算、负向句占比、16 码闭环与人类低误报回归测试
    └── test_workbench.py   # 7 子命令安全边界、--delta/adopt、防剧透回写、切分折叠与导出校验单测
```

运行全量测试（当前 26 项全绿）：

```bash
python3 -B -W error::SyntaxWarning -m unittest discover -s tests -v
```

本项目基于 [MIT License](LICENSE.txt) 开源。
