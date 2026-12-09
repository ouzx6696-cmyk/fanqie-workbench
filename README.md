# 番茄工作台（Fanqie Workbench v4.1）

面向前沿 AI Agent 的中文长篇网文创作、审改与百万字工程工作台 Skill。以番茄小说快爽与完读率契约为主战场，兼容稳推、慢燃、叠档、女频、规则怪谈与黑色幽默。

> **核心理念**：用**作品架构层**（三级大纲 + 幕末连环高潮 + 三层记忆原子锚点 + 卷末正文重构）撑住百万字不崩，用**纯净写作内核**（设定入肉与反派自利硬防线 + 顶流四大实证引擎 + 四槽 200 字冷启动微型体感库 + 跨档分流审改诊所）拉高文学上限，用**软项目管理与精炼确定性小工具箱**把机械活从大模型里卸载出去。
>
> 完整的设计思想、三支柱边界原理与演进逻辑见 [DESIGN.md](DESIGN.md)。

---

## 三支柱架构总览

| 支柱 | 核心职责 | 文档入口 |
|---|---|---|
| **一、作品架构层**<br>`references/architecture/` | 对比选项孵化、立项四问四红灯、番茄包装、卷→幕（含多元弧线与幕末连环高潮拍位）→章（含「本场召唤清单」）三级漏斗、静态设定 `###` 切片、三层记忆与原子精确锚点、卷末以正文为真源的全量重构 | [架构蓝图](references/architecture/blueprint.md) · [长篇记忆](references/architecture/memory.md) |
| **二、作家写作内核**<br>`references/craft/` | 纯文学与网文手感（零项目管理杂音）：设定入肉与反派自利硬防线、顶流四大实证引擎、四槽 200 字冷启动微型体感库、幕末连环高潮与三类重场写戏杠杆、35 类番茄题材、9 大类症状技法、写后专用跨档分流审改诊所与 9 篇拆书参考样稿 | [写作内核](references/craft/voice.md) · [微型体感库](references/craft/anchors.md) · [现场写戏](references/craft/scenes.md) · [题材契约](references/craft/genres.md) · [叙事技法](references/craft/techniques.md) · [审改诊所](references/craft/clinic.md) · [品味导读](references/craft/examples/guide.md) |
| **三、软项目管理与脚手架**<br>`references/project/` + `scripts/` | 7 场景意图路由、轻任务零建档、渐进建档与三层物理隔离、五大长篇作战流、番茄签约/首秀红线、5 个强契约模板与 7 命令纯标准库只读工具箱 | [项目作战流](references/project/playbook.md) · [平台红线](references/project/platform.md) · [workbench.py](scripts/workbench.py) |

---

## 仓库结构

```text
fanqie-workbench/
├── SKILL.md                    # v4.1 7场景意图路由协议 + 4条全局硬底线
├── DESIGN.md                   # 独立设计白皮书（不参与运行时加载）
├── agents/openai.yaml          # OpenAI / Codex 跨宿主元数据
├── assets/
│   ├── icon.svg
│   └── templates/              # 5 个与脚本双向契约对齐的正交模板
├── references/
│   ├── architecture/           # 支柱一：架构蓝图与长篇三层记忆
│   ├── craft/                  # 支柱二：纯净写作内核、题材、技法、诊所与 9 篇样稿
│   └── project/                # 支柱三：软项目管理作战流与平台红线
├── scripts/
│   ├── workbench.py            # 极薄 CLI 入口（Python 3.10+ 纯标准库，零外部依赖）
│   └── _wb/                    # 4 个高内聚确定性模块（common / inspect / context / io_ops）
└── tests/                      # Skill 契约校验与工具回归测试套件
```

---

## 挂载与使用

1. **在 Antigravity 中挂载**（任选其一）：
   - **项目级**：放入工作区 `.agents/skills/fanqie-workbench/`；
   - **全局级**：放入 `~/.gemini/config/skills/fanqie-workbench/`；
   - **声明式配置**：在 `.agents/skills.json` 或 `~/.gemini/config/skills.json` 的 `entries` 中登记路径。
2. **其他 Agent Skills 宿主**：注册至支持 `agentskills.io` 的环境（Codex / Claude Code / Cursor），Agent 通过 [SKILL.md](SKILL.md) 按意图最小集加载。

---

## 确定性小工具箱速查（Python 3.10+ 纯标准库）

> 对已有正文与原始生肉只读，无隐藏缓存文件；全部 7 个命令均支持 `--json`（`pack` 兼容 `--format json`）；Windows 若默认 `python` 指向商店别名，改用 `py -3` 或 `uv run python`。

```bash
# 1. 渐进初始化作品骨架（严格非覆写，保留已有文件）
python3 scripts/workbench.py -C 我的小说 init --stage seed

# 2. 按本场召唤清单一次装配写前上下文（--out 无损落盘并输出 L0-L5 行号索引，防终端截断）
python3 scripts/workbench.py -C 我的小说 pack C037 --out 草稿/pack_C037.md

# 3. 零噪声切片查询微型体感库、题材库、技法库与拆书样稿（无需 -C）
python3 scripts/workbench.py ref anchor 喜剧
python3 scripts/workbench.py ref genre 规则怪谈
python3 scripts/workbench.py ref tech 开头不抓人
python3 scripts/workbench.py ref example 规则

# 4. 双口径计字、缺章检测与存稿天数推演
python3 scripts/workbench.py -C 我的小说 stats --per-chapter --published C020 --daily 6000

# 5. 机械硬伤快检 + 接缝预览 + 零容忍卫生与极端百字砖块拦截 + 合库预检
python3 scripts/workbench.py -C 我的小说 check C001-C020 --brief --seams --hygiene

# 6. 流式无损合并纯净 TXT 成稿（--overwrite 仅限 导出/）
python3 scripts/workbench.py -C 我的小说 export --number-format arabic --out 导出/成稿.txt

# 7. 生肉 TXT（UTF-8 / GB18030）无损切分（先 --dry-run 预演；--overwrite 仅限 草稿/）
python3 scripts/workbench.py -C 我的小说 split 原始生肉.txt --out 正文 --dry-run
```

---

## 质量校验

```bash
python3 -B -W error::SyntaxWarning -m unittest discover -s tests -v
```
