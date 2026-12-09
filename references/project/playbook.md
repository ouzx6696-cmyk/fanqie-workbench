# 软项目管理与长篇作战流：渐进脚手架、五大场景与工具速查

> **职责边界**：本页管理“百万字长篇如何低阻力建档、流转、并发与安全交付”；全局硬底线见 [SKILL.md](../../SKILL.md)，三层记忆与重构协议见 [长篇记忆](../architecture/memory.md)。

---

## 一、渐进式项目脚手架与三层隔离

### 1. 按阶段建档（轻任务零建档；已有旧书沿用原目录）
- **立项与黄金三章（`init --stage seed`）**：只落盘 `book.yaml`、`设定/作品设定.md`、`设定/人物.md`、`大纲/全书规划.md` 与 `正文/`（黄金三章起即可按 `rhythm` 与 `ignore_names` 做卫生校验）。
- **定稿锁样转连载（`init --stage serial`）**：补齐 `记忆/状态账.md` 与 `导出/`，在 `设定/作品设定.md` 贴入 2–4 段原生品味样段；开写多卷时按卷拆出 `大纲/第X卷.md`。
- **试稿与留档**：顺写直入 `正文/`；大改前版备份入 `正文/旧版/`，多幕并行或试稿入 `草稿/`，验收后再并入 `正文/`。

```text
我的小说/
  book.yaml        # 可选配置（rhythm / chapters_dir / published_chapter / daily_target / ignore_names）
  设定/            # 作品设定.md（刻度、### 规则与原生样段）、人物.md（核心 ### 卡片与小人物表）
  大纲/            # 全书规划.md（总盘）；开写各卷拆 第X卷.md（写前只读当前卷）
  正文/            # C001.md ...（大改前版入 正文/旧版/）
  草稿/            # 可选：多幕并行暂存（act_01/C051.md）或试稿
  记忆/            # 状态账.md（幕末集中结算，卷末全量重构）
  参考/            # 可选：借用.md（跨题材拆书机制卡）
  导出/            # 独立纯净 TXT 交付目录
```

### 2. 三层物理隔离与五模板
- 原始生肉/外部参考（只读）→ 工作区留档可溯 → 独立交付包入 `导出/*.txt`。
- 五个与脚本严格对齐的可选模板：[book.yaml](../../assets/templates/book.yaml)｜[outline.md](../../assets/templates/outline.md)｜[bible.md](../../assets/templates/bible.md)｜[cast.md](../../assets/templates/cast.md)｜[state.md](../../assets/templates/state.md)。

---

## 二、五大长篇场景端到端作战流

### 场景一：新书孵化与黄金三章
1. 按 [架构蓝图](../architecture/blueprint.md) 给 2–3 个高对比画面化方案，跑 `workbench.py ref genre <题材>` 查读者契约，并跑 `ref anchor <赛道>` 从 [微型体感库](../craft/anchors.md) 选 1 段 200 字纯场景样片定声线（**写前禁加载 `examples/` 长样稿**）。
2. 过立项四问四红灯、定书名与三拍简介；跑 `workbench.py -C 我的小说 init --stage seed` 生成初始骨架。
3. 落盘第 1 卷卷纲（对齐 2 万签约 / 8 万验证 / 10 万首秀）、第 1 幕幕纲（含状态合同）与前 3–5 章带「本场召唤清单」的轻章纲，写完黄金三章后跑 `check C001-C003 --brief --seams`。
4. 定稿后截取 2–4 段原生品味样段存入 `设定/作品设定.md`，跑 `init --stage serial` 启用 `记忆/状态账.md`（写完第 1 幕完成首次幕末结算）。

### 场景二：连载推进、幕末结算与卷末重构
1. **幕内连写**：只读 [写作内核](../craft/voice.md)，跑 `workbench.py -C 我的小说 pack Cxxx --out 草稿/pack_Cxxx.md` 落盘，按输出的分层行号索引（`L0`–`L5`）用 `read_file` 无损读取（超 800 行长幕必读 `L0` + `L2` + `L3–L5`，严禁跳过 `L2` 上章全文）后直接顺写；幕内不重算大账，强数值/账本题材可每章顺手更新 `幕内临时备忘` 1–3 行净变动。
2. **幕末验收结算**：写完本幕后通读整幕正文并跑 `check <章区> --brief --seams --hygiene`，按 [长篇记忆](../architecture/memory.md) 第三节更新 `记忆/状态账.md`。
3. **卷末全量重构**：写完一整卷后按 [长篇记忆](../architecture/memory.md) 第四节以**已落稿正文为唯一真源**重写 `设定/` 与 `记忆/状态账.md`，刷新原生样段并校准下卷卷纲。

### 场景三：旧书与生肉 TXT 接管
1. 原件只读不动，先跑 `workbench.py -C 我的小说 split <原件.txt> --out 正文 --dry-run` 预演编码、卷标与缺重号，确认无误再正式切分（已有分章目录沿用原结构）；超 15 万字按卷分段实读。
2. **先建「旧书接管硬事实四卡」再落笔**：跑 `init --stage serial` 补齐设定与状态模板，开写任何续章前必须先从原文核实并落盘四项硬事实——① **核心外挂/金手指真义与触发边界**（严禁凭章题臆断吃书）；② **当前资产、住处与人际直联边界**（防把富翁塞回出租屋或越级直拨私人号码）；③ **刚铺设未收的当前主舞台与暗线**（严禁丢掉原书刚铺好的主战场另造新地名）；④ **原书气口指纹**（截取末尾 1–2 幕 2–4 段原生样段入 `设定/作品设定.md`，若拟先做Ⅱ–Ⅳ级诊改则待诊改定稿过 `check --hygiene` 后再锁 `L0`）。**原汤保真铁律**：接管续写时，原书气口指纹优先级高于通用写作内核的细腻度——若原书属轻快糙爽口语吐槽流，严禁强行“精装换皮”成电影光影工笔画。
3. 接管点在幕中途时，标定当前幕起算章号并补齐本卷剩余幕纲与下 3–5 章带「本场召唤清单」的轻章纲；续写时严守跨章转述禁复述已演剧情。

