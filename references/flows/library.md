# 作品接管、盘点与导出

手头有整本旧稿 TXT 需接管入库、想盘点全书字数与存稿进度，或要将定稿合并导出为纯净 TXT 时，按本页步骤执行。

## 1. 接管旧稿入库

1. 确认原始 TXT 路径与已发布章号（`published_chapter`）。
2. 在技能目录之外新建空目录，运行 `init --title <书名> --genre <题材>` 初始化骨架，补全 `book.yaml` 的载体、节奏、语域与已发章号。
3. 先只读预演切分，核对编码、原卷标、卷内重编号、楔子（`--preface file|skip`）、番外分流、缺空章（`--allow-gaps` / `--allow-empty`）、异常跳号提示与重号策略（`--on-duplicate refuse|suffix|sequential`）：
   ```bash
   python -B <技能目录>/scripts/workbench.py -C <作品目录> split "/路径/原始生肉.txt" --dry-run --json
   ```
4. 确认无误后去掉 `--dry-run` 正式切分，抽查首尾几章完整性，再结合已读正文补全 `设定/风味契约.md`、近期幕总结、活伏笔与后续轻纲，并从既有正文中摘两到三段原生样段（带来源章号）写入 `设定/作品设定.md` 末尾的 `## 原生样段`。

## 2. 全书盘点与存稿统计

运行 `check --brief --json`（可指定章区如 `C001-C100`），一次获取总章数、纯汉字与番茄口径总字数、章长均值/极值/偏差提示，以及依据 `published_chapter` 与 `daily_target` 算出的未发存稿章数和预计可支撑天数。

## 3. 导出纯净 TXT

先 `--dry-run` 预演核对范围与字数，再正式导出（覆盖已有文件须加 `--overwrite` 且路径限定在 `导出/` 内）；返回 `exported=true` 且 `verified=true` 即通过写出后自动读回核验：

```bash
python -B <技能目录>/scripts/workbench.py -C <作品目录> export C001-C100 --out 导出/全本成稿.txt --dry-run --json
```
