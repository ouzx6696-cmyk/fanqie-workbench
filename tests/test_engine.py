#!/usr/bin/env python3
"""Lightweight engine tests: status lifecycle, routing, cross-genre selection, ENGINE_BRIEFING, revision_guide."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

from _helpers import ROOT, run_cli

sys.path.insert(0, str(ROOT / 'scripts'))
import workbench  # noqa: E402
from _wb import rules as wb_rules  # noqa: E402


class LightweightEngineTest(unittest.TestCase):
    def test_status_lifecycle_stages_and_uninitialized(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / '阶段演进书'

            # 1) Uninitialized directory -> stage='seed', substage='uninitialized', exit 0
            r_uninit = run_cli('-C', str(book), 'status', '--json')
            self.assertEqual(r_uninit.returncode, 0, r_uninit.stderr)
            d0 = json.loads(r_uninit.stdout)
            self.assertEqual((d0['stage'], d0['substage']), ('seed', 'uninitialized'))
            self.assertEqual(d0['next_command'], 'init --stage seed')
            self.assertIn('references/flows/start.md', d0['routing']['required_docs'])

            # 2) After init --stage seed with empty flavor -> stage='seed', substage='config_pending'
            self.assertEqual(run_cli('-C', str(book), 'init', '--stage', 'seed', '--json').returncode, 0)
            d_seed = json.loads(run_cli('-C', str(book), 'status', '--json').stdout)
            self.assertEqual((d_seed['stage'], d_seed['substage']), ('seed', 'config_pending'))

            # 3) Fill flavor & outline -> debut/cold_start
            (book / '设定/风味契约.md').write_text(
                '# 风味契约\n\n## 叙述目光与实物落点\n- 煤气灯与黄铜气压表。\n\n## 破味词禁区\n- 跨语域破味词：老爷子\n',
                encoding='utf-8',
            )
            (book / '大纲/全书规划.md').write_text(
                '# 全书规划\n\n### 第1幕 灰港谜影（C001-C004）\n- 处境：修表铺夜访。\n\n'
                '### C001\n- 核心主戏：来客递表。\n'
                '### C002\n- 核心主戏：验盐霜。\n'
                '### C003\n- 核心主戏：拆暗扣。\n'
                '### C004\n- 核心主戏：入冷库。\n',
                encoding='utf-8',
            )
            d_cold = json.loads(run_cli('-C', str(book), 'status', '--json').stdout)
            self.assertEqual((d_cold['stage'], d_cold['substage']), ('debut', 'cold_start'))
            self.assertEqual(d_cold['routing']['required_docs'], ['references/methods/prose.md', 'references/methods/opening.md'])
            self.assertIn('references/methods/surgery.md', d_cold['routing']['forbidden_docs'])

            # 4) Write C001-C003 without locking samples -> debut/lock_pending
            filler = '亚瑟擦净镜片，把黄铜怀表推回绿呢垫中央，低头核对游丝刻度。\n\n' * 12
            for idx in range(1, 4):
                (book / f'正文/C{idx:03d}.md').write_text(f'# 第{idx}章 章节{idx}\n\n{filler}', encoding='utf-8')
            d_lock = json.loads(run_cli('-C', str(book), 'status', '--json').stdout)
            self.assertEqual((d_lock['stage'], d_lock['substage']), ('debut', 'lock_pending'))

            # 5) Lock native samples + init serial -> debut/sprint_20k (<20,000 han)
            (book / '设定/作品设定.md').write_text(
                '# 作品设定\n\n## 创作基因\n- 蒸汽悬疑。\n\n## 原生样段\n\n'
                '### 切片 1（来源：C001）\n雨点斜打在橱窗外，亚瑟放下铜镊子。\n',
                encoding='utf-8',
            )
            self.assertEqual(run_cli('-C', str(book), 'init', '--stage', 'serial', '--json').returncode, 0)
            d_sprint = json.loads(run_cli('-C', str(book), 'status', '--json').stdout)
            self.assertEqual((d_sprint['stage'], d_sprint['substage']), ('debut', 'sprint_20k'))
            self.assertEqual(d_sprint['progress']['next_cid'], 'C004')

            # 6) Cross 20,000 han -> serial when mid-act (e.g. C005 in C001-C006), act_end when at act_end
            (book / '大纲/全书规划.md').write_text(
                '# 全书规划\n\n### 第1幕 灰港谜影（C001-C006）\n- 处境：修表铺夜访。\n\n'
                + ''.join(f'### C{i:03d}\n- 核心主戏：推进{i}。\n' for i in range(1, 7)),
                encoding='utf-8',
            )
            long_body = '亚瑟擦净镜片，把黄铜怀表推回绿呢垫中央，低头核对游丝刻度。\n\n' * 400
            for idx in (4, 5):
                (book / f'正文/C{idx:03d}.md').write_text(f'# 第{idx}章 章节{idx}\n\n{long_body}', encoding='utf-8')
            (book / '记忆/状态账.md').write_text('## 本幕热态\n- 截至章号与所属卷幕：C005\n', encoding='utf8')
            d_ser = json.loads(run_cli('-C', str(book), 'status', '--json').stdout)
            self.assertEqual((d_ser['stage'], d_ser['substage']), ('serial', ''))
            self.assertEqual(d_ser['routing']['required_docs'], ['references/methods/prose.md'])
            self.assertIn('references/methods/surgery.md', d_ser['routing']['forbidden_docs'])

            (book / '正文/C006.md').write_text(f'# 第6章 收尾\n\n{filler}', encoding='utf-8')
            d_end = json.loads(run_cli('-C', str(book), 'status', '--json').stdout)
            self.assertEqual(d_end['stage'], 'act_end')
            self.assertIn('check C001-C006', d_end['next_command'])

    def test_status_legacy_book_and_pre20k_act_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            # 1) Legacy v6.x book (no 设定/风味契约.md, chapters present) must NOT regress to seed
            leg = Path(tmp) / '旧库兼容书'
            self.assertEqual(run_cli('-C', str(leg), 'init', '--stage', 'serial', '--json').returncode, 0)
            (leg / '设定/风味契约.md').unlink()
            (leg / '设定/作品设定.md').write_text(
                '# 作品设定\n\n## 原生样段\n\n### 切片 1（来源：C001）\n雨点打在铁皮屋檐上，老张放下账本推门而出。\n',
                encoding='utf-8',
            )
            (leg / '大纲/全书规划.md').write_text(
                '# 全书规划\n\n### 第1幕 初幕（C001-C006）\n- 处境：码头盘账。\n\n'
                + ''.join(f'### C{i:03d}\n- 核心主戏：章{i}。\n' for i in range(1, 7)),
                encoding='utf-8',
            )
            filler = '老张在码头核对货单，炭火盆里的松炭劈啪作响。\n\n' * 12
            for idx in range(1, 5):
                (leg / f'正文/C{idx:03d}.md').write_text(f'# 第{idx}章 章节{idx}\n\n{filler}', encoding='utf-8')
            d_leg = json.loads(run_cli('-C', str(leg), 'status', '--json').stdout)
            self.assertEqual((d_leg['stage'], d_leg['substage']), ('debut', 'sprint_20k'))
            self.assertTrue(any('设定/风味契约.md' in g for g in d_leg['gaps']))

            # 2) Pre-20k act end (C001-C004 completed, total_han < 20000) should trigger act_end
            (leg / '大纲/全书规划.md').write_text(
                '# 全书规划\n\n### 第1幕 初幕（C001-C004）\n- 处境：码头盘账。\n\n'
                + ''.join(f'### C{i:03d}\n- 核心主戏：章{i}。\n' for i in range(1, 5)),
                encoding='utf-8',
            )
            d_pre20_end = json.loads(run_cli('-C', str(leg), 'status', '--json').stdout)
            self.assertEqual(d_pre20_end['stage'], 'act_end')
            self.assertIn('check C001-C004', d_pre20_end['next_command'])

    def test_cross_genre_example_selection_and_revision_guide(self):
        ex_susp = wb_rules.select_cross_genre_example('规则悬疑', 'mobile')
        self.assertNotEqual(ex_susp['name'], 'suspense-game.md')

        ex_west = wb_rules.select_cross_genre_example('西幻奇幻', 'standard')
        self.assertNotEqual(ex_west['name'], 'cool-mystery.md')

        ex_urban = wb_rules.select_cross_genre_example('都市脑洞', 'mobile')
        self.assertNotEqual(ex_urban['name'], 'wild-comedy.md')

        ex_hist = wb_rules.select_cross_genre_example('历史权谋', 'mobile')
        self.assertNotEqual(ex_hist['name'], 'history-intrigue.md')

        ex_xuan = wb_rules.select_cross_genre_example('东方玄幻', 'mobile')
        self.assertNotEqual(ex_xuan['name'], 'epic-spark.md')

        ex_urban_std = wb_rules.select_cross_genre_example('都市商战', 'standard')
        self.assertEqual(ex_urban_std['name'], 'cool-mystery.md')

        guide = wb_rules.build_revision_guide(
            [{'code': 'first_order_cliche', 'message': '套话'}, {'code': 'flavor_clash', 'message': '破味'}],
            genre='都市脑洞',
            carrier='standard',
        )
        self.assertEqual(guide['role'], 'editor')
        self.assertEqual([s['code'] for s in guide['surgeries']], ['first_order_cliche', 'flavor_clash'])
        self.assertEqual(guide['recommended_example']['name'], 'cool-mystery.md')

    def test_pack_engine_briefing_preserves_l0_prefix_and_delta(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / '装包简报书'
            self.assertEqual(run_cli('-C', str(book), 'init', '--stage', 'serial', '--json').returncode, 0)
            (book / '设定/风味契约.md').write_text(
                '# 风味契约\n\n## 叙述目光与实物落点\n- 铁皮炉与旧扳手。\n',
                encoding='utf-8',
            )
            (book / '大纲/全书规划.md').write_text(
                '# 规划\n\n### 第1幕 起势（C001-C004）\n- 处境：雨夜站台。\n\n'
                '### C001\n- 核心主戏：修道岔。\n### C002\n- 核心主戏：清积雪。\n',
                encoding='utf-8',
            )
            pk1_json = json.loads(run_cli('-C', str(book), 'pack', 'C001', '--json').stdout)
            l0_1 = {x['id']: x['content'] for x in pk1_json['layers']}['L0_BOOK_CONSTANTS']
            self.assertTrue(l0_1.startswith('## 本书风味契约'))
            self.assertEqual(pk1_json['meta']['routing']['stage'], 'debut')

            self.assertEqual(run_cli('-C', str(book), 'pack', 'C001', '--out', '草稿/pack_C001.md').returncode, 0)
            p1_txt = (book / '草稿/pack_C001.md').read_text(encoding='utf-8')
            self.assertIn('<!-- ENGINE_BRIEFING -->', p1_txt)
            self.assertIn('- 角色：writer｜', p1_txt)
            self.assertNotIn('adopt C001 --from', p1_txt)

            (book / '正文/C001.md').write_text(
                '# 第1章 修道岔\n\n' + ('老马蹲在风雪里拧道岔螺栓。\n\n' * 15),
                encoding='utf-8',
            )
            pk2_res = run_cli('-C', str(book), 'pack', 'C002', '--delta', '--out', '草稿/pack_C002.md', '--json')
            self.assertEqual(pk2_res.returncode, 0, pk2_res.stderr)
            pk2 = json.loads(pk2_res.stdout)
            self.assertTrue(pk2['meta']['delta_mode'])
            p2_txt = (book / '草稿/pack_C002.md').read_text(encoding='utf-8')
            self.assertIn('<!-- ENGINE_BRIEFING -->', p2_txt)
            self.assertIn('<!-- L0_BOOK_CONSTANTS -->\n> 〔整层同前包未变', p2_txt)

    def test_adopt_revision_guide_and_milestone_hints(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / '过门指引书'
            self.assertEqual(run_cli('-C', str(book), 'init', '--stage', 'serial', '--json').returncode, 0)
            (book / 'book.yaml').write_text(
                'title: 测试\ngenre: 规则悬疑\ncarrier: mobile\nrhythm: fast\nchapters_dir: 正文\n',
                encoding='utf-8',
            )
            (book / '大纲/全书规划.md').write_text(
                '# 规划\n\n### 第1幕 初阵（C001-C004）\n- 处境：值夜。\n\n'
                '### C001\n- 核心主戏：初见。\n### C002\n- 核心主戏：查账。\n'
                '### C003\n- 核心主戏：对质。\n### C004\n- 核心主戏：收尾。\n',
                encoding='utf-8',
            )
            cand_dir = book / '草稿/候选'
            cand_dir.mkdir(parents=True, exist_ok=True)
            good_body = '值夜室的电表跳了两下，他拎起手电筒去查配电箱。\n\n' * 16

            # 1) Track-1 blocked -> emits revision_guide excluding same-genre example
            (cand_dir / 'C001_bad.md').write_text(
                '# 第1章 失控\n\n空气仿佛在这一刻凝固，他指节发白，嘴角勾起一抹冷笑。\n\n' + good_body,
                encoding='utf-8',
            )
            r_bad = run_cli('-C', str(book), 'adopt', 'C001', '--from', '草稿/候选/C001_bad.md', '--json')
            self.assertEqual(r_bad.returncode, 1)
            d_bad = json.loads(r_bad.stdout)
            self.assertIsNotNone(d_bad['revision_guide'])
            self.assertNotEqual(d_bad['revision_guide']['recommended_example']['name'], 'suspense-game.md')
            self.assertTrue(d_bad['revision_guide']['surgeries'])

            for i in (1, 2):
                (book / f'正文/C00{i}.md').write_text(f'# 第{i}章 前文\n\n' + good_body, encoding='utf-8')
            # 2) Adopt C003 unlocked -> milestone_hint suggests locking native samples
            (cand_dir / 'C003.md').write_text('# 第3章 对质\n\n' + good_body, encoding='utf-8')
            r_c3 = run_cli('-C', str(book), 'adopt', 'C003', '--from', '草稿/候选/C003.md', '--json')
            self.assertEqual(r_c3.returncode, 0, r_c3.stdout + r_c3.stderr)
            d_c3 = json.loads(r_c3.stdout)
            self.assertTrue(any('原生样段' in h for h in d_c3['milestone_hints']))

            # 3) Adopt C004 (act_end) -> milestone_hint suggests act closing check
            (cand_dir / 'C004.md').write_text('# 第4章 收尾\n\n' + good_body, encoding='utf-8')
            r_c4 = run_cli('-C', str(book), 'adopt', 'C004', '--from', '草稿/候选/C004.md', '--json')
            self.assertEqual(r_c4.returncode, 0, r_c4.stdout + r_c4.stderr)
            d_c4 = json.loads(r_c4.stdout)
            self.assertTrue(any('C001-C004' in h for h in d_c4['milestone_hints']))

    def test_workbench_engine_python_facade(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / 'Python门面测试'
            eng = workbench.WorkbenchEngine(book)
            st0 = eng.status()
            self.assertEqual(st0['stage'], 'seed')
            self.assertEqual(st0['substage'], 'uninitialized')
            self.assertEqual(eng.init(stage='seed'), 0)
            st1 = eng.status()
            self.assertEqual((st1['stage'], st1['substage']), ('seed', 'config_pending'))


if __name__ == '__main__':
    unittest.main()
