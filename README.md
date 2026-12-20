# 番茄工作台（Fanqie Workbench）

[![License: MITNC-1.0](https://img.shields.io/badge/License-MITNC--1.0-red.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B%20stdlib%20only-3776AB.svg)](scripts/workbench.py)
[![Skill V8.1 Pro](https://img.shields.io/badge/Skill-V8.1%20Pro-orange.svg)](SKILL.md)
[![Zero Network](https://img.shields.io/badge/Dependencies-Zero%20Network-2ea44f.svg)](scripts/_wb/engine.py)

**用一个中文网文创作 Skill，从一句脑洞写到长期连载。**

可以只给一段原文，让它沿着人物刚才没做完的动作续写。决定长写后，再把本书的声音、人物的选择和读者仍在等的事留在独立作品目录里，换会话也能接着写。

直接用自然语言说明想看什么、写到哪里、哪些地方要保留。构思、试写和贴文审改可以纯文本完成。管理书库时可用离线 Python 工具，只有标准库依赖。

[安装与开场](#30-秒安装与开场示例) · [按材料找用法](#按手头材料找用法) · [连载示例](#同一本书怎样接着写) · [命令速查](#cli-命令速查) · [维护指南](DESIGN.md)

---

## 30 秒安装与开场示例

无需 `pip install`，克隆到 Agent 技能目录即可启用（兼容 Antigravity、Gemini、Codex、Claude Code 等支持 Agent Skills 规范的工具；同一环境只保留一个同名版本）：

```bash
# 方式 A：安装到全局技能目录（推荐，所有新开小说项目共用）
git clone https://github.com/ouzx6696-cmyk/fanqie-workbench.git ~/.gemini/config/skills/fanqie-workbench

# 方式 B：安装到单个工作区（项目级挂载）
git clone https://github.com/ouzx6696-cmyk/fanqie-workbench.git .agents/skills/fanqie-workbench
```

装好后，**直接用自然语言对你的 Agent 下达需求**，工作台会按任务最小加载对应方法/流程与 CLI：

```text
1. 零建档试写首章：  “用 fanqie-workbench 帮我起一个蒸汽西幻悬疑脑洞，先写第一章前 2000 字试看。”
2. 正式开书建档：    “在 ../我的新书 初始化项目，先定《风味契约》和近期轻纲，再逐章推进黄金三章。”
3. 试读与选稿定稿：  “按第三章末尾接两种第四章开法先给我看，不要定稿。等我选定 B 再采用并补热态。”
4. 诊断与微创精修：  “检查 ../我的小说 第 1–10 章，先交首要问题与保留项诊断，不要擅改原稿。”
```

---

## 按手头材料找用法

| 我手里有 | 我想得到 | 从哪一页开始 |
|---|---|---|
| 一句话、参考作品、几个备选方向 | 能持续写的点子、书名简介，或拆出可借鉴的故事机制 | [立意与卖点](references/methods/premise.md) |
| 已选题材、人物或一段满意的原稿 | 这本书独有的观察习惯、对白分寸和视角 | [单书风味](references/methods/flavor.md) |
| 一个结局、一卷构想或一场卡住的戏 | 反推卷幕、排到某章，或只解开当前冲突 | [故事结构](references/methods/structure.md) · [场景选法](references/methods/scene.md) |
| 首屏构想或贴来的半章 | 直接读到新写的文字，无需建库 | [正文写法](references/methods/prose.md) · 首章加读[开篇](references/methods/opening.md) |
| 确定要写的新书 | 保留已选方向，建档并推进到约定位置 | [立项与三章交接](references/flows/start.md) |
| 已采用正文 | 续章、比较开法、核对旧承诺或收幕 | [连载](references/flows/serial.md) |
| 不满意的稿子或追读变化 | 找问题和保留项，按授权修稿、合章或复盘 | [诊断方法](references/methods/surgery.md) · [修订流程](references/flows/revision.md) |
| 多个候选、多人改稿或中断的会话 | 核实哪版生效、还缺哪一步 | [协作与恢复](references/flows/collaboration.md) |
| 旧稿、已有书库或完稿 | 接管、统计或导出，三项可单独做 | [作品管理](references/flows/library.md) |

## 同一本书怎样接着写

以“渡船人能从失物上听到主人最后一句实话”为例。以下各步都可以单独提出，只做到作者指定的位置。

1. **先试一场。** 渡船人坚持当面找零，偏偏今天他得追着一个绝不能相认的人退钱。只要这一段，就写到两人碰面，不建库。
2. **选定后开书。** 作者喜欢他记得每笔渡资的习惯。把他先看钱币磨损、再看客人手势的目光写进风味契约。初次相认的证据放进章纲，更晚才揭开的身份留在总盘。六份模板怎样分工见[正式立项](references/flows/start.md#正式立项)。
3. **用成稿接续。** 前三章逐章采用后，从实际写成的段落里选出这个人松弛、受压和做决定时的声音。假如第三章末乘客没拿找零就下了船，账里就记钱还在渡船人手上。后面只把当章需要的事实交给主笔。
4. **给第四章两种开法。** A 从渡船人追人写起，B 从乘客回来讨钱写起。两版沿用同一笔旧账。若作者只想比较，交稿就停。选定并获准采用完整 B 版后，只把 B 里发生的事记入账。
5. **隔天回来。** 若正文已经写入、账还没补，先核正式稿，再补记那笔钱。收幕时连读前后结果，核清读者还在等什么。授权继续才推进下一幕。

## 工具能帮到哪里

- **写前**用 `status` 查书况，`pack` 取本章材料。正式续写缺章纲时，建议先补纲。只做试读可明示临时假设。回写早章仍须核对没有标明时间的线索。
- **审稿**用 `check` 定位疑点。机械硬伤和轨一卫生问题影响采用，轨二生命力与风味默认提示。具体处方和五篇异题材对照见[审改方法](references/methods/surgery.md)，主笔不读对照样章。
- **采用**用 `adopt` 检查候选、保护已发范围并读回核验。作者选稿、书况核实和采用后记账仍由人或受托的 Agent 完成。预演通过不代表这些步骤已完成。

---

## CLI 命令速查

统一命令格式：`python3 -B <技能目录>/scripts/workbench.py -C <作品目录> <子命令>`  
（Windows 可用 `py -3 -B` 或 `uv run python -B`；作品目录必须置于技能目录之外；全命令支持 `--json`）

### 日常高频操作
```bash
# 1. 按任务查询当前阶段、缺口、必读/禁读清单与停止点（不授予写入权）
python3 -B scripts/workbench.py -C ../我的小说 status --target C004 --intent draft --json

# 2. 只预览时直接读 JSON。获准保存时可加 --out 草稿/pack_C004.md，先确认路径未占用
python3 -B scripts/workbench.py -C ../我的小说 pack C004 --intent draft --json

# 3. 选定完整候选后检查。示例使用 B 版，按实际路径替换
python3 -B scripts/workbench.py -C ../我的小说 check C004 --dir 草稿/B --hygiene --strict --json

# 4. 预演不写正文。若要求严拦硬穿帮，检查、预演与正式采用都加 --strict-flavor
python3 -B scripts/workbench.py -C ../我的小说 adopt C004 --from 草稿/B/C004.md --dry-run --json

# 5. 仅在作者明确授权且书况已核齐时单独执行。确认 adopted=true 后依据正文记账
# python3 -B scripts/workbench.py -C ../我的小说 adopt C004 --from 草稿/B/C004.md --receipt 草稿/证据/C004.adopt.json --json
```

### 立项、体检、接管与导出
```bash
# 新书立项预演，获准建档后去掉 --dry-run。锁样后用 init --stage serial 补状态账
python3 -B scripts/workbench.py -C ../我的新书 init --stage seed --dry-run

# 幕末体检（审改需查看全章 rhythm 指标时去掉 --brief）
python3 -B scripts/workbench.py -C ../我的小说 check C001-C008 --brief --seams --hygiene --strict --json

# 字量统计、里程碑与声线观测卡
python3 -B scripts/workbench.py -C ../我的小说 stats --per-chapter --published C008 --daily 6000

# 旧书无损切分（原件只读；先 --dry-run 预演，核对卷首与重缺号）
# 预演时 -C 指向技能外已存在的目录，可以是空目录。正式接管且缺骨架时才建库
# python3 -B scripts/workbench.py -C ../我的旧书 init --stage serial
python3 -B scripts/workbench.py -C ../我的旧书 split "/原件目录/原始生肉.txt" --dry-run --json

# 先预演。确认范围和附篇后再单独执行正式导出
python3 -B scripts/workbench.py -C ../我的小说 export C001-C100 --out 导出/全本成稿.txt --dry-run --json
# python3 -B scripts/workbench.py -C ../我的小说 export C001-C100 --out 导出/全本成稿.txt --json
```

退出码：`0` 成功（可能含非阻断提示或待办）｜`1` 数据问题或启用门槛未通过｜`2` 参数、路径、编码、已发锁或覆写冲突等执行错误。

---

## 仓库结构

```text
fanqie-workbench/
├── SKILL.md                  # Agent 入口总控：交付边界、任务路由短表、授权/事实/表达三守则
├── DESIGN.md                 # 维护者架构说明：执行链路、经验迁移表、兼容契约与评测方法
├── README.md                 # GitHub 项目主页与使用指引（即本文件）
├── LICENSE                   # MITNC-1.0 源代码可用协议
├── NOTICE.md                 # 内容与引用来源说明
├── agents/openai.yaml        # 跨宿主技能元数据
├── assets/
│   ├── icon.svg              # 技能图标
│   └── templates/            # 6 份落盘骨架模板（book.yaml / flavor / bible / cast / outline / state）
├── references/               # 按动作组织的流程册、方法册与异题材样章
│   ├── flows/                # 5 册流程：start / serial / revision / library / collaboration
│   ├── methods/              # 7 册方法：premise / flavor / structure / scene / prose / opening / surgery
│   └── examples/             # 5 篇异题材样章（仅审改态按需抽 1 篇异题材，只借方法）
├── scripts/
│   ├── workbench.py          # 可选离线工具。pack 对正文只读，指定 --out 会写草稿包
│   ├── sync_entry.py         # 由 routes.py 同步并校验 SKILL.md 任务短表
│   └── _wb/                  # 无环轻引擎（routes / bookstate / history / rules / fs / common / flavor / audit / outline / metrics / pack / adopt / split / project / engine）
└── tests/                    # 9 份自动化测试套件（含 test_history / test_workflow 与静态 DAG 门禁）
```

- 日常供 Agent 遵循的入口规约见 [SKILL.md](SKILL.md)。
- 各层职责、经验迁移表与兼容性约定见 [DESIGN.md](DESIGN.md)。

---

## 测试与许可

运行入口路由一致性检查与全量单元测试（纯 Python 标准库，无任何外部依赖）：

```bash
python3 -B scripts/sync_entry.py --check
python3 -B -W error::SyntaxWarning -m unittest discover -s tests -v
```

本项目自 2026-12-20 起按 [MIT + NO CLAUDE License（MITNC-1.0）](LICENSE) 提供。该许可证属于 **source-available（源代码可用）** 许可证，而非 OSI 认可的开源许可证；此前已发布的版本仍按其发布时随附的许可证提供。相关内容与引用来源见 [NOTICE.md](NOTICE.md)。
