# 番茄工作台（Fanqie Workbench v4.2）

面向前沿 AI Agent 的极简中文长篇网文创作、审改与百万字工程工作台 Skill。以番茄小说快爽与完读率契约为主战场，兼容稳推、慢燃、叠档、女频、规则怪谈与黑色幽默。

> **设计哲学**：用两轮跨平台/番茄完本对照盲评做彻底减法——删除全部旧版样稿与百科字典，只留 **3 份高信噪比运行时文档（合计约 5,900 字）＋ 4 篇对标顶流重锻的盲评参考案例 ＋ 6 条纯标准库确定性命令**。完整实证演进见 [DESIGN.md](DESIGN.md)。

---

## 极简架构（3 份核心文档 + 4 篇重锻参考案例 + 6 条只读命令）

```text
fanqie-workbench/
├── SKILL.md                # v4.2 最小集意图入口 + 4 条硬底线（36 行）
├── DESIGN.md               # 两轮实证白皮书与减法重构原理（不参与运行时加载）
├── agents/openai.yaml      # 跨宿主元数据
├── assets/templates/       # 5 个极简作品骨架模板（init 非覆写生成）
├── references/
│   ├── craft.md            # 日常写稿唯一必读：铁打底线 + 活人写戏四律 + 多人/幕末三拍
│   ├── serial.md           # 起书立项 + 三级大纲 + 三层记忆原子锚点 + 旧书接管 + 平台红线
│   ├── edit.md             # 写后专用：禁同档自改 + 高阶分流手术 + 四类出戏根治
│   └── examples/           # 4 篇基于顶流盲评重锻的原创参考案例（供品味/对照，写前禁加载）
├── scripts/
│   ├── workbench.py        # 纯标准库只读 CLI（init / pack / stats / check / split / export）
│   └── _wb/                # 4 个单职责内部模块
└── tests/                  # Skill 契约校验（含长度上限锁与案例洁净门禁）与 CLI 回归套件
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
