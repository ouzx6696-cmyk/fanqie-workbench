# 番茄工作台（Fanqie Workbench）

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE.txt)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B%20stdlib%20only-3776AB.svg)](scripts/workbench.py)
[![Skill v5.4](https://img.shields.io/badge/Skill-v5.4.0-orange.svg)](SKILL.md)

**把你的 AI Agent 变成一套能扛住百万字连载的中文长篇网文工作台。**

用 AI 写网文，最让人头疼的就两件事：
1. **AI 味越来越重**：写几章就开始满屏「瞳孔微缩、指节发白、仿佛在这一刻、命运的齿轮」，段落越写越厚像工作报告，越让它精修反而越干瘪。
2. **写久了就失忆吃书**：到三五十章人物性格漂移、账目和伤势对不上、伏笔忘收，最后连大纲和正文谁对谁错都分不清。

**番茄工作台就是专门治这两件事的。** 它以番茄小说「凌晨两点手机划屏」的快爽完读率为主战场，同时兼容稳推、慢燃、叠档、女频、古言修仙、规则怪谈与黑色幽默——让你从脑洞起书、黄金三章、旧书接管到几十万字日常连载和完本导出，都能跑在一条稳得住、写得活的轨道上。

---

## 你能拿它做什么

不管你是网文作者、工作室，还是需要调用写作技能的 AI Agent，以下场景都可以直接上手：

- **0 → 1 起新书**：聊脑洞、定核心情绪商品与金手指成长曲线、写书名与三拍简介、搭活设定与人物弧、写黄金三章试水。轻任务零建档，试着顺手再一键转连载。
- **百万字日常连载**：每写一章自动打包「只够写这一章」的 5 层精准上下文（支持 `--budget-tokens` 渐进降级），按幕推进、幕末结算、卷末重构。写到第 300 章，时间、伤势、资产、物件刻痕和谁知道什么依然严丝合缝。
- **旧书 / 生肉 TXT 无损接管**：丢进来几百万字旧稿，原件只读不改，两遍序号连续性切章（17 本完本畅销书 20,371 章实测 **100% 召回、0 误切**，容忍严格连续序号下的 4 类作者手误），自动处理卷内重编号、序言/楔子/番外无损落盘与重号策略，抽原书气口当基线续写。
- **20,371 章实证重标定去 AI 腔精修 & 掉追读复盘**：经 17 本完本畅销书（3,793 万纯汉字、覆盖 8 大赛道）全量实证重标定的双轨机检（轨 1 总报警 6.93%、轨 2 7.55%、20 条 AI 腔调词误报 0.49%），15 个标准诊断码（含跨章套话复读、破折号温度计与单星号斜体泄漏拦截）直连「微创四刀」审改手术表；配五节点快诊与读完率数据复盘回路。
- **拆书换血 & 完本导出**：反推爆款的情绪商品、主驱动与幕型波形，换壳重组新书；完本时一键校验缺章、空稿与施工残留，流式导出纯净 TXT（可选 `--include-extras` 带上楔子与番外）。

---

## 凭什么好用

- **写得像活人，自带微观戏剧引擎**
  把「构盘、写稿、审改」彻底隔离成三个互斥状态（附明确跨态回跳规则）。构盘阶段用「活设定戏剧悖论三问」与「开幕 3 行多方私心矩阵」先埋真冲突；写稿时 Agent 只读约 2,100 字的纯正向写作内核（口体背离反差、潜台词不翻译、双人及群像裸对话提速、受阻拉扯环、脏冲突链、配角试错撞漏洞与反常识细节钩），绝不混入审改清单和历史旧账；单章不卡死字数，戏收在钩子上就停。
- **低误杀双轨机检 + 微创四刀一轮止损，告别「越改越僵」**
  写完跑 `check --hygiene`，一阶/腔调词、加权二阶千字密度与单星号斜体/Markdown 泄漏精准抓模板腔，兼容文字游戏/模拟器的 `【UI交互】` 模态，自动豁免古籍卷次与“神州陆沉”等经典典故；半文言按题材三级分档（都市现代 15 / 高武玄幻历史 40 / 修仙古言古风世情 80）。硬规则钉死**仅轨 1 卫生码强制进审改态且每章只修一轮**，审改按「微创四刀（保真核账 / 拉扯节奏 / 场景肌理 / 潜台词对白）」定点下刀，轨 2 生命力码非阻断仅入幕末漂移复盘，绝不为了凑指标把活人笑点修死。
- **长程连载不失忆，结构自检清零静默失效**
  写前自动按 5 层单调前缀装包（创作基因与原生样段 → 本幕热态与不可逆总账 → 本幕正文 → 本场召唤人物/规则/伏笔 → 本章轻纲），自动拦截标题层级误写、幕合同缺失、空清单与悬空引用；超预算时从幕首逐章渐进降级；整幕机检自带**字数加权跨章漂移雷达**。
- **2026 番茄生态三模式对齐**
  覆盖完本签约（Lv.0/1 15/30 万锁稿）、2026-12 新增半连载签约（满 30 万）与连载签约（Lv.2+ 2 万起）三套商业节奏，明确 3 次推荐评估、7 天验证与读完率复盘路径。
- **极轻、极安全、零依赖**
  配套 CLI 纯 Python 3.10+ 标准库编写，不装第三方包、不联网、不落盘 `__pycache__`、对已有正文和原始生肉绝对只读；全命令及错误路径均输出结构化 JSON，由自动化契约与回归测试全面护航。

---

## 30 秒挂载开用

克隆到你的 Agent 技能目录即可启用（无需 `pip install`）：

```bash
# Antigravity / Gemini 全局技能目录
git clone https://github.com/ouzx6696-cmyk/fanqie-workbench.git ~/.gemini/config/skills/fanqie-workbench

# 或挂载到单个项目（兼容 Codex / Claude Code / 通用 Agent Skills）
git clone https://github.com/ouzx6696-cmyk/fanqie-workbench.git .agents/skills/fanqie-workbench
```

挂载后直接说人话就能触发，例如：
- 「帮我想个末日囤货轻喜剧脑洞，顺便出 3 个番茄风书名和简介」
- 「按这个设定建档，先写黄金三章看看味道」
- 「接管一下这本 `旧书.txt`，先切分检查，摸清文风再续写下一章」
- 「给第 18 章做一次去 AI 腔精修，别把主角的吐槽味修没了」
- 「帮我拆一下这本对标书的节奏和情绪钩子」

---

## 完整工作流一览

| 阶段 | 怎么跑 |
|---|---|
| **轻任务**（脑洞 / 简介 / 试写 / 润色 / 拆书） | 零建档，按任务进对应单一态直接出活 |
| **新书起盘** | `init --stage seed` → 落盘设定/人物/卷纲与首幕章纲 → 写黄金三章过 `check` → 截 2–4 段锁 `L0` → `init --stage serial` 并初填状态账 |
| **旧书接管** | `init --stage serial` → `split <原件.txt> --dry-run` → `split`（按需加 `--on-duplicate` / `--strip-notes`）→ 写 `published_chapter` → 抽读反推四卡并锁 `L0` → 排下幕章纲 |
| **日常连载** | `pack Cxxx --out 草稿/pack_Cxxx.md` → 写手态存 `正文/Cxxx.md` → `check Cxxx --hygiene` → 核一遍事实 → 仅轨 1 亮码进审改态修一轮，轨 2 入幕末复盘 |
| **幕末 / 卷末 / 完本** | 幕末 `check <本幕> --brief --seams --hygiene` → 刷状态账 → 排下一幕章纲；60–90 章归档压缩快照；卷末只信正文重构设定与 `L0`；完本 `export` |

---

## 常用 CLI 命令

> 工具箱为可选项，由 Agent 自动调用，也可手工运行。Windows 可用 `uv run python` 或 `py -3` 替代 `python3`；全命令及错误路径均支持 `--json`。

```bash
# 新书渐进初始化（黄金三章锁样后改 --stage serial）
python3 scripts/workbench.py -C 我的小说 init --stage seed

# 旧书无损切分（先 init --stage serial，再预演和切分，原件只读不动）
python3 scripts/workbench.py -C 我的旧书 init --stage serial
python3 scripts/workbench.py -C 我的旧书 split 原始生肉.txt --dry-run
python3 scripts/workbench.py -C 我的旧书 split 原始生肉.txt --on-duplicate sequential

# 写前 5 层上下文装包（无损落入 草稿/，支持 token 预算渐进降级）
python3 scripts/workbench.py -C 我的小说 pack C037 --out 草稿/pack_C037.md --budget-tokens 24000

# 单章 / 整幕双轨机检（支持 --summary-only / --codes / --limit 控输出体量）
python3 scripts/workbench.py -C 我的小说 check C037 --hygiene
python3 scripts/workbench.py -C 我的小说 check C001-C020 --brief --seams --hygiene
python3 scripts/workbench.py -C 我的小说 check --hygiene --summary-only --json

# 章节字数统计与存稿天数推演
python3 scripts/workbench.py -C 我的小说 stats --per-chapter --published C020 --daily 6000

# 完本纯净 TXT 导出（支持 --dry-run 预览与 --include-extras 带楔子番外）
python3 scripts/workbench.py -C 我的小说 export C001-C100 --out 导出/全本成稿.txt
```

---

## 仓库结构与架构文档

```text
fanqie-workbench/
├── SKILL.md                # Skill 入口总控：三态隔离、跨态回跳、生命周期 Runbook 与四条底线
├── DESIGN.md               # 维护者架构设计说明（不参与运行时加载）
├── agents/openai.yaml      # 跨宿主元数据
├── assets/templates/       # 5 份零噪音作品骨架模板（book.yaml / bible / cast / outline / state）
├── references/
│   ├── craft.md            # 写手态必读：正向生命力四引擎、微观戏剧与潜台词裸对话、四条叙事真实律
│   ├── serial.md           # 构盘态必读：情绪立项、戏剧悖论三问、私心矩阵、锚点契约、三层记忆与2026平台红线
│   ├── edit.md             # 审改态必读：15 个诊断码定点手术、微创四刀、结构级 AI 腔清单与读完率复盘
│   └── examples/           # 4 篇跨题材黄金样本（审改态呼吸对照）
├── scripts/
│   ├── workbench.py        # 纯标准库只读 CLI（init / pack / stats / check / split / export）
│   └── _wb/                # rules(SSOT) / common / context / inspect / io_ops
└── tests/                  # 自动化架构契约、切分与低误报回归测试
```

- 架构设计与模块契约详见 [DESIGN.md](DESIGN.md)
- 本地运行全量测试：

```bash
python3 -B -W error::SyntaxWarning -m unittest discover -s tests -v
```

本项目基于 [MIT License](LICENSE.txt) 开源。
