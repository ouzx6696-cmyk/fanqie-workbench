# 番茄工作台（Fanqie Workbench v5.0）

面向 AI Agent 的中文长篇网文连载操作系统 Skill。以番茄小说快爽与完读率契约为主战场，兼容稳推、慢燃、叠档、女频、规则怪谈与黑色幽默。

> **核心设计**：三态正交认知（写手态仅 ~1,500 字）＋ Code-ID 诊断码闭环 ＋ 严格单调 5 层上下文编译器（`L0–L4`）＋ 纯标准库只读 6 命令。架构说明见 [DESIGN.md](DESIGN.md)。

---

## 目录结构

```text
fanqie-workbench/
├── SKILL.md                # 生命周期 Runbook、三态隔离锁与 4 条底线
├── DESIGN.md               # 架构设计与契约说明（不参与运行时加载）
├── agents/openai.yaml      # 跨宿主元数据
├── assets/templates/       # 5 份零噪音数据骨架（book.yaml 仅含 CLI 消费键）
├── references/
│   ├── craft.md            # 写手态唯一必读：正向生命力四引擎 + 四条叙事真实律
│   ├── serial.md           # 构盘态必读：情绪立项、活设定、三级架构、三层记忆与平台红线
│   ├── edit.md             # 审改态专用：按 check 诊断码定点手术 + 分级精修
│   └── examples/           # 4 篇黄金样本（跨题材复健对照 + 活体回归基准）
├── scripts/
│   ├── workbench.py        # 纯标准库只读 CLI（init / pack / stats / check / split / export）
│   └── _wb/                # rules(SSOT) / common / context / inspect / io_ops
└── tests/                  # Skill 架构契约套件（拓扑/预算/Code-ID闭环/样本带）与 CLI 回归
```

---

## 挂载与常用命令

将目录放入 `~/.gemini/config/skills/fanqie-workbench/`（或项目 `.agents/skills/`）即可启用。工具箱要求 Python 3.10+ 纯标准库、零外部依赖，对已有正文与生肉只读（Windows 可用 `uv run python` 或 `py -3`）：

```bash
python3 scripts/workbench.py -C 我的小说 init --stage seed            # 渐进初始化（锁样后改 serial）
python3 scripts/workbench.py -C 我的小说 pack C037 --out 草稿/pack_C037.md  # 严格单调 L0-L4 装包
python3 scripts/workbench.py -C 我的小说 stats --per-chapter --published C020 --daily 6000
python3 scripts/workbench.py -C 我的小说 check C001-C020 --brief --seams --hygiene  # 双轨诊断码 + 窗口漂移
python3 scripts/workbench.py -C 我的小说 split 原始生肉.txt --out 正文 --dry-run
python3 scripts/workbench.py -C 我的小说 export C001-C100 --out 导出/全本成稿.txt
```

## 质量校验

```bash
python3 -B -W error::SyntaxWarning -m unittest discover -s tests -v
```
