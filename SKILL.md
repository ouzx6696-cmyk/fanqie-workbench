---
name: fanqie-workbench
description: >-
  中文长篇网文创作、审改与连载系统。用于脑洞、简介、拆书排纲、锻造风味契约、首章与前两万字、连载续写、旧稿接管、去 AI 腔与导出。以通用底盘、载体与风味解耦及百章清熵为骨架，不用于公文、论文、技术文档或单提外部量化文风指纹。
license: MIT
compatibility: "Optional deterministic CLI (scripts/workbench.py) requires Python 3.10+ stdlib only; status/check/stats/pack are read-only on prose; no network."
metadata:
  author: 番茄工作台
  version: "7.2.0"
---

# 番茄工作台

## 一、裁决序与最小加载

**裁决序**：不可逆底线 > 已采用正文事实 > 本书《风味契约》与 `L0` 原生样段 > 构盘设定与默认策略。

| 用户请求 | 建档 | 最小加载入口 |
|---|---|---|
| 脑洞 / 简介 / 拆书 / 排纲 | 按需 | 构盘态：读 [构盘与风味锻造](references/plan.md)，定首章加读开篇，建档加读 [作品管理](references/production.md) |
| 首章起笔 / 第一段 / 试写 | 零建档 | 写手态：读 [写作基座](references/base.md) + [开头与前两万字](references/opening.md)；先锚定风味 |
| 贴文续段 / 普通续章 | 按需 | 写手态：读 [写作基座](references/base.md) + 当章 `pack`；前两万字加读 [开头与前两万字](references/opening.md) |
| 正式起新书（至首幕） | 建档 | 建档并锻造 `设定/风味契约.md` -> `base`+`opening`+`pack` -> `adopt` 定三章 -> 锁样交棒转 `serial` |
| 去 AI 腔 / 救稿 / 精修 | 按需 | 审改态：读 [审改手术](references/edit.md)，救稿加读 [开头与前两万字](references/opening.md)；未授权只交诊断 |
| 掉追读 / 旧稿接管 / 导出 | 已有库 | 掉追读先审改，改纲回构盘；接管、统计与导出读 [作品管理](references/production.md)，无工具不虚称 |

**三轴解耦与隔离铁律**：
- **母机与风味分离**：[写作基座](references/base.md) 保持题材中立；目光、温度抓手与破味词写入 `设定/风味契约.md`，段长归 `book.yaml` 的 `carrier`，不让未选方向挤进写作。
- **写前物理隔离**：主笔不读审改手册、样章库、远期谜底与旧卷正文；单会话触发轨 1 审改后，下章须重读 `L0` 风味契约与样段重置声线。
- **跨态与并发**：写手可自补本世界毛边，涉因果缺口回构盘改账并重装 `pack`；多路并发读 [并发与交接](references/dispatch.md)。

## 二、唯一主干与双轨裁决

统一 CLI：`python3 <技能目录>/scripts/workbench.py -C <作品目录> <子命令>`（Windows 用 `uv run python` 或 `py -3`；作品放技能外；支持 `--json`）。

1. **连载主干**：有书库先 `status` 定阶段与必读/禁读 -> `init --stage seed` 填实 `book.yaml` 与 `设定/风味契约.md` -> `pack Cxxx --out 草稿/pack_Cxxx.md --delta` -> 过 5 项快核 -> `adopt Cxxx --from 草稿/...`（过轨 1、扫破味并落盘；无库跑 `check Cxxx --hygiene --dir 草稿/候选`）-> 记账。
2. **双轨裁决与一轮止损**：机械硬伤当场修；**仅轨 1 卫生码（`[卫生/...]`）强制修一轮复检**（硬破味加 `--strict-flavor` 阻断，`语境复核词`仅提示）；**轨 2 生命力、漂移与熵值默认非阻断，入扫尾或幕末复盘**，防修僵。
3. **双速记账与清熵**：资源与伏笔幕内刷热态；幕末跑 `check <章区> --brief --seams --hygiene` -> 结算总账快照、清微尘态并归档退场人物 -> 授权跨幕才排下幕轻纲，见 [作品管理](references/production.md)。

## 三、四条不可逆底线

1. **原件只读**：生肉 TXT 与参考稿绝不修改。
2. **正文纯净**：禁留粗斜体、反引号、写法说明、工程章号 `Cxxx` 或自检注释。
3. **改前留版**：重写或改超 30% 备至 `正文/旧版/`，长程重构备至 `记忆/归档/`，禁正则盲替。
4. **已发不可逆**：`published_chapter` 以内禁合拆改号，锁稿段不动；未发合章须同步重映射大纲与状态账。

## 四、工具与审改样本

- **确定性工具箱**：[scripts/workbench.py](scripts/workbench.py)（`status` / `init` / `pack` / `stats` / `check` / `adopt` / `split` / `export`）
- **异题材审改对照**（仅审改态抽 1 篇异题材，禁同题材，只借方法）：[证据反转](references/examples/suspense-game.md)｜[职业错位](references/examples/wild-comedy.md)｜[旧物载情](references/examples/epic-spark.md)｜[利益转向](references/examples/history-intrigue.md)｜[冷峻推演](references/examples/cool-mystery.md)
