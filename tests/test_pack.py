#!/usr/bin/env python3
"""Context compiler (pack) tests: cold start, monotonic L0-L4, spoiler isolation, rewrite shielding, budgets, and chained --delta."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from _helpers import run_cli


class PackCompilerTest(unittest.TestCase):
    def test_cold_start_builtin_templates_layers_and_self_checks(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / '模板实测书'
            self.assertEqual(run_cli('-C', str(book), 'init', '--stage', 'seed', '--json').returncode, 0)
            (book / '大纲/全书规划.md').write_text(
                '# 全书规划\n\n### 第1幕 起势（C001-C002）\n- **幕初→幕末状态变更合同**：推 3 日。\n\n'
                '### C001-C003 汇总\n- 不应被当成单章。\n\n'
                '### C001初遇\n- 核心主戏：仓门验封条。\n- **本场召唤清单**：出场人物：周明（冷面）｜关联伏笔：F01\n',
                encoding='utf-8',
            )
            r_cold = run_cli('-C', str(book), 'pack', 'C001', '--json')
            self.assertEqual(r_cold.returncode, 0, r_cold.stderr)
            cd = json.loads(r_cold.stdout)
            self.assertTrue(cd['meta']['cold_start'])
            self.assertFalse(cd['meta']['state_initialized'])
            self.assertNotIn('missing_foreshadowing', cd['meta']['warnings'])
            l4 = {x['id']: x['content'] for x in cd['layers']}['L4_TARGET_OUTLINE']
            self.assertIn('仓门验封条', l4)
            self.assertNotIn('不应被当成单章', l4)
            self.assertEqual(run_cli('-C', str(book), 'pack', 'C001', '--act-start', '0').returncode, 2)
            self.assertEqual(run_cli('-C', str(book), 'pack', 'C001', '--dir', '../outside').returncode, 2)

            # Builtin templates end-to-end: empty bullets stripped, filled values flow cleanly
            book2 = Path(tmp) / '内置模板书'
            self.assertEqual(run_cli('-C', str(book2), 'init', '--stage', 'serial', '--json').returncode, 0)
            for rel, reps in (
                ('设定/风味契约.md', [
                    ('- 进场先看什么、怎样判断、如何组织句子（叙述旁白与角色对白分开定调，换掉专名仍有独特声线）：', '- 进场先看什么、怎样判断、如何组织句子（叙述旁白与角色对白分开定调，换掉专名仍有独特声线）：冷库铁门与热量损耗。'),
                    ('- 跨语域破味词：', '- 跨语域破味词：道友、灵脉'),
                ]),
                ('设定/作品设定.md', [
                    ('- 读者为哪种感受回来，什么会破坏这种乐趣：', '- 读者为哪种感受回来，什么会破坏这种乐趣：第一人称囤货爽。'),
                    ('- 能力、代价和不能越过的限制：', '- 能力、代价和不能越过的限制：冷库不凭空生粮。'),
                    ('- 必要的时间、资源或数值换算：', '- 必要的时间、资源或数值换算：1 吨钢 = 10 热容。'),
                    ('### [规则或势力名称]', '### 吞铁排热铁律'),
                    ('- 在什么条件下起作用：', '- 在什么条件下起作用：排风须畅通。'),
                ]),
                ('设定/人物.md', [('### [姓名]（身份与立场）', '### 许岩（主角）')]),
                ('记忆/状态账.md', [('- 仍然有效的约定与生活微承诺：', '- 仍然有效的约定与生活微承诺：差 15 吨废钢。')]),
                ('大纲/全书规划.md', [
                    ('- 核心主戏：', '- 核心主戏：许岩撬开冷库。'),
                    ('  - 出场人物：', '  - 出场人物：许岩'),
                    ('  - 动用规则与器物：', '  - 动用规则与器物：吞铁排热铁律'),
                    ('  - 状态关注：', '  - 状态关注：排热口冒白烟'),
                ]),
            ):
                p = book2 / rel
                txt = p.read_text(encoding='utf-8')
                for a, b in reps:
                    txt = txt.replace(a, b)
                p.write_text(txt, encoding='utf-8')
            p2 = json.loads(run_cli('-C', str(book2), 'pack', 'C001', '--json').stdout)
            lmap2 = {x['id']: x['content'] for x in p2['layers']}
            self.assertEqual(p2['meta']['warnings'], {})
            self.assertTrue(p2['meta']['has_flavor_contract'])
            self.assertEqual(p2['meta']['flavor_banned_count'], 2)
            self.assertIn('冷库铁门与热量损耗', lmap2['L0_BOOK_CONSTANTS'])
            self.assertIn('第一人称囤货爽', lmap2['L0_BOOK_CONSTANTS'])
            self.assertIn('1 吨钢 = 10 热容', lmap2['L0_BOOK_CONSTANTS'])
            self.assertIn('差 15 吨废钢', lmap2['L1_ACT_STATE'])
            self.assertNotIn('时间锚点', lmap2['L1_ACT_STATE'])
            self.assertIn('### 吞铁排热铁律', lmap2['L3_SUMMONED'])

            # Wrong heading level, empty manifest, single-char guard, and early AI collapsed name warning
            (book2 / '设定/人物.md').write_text(
                '# 人物\n\n## 核心\n\n### 沈砚（主角）\n- 身份：审计。\n\n## 常驻小人物\n| 姓名 | 身份 |\n|---|---|\n| 陆沉 | 路人 |\n',
                encoding='utf-8',
            )
            (book2 / '大纲/全书规划.md').write_text(
                '# 规划\n\n## 第1幕 错层级（C001-C004）\n- 合同。\n\n'
                '### C001\n- 核心主戏：查账。\n- 本场召唤清单：\n  - 出场角色：沈砚、沈\n\n'
                '## C002\n- 核心主戏：错层级章纲。\n\n'
                '### C003\n- 核心主戏：空标签。\n- 本场召唤清单：\n  - 演员表：张三\n',
                encoding='utf-8',
            )
            w1 = json.loads(run_cli('-C', str(book2), 'pack', 'C001', '--json').stdout)['meta']['warnings']
            self.assertIn('沈', w1.get('missing_characters', []))
            self.assertTrue(any('###' in x for x in w1.get('structure_drift', [])))
            self.assertEqual(set(w1.get('ai_collapsed_names', [])), {'沈砚', '陆沉'})
            self.assertTrue(json.loads(run_cli('-C', str(book2), 'pack', 'C002', '--json').stdout)['meta']['warnings'].get('structure_drift'))
            self.assertTrue(json.loads(run_cli('-C', str(book2), 'pack', 'C003', '--json').stdout)['meta']['warnings'].get('empty_manifest'))

    def test_spoiler_isolation_historical_rewrite_foreshadowing_budgets_and_l0_hygiene(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / '隔离与回写书'
            self.assertEqual(run_cli('-C', str(book), 'init', '--stage', 'serial', '--json').returncode, 0)
            (book / '设定/作品设定.md').write_text(
                '# 作品设定\n\n## 创作基因\n- 白话烟火。\n\n## 锁定边界\n- 每年仅加 1 点。\n\n'
                '## 世界刻度\n- 1 两银子 = 1000 文。\n\n## 规则与势力\n### 绝密税则\n- 未召唤不可漏入 L0。\n\n'
                '## 原生样段\n\n他猛地拍了下柜台，笑着说别拿去年那套唬我。\n',
                encoding='utf-8',
            )
            (book / '设定/人物.md').write_text(
                '# 人物\n\n## 核心人物\n### 季禾（主角）\n- 筹码：1 点力量。\n'
                '- 远期演进与未揭底牌（仅构盘可见，不入写手包）：C008 偷走筑基玉简。\n\n'
                '## 归档与退场人物\n| 姓名与称呼 | 退场去向 | 留存关系 |\n|---|---|---|\n| 屠三斤 | C002退场 | 黑鳍旧账 |\n',
                encoding='utf-8',
            )
            old_rows = '\n'.join(f'| 事件{i} | C001 | 杂项 | |' for i in range(1, 19))
            (book / '记忆/状态账.md').write_text(
                '# 状态账\n\n## 本幕热态\n- 截至章号：C008\n\n'
                '## 不可逆总账\n| 事实 | 来源章号 | 持续影响 | 后续变动 |\n|---|---|---|---|\n'
                '| 铜牌背面朝左刻了一道崩口 | C002 | 认主暗记 | |\n'
                + old_rows + '\n| 第8章货主真相 | C008 | C008才揭晓 | |\n\n'
                '## 伏笔台账\n| ID | 铺垫 | 埋设章 | 谁知道 | 预计回收 | 实际回收 |\n|---|---|---|---|---|---|\n'
                '| F01 | 铜牌缺角 | C002 | 读者 | C005-C008 | C008 |\n'
                '| F02 | 已逾期 | C001 | 读者 | 第2-3章 | 待收 |\n'
                '| F03 | 卷级不误报 | C001 | 读者 | 第1卷 | |\n\n'
                '## 阶段快照\n### 截至 C008\n- 关键选择：货主身份曝光。\n',
                encoding='utf-8',
            )
            (book / '大纲/全书规划.md').write_text(
                '# 规划\n\n### 第1幕 首幕（C001-C008）\n- 开始处境：缺货。\n'
                '- 幕初→幕末状态变更合同（预计，仅构盘与幕末 2 章可见）：C008 夺取黑风堂令牌。\n\n'
                '### C001\n- 核心主戏：加点。\n- 本场召唤清单：\n  - 出场人物：季禾\n\n'
                '### C005\n- 核心主戏：核对铜牌。\n- 本场召唤清单：\n  - 出场人物：季禾、屠三斤\n  - 关联伏笔：F01\n  - 状态关注：铜牌\n\n'
                '### C007\n- 核心主戏：幕末入城。\n- 本场召唤清单：\n  - 出场人物：季禾\n',
                encoding='utf-8',
            )
            # Early chapter strips act contract & future cast evolution & unsummoned rule
            d1 = json.loads(run_cli('-C', str(book), 'pack', 'C001', '--json').stdout)
            lm1 = {x['id']: x['content'] for x in d1['layers']}
            self.assertTrue(d1['meta']['act_contract_stripped'])
            self.assertNotIn('夺取黑风堂令牌', lm1['L1_ACT_STATE'])
            self.assertNotIn('偷走筑基玉简', lm1['L3_SUMMONED'])
            self.assertNotIn('绝密税则', lm1['L0_BOOK_CONSTANTS'])
            self.assertTrue(any('二阶套词' in w for w in d1['meta']['warnings'].get('sample_hygiene', [])))

            # Last 2 chapters reveal act contract automatically
            d7 = json.loads(run_cli('-C', str(book), 'pack', 'C007', '--json').stdout)
            self.assertFalse(d7['meta']['act_contract_stripped'])
            self.assertIn('夺取黑风堂令牌', {x['id']: x['content'] for x in d7['layers']}['L1_ACT_STATE'])

            # Populate C001..C008: verify historical rewrite spoiler shield, targeted >15 log recall, archived cast summon, due/overdue FS, hard budget & --no-prose
            for idx in range(1, 9):
                (book / f'正文/C{idx:03d}.md').write_text(
                    f'# 第{idx}章 章{idx}\n\n' + ('老张在仓库点货核对单据。\n\n' * 25) + '作者有话说：求首订！\n',
                    encoding='utf-8',
                )
            dh = json.loads(run_cli('-C', str(book), 'pack', 'C005', '--budget-tokens', '120', '--json').stdout)
            hlm = {x['id']: x['content'] for x in dh['layers']}
            self.assertTrue(dh['meta']['historical_rewrite'] and dh['meta']['over_budget'])
            self.assertGreater(dh['meta']['budget_overflow_tokens'], 0)
            self.assertTrue(dh['meta']['warnings'].get('due_foreshadowing'))
            self.assertEqual(len(dh['meta']['warnings'].get('overdue_foreshadowing', [])), 1)
            self.assertIn('铜牌背面朝左刻了一道崩口', hlm['L1_ACT_STATE'])
            self.assertNotIn('第8章货主真相', hlm['L1_ACT_STATE'])
            self.assertIn('未收·历史回写已遮蔽', hlm['L3_SUMMONED'])
            self.assertIn('屠三斤', hlm['L3_SUMMONED'])
            self.assertNotIn('求首订', hlm['L2_ACT_PROSE'].split('# 第4章')[0])

            # --no-prose omits prose tails; --out writes strictly in 草稿/; takeover exempts L0 2nd-order warning
            d_np = json.loads(run_cli('-C', str(book), 'pack', 'C005', '--no-prose', '--prose-window', '1', '--json').stdout)
            self.assertNotIn('正文末段', {x['id']: x['content'] for x in d_np['layers']}['L2_ACT_PROSE'])
            self.assertEqual(run_cli('-C', str(book), 'pack', 'C005', '--out', '正文/bad.md').returncode, 2)

            (book / 'book.yaml').write_text('published_chapter: 25\n', encoding='utf-8')
            d_tk = json.loads(run_cli('-C', str(book), 'pack', 'C005', '--no-prose', '--json').stdout)
            self.assertFalse(any('二阶套词' in w for w in d_tk['meta']['warnings'].get('sample_hygiene', [])))

    def test_chained_delta_pack_preserves_l1_act_heading_and_avoids_oscillation(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / '链式增量书'
            self.assertEqual(run_cli('-C', str(book), 'init', '--stage', 'serial', '--json').returncode, 0)
            (book / '设定/作品设定.md').write_text(
                '# 船坞\n\n## 创作基因\n- 核心母题与复利主轴：地球玩家手搓方舟。\n\n'
                '## 原生样段\n\n他拧开油桶往泵里倒了半瓢柴油，冲玩家喊了一声开工。\n',
                encoding='utf-8',
            )
            (book / '设定/人物.md').write_text('# 人物\n\n## 核心人物\n### 角色1\n- 立场：活跃。\n', encoding='utf-8')
            (book / '记忆/状态账.md').write_text('# 状态账\n\n## 本幕热态\n- 截至章号：C002\n', encoding='utf-8')
            (book / '大纲/全书规划.md').write_text(
                '# 规划\n\n### 第1幕 首秀（C001-C008）\n- 开始处境：缺人。\n\n'
                + '\n'.join(f'### C00{i}\n- 核心主戏：推进{i}。\n- 本场召唤清单：\n  - 出场人物：角色1\n' for i in range(1, 7)),
                encoding='utf-8',
            )
            p1 = '“啥玩意儿？你管这叫报废件！”老陈拍着铁皮柜子直乐。'
            p2 = '老李低头看表，指针停在三点一刻，门口雨水顺着屋檐滴滴答答往下淌。'
            for idx, title in ((1, '开张'), (2, '招工'), (3, '扩建')):
                (book / f'正文/C{idx:03d}.md').write_text(f'# 第{idx}章 {title}\n\n' + '\n\n'.join([p1, p2] * 35) + '\n', encoding='utf-8')

            # Full C003 -> hot-state changes -> C004 --delta MUST retain ### 第1幕 heading
            self.assertEqual(run_cli('-C', str(book), 'pack', 'C003', '--out', '草稿/pack_C003.md', '--json').returncode, 0)
            (book / '记忆/状态账.md').write_text('# 状态账\n\n## 本幕热态\n- 截至章号：C003\n- 新状态：船壳焊完。\n', encoding='utf-8')
            pk4 = json.loads(run_cli('-C', str(book), 'pack', 'C004', '--delta', '--out', '草稿/pack_C004.md', '--json').stdout)
            self.assertTrue(pk4['meta']['delta_mode'] and not pk4['meta']['delta_fallback'])
            self.assertGreater(pk4['meta']['delta_saved_chars'], 500)
            pk4_txt = (book / '草稿/pack_C004.md').read_text(encoding='utf-8')
            self.assertIn('### 第1幕 首秀（C001-C008）', pk4_txt)
            self.assertIn('船壳焊完', pk4_txt)
            self.assertIn('已读同稿', pk4_txt)

            # Act start falls back cleanly to full pack
            pk1 = json.loads(run_cli('-C', str(book), 'pack', 'C001', '--delta', '--json').stdout)
            self.assertTrue(not pk1['meta']['delta_mode'] and pk1['meta']['delta_fallback'])

            # Adopt C004 & C005, verify C005 & C006 chained --delta stay continuously folded
            (book / '正文/C004.md').write_text('# 第4章 试航\n\n' + '\n\n'.join([p1, p2] * 35) + '\n', encoding='utf-8')
            pk5 = json.loads(run_cli('-C', str(book), 'pack', 'C005', '--delta', '--out', '草稿/pack_C005.md', '--json').stdout)
            self.assertTrue(pk5['meta']['delta_mode'])
            pk5_txt = (book / '草稿/pack_C005.md').read_text(encoding='utf-8')
            self.assertIn('### 第1幕 首秀（C001-C008）\n> 〔同前包未变', pk5_txt)
            self.assertIn('## 本幕热态\n> 〔同前包未变', pk5_txt)
            self.assertIn('已实读同前包', pk5_txt)
            self.assertIn('C002 招工（', pk5_txt)
            self.assertIn('C003 扩建（', pk5_txt)
            self.assertIn('# 第4章 试航', pk5_txt)

            (book / '正文/C005.md').write_text('# 第5章 巡航\n\n' + '\n\n'.join([p1, p2] * 35) + '\n', encoding='utf-8')
            pk6 = json.loads(run_cli('-C', str(book), 'pack', 'C006', '--delta', '--out', '草稿/pack_C006.md', '--json').stdout)
            self.assertTrue(pk6['meta']['delta_mode'])
            pk6_txt = (book / '草稿/pack_C006.md').read_text(encoding='utf-8')
            self.assertIn('## 创作基因\n> 〔同前包未变', pk6_txt)
            self.assertIn('## 原生样段\n> 〔同前包未变', pk6_txt)
            self.assertIn('### 第1幕 首秀（C001-C008）\n> 〔同前包未变', pk6_txt)
            self.assertIn('已实读同前包', pk6_txt)
            self.assertIn('C004 试航（', pk6_txt)
            self.assertIn('# 第5章 巡航', pk6_txt)
            # Explicit --against errors: missing file or missing --delta
            r_ag_miss = run_cli('-C', str(book), 'pack', 'C006', '--delta', '--against', '草稿/不存在.md', '--json')
            self.assertEqual(r_ag_miss.returncode, 2)
            self.assertEqual(json.loads(r_ag_miss.stdout)['error']['code'], 'against_not_found')

            r_ag_nodelta = run_cli('-C', str(book), 'pack', 'C006', '--against', '草稿/pack_C005.md', '--json')
            self.assertEqual(r_ag_nodelta.returncode, 2)
            self.assertEqual(json.loads(r_ag_nodelta.stdout)['error']['code'], 'invalid_args')

    def test_v7_flavor_injection_cold_start_handoff_lint_and_legacy_compat(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / '风味交棒书'
            self.assertEqual(run_cli('-C', str(book), 'init', '--stage', 'seed', '--json').returncode, 0)
            (book / '大纲/全书规划.md').write_text(
                '# 规划\n\n### 第1幕 起势（C001-C004）\n- 处境：雾夜修表。\n\n### C001\n- 核心主戏：来客递表。\n',
                encoding='utf-8',
            )
            (book / '设定/风味契约.md').write_text(
                '# 风味契约\n\n## 叙述目光与实物落点\n- 煤气灯与黄铜齿轮。\n\n'
                '## 破味词禁区\n- 跨语域破味词：老爷子、日内瓦\n\n'
                '## 冷启动质感锚点\n> 煤气表轻轻一跳，提醒着明早黑麦面包只剩干啃。\n',
                encoding='utf-8',
            )
            # 1) Cold start: flavor core + cold-start anchor injected at front of L0
            d_cold = json.loads(run_cli('-C', str(book), 'pack', 'C001', '--json').stdout)
            l0_cold = {x['id']: x['content'] for x in d_cold['layers']}['L0_BOOK_CONSTANTS']
            self.assertTrue(d_cold['meta']['cold_start'])
            self.assertTrue(l0_cold.startswith('## 本书风味契约'))
            self.assertIn('煤气表轻轻一跳', l0_cold)
            self.assertEqual(d_cold['meta']['flavor_banned_count'], 2)

            # 2) Once native samples lock in bible.md, cold-start anchor automatically retires
            (book / '设定/作品设定.md').write_text(
                '# 作品设定\n\n## 创作基因\n- 蒸汽神秘悬疑。\n\n## 原生样段\n\n'
                '### 切片 1（来源：C001）\n雨点斜打在玻璃橱窗上，亚瑟将黄铜起子放回绒布垫，微笑着问来客需要哪一种麻烦。\n',
                encoding='utf-8',
            )
            d_warm = json.loads(run_cli('-C', str(book), 'pack', 'C001', '--json').stdout)
            l0_warm = {x['id']: x['content'] for x in d_warm['layers']}['L0_BOOK_CONSTANTS']
            self.assertFalse(d_warm['meta']['cold_start'])
            self.assertIn('煤气灯与黄铜齿轮', l0_warm)
            self.assertNotIn('煤气表轻轻一跳', l0_warm)
            self.assertIn('已自动交棒折叠', l0_warm)

            # 3) Anti-pattern lint catches positive "多用四字格" while ignoring negative warnings
            (book / '设定/风味契约.md').write_text(
                '# 风味契约\n\n## 叙述目光与实物落点\n- 建议多用四字格与宏大形容词堆满气势。\n\n## 破味词禁区\n- 跨语域破味词：卧槽\n',
                encoding='utf-8',
            )
            w_anti = json.loads(run_cli('-C', str(book), 'pack', 'C001', '--json').stdout)['meta']['warnings']
            self.assertTrue(w_anti.get('flavor_contract'))

            # 4) Legacy v6.x repo without 设定/风味契约.md degrades gracefully with zero errors
            (book / '设定/风味契约.md').unlink()
            r_leg = run_cli('-C', str(book), 'pack', 'C001', '--json')
            self.assertEqual(r_leg.returncode, 0, r_leg.stderr)
            self.assertFalse(json.loads(r_leg.stdout)['meta']['has_flavor_contract'])

            # 5) Watch-only flavor contract counts flavor_watch_count and satisfies lint_flavor_contract
            (book / '设定/风味契约.md').write_text(
                '# 风味契约\n\n## 叙述目光与实物落点\n- 煤气灯。\n\n'
                '## 破味词禁区\n- 语境复核词（可选）：恍惚、老家伙\n',
                encoding='utf-8',
            )
            d_watch = json.loads(run_cli('-C', str(book), 'pack', 'C001', '--json').stdout)
            self.assertEqual(d_watch['meta']['flavor_banned_count'], 0)
            self.assertEqual(d_watch['meta']['flavor_watch_count'], 2)
            self.assertFalse(d_watch['meta']['warnings'].get('flavor_contract'))

            # 6) L0 native sample paragraph thickness follows book.yaml carrier (standard allows ~58 han, mobile warns)
            std_sample_p = '圣米迦勒港的秋雨裹着煤烟，细密地抽打着钟表街的格子橱窗，墙角那只黄铜气压表轻轻往下跳了一格，提醒着屋主今晚的泥煤储备所剩无几了。'
            (book / '设定/作品设定.md').write_text(
                '# 作品设定\n\n## 创作基因\n- 蒸汽神秘悬疑。\n\n## 原生样段\n\n'
                + '\n\n'.join([std_sample_p] * 3)
                + '\n',
                encoding='utf-8',
            )
            (book / 'book.yaml').write_text('title: 灰港\ngenre: 西幻奇幻\ncarrier: standard\nregister: translated\n', encoding='utf-8')
            d_std_s = json.loads(run_cli('-C', str(book), 'pack', 'C001', '--json').stdout)
            self.assertFalse(any('L0样段段均偏厚' in w for w in d_std_s['meta']['warnings'].get('sample_hygiene', [])))

            (book / 'book.yaml').write_text('title: 灰港\ngenre: 西幻奇幻\ncarrier: mobile\nregister: translated\n', encoding='utf-8')
            d_mob_s = json.loads(run_cli('-C', str(book), 'pack', 'C001', '--json').stdout)
            self.assertTrue(any('L0样段段均偏厚' in w for w in d_mob_s['meta']['warnings'].get('sample_hygiene', [])))


if __name__ == '__main__':
    unittest.main()
