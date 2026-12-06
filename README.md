# 番茄工作台（Fanqie Workbench）

面向前沿 AI Agent 的中文长篇网文创作、审改与长篇工程工作台技能。以番茄小说快爽与完读率契约为主战场，兼容稳推、慢燃、叠档、女频、规则怪谈与黑色幽默脑洞。

> **设计哲学**：用高自由度原则唤醒顶级活人作家直觉，用中自由度弹性骨架承接长篇结构，用低自由度只读脚手架托底百万字防漂移与平台不可逆红线——指导 Agent，绝不替 Agent 写死文笔。

---

## 双架构与三级自由度总览

| 架构 | 自由度与职责 | 文档入口 |
|---|---|---|
| **架构一 · 作家内核**<br>`references/writer/` | **高自由度（唤醒而非框死）**：日常落笔只读 1 篇超精炼的 [作家内核](references/writer/core.md)，配 9 篇多声线王牌样稿定审美标尺；深度推演、35 类题材契约、带索引叙事技法与事后审改诊所按需取用 | [作家内核](references/writer/core.md) · [故事与人物深潜](references/writer/craft.md) · [题材契约](references/writer/genres.md) · [叙事技法](references/writer/techniques.md) · [审改诊所](references/writer/clinic.md) · [品味导读](references/writer/examples/guide.md) |
| **架构二 · 长篇工作台**<br>`references/workbench/` | **中 / 低自由度（托底而非绑手）**：仅在长篇连载、旧书生肉接管、多幕并发与整卷交付时介入，解决跨会话失忆、数值漂移、大文本切分与平台红线；轻创作任务自动退场 | [场景作战简图](references/workbench/playbooks.md) · [工作台工程底座](references/workbench/system.md) · [平台生态红线](references/workbench/platform.md) |

---

## 核心特性

1. **三层渐进披露，极高信噪比**：入口 [SKILL.md](SKILL.md) 控制在 45 行以内，日常续写与轻创作仅加载 <2,400 字符的 [作家内核](references/writer/core.md)；所有超过百行的长参考顶部均配精确行号索引，支持按板块切片直读。
2. **9 篇高天花板多声线品味库**：涵盖都市手艺、系统喜剧、玄幻强对抗、女频高张力重生宅斗、规则怪谈微恐、黑幽默脑洞六大主力赛道，辅以稳推悬疑、慢燃关系、第一人称三篇对照样稿；全库通过自动化零一/二阶 AI 腔、零姓名坍缩与 `qa` 零提示校验。
3. **正交五模板 + 单一真源**：[book.yaml](assets/templates/book.yaml)、[bible.md](assets/templates/bible.md)、[cast.md](assets/templates/cast.md)、[plan.md](assets/templates/plan.md)、[state.md](assets/templates/state.md) 各守其责、均为可选起点，不强迁作者既有目录。
4. **纯标准库 6 命令只读脚手架（[scripts/workbench.py](scripts/workbench.py)）**：绝不修改已有正文、不做 AI 词表硬打分；专司双口径计字与呼吸画像（`stats`）、机械硬伤与接缝抽取（`qa`）、跨文件追踪与面板回退预警（`trace`）、溢出章号审计（`audit-refs`）、纯净成稿合并（`export`）与生肉 TXT 无损切分（`split`）。

---

## 仓库结构

```text
fanqie-workbench/
├── SKILL.md                    # Agent Skills 标准路由入口
├── agents/openai.yaml          # OpenAI / Codex 宿主元数据
├── assets/
│   ├── icon.svg                # 技能图标
│   └── templates/              # 5 个职责正交的可选长篇档案模板
├── references/
│   ├── writer/                 # 架构一：作家内核、深潜、35 类题材、技法、诊所与 9 篇样稿
│   └── workbench/              # 架构二：五大场景简图、工程底座与番茄平台红线
├── scripts/workbench.py        # Python 3.10+ 纯标准库只读 CLI（6 子命令）
└── tests/                      # 42 项自动化回归与卫生校验（文档/样稿/CLI）
```

---

## 挂载与使用方式

1. **在 Antigravity 中挂载**（任选其一）：
   - **项目级**：放入工作区 `.agents/skills/fanqie-workbench/`；
   - **全局级**：放入 `~/.gemini/config/skills/fanqie-workbench/`；
   - **声明式配置**：在 `.agents/skills.json` 或 `~/.gemini/config/skills.json` 的 `entries` 中登记父目录路径。
2. **在其他 Agent Skills 宿主中使用**：注册至支持 `agentskills.io` 标准的环境（Codex / Claude Code / Cursor），Agent 通过 [SKILL.md](SKILL.md) 按需加载双架构，OpenAI / Codex 宿主自动读取 [openai.yaml](agents/openai.yaml)。
3. **配合真实小说目录**：轻任务（脑洞、书名简介、单段润色、短篇试写）直接对话开写、不建工程目录；已有长篇沿用作者原目录与命名，绝不为工具强迁结构。

---

## 只读 CLI 脚手架速查（Python 3.10+ 纯标准库）

> Windows 若默认 `python` 指向商店别名，可改用 `py -3` 或 `uv run python`。所有命令自动读取 `book.yaml`（`--no-config` 禁用），命令行参数优先，`--dir` 兼容 `--chapters-dir`；`stats` / `qa` / `trace` / `audit-refs` / `split` 均支持 `--json`。

```bash
# 1. 双口径计字、逐章明细、存稿推演，以及结构呼吸画像（含 >=60 字长段、对白独立成段）/ 阶段偏移对比
python3 scripts/workbench.py -C 我的小说 stats --per-chapter --published C020 --daily 6000
python3 scripts/workbench.py -C 我的小说 stats C051-C060 --compare C021-C050

# 2. 机械硬伤、排版泄漏、第四面墙复核 + --seams 去章题接缝直连预览
python3 scripts/workbench.py -C 我的小说 qa C001-C020 --brief --seams

# 3. 跨文件关键词追踪，或 --panels 抽取全部【…】面板，按目录预警疑似数值回退并提示超长面板（自动跳过旧版/）
python3 scripts/workbench.py -C 我的小说 trace 钥匙 C050-C100 --keyword 青霜剑
python3 scripts/workbench.py -C 我的小说 trace --panels C050-C100

# 4. 溢出旧章号审计与 book.yaml 键名校验（自动跳过外部拆书笔记 参考/借用*；完本加 --mode complete）
python3 scripts/workbench.py -C 我的小说 audit-refs --mode complete --summary

# 5. 无损合并纯净 TXT 成稿（支持中文/阿拉伯章号、裸 H1 标题、--preview 仅输出、--overwrite 仅限 导出/ 与 --allow-outside）
python3 scripts/workbench.py -C 我的小说 export --number-format arabic --out 导出/成稿.txt

# 6. 单文件生肉 TXT 无损只读切分（兼容无空格章题，原件零修改；先 --dry-run 预演编码、卷标与缺重号）
python3 scripts/workbench.py -C 我的小说 split 原始生肉.txt --out 正文 --dry-run
```

---

## 质量校验

```bash
python3 -B -W error::SyntaxWarning -m unittest discover -s tests -v
```
