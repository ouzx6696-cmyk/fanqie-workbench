---
name: fanqie-workbench
description: >-
  中文网络小说创作、审改与百万字长篇连载操作系统。用于番茄及其他平台的脑洞、书名简介、拆书、起书排纲、首章起笔、开头重写、黄金三章、前两万字冲刺、单章试写、连载续写、跨幕推进、旧稿接管、去 AI 腔精修、掉追读复盘与成稿导出。以爆款呼吸弹性、活人野气与百章清熵为底盘，支持多维写法组合与保留原作声线。不用于一般公文、论文、技术文档或单纯提取外部作者量化文风指纹。
license: MIT
compatibility: "Optional deterministic CLI (scripts/workbench.py) requires Python 3.10+ stdlib only; check/stats/pack are read-only on prose; no network."
metadata:
  author: 番茄工作台
  version: "6.5.0"
---

# 番茄工作台

## 一、裁决序与最小加载

**裁决序**：不可逆底线 > 已采用正文事实 > 本书立项硬核与 `L0` 创作基因 > 默认赛道策略。

| 用户请求 | 建档 | 最小加载入口与停止处 |
|---|---|---|
| 脑洞 / 书名简介 / 拆书 / 排纲 | 按需 | 构盘态：读 [构盘与写法库](references/plan.md)，规划首章加读开篇，建档加读 [作品管理](references/production.md)，到指定层级即停 |
| 首章起笔 / 第一段 / 开头试写 | 零建档 | 写手态：读 [写作基座](references/base.md) + [开头与前两万字](references/opening.md)；跨风格混合可先查构盘写法库收敛 |
| 贴文续段 / 普通续章 / 单章试写 | 按需 | 写手态：只读 [写作基座](references/base.md) + 当章 `pack` 包；新书冲刺前两万字速查 [开头与前两万字](references/opening.md) 第三节 |
| 正式起新书（黄金三章至首幕） | 建档 | 构盘建档排纲 -> 首章走 `base`+`opening` -> 逐章 `adopt` 定三章 -> 多调性锁样 `L0` 转 `serial` -> 过 1万/2万线 |
| 去 AI 腔 / 开头救稿 / 精修 / 合章 | 按需 | 审改态：读 [审改手术](references/edit.md)，开头救稿加读 [开头与前两万字](references/opening.md)；未授权改稿只交诊断与证据 |
| 掉追读复盘 / 旧稿接管 / 导出 | 已有库 | 掉追读先审改定位，改纲回构盘；接管、统计与导出读 [作品管理](references/production.md)，无工具不虚称已检 |

**读写隔离铁律**：
- **不让未选方向挤进写作**：构盘在 [构盘与写法库](references/plan.md) 定好风格与母题边界后，写入 `设定/作品设定.md` 的 `## 创作基因`（`L0`）；单场技法只摘 1 条入轻纲，用完即撤。
- **写前物理隔离**：主笔写稿不读审改手册、样章库、远期谜底与旧卷正文；单会话触发轨 1 审改后，续写下章须重读 `L0` 强重置声线。
- **跨态回跳与并发**：写手可自补生活毛边，涉及因果、能力边界或事实缺口须停笔回构盘改账并重装 `pack`；多路并发读 [并发与交接](references/dispatch.md)。

## 二、唯一主干闭环与双轨裁决

统一 CLI：`python3 <技能目录>/scripts/workbench.py -C <作品目录> <子命令>`（Windows 用 `uv run python` 或 `py -3`；作品放技能目录外；全命令支持 `--json`）。

1. **连载主干**：`init --stage seed` 填实 `book.yaml` -> 写前装 `pack Cxxx --out 草稿/pack_Cxxx.md --delta` 并实读装包与告警 -> 出候选稿至 `草稿/`，过基座 5 项快核 -> 跑 `adopt Cxxx --from 草稿/...`（自动过轨 1 卫生红线并按 SHA-256 原子写入 `正文/Cxxx.md`；无正式库跑 `check Cxxx --hygiene`）-> 依采用版记账。
2. **双轨裁决与一轮止损**：机械硬伤当场修；**仅轨 1 卫生码（`[卫生/...]`）强制进审改态定点修一轮并复检**，误报说明不追修，一轮后残余真病如实交代；**轨 2 生命力码、长程漂移与书库熵值非阻断，仅入幕末复盘**，防反复抛光把活气修僵。
3. **双速记账与幕末清熵**：大额资源变动、微承诺与伏笔在幕内随章刷热态；整幕完结跑 `check <章区> --brief --seams --hygiene` -> 结算总账与快照、清零微尘态并定期归档退场人物 -> 授权跨幕才排下幕轻纲，详见 [作品管理](references/production.md)。

## 三、四条不可逆底线

1. **原件只读**：生肉 TXT 与参考稿绝不修改。
2. **正文纯净**：禁留粗斜体、反引号、写法说明、工程章号 `Cxxx` 或自检注释。
3. **改前留版**：整章重写或改超 30% 备至 `正文/旧版/`，长程重构前备至 `记忆/归档/`，禁正则盲替。
4. **已发不可逆**：`published_chapter` 以内严禁合拆改号，锁稿段不动；未发合章须同步重映射大纲与状态账。

## 四、工具与审改样本

- **确定性工具箱**：[scripts/workbench.py](scripts/workbench.py)（`init` / `pack` / `stats` / `check` / `adopt` / `split` / `export`）
- **异题材审改对照**（仅审改态抽 1 篇异题材，禁同题材，只借方法）：[证据反转](references/examples/suspense-game.md)｜[职业错位](references/examples/wild-comedy.md)｜[旧物载情](references/examples/epic-spark.md)｜[利益转向](references/examples/history-intrigue.md)
