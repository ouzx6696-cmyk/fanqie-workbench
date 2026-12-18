#!/usr/bin/env python3
"""Atomic chapter adoption tests: Track-1 gate, published_chapter lock, backups, receipts, headings, and symlink guards."""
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
from _wb import adopt as wb_adopt  # noqa: E402


class AdoptCommandTest(unittest.TestCase):
    def test_adopt_full_lifecycle_locks_headings_strict_single_and_guards(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / '原子采用书'
            self.assertEqual(run_cli('-C', str(book), 'init', '--stage', 'serial', '--json').returncode, 0)
            (book / 'book.yaml').write_text(
                'title: 船坞\ngenre: 科幻末世\nrhythm: fast\nregister: plain\npublished_chapter: 1\n',
                encoding='utf-8',
            )
            p_ok1 = '“啥玩意儿？你管这叫报废件！”老陈拍着铁皮柜子直乐。'
            p_ok2 = '老李低头看表，指针停在三点一刻，门口雨水顺着屋檐滴滴答答往下淌。'
            for idx, title in ((1, '开张'), (2, '招工')):
                (book / f'正文/C{idx:03d}.md').write_text(
                    f'# 第{idx}章 {title}\n\n' + '\n\n'.join([p_ok1, p_ok2] * 35) + '\n',
                    encoding='utf-8',
                )

            cand_dir = book / '草稿/候选'
            cand_dir.mkdir(parents=True, exist_ok=True)
            body_ok = '\n\n'.join([p_ok1, p_ok2] * 35) + '\n'

            # 1) Dry-run & clean atomic adopt with receipt inside 草稿/
            (cand_dir / 'C003.md').write_text('# 第3章 试航\n\n' + body_ok, encoding='utf-8', newline='\n')
            r_dry = run_cli('-C', str(book), 'adopt', 'C003', '--from', '草稿/候选/C003.md', '--dry-run', '--json')
            self.assertEqual(r_dry.returncode, 0, r_dry.stderr)
            self.assertFalse((book / '正文/C003.md').exists())

            r_ad = run_cli(
                '-C', str(book), 'adopt', 'C003', '--from', '草稿/候选/C003.md',
                '--receipt', '草稿/证据/C003.adopt.json', '--json',
            )
            self.assertEqual(r_ad.returncode, 0, r_ad.stderr)
            d_ad = json.loads(r_ad.stdout)
            self.assertTrue(d_ad['adopted'])
            self.assertEqual(d_ad['candidate_sha256'], d_ad['adopted_sha256'])
            self.assertTrue((book / '正文/C003.md').is_file())
            self.assertTrue((book / '草稿/证据/C003.adopt.json').is_file())

            # 2) published_chapter=1 locks C001 even with --backup-existing
            (cand_dir / 'C001.md').write_text('# 第1章 改\n\n' + body_ok, encoding='utf-8')
            r_pub = run_cli('-C', str(book), 'adopt', 'C001', '--from', '草稿/候选/C001.md', '--backup-existing', '--json')
            self.assertEqual(r_pub.returncode, 2)
            self.assertEqual(json.loads(r_pub.stdout)['error']['code'], 'published_locked')

            # 3) Existing unpublished C002 blocked without --backup-existing, backed up with flag
            (cand_dir / 'C002.md').write_text('# 第2章 改\n\n' + body_ok, encoding='utf-8')
            self.assertEqual(run_cli('-C', str(book), 'adopt', 'C002', '--from', '草稿/候选/C002.md', '--json').returncode, 2)
            r_bak = run_cli('-C', str(book), 'adopt', 'C002', '--from', '草稿/候选/C002.md', '--backup-existing', '--json')
            self.assertEqual(r_bak.returncode, 0, r_bak.stderr)
            self.assertTrue(json.loads(r_bak.stdout)['backup_path'].startswith('正文/旧版/C002_'))

            # 4) Chinese/colon heading + CRLF + BOM + zero-width normalization + --strict-single
            raw_c4 = ('\ufeff# 第四章：巡检\r\n\r\n他喉结滚了滚，拎着扳手走进船舱\u200b。\r\n\r\n' + body_ok.replace('\n', '\r\n')).encode('utf-8')
            (cand_dir / 'C004.md').write_bytes(raw_c4)
            r_ss = run_cli('-C', str(book), 'adopt', 'C004', '--from', '草稿/候选/C004.md', '--strict-single', '--json')
            self.assertEqual(r_ss.returncode, 0, r_ss.stdout + r_ss.stderr)
            d_ss = json.loads(r_ss.stdout)
            self.assertTrue(d_ss['adopted'])
            self.assertEqual([x['match'] for x in d_ss['strict_single_hits']], ['喉结滚了滚'])
            adopted_bytes = (book / '正文/C004.md').read_bytes()
            self.assertNotIn(b'\r\n', adopted_bytes)
            self.assertFalse(adopted_bytes.startswith(b'\xef\xbb\xbf'))
            self.assertNotIn('\u200b', adopted_bytes.decode('utf-8'))

            # 5) Track-1 AI slop & mechanical residue block with exact codes
            (cand_dir / 'C005.md').write_text(
                '# 第5章 废稿\n\n空气仿佛在这一刻凝固了，他指节微微发白，嘴角勾起一抹弧度，鸦雀无声，倒吸一口凉气。\n',
                encoding='utf-8',
            )
            r_bad = run_cli('-C', str(book), 'adopt', 'C005', '--from', '草稿/候选/C005.md', '--json')
            self.assertEqual(r_bad.returncode, 1)
            self.assertFalse((book / '正文/C005.md').exists())
            r_bad_txt = run_cli('-C', str(book), 'adopt', 'C005', '--from', '草稿/候选/C005.md')
            self.assertEqual(r_bad_txt.returncode, 1)
            self.assertIn('[卫生/', r_bad_txt.stdout)
            self.assertNotIn('[hygiene/', r_bad_txt.stdout)

            # Equivalent --dir spelling (relative or absolute) cannot bypass published_chapter lock
            for eq_dir in ('正文/../正文', str((book / '正文').resolve())):
                r_lock_eq = run_cli(
                    '-C', str(book), 'adopt', 'C001', '--dir', eq_dir,
                    '--from', '草稿/候选/C002.md', '--backup-existing', '--json',
                )
                self.assertEqual(r_lock_eq.returncode, 2, eq_dir)
                self.assertEqual(json.loads(r_lock_eq.stdout)['error']['code'], 'published_locked', eq_dir)

            # Receipt write failure degrades to receipt_warning without masking adoption
            (cand_dir / 'C009.md').write_text('# 第9章 回执容错\n\n' + body_ok, encoding='utf-8')
            ns = SimpleNamespace(
                chapter=9, source='草稿/候选/C009.md', dir=None, strict_single=False,
                backup_existing=False, receipt='草稿/证据/C009.adopt.json',
                dry_run=False, ignore_names=None, no_config=False, json=True,
            )
            import io
            buf = io.StringIO()
            with mock.patch.object(wb_adopt, 'atomic_write_text', side_effect=OSError('disk full')):
                with mock.patch('sys.stdout', buf):
                    rc_rec = wb_adopt.cmd_adopt(book, ns)
            self.assertEqual(rc_rec, 0)
            d_rec = json.loads(buf.getvalue())
            self.assertTrue(d_rec['adopted'])
            self.assertIn('receipt_warning', d_rec)
            self.assertTrue((book / '正文/C009.md').is_file())

            (cand_dir / 'C006.md').write_text('# 第6章 残留\n\n正文。\n\nTODO待补\n', encoding='utf-8')
            r_res = run_cli('-C', str(book), 'adopt', 'C006', '--from', '草稿/候选/C006.md', '--json')
            self.assertEqual(r_res.returncode, 1)
            self.assertEqual(json.loads(r_res.stdout)['blockers'][0]['code'], 'residue')

            # 6) Heading mismatch blocked (exit 1)
            (cand_dir / 'C007.md').write_text('# 第9章 错号\n\n' + body_ok, encoding='utf-8')
            r_hm = run_cli('-C', str(book), 'adopt', 'C007', '--from', '草稿/候选/C007.md', '--json')
            self.assertEqual(r_hm.returncode, 1)
            self.assertEqual(json.loads(r_hm.stdout)['error']['code'], 'heading_mismatch')

            # 7) Path security guards: --receipt outside 草稿, --dir 设定, symlink candidate
            r_rec = run_cli('-C', str(book), 'adopt', 'C006', '--from', '草稿/候选/C006.md', '--receipt', '设定/bad.json', '--json')
            self.assertEqual(r_rec.returncode, 2)
            self.assertEqual(json.loads(r_rec.stdout)['error']['code'], 'invalid_receipt_path')

            r_dir = run_cli('-C', str(book), 'adopt', 'C006', '--from', '草稿/候选/C006.md', '--dir', '设定', '--json')
            self.assertEqual(r_dir.returncode, 2)
            self.assertEqual(json.loads(r_dir.stdout)['error']['code'], 'invalid_dest')

            sym_cand = cand_dir / 'C008_link.md'
            try:
                os.symlink(cand_dir / 'C003.md', sym_cand)
            except OSError:
                pass
            else:
                r_sym = run_cli('-C', str(book), 'adopt', 'C008', '--from', '草稿/候选/C008_link.md', '--json')
                self.assertEqual(r_sym.returncode, 2)
                self.assertEqual(json.loads(r_sym.stdout)['error']['code'], 'symlink_blocked')

    def test_v7_adopt_flavor_clash_advisory_and_strict_flavor_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / '采用风味书'
            self.assertEqual(run_cli('-C', str(book), 'init', '--stage', 'serial', '--json').returncode, 0)
            (book / 'book.yaml').write_text(
                'title: 剑冢\ngenre: 东方玄幻\ncarrier: mobile\nrhythm: steady\nregister: archaic\nchapters_dir: 正文\n',
                encoding='utf-8',
            )
            (book / '设定/风味契约.md').write_text(
                '# 风味契约\n\n## 叙述目光与实物落点\n- 血雪湿炭。\n\n## 破味词禁区\n- 跨语域破味词：违背重力、焊死、一息对齐\n',
                encoding='utf-8',
            )
            cand_dir = book / '草稿/候选'
            cand_dir.mkdir(parents=True, exist_ok=True)
            cand_txt = (
                '# 第1章 血雪残碑\n\n雪粒竟违背重力悬在半空，灵剑像焊死在鞘中。\n\n'
                + ('他拎起冷剑油，顺着暗红血雪慢步走向黑曜冻土上的古碑。\n\n' * 20)
            )
            (cand_dir / 'C001.md').write_text(cand_txt, encoding='utf-8')

            # 1) --strict-flavor blocks adoption with exit code 1
            r_blk = run_cli('-C', str(book), 'adopt', 'C001', '--from', '草稿/候选/C001.md', '--strict-flavor', '--json')
            self.assertEqual(r_blk.returncode, 1)
            self.assertFalse((book / '正文/C001.md').exists())
            d_blk = json.loads(r_blk.stdout)
            self.assertEqual([x['match'] for x in d_blk['flavor_clashes']], ['违背重力', '焊死'])
            self.assertEqual({b['track'] for b in d_blk['blockers']}, {'flavor'})

            # 2) Default adopt succeeds (Track-2 advisory) while reporting flavor_clashes clearly
            r_ok = run_cli('-C', str(book), 'adopt', 'C001', '--from', '草稿/候选/C001.md')
            self.assertEqual(r_ok.returncode, 0, r_ok.stdout + r_ok.stderr)
            self.assertTrue((book / '正文/C001.md').is_file())
            self.assertIn('[风味/flavor_clash]', r_ok.stdout)
            self.assertIn('违背重力', r_ok.stdout)

    def test_adopt_flavor_watch_terms_non_blocking_under_strict_flavor(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / '复核过门书'
            self.assertEqual(run_cli('-C', str(book), 'init', '--stage', 'serial', '--json').returncode, 0)
            (book / 'book.yaml').write_text(
                'title: 灰港\ngenre: 西幻奇幻\ncarrier: standard\nrhythm: steady\nregister: translated\nchapters_dir: 正文\n',
                encoding='utf-8',
            )
            (book / '设定/风味契约.md').write_text(
                '# 风味契约\n\n## 叙述目光与实物落点\n- 煤气表与黑钢怀表。\n\n'
                '## 破味词禁区\n'
                '- 跨语域破味词：违背重力\n'
                '- 语境复核词（可选）：老爷子、恍惚\n'
                '- 豁免词：恍惚间\n',
                encoding='utf-8',
            )
            cand_dir = book / '草稿/候选'
            cand_dir.mkdir(parents=True, exist_ok=True)
            body_fill = '格雷厄姆拧小煤气灯阀门，把怀表夹板放到放大镜下细看。\n\n' * 16
            (cand_dir / 'C001.md').write_text(
                '# 第1章 复核放行\n\n他有片刻恍惚，想起恍惚间见过的那位老爷子。\n\n' + body_fill,
                encoding='utf-8',
            )
            r_ok = run_cli('-C', str(book), 'adopt', 'C001', '--from', '草稿/候选/C001.md', '--strict-flavor')
            self.assertEqual(r_ok.returncode, 0, r_ok.stdout + r_ok.stderr)
            self.assertTrue((book / '正文/C001.md').is_file())
            self.assertIn('语境复核', r_ok.stdout)
            self.assertIn('[风味/flavor_clash]', r_ok.stdout)
            self.assertIn('老爷子', r_ok.stdout)


if __name__ == '__main__':
    unittest.main()
