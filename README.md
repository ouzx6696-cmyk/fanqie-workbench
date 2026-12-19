# 番茄工作台 · V8.0

面向中文网络小说的 Agent Skill。可以从一段来稿开始，也可以管理整本连载。没有 Python 时仍能按给定材料构思、试写和审改。需要查库、检查或写入正式章时，再调用离线工具。

**从 [技能入口](SKILL.md) 开始。** 本目录可以单独复制。保留技能名 `fanqie-workbench`，部署时只启用一个同名版本，避免入口与工具来自不同副本。作品放在技能目录之外。迁移旧书前先备份，在副本上确认配置、章号和已发范围，不要把初始化当作升级步骤。

## 直接给 Agent 的请求

| 你想做的事 | 可以这样说 | 工作台在哪里停 |
|---|---|---|
| 测点子 | 同一位守库人，给我三个不同的故事驱动，每个写一个眼前两难 | 只交方向 |
| 探声线 | 用这段原文的眼光，写 300 字开头。她知道账不平，还不知道是谁改的 | 只交开头，不建档 |
| 试读 | 按第三章最后一幕接两种第四章开法，我先看，不要定稿 | 两个候选，不记账 |
| 定稿 | 采用我选的 B，补第四章热态和新伏笔，到这里停 | 核选稿、采用、记账，不续写 |
| 诊断 | 读者说这幕拖，指出最想跳读的一处和最该保留的一处 | 原句、判断、影响 |
| 回写 | 复核第二章的知情边界，只列出后面才成立的信息 | 只给证据和影响 |

## 已有书库的 CLI 示例

从当前技能目录执行。使用 Python 3.10+ 和标准库。Windows 也可用 `py -3` 或 `uv run python`。所有命令接受 `--json`，参数以各子命令 `--help` 为准。

```bash
python -B scripts/workbench.py -C ../我的书 status --target C004 --intent draft --json
python -B scripts/workbench.py -C ../我的书 pack C004 --intent draft --json
python -B scripts/workbench.py -C ../我的书 check C004 --dir 草稿/B --hygiene --strict --json
python -B scripts/workbench.py -C ../我的书 adopt C004 --from 草稿/B/C004.md --dry-run --json
```

这些示例不会写入正式章。`pack` 未带 `--out` 时直接返回各层内容，加 `--out` 会写入草稿包。只有用户明确选定稿件并授权采用，才进入[连载流程](references/flows/serial.md)的正式写入步骤。`--intent adopt` 只改变建议，真正修改正文的是 `adopt` 子命令。工具不会代替作者选择候选、宣布跨幕授权或自动撰写账本。

| 任务 | 命令和注意事项 |
|---|---|
| 新建 | `init --stage seed` 搭骨架，锁样后 `init --stage serial` 补账本。两者支持 `--dry-run` 并跳过已有文件 |
| 定位与装包 | `status` 先查动作、缺口和停止点，`pack` 取所需事实。默认全量，确认当前写手读过上包后才用 `--delta` |
| 统计与检查 | `stats` 看实际汉字、进度和声线。`check --hygiene` 报告双轨结果，加 `--strict` 才把卫生问题计为失败。`--strict-single` 只逐处列示 |
| 采用 | 先确认目标和候选路径。正式执行后查看 `adopted`、读回摘要与回执告警。旧稿替换另走[修订流程](references/flows/revision.md) |
| 接管与导出 | `split 原稿.txt --dry-run` 预览后核实卷首和重缺号。`export --dry-run` 核对范围，正式导出还需确认 `verified`。详见[作品管理](references/flows/library.md) |

退出码 0 表示本次操作成功，可能仍有提示或待办。1 表示数据问题或启用的质量门槛未通过。2 表示参数、路径、编码、已发锁、覆写冲突等执行问题。先读返回字段，尤其不要把成功预演当作采用。

## 维护与验证

```bash
python -B scripts/sync_entry.py --check
python -B -W error::SyntaxWarning -m unittest discover -s tests
```

[架构与经验迁移](DESIGN.md) 解释各层职责、兼容范围和评测方法；[校准记录](校准记录.md) 记录对重构报告的逐项核对、本轮修复和仍待验证的事项。[许可说明](LICENSE.txt) 保留在本目录。技术测试检查文件和行为，实际阅读体验仍需用同输入盲读判断。
