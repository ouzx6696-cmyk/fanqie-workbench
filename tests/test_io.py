#!/usr/bin/env python3
"""Project I/O tests: progressive init, two-pass lossless split, and streaming verified export."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from _helpers import ROOT, run_cli

sys.path.insert(0, str(ROOT / 'scripts'))
from _wb import parse_raw_txt_chapters  # noqa: E402
from _wb import project as wb_project  # noqa: E402
from _wb.fs import WorkbenchError  # noqa: E402


class ProjectIOTest(unittest.TestCase):
    def test_init_progressive_non_overwriting_and_guards(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / '新书'
            r_dry = run_cli('-C', str(book), 'init', '--stage', 'seed', '--dry-run', '--json')
            self.assertEqual(r_dry.returncode, 0, r_dry.stderr)
            self.assertFalse(book.exists())

            r_seed = run_cli('-C', str(book), 'init', '--stage', 'seed', '--json')
            self.assertEqual(r_seed.returncode, 0, r_seed.stderr)
            self.assertEqual(
                set(json.loads(r_seed.stdout)['created_files']),
                {'book.yaml', '设定/风味契约.md', '设定/作品设定.md', '设定/人物.md', '大纲/全书规划.md'},
            )

            bible = book / '设定/作品设定.md'
            bible.write_text('# 自定义设定\n', encoding='utf-8')
            r_ser = run_cli('-C', str(book), 'init', '--stage', 'serial', '--json')
            self.assertEqual(r_ser.returncode, 0, r_ser.stderr)
            sdata = json.loads(r_ser.stdout)
            self.assertIn('设定/作品设定.md', sdata['skipped_files'])
            self.assertEqual(set(sdata['created_files']), {'记忆/状态账.md'})
            self.assertEqual(bible.read_text(encoding='utf-8'), '# 自定义设定\n')

            # Occupied paths, symlink guard, and skill-root rejection
            book2 = Path(tmp) / '占坑书'
            book2.mkdir()
            (book2 / '正文').write_text('not a dir', encoding='utf-8')
            self.assertEqual(run_cli('-C', str(book2), 'init', '--stage', 'seed').returncode, 2)
            book3 = Path(tmp) / '目录占文件书'
            (book3 / '设定/作品设定.md').mkdir(parents=True)
            self.assertEqual(run_cli('-C', str(book3), 'init', '--stage', 'seed').returncode, 2)
            book4 = Path(tmp) / '软链初始化书'
            (book4 / '设定').mkdir(parents=True)
            try:
                os.symlink(book4 / '正文/C001.md', book4 / '设定/作品设定.md')
            except OSError:
                pass
            else:
                self.assertEqual(run_cli('-C', str(book4), 'init', '--stage', 'seed').returncode, 2)
            self.assertEqual(run_cli('-C', str(ROOT), 'init', '--stage', 'seed').returncode, 2)

    def test_split_sequentiality_encodings_duplicates_resets_and_extras(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            book = tmp_p / '切分回归书'
            self.assertEqual(run_cli('-C', str(book), 'init', '--stage', 'serial').returncode, 0)

            raw_a = tmp_p / 'case_a.txt'
            raw_a.write_text(
                '这是卷首简介内容，保留不能丢。\n'
                '第0章 楔子\n楔子里的故事。\n'
                '第一卷 风起\n这是卷首语。\n'
                '第1章 我们是假面小……\n正文第一段。\n第三章写完了他才睡。\nC919 客机起飞了。\n'
                '### 第5章 小标题\n小标题后面的正文。\n'
                '----------------------------------------\n作者有话说：求月票求助力！\n'
                '第２章 感谢你送来的人头；让我大胆胡说一下\n全角数字和分号标题的正文。\n'
                '\ufeff第3章 拼接处带BOM。\n中段带BOM和句号结尾章题的正文。\n'
                '番外一 师父的往事\n师父年轻时候的事。\n'
                '完本感言\n感谢大家一路陪伴。\n',
                encoding='utf-8',
            )
            r_a = run_cli('-C', str(book), 'split', str(raw_a), '--out', '草稿/a', '--strip-notes', '--json')
            self.assertEqual(r_a.returncode, 0, r_a.stdout + r_a.stderr)
            da = json.loads(r_a.stdout)
            self.assertTrue(da['ok'])
            self.assertEqual((da['chapter_count'], da['missing'], da['written']), (3, [], 3))
            for fn in ('楔子.md', '卷01_卷首.md', '番外01.md', '附录01.md'):
                self.assertIn(fn, da['extra_files_written'])
            c1 = (book / '草稿/a/C001.md').read_text(encoding='utf-8')
            self.assertIn('第三章写完了他才睡', c1)
            self.assertIn('C919 客机起飞了', c1)
            self.assertIn('### 第5章 小标题', c1)
            self.assertNotIn('求月票求助力', c1)
            self.assertNotIn('----------------------------------------', c1)

            # Volume reset auto-offset
            raw_b = tmp_p / 'case_b.txt'
            raw_b.write_text(
                '第一卷 启程\n第1章 甲\n内容一。\n第2章 乙\n内容二。\n'
                '第二卷 破局\n第1章 丙\n内容三。\n第2章 丁\n内容四。\n',
                encoding='utf-8',
            )
            db = json.loads(run_cli('-C', str(book), 'split', str(raw_b), '--out', '草稿/b', '--json').stdout)
            self.assertEqual((db['chapter_count'], db['duplicates']), (4, []))
            self.assertTrue(db['volume_resets'])

            # Duplicate refuse / sequential / suffix + empty-dup collapse + empty-ch guard
            raw_dup = tmp_p / 'dup2.txt'
            raw_dup.write_text('第1章 甲\n内容甲。\n第1章 乙\n内容乙。\n第2章 丙\n内容丙。\n', encoding='utf-8')
            r_dry = run_cli('-C', str(book), 'split', str(raw_dup), '--dry-run', '--json')
            self.assertEqual(r_dry.returncode, 1)
            self.assertEqual(len(json.loads(r_dry.stdout)['duplicate_details'][0]['occurrences']), 2)
            self.assertEqual(run_cli('-C', str(book), 'split', str(raw_dup), '--out', '草稿/seq', '--on-duplicate', 'sequential', '--json').returncode, 0)
            self.assertTrue((book / '草稿/seq/C003.md').is_file())
            self.assertEqual(run_cli('-C', str(book), 'split', str(raw_dup), '--out', '草稿/sfx', '--on-duplicate', 'suffix', '--json').returncode, 0)
            self.assertTrue((book / '草稿/sfx/C001b.md').is_file())

            raw_edup = tmp_p / 'edup.txt'
            raw_edup.write_text('第1章 重复空题\n第1章 重复空题\n正文一。\n第2章 正常\n正文二。\n', encoding='utf-8')
            d_ed = json.loads(run_cli('-C', str(book), 'split', str(raw_edup), '--out', '草稿/edup', '--json').stdout)
            self.assertEqual((d_ed['chapter_count'], d_ed['duplicates'], len(d_ed['collapsed_duplicate_headings'])), (2, [], 1))

            raw_em = tmp_p / 'em.txt'
            raw_em.write_text('第1章 空章\n\n第2章 正常\n有内容。\n', encoding='utf-8')
            self.assertEqual(run_cli('-C', str(book), 'split', str(raw_em), '--out', '草稿/eb', '--json').returncode, 1)
            self.assertEqual(run_cli('-C', str(book), 'split', str(raw_em), '--out', '草稿/ea', '--allow-empty', '--json').returncode, 0)

            # UTF-16 BOM, sparse bad-byte UTF-8 recovery, Big5 rejection, GB18030 + gaps + CWD fallback + symlink
            raw_u16 = tmp_p / 'u16.txt'
            raw_u16.write_bytes('第1章 宽字节\n这是宽字节正文。\n'.encode('utf-16'))
            self.assertEqual(json.loads(run_cli('-C', str(book), 'split', str(raw_u16), '--dry-run', '--json').stdout)['encoding'], 'utf-16')

            raw_cor = tmp_p / 'corrupt.txt'
            good_b = ('第1章 坏字节\n' + '这是正常的中文正文句子。\n' * 30).encode('utf-8')
            raw_cor.write_bytes(good_b[:50] + b'\xff' + good_b[50:])
            d_cor = json.loads(run_cli('-C', str(book), 'split', str(raw_cor), '--dry-run', '--json').stdout)
            self.assertEqual(d_cor['encoding'], 'utf-8-sig(recovered)')
            self.assertGreaterEqual(d_cor['garble_count'], 1)

            raw_b5 = tmp_p / 'big5.txt'
            raw_b5.write_bytes(('第一章 繁體測試\n這是一段很長的繁體中文小說內容，用來測試編碼偵測會不會誤判。\n' * 5).encode('big5'))
            r_b5 = run_cli('-C', str(book), 'split', str(raw_b5), '--dry-run', '--json')
            self.assertEqual(r_b5.returncode, 2)
            self.assertIn('Big5', json.loads(r_b5.stdout)['error']['message'])

            raw_gb = tmp_p / 'raw_gb.txt'
            raw_gb_bytes = (
                '简介。\n第0章 楔子\n楔子。\n第一卷 初出\n第一章 起势\n正文一。\nC3 货架\nC4 炸药\n第三章 跳号\n正文三。\n'
            ).encode('gb18030')
            raw_gb.write_bytes(raw_gb_bytes)
            self.assertEqual(run_cli('-C', str(book), 'split', 'raw_gb.txt', '--out', '草稿/gb', '--json', cwd=tmp_p).returncode, 1)
            self.assertEqual(run_cli('-C', str(book), 'split', 'raw_gb.txt', '--out', '草稿/gb', '--allow-gaps', '--json', cwd=tmp_p).returncode, 0)
            self.assertIn('C3 货架', (book / '草稿/gb/C001.md').read_text(encoding='utf-8'))
            self.assertEqual(raw_gb.read_bytes(), raw_gb_bytes)

            (book / '草稿/子目录冲突/C001.md').mkdir(parents=True)
            self.assertEqual(run_cli('-C', str(book), 'split', str(raw_gb), '--out', '草稿/子目录冲突', '--overwrite').returncode, 2)

            sym_dir = book / '草稿/软链测试'
            sym_dir.mkdir(parents=True)
            (book / '正文/C001.md').write_text('# 第1章 原\n\n第一句正文。\n', encoding='utf-8')
            try:
                os.symlink(book / '正文/C001.md', sym_dir / 'C001.md')
            except OSError:
                pass
            else:
                self.assertEqual(run_cli('-C', str(book), 'split', str(raw_gb), '--out', '草稿/软链测试', '--overwrite').returncode, 2)
                self.assertIn('第一句正文', (book / '正文/C001.md').read_text(encoding='utf-8'))

    def test_split_sequential_author_typos_and_prose_guards(self):
        raw = (
            '第1章 正常开篇\n这是第一章正文。\n第99 个方案写得太草率了。\n99章那年大家还没搬出老城。\n'
            '第2章《括号紧贴无空格》\n正文二。\n'
            '第3 漏打章字的标题\n正文三。\n'
            '第4篇 误用篇字代章\n正文四。\n'
            '5章 漏打第字的标题\n正文五。\n'
            '第6章 正常收尾\n正文六。\n'
        )
        res = parse_raw_txt_chapters(raw)
        self.assertEqual([e['chapter'] for e in res['entries']], [1, 2, 3, 4, 5, 6])
        self.assertEqual(res['entries'][1]['title'], '《括号紧贴无空格》')
        self.assertEqual(res['entries'][2]['title'], '漏打章字的标题')
        self.assertEqual(res['entries'][3]['title'], '误用篇字代章')
        self.assertEqual(res['entries'][4]['title'], '漏打第字的标题')

        prose_noise = (
            '第1章 首章\n第2 个想法听起来不错。\n第10 远跳漏章字不是章节。\n20章 远跳漏第字也不是章节。\n第2章 次章\n正文。\n'
        )
        self.assertEqual([e['chapter'] for e in parse_raw_txt_chapters(prose_noise)['entries']], [1, 2])

        # Chinese numerals containing 零 must keep exact chapter numbers (101-103, not 110-130)
        raw_zero = (
            '第一百零一章 破晓\n今日已是我入门的第三天。\n'
            '第一百零二章 试剑\n正文一百零二。\n'
            '第一百零三章 归途\n今日已更两章，求月票\n'
        )
        res_zero = parse_raw_txt_chapters(raw_zero, strip_notes=True)
        self.assertEqual([e['chapter'] for e in res_zero['entries']], [101, 102, 103])
        self.assertIn('今日已是我入门的第三天', res_zero['entries'][0]['body'])
        self.assertNotIn('今日已更两章', res_zero['entries'][2]['body'])

        # --on-duplicate suffix text reports suffix split rather than blocked
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / '后缀文案书'
            book.mkdir()
            raw_dup = book / 'dup.txt'
            raw_dup.write_text('第1章 甲\n正文甲。\n第1章 乙\n正文乙。\n', encoding='utf-8')
            r_sfx = run_cli('-C', str(book), 'split', str(raw_dup), '--on-duplicate', 'suffix', '--dry-run')
            self.assertEqual(r_sfx.returncode, 0, r_sfx.stderr)
            self.assertIn('重复章号按后缀拆分', r_sfx.stdout)
            self.assertNotIn('重复章号拦截', r_sfx.stdout)

    def test_export_preview_extras_suffix_blocking_overwrite_and_verified(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / '完本'
            (book / '正文').mkdir(parents=True)
            (book / '正文/C001.md').write_text('# 破晓\n\n第一句正文。\n', encoding='utf-8')
            (book / '正文/C002.md').write_text('# 第2章 夜雨\n\n第二句正文。\n', encoding='utf-8')
            (book / '正文/楔子.md').write_text('# 楔子\n\n前传正文。\n', encoding='utf-8')
            (book / '正文/番外01.md').write_text('# 番外一\n\n【待补】空着。\n', encoding='utf-8')
            (book / '正文/C002b.md').write_text('# 第2章 副章\n\n遗漏。\n', encoding='utf-8')

            self.assertEqual(run_cli('-C', str(book), 'export', '--preview', '--json').returncode, 2)
            r_sfx = run_cli('-C', str(book), 'export', '--dry-run', '--json')
            self.assertEqual(r_sfx.returncode, 1)
            self.assertEqual(json.loads(r_sfx.stdout)['unexported_suffix_files'], ['C002b.md'])

            r_bad_ex = run_cli('-C', str(book), 'export', '--ignore-suffix', '--include-extras', '--dry-run', '--json')
            self.assertEqual(r_bad_ex.returncode, 1)
            self.assertTrue(json.loads(r_bad_ex.stdout)['bad_extras'])

            (book / '正文/番外01.md').write_text('# 番外一\n\n完整番外正文。\n', encoding='utf-8')
            r_prev = run_cli('-C', str(book), 'export', '--ignore-suffix', '--include-extras', '--preview')
            self.assertEqual(r_prev.returncode, 0, r_prev.stderr)
            self.assertIn('前传正文', r_prev.stdout)
            self.assertIn('第一章 破晓', r_prev.stdout)
            self.assertIn('完整番外正文', r_prev.stdout)

            r_ok = run_cli('-C', str(book), 'export', '--ignore-suffix', '--number-format', 'arabic', '--out', '导出/成稿.txt', '--json')
            self.assertEqual(r_ok.returncode, 0, r_ok.stdout)
            d_ok = json.loads(r_ok.stdout)
            self.assertTrue(d_ok['exported'] and d_ok['verified'])

            # Conflict on existing file fails even in dry-run; --overwrite allowed inside 导出/ only; prose dir blocked
            self.assertEqual(run_cli('-C', str(book), 'export', '--ignore-suffix', '--dry-run', '--json').returncode, 2)
            self.assertEqual(run_cli('-C', str(book), 'export', '--ignore-suffix', '--out', '导出/成稿.txt', '--overwrite').returncode, 0)
            self.assertEqual(run_cli('-C', str(book), 'export', '--ignore-suffix', '--out', '正文/坏导出.txt').returncode, 2)

            # Volume prefaces written by split (卷NN_卷首.md) block export by name
            (book / '正文/卷01_卷首.md').write_text('# 第一卷\n\n卷首引言。\n', encoding='utf-8')
            r_vp = run_cli('-C', str(book), 'export', '--ignore-suffix', '--out', '导出/卷首阻断.txt', '--dry-run', '--json')
            self.assertEqual(r_vp.returncode, 1)
            self.assertEqual(json.loads(r_vp.stdout)['unexported_volume_prefaces'], ['卷01_卷首.md'])
            (book / '正文/卷01_卷首.md').unlink()

            # Read-back verification failure quarantines the output file under .bad
            ns = SimpleNamespace(
                chapters=None, dir=None, out='导出/核验失败.txt', number_format='arabic',
                preview=False, dry_run=False, overwrite=False, allow_outside=False,
                ignore_suffix=True, include_extras=False, no_config=False, json=False,
            )
            orig_read = wb_project.read
            def _corrupt_readback(p: Path) -> str:
                return '损坏的读回内容\n' if p.name == '核验失败.txt' else orig_read(p)
            with mock.patch.object(wb_project, 'read', side_effect=_corrupt_readback):
                with self.assertRaises(WorkbenchError) as cm:
                    wb_project.cmd_export(book, ns)
            self.assertEqual(cm.exception.code, 'export_verify_failed')
            self.assertFalse((book / '导出/核验失败.txt').exists())
            self.assertTrue((book / '导出/核验失败.txt.bad').is_file())


if __name__ == '__main__':
    unittest.main()
