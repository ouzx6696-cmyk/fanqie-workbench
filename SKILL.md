---
name: fanqie-workbench
description: >-
  中文网络小说创作、审改与百万字长篇连载操作系统。用于脑洞、书名简介、拆书、起书排纲、锻造单书风味契约、首章起笔、黄金三章、前两万字冲刺、连载续写、跨幕推进、旧稿接管、去 AI 腔精修、掉追读复盘与成稿导出。以通用活人底盘、载体与风味三轴解耦及百章清熵为骨架，支持任意题材独立注入。不用于一般公文、论文、技术文档或单纯提取外部作者量化文风指纹。
license: MIT
compatibility: "Optional deterministic CLI (scripts/workbench.py) requires Python 3.10+ stdlib only; check/stats/pack are read-only on prose; no network."
metadata:
  author: 番茄工作台
  version: "7.0.0"
---

# 番茄工作台

## 一、裁决序与最小加载

**裁决序**：不可逆底线 > 已采用正文事实 > 本书《风味契约》与 `L0` 原生样段 > 构盘设定与默认策略。

| 用户请求 | 建档 | 最小加载入口与停止处 |
|---|---|---|
| 脑洞 / 书名简介 / 拆书 / 排纲 | 按需 | 构盘态：读 [构盘与风味锻造](references/plan.md)，定首章加读开篇，建档加读 [作品管理](references/production.md)，到指定层即停 |
| 首章起笔 / 第一段 / 开头试写 | 零建档 | 写手态：读 [写作基座](references/base.md) + [开头与前两万字](references/opening.md)；先从构盘风味种子表锚定风味 |
| 贴文续段 / 普通续章 / 单章试写 | 按需 | 写手态：只读 [写作基座](references/base.md) + 当章 `pack` 包（`L0` 注入风味契约）；冲前两万字查 [开头与前两万字](references/opening.md) |
| 正式起新书（黄金三章至首幕） | 建档 | 建档并锻造 `设定/风味契约.md` -> 首章走 `base`+`opening`+`pack` -> 逐章 `adopt` 定三章 -> 锁样 `L0` 交棒转 `serial` |
| 去 AI 腔 / 开头救稿 / 精修 / 合章 | 按需 | 审改态：读 [审改手术](references/edit.md)，开头救稿加读 [开头与前两万字](references/opening.md)；未授权改稿只交诊断与证据 |
| 掉追读复盘 / 旧稿接管 / 导出 | 已有库 | 掉追读先审改定位，改纲回构盘；接管、统计与导出读 [作品管理](references/production.md)，无工具不虚称已检 |

**三轴解耦与读写隔离铁律**：
- **母机与风味分离**：[写作基座](references/base.md) 保持题材中立；目光、温度抓手与破味词写入 `设定/风味契约.md`，段长归 `book.yaml` 的 `carrier`，不让未选方向挤进写作。
- **写前物理隔离**：主笔不读审改手册、样章库、远期谜底与旧卷正文；单会话触发轨 1 审改后，下章须重读 `L0` 风味契约与样段重置声线。
- **跨态与并发**：写手可自补本世界毛边，涉因果或事实缺口须回构盘改账并重装 `pack`；多路并发读 [并发与交接](references/dispatch.md)。

## 二、唯一主干闭环与双轨裁决

统一 CLI：`python3 <技能目录>/scripts/workbench.py -C <作品目录> <子命令>`（Windows 用 `uv run python` 或 `py -3`；作品放技能外；全命令支持 `--json`）。

1. **连载主干**：`init --stage seed` 填实 `book.yaml` 与 `设定/风味契约.md` -> 装 `pack Cxxx --out 草稿/pack_Cxxx.md --delta` -> 出候选稿至 `草稿/` 过 5 项快核 -> `adopt Cxxx --from 草稿/...`（过轨 1 红线、扫破味词并 SHA-256 原子落盘 `正文/Cxxx.md`；无库跑 `check Cxxx --hygiene --dir 草稿/候选`）-> 依采用版记账。
2. **双轨裁决与一轮止损**：机械硬伤当场修；**仅轨 1 卫生码（`[卫生/...]`）强制审改定点修一轮复检**（严控破味加 `--strict-flavor`）；**轨 2 生命力与风味、漂移与熵值默认非阻断，入扫尾或幕末复盘**，防抛光修僵。
3. **双速记账与清熵**：资源、微承诺与伏笔幕内刷热态；幕末跑 `check <章区> --brief --seams --hygiene` -> 结算总账快照、清微尘态并归档退场人物 -> 授权跨幕才排下幕轻纲，见 [作品管理](references/production.md)。

## 三、四条不可逆底线

1. **原件只读**：生肉 TXT 与参考稿绝不修改。
2. **正文纯净**：禁留粗斜体、反引号、写法说明、工程章号 `Cxxx` 或自检注释。
3. **改前留版**：重写或改超 30% 备至 `正文/旧版/`，长程重构前备至 `记忆/归档/`，禁正则盲替。
4. **已发不可逆**：`published_chapter` 以内严禁合拆改号，锁稿段不动；未发合章须同步重映射大纲与状态账。

## 四、工具与审改样本

- **确定性工具箱**：[scripts/workbench.py](scripts/workbench.py)（`init` / `pack` / `stats` / `check` / `adopt` / `split` / `export`）
- **异题材审改对照**（仅审改态抽 1 篇异题材，禁同题材，只借方法）：[证据反转](references/examples/suspense-game.md)｜[职业错位](references/examples/wild-comedy.md)｜[旧物载情](references/examples/epic-spark.md)｜[利益转向](references/examples/history-intrigue.md)
