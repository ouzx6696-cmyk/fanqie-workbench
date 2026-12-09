# 番茄工作台（Fanqie Workbench）

面向 AI Agent 的中文长篇网文创作、审改与连载工程工作台 Skill。以番茄小说快爽与完读率契约为主战场，兼容稳推、慢燃、叠档、女频、规则怪谈与黑色幽默。

> **核心结构**：**3 份高信噪比运行时核心文档（合计约 7,100 字；日常写稿仅加载约 1,800 字 `craft.md`）＋ 4 篇原创参考案例 ＋ 6 条纯标准库只读命令**。架构边界与工程约定见 [DESIGN.md](DESIGN.md)。

---

## 目录结构

```text
fanqie-workbench/
├── SKILL.md                # 意图路由入口与 4 条硬底线（36 行）
├── DESIGN.md               # 架构设计与工程边界说明（不参与运行时加载）
├── agents/openai.yaml      # 跨宿主元数据
├── assets/templates/       # 5 个作品骨架模板（init 非覆写生成）
├── references/
│   ├── craft.md            # 日常写稿唯一必读：铁打底线 + 活人写戏四律 + 多人/幕末三拍
│   ├── serial.md           # 分轨立项架构 + 解耦卷/四幕型/轻章纲 + 三层记忆与半卷压缩 + 旧书接管 + 平台红线
│   ├── edit.md             # 写后专用：高阶精修分流 + 四类出戏根治 + 五节点掉追读快诊
│   └── examples/           # 4 篇原创参考案例（供品味研读与写后对照，写前禁载入同题材上下文）
├── scripts/
│   ├── workbench.py        # 纯标准库只读 CLI（init / pack / stats / check / split / export）
│   └── _wb/                # 4 个单职责内部模块
└── tests/                  # Skill 契约校验（字数上限、案例洁净度、链接与 LF）与 CLI 回归套件
```

---

## 挂载与常用命令

将目录放入 `~/.gemini/config/skills/fanqie-workbench/`（或项目 `.agents/skills/`）即可启用。工具箱要求 Python 3.10+ 纯标准库、零外部依赖，对已有正文与原始生肉只读（Windows 若 `python` 指向商店别名请用 `uv run python` 或 `py -3`）：

```bash
python3 scripts/workbench.py -C 我的小说 init --stage seed            # 渐进初始化（锁样后改 serial）
python3 scripts/workbench.py -C 我的小说 pack C037 --out 草稿/pack_C037.md  # 无损装包 + L0-L5 行号索引
python3 scripts/workbench.py -C 我的小说 stats --per-chapter --published C020 --daily 6000
python3 scripts/workbench.py -C 我的小说 check C001-C020 --brief --seams --hygiene
python3 scripts/workbench.py -C 我的小说 split 原始生肉.txt --out 正文 --dry-run
python3 scripts/workbench.py -C 我的小说 export C001-C100 --out 导出/全本成稿.txt
```

## 质量校验

```bash
python3 -B -W error::SyntaxWarning -m unittest discover -s tests -v
```
