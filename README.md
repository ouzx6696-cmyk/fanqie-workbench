# 番茄工作台（Fanqie Workbench v7.0）

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE.txt)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B%20stdlib%20only-3776AB.svg)](scripts/workbench.py)
[![Skill v7.0](https://img.shields.io/badge/Skill-v7.0.0-orange.svg)](SKILL.md)

**面向中文长篇网文创作、审改与百万字连载的统合型操作系统。**

V7.0 完成**“通用中立母机 × 平台载体 × 单书专属风味契约”三轴正交重构**：日常续写仍仅加载 `SKILL.md` + 题材中立的 `base.md` + 当章 `pack` 包；每本书在书库内独立锻造一份 `设定/风味契约.md`，由纯 Python 标准库 CLI 自动注入 `L0` 最前部并完成冷启动交棒与破味词审计，让西幻、玄幻、科幻、都市、历史与番茄脑洞各自长出纯正风味，彻底根治“千书一面”与单赛道串味。

---

## 核心架构

- **三轴正交解耦（全局中立母机 × 载体配置 × 单书风味契约）**
  - **轴 1 · 通用活人底盘（`base.md`）**：彻底剥离单赛道市井口癖与默认切镜模板，只留跨题材普适的实物压迫、本世界活人温度、嵌入式推演、主视角纪律与 5 项人眼快核（负向禁令句 `<16%`）。
  - **轴 2 · 平台阅读载体（`book.yaml` `carrier` + `register` 4 档）**：将段长标尺独立为 `carrier`（`mobile` / `standard` / `wide`），将语域扩为 4 档（`plain` / `translated` / `balanced` / `archaic`），彻底告别“用题材硬猜段长”与对起点/西幻/科幻畅销书的误杀。
  - **轴 3 · 本书专属风味真源（`设定/风味契约.md`）**：立项时按 `plan.md` 六维锻造协议为每本书量身定制（叙述目光、低饱和实物落点、本世界活人温度抓手、推演与对话礼仪、破味词禁区与冷启动质感锚点）。`pack` 自动注入 `L0` 最前部，待黄金三章锁入 `原生样段` 后自动交棒折叠冷启动锚点。
- **双轨 16 项全激活诊断码与色温感知长程雷达（`check --hygiene` / `stats`）**
  轨 1（8 项硬卫生码）阻断套话、AI 腔、超载体死砖块、坍缩名与第四面墙；轨 2（8 项生命力与风味码，新增 `flavor_clash` 单书破味词逐行扫描，支持 `--strict-flavor` 升阻断）配合色温感知 `drift_trend`（不再对冷峻西幻/科幻误报“情绪发冷”）、风味纯观测快照（推演/意象/市井密度）与 `library_health` 书库熵值，守住 30–500 章不串味不退化。
- **唯一连载主干与 11 模块无环引擎（`scripts/workbench.py`）**
  纯 Python 3.10+ 标准库、零网络依赖、`schema_version: "7.0"`（100% 向后兼容 v6.x 旧书库），7 个子命令形成完整闭环：`init` 渐进建档 → `pack --delta` 5 层风味注入增量装包 → `adopt` 过门与 SHA-256 原子落盘 → `stats` / `check` 统计与双轨审计 → `split` 无损生肉切分 → `export` 读回校验导出。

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
# 1. 新书立项建档（自动生成 book.yaml 与 设定/风味契约.md 骨架，黄金三章锁样后转 --stage serial）
python3 -B scripts/workbench.py -C 我的小说 init --stage seed

# 2. 旧书无损切分（原件只读；残本加 --allow-gaps；重号优先 --on-duplicate suffix）
python3 -B scripts/workbench.py -C 我的旧书 init --stage serial
python3 -B scripts/workbench.py -C 我的旧书 split 原始生肉.txt --dry-run
python3 -B scripts/workbench.py -C 我的旧书 split 原始生肉.txt --on-duplicate suffix

# 3. 写前 5 层单调装包（自动注入 设定/风味契约.md 至 L0；连载加 --delta 链式折叠未变块）
python3 -B scripts/workbench.py -C 我的小说 pack C037 --out 草稿/pack_C037.md --delta

# 4. 原生原子过门采用（自动跑轨 1 卫生校验、逐行报出单书破味词 flavor_clash；加 --strict-flavor 可硬拦破味词）
python3 -B scripts/workbench.py -C 我的小说 adopt C037 --from 草稿/候选/C037.md --receipt 草稿/证据/C037.adopt.json --json

# 5. 双轨审计、单书破味词扫描、接缝预览与长程色温感知漂移监测
python3 -B scripts/workbench.py -C 我的小说 check C037 --dir 草稿/候选 --hygiene
python3 -B scripts/workbench.py -C 我的小说 check C001-C020 --brief --seams --hygiene --strict-flavor
python3 -B scripts/workbench.py -C 我的小说 check C001-C020 --hygiene --strict-single --summary-only

# 6. 字量统计、1万/2万跨线里程碑、声线与风味观测卡（满 4 章且累计 3,000 汉字激活）与书库熵值
python3 -B scripts/workbench.py -C 我的小说 stats --per-chapter --published C020 --daily 6000

# 7. 完本纯净 TXT 导出（先 --dry-run 预演，正式导出自动读回 verified 校验）
python3 -B scripts/workbench.py -C 我的小说 export C001-C100 --dry-run --json
python3 -B scripts/workbench.py -C 我的小说 export C001-C100 --out 导出/全本成稿.txt
```

---

## 仓库结构

```text
fanqie-workbench/
├── SKILL.md                # 入口总控：裁决序、三轴解耦最小加载路由、唯一连载主干与四条底线
├── DESIGN.md               # 维护者架构设计说明（v7.0.0，不参与运行时加载）
├── README.md               # 项目总览与 CLI 速查
├── LICENSE.txt             # MIT 开源协议与样本引用声明
├── agents/openai.yaml      # 跨宿主技能元数据
├── assets/
│   ├── icon.svg            # 技能图标
│   └── templates/          # 6 份落盘骨架模板（10 键 book.yaml / 风味契约 / 作品设定 / 人物 / 大纲 / 状态账）
├── references/
│   ├── base.md             # 写手日常必读（题材中立母机）：实物现场、本世界活人温度、嵌入式推演与 5 项快核
│   ├── opening.md          # 开头与前两万字专册：留存结构与色温解耦、四类引擎、锁样交棒与五硬杠
│   ├── plan.md             # 构盘与风味锻造：六维风味契约协议、6 赛道原型种子表、剧情模型与百章复利
│   ├── edit.md             # 审改手术：四道红线、16 码定点手术（含 flavor_clash）、六类出戏速治与微创四刀
│   ├── production.md       # 工程运维（按需）：10 键建档、L0 风味注入与交棒、adopt 过门、双速清熵与导出
│   ├── dispatch.md         # 并发治理（按需）：依赖矩阵、单线五步、候选不记账与超长篇分卷并发
│   └── examples/           # 4 篇异题材黄金样本（仅审改态跨题材对照）
├── scripts/
│   ├── workbench.py        # 纯标准库 CLI 入口（check/stats/pack 只读；init/adopt/split/export 安全写盘）
│   └── _wb/                # 11 个无环职责模块：rules / fs / common / flavor / audit / outline / metrics / pack / adopt / split / project
└── tests/                  # 6 份按能力域分治的自动化契约测试套件
    ├── test_skill.py       # 文档预算、负向句占比、16 码闭环、10 键与 6 模板契约、零化石与纯 stdlib
    ├── test_core.py        # 中文数字、10 键/v6.x 兼容 book.yaml、编码恢复、路径安全原语与退出码
    ├── test_audit.py       # 机械检查、16 码双轨与 flavor_clash 审计、分载体砖块、色温感知漂移与熵值
    ├── test_pack.py        # L0 风味注入与冷启动交棒、防剧透、历史回写遮蔽、预算与链式 --delta
    ├── test_adopt.py       # 原子过门、已发章锁、防覆写备份、--strict-flavor 与 SHA-256 回执
    └── test_io.py          # 渐进建档 init（含风味契约）、两遍生肉切分 split 与读回校验导出 export
```

运行全量测试：

```bash
python3 -B -W error::SyntaxWarning -m unittest discover -s tests -v
```

本项目基于 [MIT License](LICENSE.txt) 开源。
