---
name: fanqie-workbench
description: >-
  番茄小说中文长篇网文创作、审改与百万字长篇工程工作台技能，以番茄快爽与完读率契约为主战场，兼容稳推、慢燃、叠档、女频、规则怪谈与黑色幽默。
  凡涉及网文脑洞起书、起书名简介、黄金三章、连载续写、整卷按幕推进、旧书与生肉TXT接管、去AI腔精修、诊毒点、未发存稿合章、完本导出或拆书换血，即使未明言调用技能也应启用。
  不用于非虚构公文、技术文档、学术写作或单纯提取外部作者量化文风指纹。
license: MIT
compatibility: "Optional read-only-on-prose CLI toolkit (scripts/workbench.py) requires Python 3.10+ (stdlib only); no network required."
metadata:
  author: 番茄工作台
  version: "4.1.0"
---

# 番茄工作台（v4.1）

## 意图路由协议（先判场景，按最小集加载）

| 用户意图 | 必读文档（见下方三支柱） | 确定性工具 | 交付与门禁 |
|---|---|---|---|
| **1. 轻任务**（脑洞/书名简介/人设/润色/试写） | 写作内核（脑洞/起名加架构蓝图，诊毒加审改诊所） | 不运行，**零建档** | 正文与分析分离直出 |
| **2. 新书立项与黄金三章** | 架构蓝图 + 写作内核 + 微型体感库（按赛道选 1 片，写前禁读长样稿） | `ref genre`/`anchor`；`init --stage seed`；锁样后 `init --stage serial` | 三章过 `check --brief --seams`，定稿锁 `L0` 原生样段 |
| **3. 日常连载续写（幕内）** | 写作内核（幕末连环高潮/重场/多视角加现场写戏） | `pack Cxxx --out 草稿/pack_Cxxx.md`（按行号索引 `read_file` 无损读取） | 一次顺写落稿入 `正文/` 过机检，禁同档轻模循环自改 |
| **4. 幕末结算与卷末重构** | 长篇记忆 | `check <章区> --brief --seams --hygiene` | 幕末刷 `状态账.md` 原子锚点；卷末先备份再**以正文重构** |
| **5. 旧书与生肉 TXT 接管** | 项目作战流 + 长篇记忆 | `split <原件.txt> --dry-run` 切分 + `init --stage serial` | 原件不动；先建硬事实四卡、守原书气口再向后配平 |
| **6. 事后审改、合章与导出** | 审改诊所 + 平台红线（合章/改设加项目作战流） | `check --brief --seams --hygiene` / `export` | 先留前版再按高阶分流手术重写；严守已发禁改号 |
| **7. 拆书提炼与跨题材换血** | 项目作战流（场景五）+ 品味导读 | `ref tech` / `ref example` 查机制落点 | 绑定章号原句，剥壳换血记入 `参考/借用.md` |

## 四条全局硬底线（SSOT）

1. **原始输入零修改**：生肉 TXT 与外部参考稿只读不动。
2. **正文与分析分离**：交稿时纯正文与说明、自检严格隔离，写作术语不入正文。
3. **先留前版、实读重写**：正文大改备份至 `草稿/` 或 `正文/旧版/`，卷末重构先备份旧档至 `记忆/归档/`，禁正则盲替。
4. **已发章节不可逆**：已发布章节严禁合章、拆章或改号；未发存稿合章须核对中缝与状态账。

## 三支柱与工具箱

- **一、架构层**：[架构蓝图](references/architecture/blueprint.md)｜[长篇记忆](references/architecture/memory.md)
- **二、写作内核**：[写作内核](references/craft/voice.md)｜[微型体感库](references/craft/anchors.md)｜[现场写戏](references/craft/scenes.md)｜[题材契约](references/craft/genres.md)｜[叙事技法](references/craft/techniques.md)｜[审改诊所](references/craft/clinic.md)｜[品味导读](references/craft/examples/guide.md)
  - 拆书参考样稿（仅作拆书/事后对照，写前禁加载）：[都市手艺](references/craft/examples/urban-craft.md)、[系统喜剧](references/craft/examples/system-humor.md)、[玄幻强对抗](references/craft/examples/xuanhuan-blade.md)、[女频快爽](references/craft/examples/female-revenge.md)、[规则微恐](references/craft/examples/weird-rules.md)、[黑幽默脑洞](references/craft/examples/dark-comedy.md)、[稳推悬疑](references/craft/examples/steady-mystery.md)、[慢燃关系](references/craft/examples/slow-burn.md)、[第一人称](references/craft/examples/first-person.md)
- **三、项目管理**：[项目作战流](references/project/playbook.md)｜[平台红线](references/project/platform.md)｜[scripts/workbench.py](scripts/workbench.py)（对已有正文与原始生肉只读，不读源码直调：`init` / `pack` / `ref` / `stats` / `check` / `export` / `split`）
