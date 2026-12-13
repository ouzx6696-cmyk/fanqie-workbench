---
name: fanqie-workbench
description: >-
  中文网络小说创作、审改与百万字长篇连载操作系统（V6.3 长程防漂移与真爆款对标版）。用于番茄及其他平台的脑洞、书名简介、拆书、起书排纲、首章起笔、开头重写、黄金三章、前两万字冲刺、单章试写、连载续写、跨幕推进、旧稿接管、去 AI 腔精修、掉追读复盘与成稿导出。以爆款呼吸弹性与活人野气为底盘，支持多维写法组合与保留原作声线。不用于一般公文、论文、技术文档或单纯提取外部作者量化文风指纹。
license: MIT
compatibility: "Optional deterministic CLI (scripts/workbench.py) requires Python 3.10+ stdlib only; check/stats/pack are read-only on prose; no network."
metadata:
  author: 番茄工作台
  version: "6.3.0"
---

# 番茄工作台 V6.3

## 一、先认成品再最小加载

**裁决序**：不可逆底线 > 已采用叙事事实 > 本书立项硬核与 `L0` 创作基因 > 默认赛道策略。

| 用户请求 | 建档 | 最小加载入口与停止处 |
|---|---|---|
| 脑洞 / 书名简介 / 拆书 / 立项排纲 | 按需 | 构盘态：只读 [构盘与写法库](references/plan.md)（首章与前两万字规划加读开篇；正式建档加读 [作品管理](references/production.md)），到指定层级即停 |
| 首章起笔 / 第一段 / 开头试写 | 零建档 | 写手态：只读 [写作基座](references/base.md) + [开头与前两万字](references/opening.md)（共 2 册）；跨风格混合可按需速查构盘写法库后收敛 |
| 贴文续段 / 普通续章 / 单章试写 | 按需 | 写手态：日常续写只读 [写作基座](references/base.md)（1 册）+ 当前 `pack` 包；新书迈入 C004 冲刺前两万字时速查 [开头与前两万字](references/opening.md) 第三节；缺前提回构盘，跨幕先结算 |
| 正式起新书（含黄金三章与首幕） | 建档 | 构盘建档排纲 -> 首章走 `base`+`opening` -> C002-C003 逐章候选过机检再采用 -> 多调性锁样 `L0` 转 `serial` -> 按实累计字数过 1万/2万线 |
| 去 AI 腔 / 开头救稿 / 精修 / 合章 | 按需 | 审改态：只读 [审改手术](references/edit.md)（开头救稿加读 [开头与前两万字](references/opening.md)）；只问原因交证据，授权改稿才动笔 |
| 掉追读复盘 / 接管旧稿 / 导出 | 已有库 | 掉追读先审改定位，需改纲回构盘；接管、统计与导出读 [作品管理](references/production.md)，无工具时只核对不虚称已检 |

**最小加载与隔离铁律**：
- **不让未选方向挤进写作**：长期风格（类型、口吻、节奏）与核心母题边界由构盘在 [构盘与写法库](references/plan.md) 选定后，写成具体行动落入 `设定/作品设定.md` 的 `## 创作基因`（`L0`）；单场技法由总控摘 1 条写入当章轻纲，用完即撤。**主笔写稿禁读审改手册、样章库、远期谜底与旧卷正文**（`pack` 默认剥离早章幕末合同、人物远期底牌与归档角色；单会话触发轨 1 审改后写下章须重读 `L0` 强重置声线）。
- **跨态回跳与多路交接**：写手可自补生活毛边；涉及因果、能力边界或既成事实缺口须停笔 -> 回构盘改设定并记入 `记忆/状态账.md` -> 重装 `pack` -> 回写手态。多路并发、候选采用或版本冲突读 [并发与交接](references/dispatch.md)。

## 二、标准闭环与强制机检

统一 CLI：`python3 <技能目录>/scripts/workbench.py -C <作品目录> <子命令>`（Windows 用 `uv run python` 或 `py -3`；作品在技能目录外；支持 `--json`）。

1. **新书与日常闭环**：建档用 `init --stage seed`，填实 `book.yaml`（`title`/`genre`/`rhythm`/`register`/`chapter_words`/`chapters_dir`/`published_chapter`）；续写前现装 `pack Cxxx --out 草稿/pack_Cxxx.md`（连载可加 `--delta`）并**实读装包与告警** -> 先出候选稿（`草稿/`），过基座 5 项快核并跑 **`adopt Cxxx --from 草稿/...`**（过轨 1 `--hygiene` 并按 SHA-256 原子落盘 `正文/Cxxx.md`，或先 `check Cxxx --dir 草稿/... --hygiene`）-> 依采用版记账。
2. **双轨裁决与一轮止损**：`check` 报无标签硬伤当场修；**仅轨 1 卫生码（`[卫生/...]`）强制进审改态定点修一轮并复检**（误报说明不追修，硬伤必修，一轮后残余真病如实交代）；**轨 2 生命力码（`[生命力/...]`）、漂移/熵值提示与章长提示非阻断，仅入幕末复盘**，禁反复抛光把人味修僵。
3. **双速记账与幕末清熵**：高频资金、稀缺物资、新埋或实收伏笔在幕内随章更新热态与伏笔列；整幕完结跑 `check <章区> --brief --seams --hygiene` -> 按采用版结算总账与快照、**清零微尘态并按期归档退场人物** -> 授权跨幕才排下幕轻纲。详见 [作品管理](references/production.md)。

## 三、四条不可逆底线

1. **原件只读**：生肉 TXT 与参考稿绝不修改。
2. **正文纯净**：正文禁留 Markdown 粗体、斜体、反引号、写法说明、工程章号（`Cxxx`）或自检注释。
3. **改前留版**：整章重写或改动超 30% 先备至 `正文/旧版/`，长程重构前归档至 `记忆/归档/`，禁正则盲替。
4. **已发不可逆**：`published_chapter` 以内已发章严禁合章、拆章或改号；锁稿段不动；未发合章须同步重映射大纲与状态账。

## 四、工具与审改对照样本

- **工具箱**：[scripts/workbench.py](scripts/workbench.py)（`init` / `pack` / `stats` / `check` / `adopt` / `split` / `export`）
- **审改呼吸与技法对照**（仅审改态按需抽 1 篇**异题材**样本，禁同题材，只借方法不借句段）：[证据反转](references/examples/suspense-game.md)｜[职业错位](references/examples/wild-comedy.md)｜[旧物载情](references/examples/epic-spark.md)｜[利益转向](references/examples/history-intrigue.md)