### 场景四：中途改设、四级精修、未发合章与完本导出
- **中途改设**：用宿主搜索定位全库命中点；已发章严守 [平台红线](platform.md) 不改号，仅向后做最小兼容解释，未发存稿与设定/状态顺向更新（改名/旧设映射仅留 `草稿/` 或 `记忆/归档/`，正式 `设定/` 只留现用真名防 `L3` 回流）。
- **四级精修手术面**（进场读 [审改诊所](../craft/clinic.md)，**禁同档轻模循环自改**，交高阶主笔按病灶分流；先列必保高光与原稿伏笔螺丝核对单、大改留前版至 `正文/旧版/`）：
  - **Ⅰ级定点微创**（改 15%–30% 切五刀真病，保原稿野气与逻辑钉子）｜**Ⅱ级高阶整章重写**（专治首屏平缓、提前泄底或节奏板结，带伏笔螺丝单逐段重写）｜**Ⅲ级幕内重塑**（重构交锋与连环高潮拍位）｜**Ⅳ级未发合章**（仅限未发存稿；必读原中缝前后 5 段删旧预告复述，防时空倒带与道具重复爆发；删去合并后多余尾章前必核 `正文/旧版/` 已留档，并把 `记忆/状态账.md` 里程碑与伏笔来源章号重映射至新章号）。
- **完本导出**：逐幕验收后顺序跑 `check --brief --seams --hygiene` → `export --out 导出/全本成稿.txt`。

### 场景五：拆书提炼与跨题材换血
1. 进场读拆解对象真实正文 + [品味导读](../craft/examples/guide.md) + `ref tech`。
2. 三项硬要求：结论绑定具体章号/动作/数字/原句；写出取舍得失；明示实读边界。
3. 换血三核对：剥离行业道具后机制可一句话讲清；筹码代价长在本书世界观内；对手吃瘪由自身算盘驱动。复用记入 `参考/借用.md`。

---

## 三、契约化多幕并发与确定性工具箱速查

### 1. 契约化多幕并发
- 并发前先签定各幕「幕初→幕末状态变更合同」（锁定章区、时间锚点、不可动用道具与保留伏笔 ID）；单幕由单个代理在 `草稿/act_XX/` 串行写完，`正文/`、`设定/`、`记忆/` 由主控独占写入。
- 合库前跑 `workbench.py -C 我的小说 check --merge-dirs 草稿/act_01 草稿/act_02 --brief --seams --hygiene`，确定性核验跨目录无重号、无断章、跨幕接缝顺滑且零残留后再并入。

### 2. 确定性工具箱速查（`scripts/workbench.py`，Python 3.10+ 纯标准库）
> 对已有正文与原始生肉只读；自动读 `book.yaml`（`--no-config` 禁用），CLI 传参优先；`--dir` 兼容 `--chapters-dir`；全部 7 个命令均支持 `--json`（`pack` 同时兼容 `--format json`）；`split` 相对路径优先查 `-C` 目录，未找到时安全回退至当前工作目录。

```bash
# 1. 渐进初始化项目骨架（严格非覆写，已有文件自动跳过）
python3 /path/to/scripts/workbench.py -C 我的小说 init --stage seed   # 或 --stage serial

# 2. 写前上下文确定性装包（推荐 --out 落盘并输出 L0-L5 行号索引，防终端截断；仅需切片加 --no-prose）
python3 /path/to/scripts/workbench.py -C 我的小说 pack C037 --out 草稿/pack_C037.md
python3 /path/to/scripts/workbench.py -C 我的小说 pack C037 --no-prose

# 3. 零噪声切片查询 Skill 知识库（无需 -C：anchor / genre / tech / example）
python3 /path/to/scripts/workbench.py ref anchor 喜剧    # 冷启动 200 字纯场景体感片（四槽）
python3 /path/to/scripts/workbench.py ref genre 规则怪谈
python3 /path/to/scripts/workbench.py ref tech 开头不抓人
python3 /path/to/scripts/workbench.py ref example 规则   # 仅作拆书学习与事后对照，写前禁加载

# 4. 双口径计字、缺章检测与存稿天数推演
python3 /path/to/scripts/workbench.py -C 我的小说 stats --per-chapter --published C020 --daily 6000

# 5. 机械硬伤快检 + --seams 接缝 + --hygiene 零容忍卫生与极端百字砖块拦截 + --merge-dirs 合库预检
python3 /path/to/scripts/workbench.py -C 我的小说 check C001-C020 --brief --seams --hygiene

# 6. 流式无损导出纯净 TXT（--preview 仅打印；--overwrite 仅限 导出/；--allow-outside 允许外部路径）
python3 /path/to/scripts/workbench.py -C 我的小说 export C001-C100 --out 导出/全本成稿.txt

# 7. 生肉 TXT（UTF-8 / GB18030）无损切分（先 --dry-run 预演；--overwrite 仅限 草稿/）
python3 /path/to/scripts/workbench.py -C 我的小说 split 原始生肉.txt --out 正文 --dry-run
```

- **退出码约定**：`0` 正常；`1` 缺章 / 空稿 / 施工乱码 / 合库重号冲突 / 切分缺号预警（照常切出并返回 1）/ 重号拦截（零写入并返回 1）；`2` 参数、路径越界或覆写防护错误。
