#!/usr/bin/env python3
"""Lean automated test suite for scripts/workbench.py (stdlib unittest)."""
from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import workbench  # noqa: E402


class _BookTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.book = Path(self.tmp.name) / 'demo_book'
        for d in ('正文', '设定', '大纲', '记忆', '参考'):
            (self.book / d).mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        self.tmp.cleanup()

    def _run(self, *cli_args: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = workbench.main(['-C', str(self.book), *cli_args])
        return code, out.getvalue(), err.getvalue()

    def _raw(self, name: str, content: str) -> Path:
        p = Path(self.tmp.name) / name
        p.write_text(content, encoding='utf-8')
        return p


class WorkbenchHelpersTest(unittest.TestCase):
    def test_cn_int_dual_count_and_chapter_filenames(self):
        for token, expected in (
            ('一', 1), ('十一', 11), ('一百零五', 105), ('一百十一', 111), ('一百十二', 112),
            ('二百十', 210), ('两百三十四', 234), ('一千零十', 1010), ('一千零十二', 1012), ('007', 7),
        ):
            self.assertEqual(workbench.parse_cn_int(token), expected, token)
        for bad_unit in ('百', '千', '万'):
            self.assertIsNone(workbench.parse_cn_int(bad_unit))
        for n in (1, 10, 105, 9999):
            self.assertEqual(workbench.parse_cn_int(workbench.chinese(n)), n)

        res = workbench.check_chapter('# 第1章 开炉\n\n裴铮举起大锤，“砰！”123块碎渣落地。\n')
        self.assertEqual(res['title'], '开炉')
        self.assertGreater(res['fanqie'], res['han'])

        for fname, exp in (
            ('C001.md', 1), ('第一卷_第012章 破局.md', 12), ('Vol2_009_尾声.md', 9),
            ('【033】换灯.txt', 33), ('第一章破晓.md', 1),
        ):
            self.assertEqual(workbench.chapter_number(Path(fname)), exp, fname)

    def test_split_title_and_plain_title_guard(self):
        self.assertEqual(workbench.split_title('# 第一章 谁敢来？\n正文。')[:2], ('谁敢来？', '正文。'))
        self.assertEqual(workbench.split_title('第一章 退婚？你也配！\n正文。')[0], '退婚？你也配！')
        self.assertEqual(workbench.split_title('第一章破晓\n正文。')[0], '破晓')
        self.assertEqual(workbench.split_title('# 签字，或者赔十四万\n\n冷风灌进脖子。')[:2], ('签字，或者赔十四万', '\n冷风灌进脖子。'))
        self.assertEqual(workbench.split_title('## 残留小标题\n\n正文。')[0], '')
        for prose in ('第一节课下课铃响了，他还趴在桌上！', '第三章的内容…', '第一节 回忆', '第十二章 他说完，'):
            t, body, off = workbench.split_title(prose + '\n他抬起头。')
            self.assertEqual((t, off), ('', 1), prose)
            self.assertIn(prose, body)

    def test_check_chapter_mechanical_detectors_and_scene_breaks(self):
        det = workbench.check_chapter(
            '# C001 测试\n\n'
            '他拿起 `2` 枚硬币，**冷笑**转身，这里有【待补】。\n'
            '## 残留小标题\n'
            '他说\x0c完了，\u2028又停住。\n'
            '他心里嘀咕「不对\n'
            '（全章完，\n'
        )
        self.assertEqual([(h['type'], h['line']) for h in det['hard']], [('residue', 3)])
        self.assertEqual({h['type'] for h in det['hints']}, {'bold', 'markdown_leak', 'punct'})
        self.assertEqual([h['line'] for h in det['hints'] if h['type'] == 'punct'], [6, 7])

        # Lowercase todo/tbd and scene breaks are NOT flagged; empty body is hard blocked
        self.assertEqual(workbench.check_chapter('# 第1章\n\n他扔掉 todo 与 tbd 标签。\n\n* * *\n\n……\n')['hard'], [])
        self.assertEqual(workbench.check_chapter('# 第2章\n\n   \n')['hard'][0]['type'], 'empty')


class WorkbenchCliTest(_BookTestCase):
    def test_skill_root_guard_unknown_cmds_and_book_yaml(self):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(workbench.main(['-C', str(ROOT), 'stats']), 2)
        for removed in ('qa', 'trace', 'audit-refs'):
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as cm:
                    workbench.main(['-C', str(self.book), removed])
                self.assertEqual(cm.exception.code, 2)

        (self.book / 'book.yaml').write_text(
            'title: "死炉\\"开锋\\""\nchapters_dir: 草稿/act_1\nmeta:\n  nested: foo\n', encoding='utf-8'
        )
        cfg = workbench.load_book_config(self.book)
        self.assertEqual((cfg['title'], cfg['chapters_dir']), ('死炉"开锋"', '草稿/act_1'))
        self.assertNotIn('nested', cfg)

        act1 = self.book / '草稿/act_1'
        act1.mkdir(parents=True)
        (act1 / 'C001.md').write_text('# 第1章 起\n\n他推开门。\n', encoding='utf-8')
        c1, o1, _ = self._run('stats', '--json')
        self.assertEqual((c1, json.loads(o1)['chapter_count']), (0, 1))
        (self.book / '正文/C001.md').write_text('# 第1章 正\n\n进门。\n', encoding='utf-8')
        (self.book / '正文/C002.md').write_text('# 第2章 续\n\n关门。\n', encoding='utf-8')
        c2, o2, _ = self._run('stats', '--no-config', '--json')
        self.assertEqual((c2, json.loads(o2)['chapter_count']), (0, 2))

    def test_stats_dual_count_per_chapter_and_stock(self):
        (self.book / 'book.yaml').write_text('published_chapter: C001\ndaily_target: 10\n', encoding='utf-8')
        (self.book / '正文/C001.md').write_text('# 第1章 甲\n\n裴铮砸向铁胎。\n', encoding='utf-8')
        (self.book / '正文/C002.md').write_text('# 第2章 乙\n\n老蒯拉满风箱，地火窜出三尺高！\n', encoding='utf-8')

        code, out, _ = self._run('stats', '--per-chapter', '--json')
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data['chapter_count'], 2)
        self.assertEqual(data['stock']['published'], 1)
        self.assertEqual(data['stock']['continuous_chapters'], 1)
        self.assertEqual([x['cid'] for x in data['per_chapter']], ['C001', 'C002'])

        # daily_target alone triggers stock; non-default --dir does not inherit published_chapter; span + stock flags exit 2; empty halts stock
        (self.book / 'book.yaml').write_text('daily_target: 10\n', encoding='utf-8')
        dc, do, _ = self._run('stats', '--json')
        self.assertEqual((dc, json.loads(do)['stock']['published'], json.loads(do)['stock']['continuous_chapters']), (0, 0, 2))
        act = self.book / '草稿/act_x'
        act.mkdir(parents=True)
        (act / 'C010.md').write_text('# 第10章 孤\n\n独章。\n', encoding='utf-8')
        nc, no, _ = self._run('stats', '--dir', '草稿/act_x', '--json')
        self.assertEqual((nc, json.loads(no)['stock']), (0, None))
        self.assertEqual(self._run('stats', 'C001', '--daily', '10')[0], 2)
        (self.book / '正文/C004.md').write_text('# 第4章 断\n\n四。\n', encoding='utf-8')
        self.assertEqual(self._run('stats', '--json')[0], 1)
        (self.book / '正文/C003.md').write_text('# 第3章 空\n\n  \n', encoding='utf-8')
        (self.book / '正文/C002.md').write_text('# 第2章 停\n\n二。\n', encoding='utf-8')
        self.assertEqual(json.loads(self._run('stats', '--json')[1])['stock']['continuous_chapters'], 2)

    def test_check_non_default_dir_c000_guard_and_seams(self):
        act2 = self.book / '草稿/act_02'
        act2.mkdir(parents=True)
        (act2 / 'C051.md').write_text('# 第51章 起\n\n韩烬砸裂契书。\n* * *\n……\n', encoding='utf-8')
        (act2 / 'C052.md').write_text('# 第52章 承\n\n老耿扛着\u2028风箱进院。\n', encoding='utf-8')

        code, out, _ = self._run('check', '--chapters-dir', '草稿/act_02', '--seams', '--json')
        self.assertEqual(code, 0, out)
        data = json.loads(out)
        self.assertEqual(data['summary']['missing'], [])
        self.assertEqual(data['seams'][0]['tail'], ['韩烬砸裂契书。'])
        self.assertEqual(data['seams'][0]['head'], ['老耿扛着\u2028风箱进院。'])

        # Hard residue exits 1 and --brief omits clean chapters
        (act2 / 'C053.md').write_text('# 第53章 残\n\n这里有 TODO 待补。\n', encoding='utf-8')
        bc, bo, _ = self._run('check', '--dir', '草稿/act_02', '--brief', '--json')
        self.assertEqual(bc, 1)
        self.assertEqual([c['cid'] for c in json.loads(bo)['chapters']], ['C053'])

        # ../ path traversal rejected across commands
        for bad_cmd in (
            ('stats', '--dir', '../outside'),
            ('check', '--dir', '../outside'),
            ('export', '--dir', '../outside'),
            ('split', str(self._raw('t.txt', '第一章 一\n甲\n')), '--out', '../outside'),
        ):
            self.assertEqual(self._run(*bad_cmd)[0], 2)

        (self.book / '正文/C000.md').write_text('# 楔子\n\n雨夜。\n', encoding='utf-8')
        for cmd in ('stats', 'check', 'export'):
            c, _, err = self._run(cmd)
            self.assertEqual(c, 2)
            self.assertIn('章号 0 不纳入章节序列', err)

    def test_export_preview_bare_h1_and_overwrite_guard(self):
        (self.book / '正文/C001.md').write_text('# 少了八十四公分\n\n裴铮举起玄铁重锤。\n', encoding='utf-8')
        (self.book / '正文/C002.md').write_text('第一节课下课铃响了！\n同桌推了他一把。\n', encoding='utf-8')

        p_code, p_out, _ = self._run('export', '--preview')
        self.assertEqual(p_code, 0)
        self.assertIn('第一章 少了八十四公分\n\n裴铮举起玄铁重锤。', p_out)
        self.assertFalse((self.book / '导出').exists())

        self.assertEqual(self._run('export', '--out', '设定/bad.txt')[0], 2)
        self.assertEqual(self._run('export', '--out', '导出/成稿.txt')[0], 0)
        self.assertEqual(self._run('export', '--out', '导出/成稿.txt')[0], 2)
        self.assertEqual(self._run('export', '--out', '导出/成稿.txt', '--overwrite', '--number-format', 'arabic')[0], 0)
        self.assertIn('第1章 少了八十四公分', (self.book / '导出/成稿.txt').read_text('utf-8'))

        raw = self.book / '原稿.txt'
        raw.write_text('原文。', encoding='utf-8')
        self.assertEqual(self._run('export', '--out', '原稿.txt', '--overwrite')[0], 2)
        self.assertEqual(raw.read_text('utf-8'), '原文。')

        ext = Path(self.tmp.name) / 'out.txt'
        self.assertEqual(self._run('export', '--out', str(ext))[0], 2)
        self.assertEqual(self._run('export', '--out', str(ext), '--allow-outside')[0], 0)
        ext.write_text('外部原件。', encoding='utf-8')
        self.assertEqual(self._run('export', '--out', str(ext), '--allow-outside', '--overwrite')[0], 2)
        self.assertEqual(ext.read_text('utf-8'), '外部原件。')

        # Missing chapter or hard residue blocks export and returns 1 in --preview
        (self.book / '正文/C004.md').write_text('# 第4章 缺\n\n四。\n', encoding='utf-8')
        self.assertEqual(self._run('export', '--out', '导出/fail.txt')[0], 1)
        self.assertFalse((self.book / '导出/fail.txt').exists())
        self.assertEqual(self._run('export', '--preview')[0], 1)

    def test_split_gb18030_immutability_heuristics_and_conflict_guards(self):
        raw_txt = Path(self.tmp.name) / 'raw.txt'
        raw_bytes = (
            '序言简介。\n\n第0章 楔子\n雨夜。\n\n第一卷 孤峡起炉\n引言跳过。\n'
            '第一章破晓\n第三节课开始了，\n第一节 回忆\n炉火亮了。\n'
            '第2章开局\n老耿抬来风箱。\n'
        ).encode('gb18030')
        raw_txt.write_bytes(raw_bytes)

        dc, do, _ = self._run('split', str(raw_txt), '--out', '草稿/raw_in', '--dry-run', '--json')
        self.assertEqual(dc, 0)
        dj = json.loads(do)
        self.assertEqual((dj['encoding'], dj['chapter_count'], dj['written']), ('gb18030', 2, 0))
        self.assertEqual(len(dj['zero_chapters']), 1)
        self.assertGreater(dj['volume_preface_han'], 0)
        self.assertFalse((self.book / '草稿/raw_in').exists())

        dt_c, dt_o, _ = self._run('split', str(raw_txt), '--out', '草稿/raw_in', '--dry-run')
        self.assertEqual(dt_c, 0)
        self.assertIn('第0章/楔子跳过', dt_o)
        self.assertIn('卷标后引言跳过', dt_o)

        sc, so, _ = self._run('split', str(raw_txt), '--out', '草稿/raw_in', '--json')
        self.assertEqual(sc, 0)
        self.assertEqual(json.loads(so)['written'], 2)
        self.assertIn('# 第1章 破晓', (self.book / '草稿/raw_in/C001.md').read_text('utf-8'))
        self.assertEqual(raw_txt.read_bytes(), raw_bytes)

        # Duplicate chapter numbers blocked (exit 1, zero writes); --out . and same-chapter-diff-name rejected (exit 2)
        dup_raw = self._raw('dup.txt', '第一章 一\n甲\n第一章 二\n乙\n')
        bc, bo, _ = self._run('split', str(dup_raw), '--out', '草稿/bad', '--json')
        self.assertEqual((bc, json.loads(bo)['written']), (1, 0))
        self.assertFalse((self.book / '草稿/bad').exists())
        self.assertEqual(self._run('split', str(raw_txt), '--out', '.')[0], 2)

        conflict_dir = self.book / '草稿/conflict'
        conflict_dir.mkdir(parents=True)
        (conflict_dir / '第1章.md').write_text('# 第1章 旧\n\n旧。\n', encoding='utf-8')
        self.assertEqual(self._run('split', str(raw_txt), '--out', '草稿/conflict', '--overwrite')[0], 2)

        # Inline volume+chapter, ellipsis in # heading, --overwrite restricted to 草稿/, forbidden dirs, self-overwrite, Skill-dir source, missing exits 1
        inline_raw = self._raw('inline.txt', '第一卷 第一章 破晓\n一。\n# 第2章 等一下……\n二。\n第4章 跳号\n四。\n')
        ic, io_json, _ = self._run('split', str(inline_raw), '--out', '草稿/inline', '--json')
        self.assertEqual(ic, 1)
        ij = json.loads(io_json)
        self.assertEqual((ij['chapter_count'], ij['volume_preface_han'], ij['missing']), (3, 0, [3]))
        self.assertIn('一。', (self.book / '草稿/inline/C001.md').read_text('utf-8'))
        self.assertEqual(self._run('split', str(inline_raw), '--out', '草稿/inline')[0], 2)
        self.assertEqual(self._run('split', str(inline_raw), '--out', '草稿/inline', '--overwrite')[0], 1)

        (self.book / '正文/C001.md').write_text('# 第1章 已有正文\n\n不可覆盖。\n', encoding='utf-8')
        self.assertEqual(self._run('split', str(raw_txt), '--out', '正文', '--overwrite')[0], 2)
        self.assertIn('不可覆盖。', (self.book / '正文/C001.md').read_text('utf-8'))
        for forbidden in ('导出', '设定', '记忆', '大纲', '参考'):
            self.assertEqual(self._run('split', str(raw_txt), '--out', forbidden)[0], 2)
        self.assertEqual(self._run('split', '草稿/inline/C001.md', '--out', '草稿/inline', '--overwrite')[0], 2)
        self.assertEqual(self._run('split', str(ROOT / 'SKILL.md'), '--out', '草稿/s')[0], 2)


if __name__ == '__main__':
    unittest.main()
