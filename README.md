# 番茄工作台（Fanqie Workbench）

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE.txt)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B%20stdlib%20only-3776AB.svg)](scripts/workbench.py)
[![Skill v5.0](https://img.shields.io/badge/Skill-v5.0.0-orange.svg)](SKILL.md)

**把你的 AI Agent 变成一套能扛住百万字连载的中文长篇网文工作台。**

用 AI 写网文，最让人头疼的就两件事：
1. **AI 味越来越重**：写几章就开始满屏「瞳孔微缩、指节发白、倒吸冷气、不是……而是……」，段落越写越厚像工作报告，越让它精修反而越干瘪。
2. **写久了就失忆吃书**：到三五十章人物性格漂移、账目和伤势对不上、伏笔忘收，最后连大纲和正文谁对谁错都分不清。

**番茄工作台就是专门治这两件事的。** 它以番茄小说「凌晨两点手机划屏」的快爽完读率为主战场，同时兼容稳推、慢燃、叠档、女频、规则怪谈与黑色幽默——让你从脑洞起书、黄金三章、旧书接管到几十万字日常连载和完本导出，都能跑在一条稳得住、写得活的轨道上。

---

## 你能拿它做什么

不管你是网文作者、工作室，还是需要调用写作技能的 AI Agent，以下场景都可以直接上手：

- **0 → 1 起新书**：聊脑洞、定核心情绪卖点、写书名与三拍简介、搭活设定与人物关系圈、写黄金三章试水。轻任务零建档，试着顺手再一键转连载。
- **百万字日常连载**：每写一章自动打包「只够写这一章」的精准上下文，按幕推进、幕末结算、卷末重构。写到第 300 章，时间、伤势、资产、物件刻痕和谁知道什么依然严丝合缝。
- **旧书 / 生肉 TXT 无损接管**：丢进来几十万字旧稿，原件只读不改，自动识别编码无损切章、抽原书气口当基线续写——绝不把原本轻快糙爽的文风硬改成工笔八股。
- **去 AI 腔精修 & 掉追读诊毒**：先用确定性机检抓套话、坍缩名、百字砖块、口语脱水与半文言硬化，再按诊断码定点动刀；针对 C001、签约期、首秀期、长线期五大掉追读节点直接给处方。
- **拆书换血 & 完本导出**：反推爆款的情绪商品、主驱动与幕型波形，换壳重组新书；完本时一键校验缺章与施工残留，流式导出纯净 TXT。

---

## 凭什么好用

- **写得像活人，不背「禁词表」也能去 AI 腔**
  把「构盘、写稿、审改」彻底隔离成三个互斥状态。写稿时 Agent 只读约 1,500 字的纯正向写作心法（怎么把对话、节奏、生活毛边和反转写活），绝不混入审改清单和历史旧账——思路不拧巴，文字自然有野气；单章不卡死字数，戏收在钩子上就停。
- **机检兜底 + 一轮止损，彻底告别「越改越僵」**
  写完直接跑 `check --hygiene`，12 个标准诊断码直连审改手术表，亮哪修哪。硬规则规定**每章最多修一轮**、**原书/样段基线优先**，只切真病、不压干口语，再也不会陷入「AI 自己反复改十遍把笑点全删光」的死循环。
- **长程连载不失忆，还能提前抓文风漂移**
  写前自动按 5 层顺序装包（创作基因与原生样段 → 本幕热态与不可逆总账 → 本幕正文 → 本场召唤人物/规则/伏笔 → 本章轻纲），空模板自动剔除、缺章纲和悬空引用立刻预警；整幕机检自带**跨章漂移雷达**，段长刚变厚、口语刚发干就能提前拉回来。
- **自带 4 篇实测「黄金带」活体样本**
  内置悬疑博弈、荒诞喜剧、史诗燃点、历史权谋 4 篇完整样例，全部通过零套话、零砖块、高口语活度机检，既做审改态跨题材呼吸对照，也是工具箱防误杀的活体基准。
- **极轻、极安全、零依赖**
  配套 CLI 纯 Python 3.10+ 标准库编写，不装第三方包、不联网、对已有正文和原始生肉绝对只读；四条铁底线（原件只读、正文纯净、改前留版、已发章绝不合拆改号）全仓 13 项自动化契约与回归测试护航。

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
| **旧书接管** | `init --stage serial` → `split <原件.txt> --dry-run` → `split` → 写 `published_chapter` → 抽读反推四卡并锁 `L0` → 排下幕章纲 |
| **日常连载** | `pack Cxxx --out 草稿/pack_Cxxx.md` → 写手态存 `正文/Cxxx.md` → `check Cxxx --hygiene` → 核一遍事实 → 无码放行 / 亮码进审改态只修一轮 |
| **幕末 / 卷末 / 完本** | 幕末 `check <本幕> --brief --seams --hygiene` → 刷状态账 → 排下一幕章纲；60–90 章归档压缩快照；卷末只信正文重构设定与 `L0`；完本 `export` |

---

## 常用 CLI 命令

> 工具箱为可选项，由 Agent 自动调用，也可手工运行。Windows 可用 `uv run python` 或 `py -3` 替代 `python3`；全命令支持 `--json`。

```bash
# 新书渐进初始化（黄金三章锁样后改 --stage serial）
python3 scripts/workbench.py -C 我的小说 init --stage seed

# 旧书无损切分（先 init --stage serial，再预演和切分，原件只读不动）
python3 scripts/workbench.py -C 我的旧书 init --stage serial
python3 scripts/workbench.py -C 我的旧书 split 原始生肉.txt --dry-run
python3 scripts/workbench.py -C 我的旧书 split 原始生肉.txt

# 写前 5 层上下文装包（无损落入 草稿/，防终端截断）
python3 scripts/workbench.py -C 我的小说 pack C037 --out 草稿/pack_C037.md

# 单章 / 整幕双轨机检（硬红线 + 生命力雷达 + 跨章漂移 + 接缝预览）
python3 scripts/workbench.py -C 我的小说 check C037 --hygiene
python3 scripts/workbench.py -C 我的小说 check C001-C020 --brief --seams --hygiene

# 章节字数统计与存稿天数推演
python3 scripts/workbench.py -C 我的小说 stats --per-chapter --published C020 --daily 6000

# 完本纯净 TXT 导出
python3 scripts/workbench.py -C 我的小说 export C001-C100 --out 导出/全本成稿.txt
```

---

## 仓库结构与架构文档

```text
fanqie-workbench/
├── SKILL.md                # Skill 入口总控：三态隔离、生命周期 Runbook 与四条底线
├── DESIGN.md               # 维护者架构设计说明（不参与运行时加载）
├── agents/openai.yaml      # 跨宿主元数据
├── assets/templates/       # 5 份零噪音作品骨架模板（book.yaml / bible / cast / outline / state）
├── references/
│   ├── craft.md            # 写手态必读：正向生命力四引擎 + 四条叙事真实律
│   ├── serial.md           # 构盘态必读：情绪立项、活设定、三级架构、三层记忆、旧书与拆书
│   ├── edit.md             # 审改态必读：12 个诊断码定点手术 + 分级精修 + 五节点快诊
│   └── examples/           # 4 篇跨题材黄金样本（审改态呼吸对照 + 机检防误杀基准）
├── scripts/
│   ├── workbench.py        # 纯标准库只读 CLI（init / pack / stats / check / split / export）
│   └── _wb/                # rules(SSOT) / common / context / inspect / io_ops
└── tests/                  # 13 项架构契约与 CLI 回归测试
```

- 架构设计与模块契约详见 [DESIGN.md](DESIGN.md)
- 本地运行全量测试：

```bash
python3 -B -W error::SyntaxWarning -m unittest discover -s tests -v
```

本项目基于 [MIT License](LICENSE.txt) 开源。
