# 作品接管、盘点与导出

手头有一整本旧稿 TXT 需要接管进书库、想盘点全书字数与存稿进度，或者要把定稿合并导出为纯净 TXT 时，按本页步骤操作。

## 1. 接管旧稿入库

1. 先确认原始 TXT 文件的存放路径，以及作品当前已经发布到的章号（`published_chapter`）。
2. 在技能目录之外新建一个空目录，运行 `init` 初始化作品骨架，并把书名、题材、节奏、已发章号等基础信息填进 `book.yaml`。
3. 先做一次只读预演切分，确认切分结果符合预期：
   ```bash
   python -B <技能目录>/scripts/workbench.py -C <作品目录> split "/路径/原始生肉.txt" --dry-run --json
   ```
   预演时重点核对识别出的文件编码（支持 UTF-8、GB18030、UTF-16 以及稀疏坏字节自动恢复）、多卷章节的卷内重编号情况、卷首楔子处理方式（`--preface file|skip`）、番外是否正常分流，以及缺空章（`--allow-gaps` / `--allow-empty`）和重号处理策略（`--on-duplicate refuse|suffix|sequential`）。
4. 确认一切准确后，去掉 `--dry-run` 正式执行切分，抽查首尾几章的内容完整性，再结合已读正文补全 `设定/风味契约.md`、近期幕总结、未结伏笔与后续轻纲。

## 2. 全书盘点与存稿统计

运行 `check --brief --json`（也可以在后面指定章区，例如 `C001-C100`），即可一次性获得全书总章数、纯汉字与番茄口径总字数、平均/最短/最长章长、章长偏差提示，以及依据 `published_chapter` 与 `daily_target` 算出的未发存稿章数和预计可支撑天数。

## 3. 导出纯净 TXT

导出前同样建议先用 `--dry-run` 预演一遍，核对即将导出的章区范围与总字数：

```bash
python -B <技能目录>/scripts/workbench.py -C <作品目录> export C001-C100 --out 导出/全本成稿.txt --dry-run --json
```

核对无误后去掉 `--dry-run` 正式生成。若需覆盖已有导出文件，加上 `--overwrite`（导出路径限定在 `导出/` 目录内）；看到返回结果中 `exported=true` 且 `verified=true`，就说明文件已写出并通过读回核验。
