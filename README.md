# 番茄工作台（Fanqie Workbench）

面向前沿 AI Agent 的中文长篇网文创作、审改与长篇工程工作台技能，以番茄小说为主战场（快爽主力与完读率契约），兼容稳推、慢燃、叠档、女频、规则怪谈与黑色幽默脑洞。

**核心哲学：用高自由度原则唤醒 AI 的顶级作家直觉，用中自由度弹性骨架承接长篇结构，用低自由度只读脚手架托底百万字防漂移与平台红线。**

---

## 双架构与三级自由度总览

| 架构 | 自由度与职责 | 入口 |
|---|---|---|
| **一、作家内核**<br>`references/writer/` | **高自由度（唤醒而非框死）**：1 篇精炼的 [作家内核](references/writer/core.md) 作为日常落笔唯一必读，配合 9 篇王牌多声线品味样稿直接拉高生成上限；深度推演、35 类题材契约、带索引叙事技法与事后审改诊所按需查阅 | [作家内核](references/writer/core.md) · [故事与人物深潜](references/writer/craft.md) · [题材契约](references/writer/genres.md) · [叙事技法](references/writer/techniques.md) · [审改诊所](references/writer/clinic.md) · [品味导读](references/writer/examples/guide.md) |
| **二、长篇工作台**<br>`references/workbench/` | **中/低自由度（托底而非绑手）**：只在长篇连载、旧书生肉接管、整卷交付时介入，解决上下文稀释、跨会话记忆、大文本无损切分与平台不可逆红线；轻任务自动退场隐身 | [场景作战简图](references/workbench/playbooks.md) · [工作台工程底座](references/workbench/system.md) · [平台生态红线](references/workbench/platform.md) |

---

## 核心特性

1. **三层渐进披露，极速取用**：日常续写与轻创作只需加载 ~2,400 字符的 [作家内核](references/writer/core.md)；不足百行的薄参考可直接通读，超过百行的长参考顶部均配精确行号索引支持按板块切片读取。
2. **高天花板多声线品味库（9 篇）**：覆盖都市手艺、系统轻喜剧、玄幻强对抗、女频高张力重生宅斗、规则怪谈微恐、黑色幽默脑洞六大主力赛道，以及稳推悬疑、慢燃关系、第一人称三篇对照样稿，全库通过零一/二阶 AI 腔与零姓名坍缩自动化检验。
3. **极简锋利 6 命令只读脚手架（`scripts/workbench.py`，纯标准库）**：绝不修改已有正文、绝不绑死作者目录；支持 `stats`（含 `--per-chapter` 逐章明细与呼吸画像对比）、`qa`（含第四面墙检测与 `--seams` 去章题接缝直连预览）、`trace`（`--panels` 自动预警疑似数值回退）、`audit-refs`、`export` 与 `split`（生肉 TXT 只读无损切分）。

---

## 挂载与使用方式

1. **在 Antigravity 中挂载**（任选其一）：
   - **项目级**：放入工作区 `.agents/skills/fanqie-workbench/`；
   - **全局级**：放入 `~/.gemini/config/skills/fanqie-workbench/`；
   - **声明式配置**：在 `.agents/skills.json` 或 `~/.gemini/config/skills.json` 的 `entries` 中添加父目录路径。
2. **在其他 Agent Skills 宿主中使用**：注册至支持 `agentskills.io` 标准的环境（Codex / Claude Code / Cursor），Agent 通过 [SKILL.md](SKILL.md) 按需加载双架构内容，OpenAI / Codex 宿主自动读取 [openai.yaml](agents/openai.yaml)。
3. **配合真实小说文件夹**：已有小说沿用原结构与命名，绝不为工具强迁目录；文学质量与整幕验收始终由 Agent 实读完成。

---

## 只读辅助脚本（`scripts/workbench.py`，Python 3.10+ 纯标准库）

Windows 环境若默认 `python` 指向商店别名，可改用 `py -3` 或 `uv run python`：

```bash
# 1. 双口径总字数与逐章明细（--per-chapter）、存稿推演与按需结构呼吸画像 / 阶段漂移对比
python3 scripts/workbench.py -C 我的小说 stats --per-chapter --published C020 --daily 6000
python3 scripts/workbench.py -C 我的小说 stats C051-C060 --compare C021-C050

# 2. 机械硬伤、第四面墙、排版复核，加 --seams 一屏抽取相邻章去章题接缝
python3 scripts/workbench.py -C 我的小说 qa C001-C020 --brief --seams

# 3. 跨文件关键词检索，或用 --panels 抽取全部【…】面板并预警疑似数值倒退
python3 scripts/workbench.py -C 我的小说 trace 钥匙 C050-C100 --keyword 青霜剑
python3 scripts/workbench.py -C 我的小说 trace --panels C050-C100

# 4. 溢出旧章号审计与 book.yaml 键名校验（完本加 --mode complete，--summary 按章聚簇）
python3 scripts/workbench.py -C 我的小说 audit-refs --mode complete --summary

# 5. 无损合并规范 TXT 成稿（支持中文/阿拉伯章号、裸 H1 标题、--overwrite 与 --allow-outside）
python3 scripts/workbench.py -C 我的小说 export --number-format arabic --out 导出/成稿.txt

# 6. 单文件生肉 TXT 无损只读切分（原件零修改，先 --dry-run 预演编码、卷标与缺重号）
python3 scripts/workbench.py -C 我的小说 split 原始生肉.txt --out 正文 --dry-run
```

---

## 质量校验

```bash
python3 -W error::SyntaxWarning -m unittest discover -s tests -v
```
