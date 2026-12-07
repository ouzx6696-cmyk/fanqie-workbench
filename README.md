# 番茄工作台（Fanqie Workbench）

面向前沿 AI Agent 的中文长篇网文创作、审改与工程工作台技能。以番茄小说快爽与完读率契约为主战场，兼容稳推、慢燃、叠档、女频、规则怪谈与黑色幽默脑洞。

> **设计哲学**：用结构化设定与三层记忆解决长篇吃书，用高自由度作家内核唤醒活人直觉，用极简项目管理与 4 命令脚本托底物理边界——把复杂思考留给大模型，把确定性机械活交给小脚本。
>
> 完整的项目创作思路、三层记忆原理与 `v1 → v2` 开发演进逻辑，见 [DESIGN.md](DESIGN.md)。

---

## 三结构与核心闭环总览

| 结构 | 职责定位 | 文档入口 |
|---|---|---|
| **结构一 · 设定层搭建**<br>`references/setting/` | 对话孵化灵感 → 适配番茄的好卷纲（首卷7–10万/后卷10–25万）/ 幕纲（4–14章）/ 带「本场召唤清单」的轻章纲 → AI 友好持久化设定集 + **按幕更新**的动态状态 + **卷末以正文为真源的全量重构** | [设定层方法论](references/setting/methodology.md) · [设定与动态状态](references/setting/lore-and-state.md) |
| **结构二 · 作家写作内核**<br>`references/writer/` | 设定层协同契约（写前四件套装包 + 设定入肉四律）、活人创作四把钥匙、现场写戏与知情边界、35 类番茄题材、9 大类叙事技法、事后审改诊所与 9 篇王牌多声线品味样稿 | [作家内核](references/writer/core.md) · [现场写戏与视角](references/writer/scene-craft.md) · [题材契约](references/writer/genres.md) · [叙事技法](references/writer/techniques.md) · [审改诊所](references/writer/clinic.md) · [品味导读](references/writer/examples/guide.md) |
| **结构三 · 项目管理**<br>`references/project/` | 渐进目录与三层隔离、五大场景作战流（含幕末状态结算与卷末全量重构触发流）、番茄 2万签约/8万验证/10万首秀红线、5 个正交模板与 4 命令确定性脚本 | [项目管理与作战流](references/project/workflow.md) · [平台生态红线](references/project/platform.md) |

---

## 核心特性

1. **三层记忆模型（对齐现代 Agent 上下文特性）**：
   - **短程（幕内）**：写同一幕时直接**全量实读本幕已落稿正文**（跨幕首章含上幕终章），声线与微细节 100% 在线，幕内不必每章手搓大账；
   - **中程（跨幕）**：推荐**每写完一幕**集中结算一次 `记忆/状态账.md`；
   - **长程（跨卷）**：按章纲「本场召唤清单」精准切片读取 `设定/`，推荐**每写完一卷**以已落稿正文为唯一真源全量重构持久化设定集与动态状态。
2. **9 篇多声线王牌品味库**：覆盖都市手艺、系统喜剧、玄幻强对抗、女频重生宅斗、规则微恐、黑幽默脑洞六大主力赛道，辅以稳推悬疑、慢燃关系、第一人称三篇对照样稿；全库通过自动化零 AI 腔、零姓名坍缩与机械检查。
3. **极简确定性 4 命令脚本（[scripts/workbench.py](scripts/workbench.py)）**：Python 3.10+ 纯标准库、对已有正文与原始生肉只读——`stats`（双口径计字与存稿推演）、`check`（纯机械硬伤 + `--seams` 接缝直连预览）、`export`（纯净 TXT 合稿）与 `split`（生肉 TXT 无损切分）。

---

## 仓库结构

```text
fanqie-workbench/
├── SKILL.md                    # Agent Skills 标准路由入口（v2.0.0）
├── DESIGN.md                   # 项目创作思路、架构原理与 v1→v2 开发演进文档
├── agents/openai.yaml          # OpenAI / Codex 宿主元数据
├── assets/
│   ├── icon.svg                # 技能图标
│   └── templates/              # 5 个正交长篇模板（book.yaml / outline / bible / cast / state）
├── references/
│   ├── setting/                # 结构一：设定层方法论、AI友好设定集与卷末重构协议
│   ├── writer/                 # 结构二：作家内核、写戏与视角、35类题材、技法、诊所与9篇样稿
│   └── project/                # 结构三：五大场景作战流、番茄平台红线
├── scripts/workbench.py        # 纯标准库只读 CLI（stats / check / export / split）
└── tests/                      # 精简自动化回归与卫生校验套件
```

---

## 挂载与使用方式

1. **在 Antigravity 中挂载**（任选其一）：
   - **项目级**：放入工作区 `.agents/skills/fanqie-workbench/`；
   - **全局级**：放入 `~/.gemini/config/skills/fanqie-workbench/`；
   - **声明式配置**：在 `.agents/skills.json` 或 `~/.gemini/config/skills.json` 的 `entries` 中登记父目录路径。
2. **在其他 Agent Skills 宿主中使用**：注册至支持 `agentskills.io` 标准的环境（Codex / Claude Code / Cursor），Agent 通过 [SKILL.md](SKILL.md) 按需加载三结构，OpenAI / Codex 宿主自动读取 [openai.yaml](agents/openai.yaml)。
3. **配合真实小说目录**：轻任务直接对话开写、不建工程目录；已有长篇沿用作者原目录与命名。

---

## 对正文与原件只读 CLI 脚手架速查（Python 3.10+ 纯标准库）

> Windows 若默认 `python` 指向商店别名，可改用 `py -3` 或 `uv run python`。所有命令自动读取 `book.yaml`（`--no-config` 禁用），`--dir` 兼容 `--chapters-dir`；`stats` / `check` / `split` 支持 `--json`。

```bash
# 1. 双口径计字、缺章检测、逐章明细与存稿天数推演
python3 scripts/workbench.py -C 我的小说 stats --per-chapter --published C020 --daily 6000

# 2. 纯机械硬伤快检（空稿/施工乱码/裸Markdown/未闭合引号括号）+ --seams 去章题接缝直连预览
python3 scripts/workbench.py -C 我的小说 check C001-C020 --brief --seams

# 3. 无损合并纯净 TXT 成稿（支持中文/阿拉伯章号、裸 H1 标题、--preview 仅输出、--overwrite 仅限 导出/）
python3 scripts/workbench.py -C 我的小说 export --number-format arabic --out 导出/成稿.txt

# 4. 单文件生肉 TXT（UTF-8 / GB18030）无损切分（先 --dry-run 预演编码、卷标与缺重号；--overwrite 仅限 草稿/）
python3 scripts/workbench.py -C 我的小说 split 原始生肉.txt --out 正文 --dry-run
```

---

## 质量校验

```bash
python3 -B -W error::SyntaxWarning -m unittest discover -s tests -v
```
