#!/usr/bin/env python3
"""Core primitives tests: Chinese numerals, book.yaml edge cases, chapter scan, fs guards, and CLI exit/JSON contracts."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

from _helpers import ROOT, run_cli

sys.path.insert(0, str(ROOT / 'scripts'))
from _wb import AUTHOR_NOTE_RE, WorkbenchError, load_book_config, normalize_register, parse_cn_int, resolve_carrier_tier  # noqa: E402
from _wb.common import is_default_chapters_dir  # noqa: E402
from _wb.fs import assert_no_symlink, atomic_write_text, resolve_drafts_dest  # noqa: E402


class CorePrimitivesTest(unittest.TestCase):
    def test_parse_cn_int_valid_colloquial_and_invalid_forms(self):
        cases = [
            ('12', 12), ('十', 10), ('十一', 11), ('一百十一', 111),
            ('一百零一', 101), ('一百零五', 105), ('二百零三', 203),
            ('一千零一', 1001), ('一千零十二', 1012), ('一万零一', 10001),
            ('一万零二十', 10020), ('一万零一百五', 10150), ('一万零一百零五', 10105),
            ('二零二六', 2026), ('一百五', 150), ('一百一', 110),
            ('二千五', 2500), ('一万五', 15000), ('廿一', 21), ('卅二', 32),
            ('壹拾贰', 12), ('２３', 23),
        ]
        for raw, expected in cases:
            self.assertEqual(parse_cn_int(raw), expected, raw)
        for bad in ('', '一二十', '十十', '零十', '二百三百', '二千零', '万', '²', '2²'):
            self.assertIsNone(parse_cn_int(bad), f'Should reject invalid numeral: {bad}')

        # AUTHOR_NOTE_RE must match actual update notes without eating in-story prose
        for note in (
            '今日已更两章，求月票', '今日已更，求推荐票', '今日已更完', '今日第三更',
            '今日两更', '今日更新完毕', '今日已发两章', '今日已发完', '今日更两章', '今日更一万字',
        ):
            self.assertTrue(bool(AUTHOR_NOTE_RE.match(note)), note)
        for prose in (
            '今日已是我入门的第三天', '今日第一战，绝不能退。', '今日第三场比试开始了。',
            '今日更冷了。', '今日已经更冷了。', '今日更胜昨日。',
            '今日已发现敌踪，速报将军。', '今日已经发生三起命案。', '今日已发出密信。', '今日已新来三名杂役。',
        ):
            self.assertFalse(bool(AUTHOR_NOTE_RE.match(prose)), prose)

        # is_default_chapters_dir normalizes equivalent paths so published lock cannot be bypassed
        class _Args:
            def __init__(self, d: str | None) -> None:
                self.dir = d
        for equiv in (None, '正文', './正文', '正文/', '正文/../正文'):
            self.assertTrue(is_default_chapters_dir(_Args(equiv), {}, equiv or '正文'), repr(equiv))
        self.assertFalse(is_default_chapters_dir(_Args('草稿/候选'), {}, '草稿/候选'))

    def test_book_yaml_indented_nested_unicode_and_bracket_list(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / '配置边界书'
            book.mkdir()
            (book / 'book.yaml').write_text(
                'title:\n'
                '  rhythm: steady\n'
                'genre: 悬疑\n'
                'extra:\n'
                '  rhythm: fast\n'
                '---\n'
                '  ignore_names: [老周, 沉]\n',
                encoding='utf-8',
            )
            cfg1 = load_book_config(book)
            self.assertEqual(cfg1.get('rhythm'), 'steady')
            self.assertEqual(cfg1.get('ignore_names'), '[老周, 沉]')

            (book / 'book.yaml').write_text(
                '  title: ""\n'
                '  extra:\n'
                '    rhythm: fast\n'
                '  rhythm: steady\n'
                'genre: 悬疑\n'
                'published_chapter: C005\n',
                encoding='utf-8',
            )
            cfg2 = load_book_config(book)
            self.assertEqual(cfg2.get('rhythm'), 'steady')
            self.assertEqual(cfg2.get('published_chapter'), 5)

            # Unicode superscript scalar must not raise ValueError
            (book / 'book.yaml').write_text('title: ²\nchapters_dir: 正文\n', encoding='utf-8')
            self.assertEqual(load_book_config(book).get('title'), '²')

            # V7.0 10-key carrier/register parsing & v6.x 9-key backward compatibility
            (book / 'book.yaml').write_text(
                'title: 灰雾\ngenre: 西幻奇幻\ncarrier: standard\nrhythm: steady\nregister: translated\n',
                encoding='utf-8',
            )
            cfg3 = load_book_config(book)
            self.assertEqual(resolve_carrier_tier(cfg3.get('carrier', ''), cfg3.get('rhythm', ''), cfg3.get('genre', '')), 'standard')
            self.assertEqual(normalize_register(cfg3.get('register', ''), cfg3.get('genre', '')), 'translated')
            # Legacy v6.x book.yaml without carrier falls back cleanly
            self.assertEqual(resolve_carrier_tier('', 'fast', '历史'), 'mobile')
            self.assertEqual(resolve_carrier_tier('', 'slow', '历史'), 'standard')
            self.assertEqual(normalize_register('', '硬核科幻'), 'translated')

    def test_fs_atomic_write_drafts_dest_and_symlink_guards(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / '安全原语书'
            (book / '草稿').mkdir(parents=True)
            (book / '设定').mkdir()
            dest = resolve_drafts_dest(book, '草稿/pack_C001.md', label='装包')
            atomic_write_text(dest, '第一行\r\n第二行\r\n')
            self.assertEqual(dest.read_bytes(), '第一行\n第二行\n'.encode('utf-8'))

            with self.assertRaises(WorkbenchError) as cm:
                resolve_drafts_dest(book, '设定/bad.md', label='回执', code='invalid_receipt_path')
            self.assertEqual(cm.exception.code, 'invalid_receipt_path')

            sym = book / '草稿/link.md'
            try:
                os.symlink(book / '设定', sym)
            except OSError:
                pass
            else:
                with self.assertRaises(WorkbenchError) as cm2:
                    assert_no_symlink(book, '草稿/link.md', action='写入')
                self.assertEqual(cm2.exception.code, 'symlink_blocked')

    def test_scan_non_chapter_filtering_heading_mismatch_and_json_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / '扫描与退出码书'
            (book / '正文').mkdir(parents=True)
            (book / '正文/C001.md').write_text(
                '第1章 我们是假面小……\n\nC3 货架上摆着工具。\n……\n※\n----------------------------------------\n',
                encoding='utf-8',
            )
            (book / '正文/C002.md').write_text('# 第7章 错号标题\n\n正文二〇二六。\n', encoding='utf-8')
            (book / '正文/C003.md').write_text('第3章里他死了。\n\n后续正文。\n', encoding='utf-8')
            # Non-chapter files must be ignored safely
            (book / '正文/2026-12-10 日记.md').write_text('日记。\n', encoding='utf-8')
            (book / '正文/1.5 修订.md').write_text('修订。\n', encoding='utf-8')
            (book / '正文/001-旧版.md').write_text('旧版。\n', encoding='utf-8')
            (book / '正文/C000.md').write_text('楔子。\n', encoding='utf-8')

            rc = run_cli('-C', str(book), 'check', '--json')
            self.assertEqual(rc.returncode, 0, rc.stdout + rc.stderr)
            cd = json.loads(rc.stdout)
            self.assertEqual(cd['summary']['chapter_count'], 3)
            self.assertLess(cd['chapters'][0]['fanqie'], 25)
            self.assertIn('heading_number_mismatch', {h['type'] for h in cd['chapters'][1]['hints']})

            # JSON error output on argparse failure & invalid flag combinations
            r_arg = run_cli('-C', str(book), 'check', '--limit', '0', '--json')
            self.assertEqual(r_arg.returncode, 2)
            self.assertEqual(json.loads(r_arg.stdout)['error']['code'], 'invalid_args')

            r_st = run_cli('-C', str(book), 'check', '--strict', '--json')
            self.assertEqual(r_st.returncode, 2)
            self.assertEqual(json.loads(r_st.stdout)['error']['code'], 'invalid_args')

            # Single-directory duplicate chapter returns exit 1 + JSON error
            (book / '正文/第1章.md').write_text('# 第1章 乙\n\n正文。\n', encoding='utf-8')
            r_dup = run_cli('-C', str(book), 'check', '--json')
            self.assertEqual(r_dup.returncode, 1)
            self.assertEqual(json.loads(r_dup.stdout)['error']['code'], 'duplicate_chapter')
            (book / '正文/第1章.md').unlink()

            # Empty chapter causes stats to exit 1
            (book / '正文/C004.md').write_text('# 第4章 空稿\n\n', encoding='utf-8')
            r_em = run_cli('-C', str(book), 'stats', '--json')
            self.assertEqual(r_em.returncode, 1)
            self.assertEqual(json.loads(r_em.stdout)['empty_chapters'], [4])


if __name__ == '__main__':
    unittest.main()
