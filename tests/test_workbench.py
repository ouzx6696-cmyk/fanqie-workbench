#!/usr/bin/env python3
"""Automated regression test suite for scripts/workbench.py (stdlib unittest)."""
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


class WorkbenchHelpersTest(unittest.TestCase):
    def test_cn_int_roundtrip(self):
        cases = [
            ('一', 1),
            ('十', 10),
            ('十一', 11),
            ('二十', 20),
            ('一百零五', 105),
            ('一千零二十', 1020),
            ('两百三十四', 234),
            ('007', 7),
        ]
        for token, expected in cases:
            self.assertEqual(workbench.parse_cn_int(token), expected)
        for n in (1, 10, 11, 20, 105, 1020, 9999):
            self.assertEqual(workbench.parse_cn_int(workbench.chinese(n)), n)

    def test_dual_word_count(self):
        sample = '# 第1章 开炉\n\n裴铮举起大锤，“砰！”三百斤赤煞铁震裂，123块碎渣落地。\n'
        res = workbench.inspect_detailed(sample)
        self.assertEqual(res['title'], '开炉')
        self.assertGreater(res['fanqie'], res['han'])
        self.assertEqual(res['han'], workbench.count_han('裴铮举起大锤砰三百斤赤煞铁震裂块碎渣落地'))

    def test_qa_mechanical_detectors_only(self):
        long_para = '炉火呼啸，赤煞铁胎在铁砧上剧烈震颤。' * 14
        sample = (
            '# C001 测试章\n\n'
            '他拿起 `2` 枚硬币，**冷笑**转身——走——过，这里有【待补】。\n'
            '## 残留小标题\n'
            '- 列表项残留\n'
            f'{long_para}\n'
            '砰。？。\n'
        )
        res = workbench.inspect_detailed(sample, rhythm='fast')
        self.assertEqual([h['type'] for h in res['hard']], ['residue'])
        hint_types = {h['type'] for h in res['hints']}
        self.assertEqual(hint_types, {'bold', 'markdown_leak', 'wall_of_text', 'punct'})

        # Literary prose patterns (cliches, dashes, contrast sentences) belong to Agent reading, not qa
        literary_sample = (
            '# C002 纯文学模式交由实读\n\n'
            '他喉结滚动了一下，指节发白——这不是运气，而是准备。\n'
            '他不是害怕，而是克制；与其说紧张，不如说清醒；这不是试探，而是底线。\n'
            '属于赤铁开锋的壮阔史诗，才刚刚在这座孤岛上掀开第一页血色序幕。\n'
        )
        res_lit = workbench.inspect_detailed(literary_sample, rhythm='steady')
        self.assertEqual(res_lit['hard'], [])
        self.assertEqual(res_lit['hints'], [])

    def test_qa_broken_paragraph_and_unclosed_quotes_or_brackets(self):
        chopped_sample = (
            '# C005 切句残损\n\n'
            '老许清了清嗓子，把一摞厚实的账本连同塑封的‘后厨免责交接卡’\n'
            '拍在红木桌面上，冷声说道：“这页谁签？”\n'
            '旁边掌柜连忙摆手：“这事可不归我管。\n'
            '【获得铜钱+50\n'
            '（全章完）\n'
        )
        res = workbench.inspect_detailed(chopped_sample, rhythm='steady')
        punct_lines = [h['line'] for h in res['hints'] if h['type'] == 'punct']
        self.assertEqual(punct_lines, [3, 5, 6])

    def test_empty_and_garble_blocked_as_hard_residue(self):
        dirty = '# 第10章 脏稿\n\n他被多次<i class="icon icon-uniE003"></i>，而且满地\ufffd残字。\n'
        res = workbench.inspect_detailed(dirty, rhythm='fast')
        self.assertEqual([h['type'] for h in res['hard']], ['residue'])

        empty = '# 第11章 空稿\n\n   \n'
        res_empty = workbench.inspect_detailed(empty, rhythm='fast')
        self.assertEqual([h['type'] for h in res_empty['hard']], ['empty'])

    def test_qa_rhythm_dialogue_and_exclamation_bounds(self):
        prose = '# C001 静夜\n\n' + ('雨点敲在瓦片上，屋檐下灯火微摇，他推开门看向雾港。' * 65)
        fast_res = workbench.inspect_detailed(prose, rhythm='fast')
        slow_res = workbench.inspect_detailed(prose, rhythm='slow')
        self.assertIn('low_dialogue', {h['type'] for h in fast_res['hints']})
        self.assertNotIn('low_dialogue', {h['type'] for h in slow_res['hints']})

        heavy_dlg = '“今日这炉铁胚到底还能不能赶在午时前淬出三纹重剑？”' * 50
        res_hd = workbench.inspect_detailed('# C002 高对话\n\n他站起身。\n' + heavy_dlg + '\n', rhythm='fast')
        self.assertIn('high_dialogue', {h['type'] for h in res_hd['hints']})

        body_hi_excl = '他一剑劈出！火星四溅！众人惊呼！石碑震颤！' * 35
        res_hi = workbench.inspect_detailed('# C003 高密叹号\n\n' + body_hi_excl, rhythm='fast')
        self.assertIn('high_excl', {h['type'] for h in res_hi['hints']})

        long_zero = '# C004 无叹\n\n' + ('炉火照亮了黑漆案面与青石砖阶。' * 160)
        res_z = workbench.inspect_detailed(long_zero, rhythm='steady')
        self.assertIn('zero_excl', {h['type'] for h in res_z['hints']})

    def test_split_title_and_concept_quotes_excluded(self):
        t1, b1, _ = workbench.split_title('# 第一章 谁敢来？\n正文内容。')
        t2, b2, _ = workbench.split_title('第一章 谁敢来！\n正文内容。')
        t3, b3, _ = workbench.split_title('第一章回来了，他推开门。\n第二行。')
        self.assertEqual((t1, b1.strip()), ('谁敢来？', '正文内容。'))
        self.assertEqual((t2, b2.strip()), ('谁敢来！', '正文内容。'))
        self.assertEqual(t3, '')
        self.assertIn('第一章回来了', b3)

        title_bad = '# C001 TODO 未定章题\n\n他盯着桌上那张写着“守夜人”和“青霜”的旧木牌看了一眼，随即收进袖中。'
        res = workbench.inspect_detailed(title_bad, rhythm='fast')
        self.assertTrue(any(h['type'] == 'residue' and h['line'] == 1 for h in res['hard']))
        self.assertEqual(res['quoted_pct'], 0.0)

        spoken = '# C001 真对话\n\n谢明礼皱眉问道：“守夜人什么时候到的？”旁人连忙低声答道：“刚进门。”'
        res_spoken = workbench.inspect_detailed(spoken, rhythm='fast')
        self.assertGreater(res_spoken['quoted_pct'], 20.0)

    def test_fourth_wall_detection_and_expanded_chapter_filenames(self):
        leak = '# 第5章 延续上一幕的危机\n\n他在第3章拿到的钥匙这会儿丢了，全书唯一线索断在眼前。\n'
        res = workbench.inspect_detailed(leak, rhythm='steady')
        fw_hints = [h for h in res['hints'] if h['type'] == 'fourth_wall']
        self.assertEqual(len(fw_hints), 2)

        # In-world legitimate terms (第三章程 / 第一卷宗) must NOT false-trigger
        safe = '# 第5章 验账\n\n他翻开商会第三章程与库房第一卷宗，一笔一笔核对账目。\n'
        res_safe = workbench.inspect_detailed(safe, rhythm='steady')
        self.assertEqual([h for h in res_safe['hints'] if h['type'] == 'fourth_wall'], [])

        # Expanded existing-book filename patterns
        filename_cases = [
            ('C001.md', 1),
            ('第一卷_第012章 破局.md', 12),
            ('卷二-第十五章.txt', 15),
            ('v1_c008.md', 8),
            ('Vol2_009_尾声.md', 9),
            ('[021] 雨夜.md', 21),
            ('【033】换灯.txt', 33),
        ]
        for fname, expected in filename_cases:
            self.assertEqual(workbench.chapter_number(Path(fname)), expected, fname)


class WorkbenchCliFlowTest(unittest.TestCase):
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

    def test_skill_root_guard_and_unknown_subcommands(self):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = workbench.main(['-C', str(ROOT), 'stats'])
        self.assertEqual(code, 2)

        for unknown_cmd in ('init', 'report', 'ingest', 'seam', 'ledger', 'profile', 'check-voice', 'style-drift', 'verify-pack'):
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as cm:
                    workbench.main(['-C', str(self.book), unknown_cmd])
                self.assertEqual(cm.exception.code, 2)

    def test_stats_qa_and_export_lifecycle_with_unified_json_and_guards(self):
        (self.book / 'book.yaml').write_text(
            'title: "死炉\\\"开锋\\\""\nrhythm: fast\npublished_chapter: C001\ndaily_target: 1000\n',
            encoding='utf-8',
        )
        (self.book / '正文/C001.md').write_text(
            '# 第1章 砸契\n\n裴铮举起玄铁重锤砸向赤煞铁胎，火星四溅劈开黑雾。\n',
            encoding='utf-8',
        )
        (self.book / '正文/C002.md').write_text(
            '# 第2章 断炭\n\n老蒯拉满牛皮风箱，地火猛地窜出炉口三尺高！\n',
            encoding='utf-8',
        )

        s_code, s_out, _ = self._run('stats', '--json')
        self.assertEqual(s_code, 0)
        s_data = json.loads(s_out)
        self.assertNotIn('chapters', s_data)
        self.assertEqual(s_data['chapter_count'], 2)
        self.assertNotIn('profile', s_data)
        self.assertEqual(s_data['stock']['published'], 1)
        self.assertEqual(workbench.load_book_config(self.book)['title'], '死炉"开锋"')

        q_code, q_out, _ = self._run('qa', '--json')
        self.assertEqual(q_code, 0)
        q_data = json.loads(q_out)
        self.assertNotIn('chapters', q_data['summary'])
        self.assertEqual(q_data['summary']['chapter_count'], 2)
        self.assertFalse(q_data['summary']['hard_found'])

        # Export inside protected folder fails
        e_prot, _, _ = self._run('export', '--out', '设定/成稿.txt')
        self.assertEqual(e_prot, 2)

        e_code, _, _ = self._run('export', '--out', '导出/成稿.txt')
        self.assertEqual(e_code, 0)
        self.assertIn('第一章 砸契', (self.book / '导出/成稿.txt').read_text(encoding='utf-8'))

        # Duplicate without --overwrite returns 2; with --overwrite returns 0
        e_dup, _, _ = self._run('export', '--out', '导出/成稿.txt')
        self.assertEqual(e_dup, 2)
        e_ovw, _, _ = self._run('export', '--out', '导出/成稿.txt', '--overwrite', '--number-format', 'arabic')
        self.assertEqual(e_ovw, 0)
        self.assertIn('第1章 砸契', (self.book / '导出/成稿.txt').read_text(encoding='utf-8'))

        # Outside export requires --allow-outside
        ext_txt = Path(self.tmp.name) / 'external_bundle.txt'
        e_out_deny, _, _ = self._run('export', '--out', str(ext_txt))
        self.assertEqual(e_out_deny, 2)
        e_out_ok, _, _ = self._run('export', '--out', str(ext_txt), '--allow-outside')
        self.assertEqual(e_out_ok, 0)
        self.assertTrue(ext_txt.is_file())

    def test_stats_profile_and_cross_dir_baseline_compare(self):
        # Human-like baseline chapters C001-C002 in 正文/
        (self.book / '正文/C001.md').write_text(
            '# 第1章 试火\n\n'
            '黑车停在巷口。\n'
            '没动静！\n'
            '陆沉推门下车，随手关上车门，转头看向守门人。\n'
            '老周连忙说道：\n'
            '“掌柜，后院那批铁料刚卸完，账册在这儿。”\n'
            '【锻造熟练度+5】\n',
            encoding='utf-8',
        )
        (self.book / '正文/C002.md').write_text(
            '# 第2章 验契\n\n'
            '刀光一闪！\n'
            '木牌裂成两半，掉在青石台阶上，发出清脆声响。\n'
            '陆沉淡淡道：“拿回去重签。”\n'
            '【声望+10】\n',
            encoding='utf-8',
        )
        # Draft act chapters C003-C004 in 草稿/act_01 with heavier clauses & bare action colons
        draft_act = self.book / '草稿/act_01'
        draft_act.mkdir(parents=True, exist_ok=True)
        (draft_act / 'C003.md').write_text(
            '# 第3章 精装草稿\n\n'
            '两辆涂着深蓝色防锈漆的重型运载马车稳稳停靠在宏伟的青石板广场正中央。\n'
            '穿着织金锦缎长袍的管事抬起右手扶正银丝眼镜框：\n'
            '“按照商会第三十二条核验章程，所有外来矿石必须经过三轮复检方可入库。”\n'
            '【检测到特殊商会事件（当前铜钱余额：520枚；剩余次数：2）】\n'
            '陆沉端起热茶微微一笑，望向远方连绵起伏的群山轮廓。\n',
            encoding='utf-8',
        )
        (draft_act / 'C004.md').write_text(
            '# 第4章 续篇草稿\n\n'
            '清晨六点整的微凉山风吹拂着挂满露珠的铁匠铺青瓦屋檐与铜制风铃。\n'
            '副管事展开一卷烫金羊皮契约文书放到桌角：\n'
            '“今日午时之前必须完成全部三百斤玄铁精胚的交付手续。”\n',
            encoding='utf-8',
        )

        p_code, p_out, _ = self._run('stats', 'C001-C002', '--profile', '--json')
        self.assertEqual(p_code, 0)
        p_json = json.loads(p_out)
        prof = p_json['profile']
        self.assertGreater(prof['narration_sentence']['short_le8_pct'], 20.0)
        self.assertEqual(prof['dialogue']['explicit_tag_pct'], 100.0)
        self.assertEqual(prof['panel']['chapter_end_pct'], 100.0)

        # Compare draft_act C003-C004 against baseline C001-C002 (auto fallback to 正文/)
        c_code, c_out, _ = self._run('stats', 'C003-C004', '--dir', '草稿/act_01', '--compare', 'C001-C002', '--json')
        self.assertEqual(c_code, 0)
        c_json = json.loads(c_out)
        self.assertIn('baseline_profile', c_json)
        cmp = c_json['comparison']
        self.assertGreater(cmp['han_p50_ratio'], 1.2)
        self.assertLess(cmp['short_sent_le8_delta'], -20.0)
        self.assertGreater(c_json['profile']['narration_clause']['long_ge18_pct'], 50.0)
        self.assertEqual(c_json['profile']['dialogue']['explicit_tag_pct'], 0.0)

        # Text mode rendering check
        t_code, t_out, _ = self._run('stats', 'C003-C004', '--dir', '草稿/act_01', '--compare', 'C001-C002')
        self.assertEqual(t_code, 0)
        self.assertIn('结构呼吸画像（对比基准 C001-C002 共 2 章）', t_out)

    def test_isolated_dir_qa_and_custom_chapters_dir(self):
        sub_out = self.book / '草稿/act_05'
        sub_out.mkdir(parents=True, exist_ok=True)
        (sub_out / 'C387.md').write_text(
            '# 第387章 破阵\n\n裴铮拎起玄铁重锤跨入石殿，“谁敢拦我？”守卫连退三步！\n',
            encoding='utf-8',
        )
        (sub_out / 'C388.md').write_text(
            '# 第388章 夺印\n\n老蒯上前收好铜印，“走！”两人翻出高墙。\n',
            encoding='utf-8',
        )
        code, out, _ = self._run('qa', 'C387-C388', '--dir', '草稿/act_05', '--no-config', '--json')
        self.assertEqual(code, 0)
        q_res = json.loads(out)
        self.assertEqual(q_res['summary']['missing'], [])
        self.assertFalse(q_res['summary']['hard_found'])

        (self.book / 'book.yaml').write_text('chapters_dir: 草稿/act_05\n', encoding='utf-8')
        s_code, s_out, _ = self._run('stats', 'C387-C388', '--json')
        self.assertEqual(s_code, 0)
        self.assertEqual(json.loads(s_out)['chapter_count'], 2)

    def test_trace_supports_chapter_range_keywords_and_excludes_old(self):
        for idx in range(1, 5):
            (self.book / f'正文/C{idx:03d}.md').write_text(
                f'# 第{idx}章 试剑\n\n他在第{idx}章握住青霜剑，还剩铜钱{idx}枚。\n',
                encoding='utf-8',
            )
        old_dir = self.book / '正文/旧版'
        old_dir.mkdir(parents=True, exist_ok=True)
        (old_dir / 'C002.md').write_text('# 第2章 旧版\n\n青霜剑旧稿。\n', encoding='utf-8')
        (self.book / '设定/武器.md').write_text('# 武器\n青霜剑别名寒铁刃。\n', encoding='utf-8')

        code, out, _ = self._run('trace', '青霜剑', 'C002-C003', '--json')
        self.assertEqual(code, 0)
        res = json.loads(out)
        self.assertEqual(res['hit_count'], 2)
        self.assertEqual([m['file'] for m in res['matches']], ['正文/C002.md', '正文/C003.md'])

        code_all, out_all, _ = self._run('trace', '青霜剑', '--keyword', '寒铁刃', '--json')
        self.assertEqual(code_all, 0)
        files_all = [m['file'] for m in json.loads(out_all)['matches']]
        self.assertIn('设定/武器.md', files_all)
        self.assertNotIn('正文/旧版/C002.md', files_all)

        code_ch, out_ch, _ = self._run('trace', '青霜剑', '--chapters-only', '--json')
        self.assertEqual(code_ch, 0)
        self.assertEqual(len(json.loads(out_ch)['matches']), 4)

        # trace with explicit --dir AND chapter span filters correctly (e.g. draft act folders)
        draft_act = self.book / '草稿/act_02'
        draft_act.mkdir(parents=True, exist_ok=True)
        for idx in (11, 12, 13):
            (draft_act / f'C{idx:03d}.md').write_text(
                f'# 第{idx}章 演练\n\n青霜剑出鞘。\n【剑意熟练度：{idx}.0%】\n',
                encoding='utf-8',
            )
        code_dr, out_dr, _ = self._run('trace', '--panels', 'C011-C012', '--dir', '草稿/act_02', '--json')
        self.assertEqual(code_dr, 0)
        dr_files = [m['file'] for m in json.loads(out_dr)['matches']]
        self.assertEqual(dr_files, ['草稿/act_02/C011.md', '草稿/act_02/C012.md'])

    def test_chapter_ref_avoids_vitamin_c_and_memory_audit(self):
        (self.book / '正文/C001.md').write_text('# 第1章 试验\n\n他喝下热水。\n', encoding='utf-8')
        (self.book / '设定/规则.md').write_text(
            '# 规则\n每天补充维生素C500毫克，随后登上第十五节车厢去往北站。\n',
            encoding='utf-8',
        )
        (self.book / '大纲/全书规划.md').write_text('# 全书\n计划在 C050 大结局。\n', encoding='utf-8')
        (self.book / '记忆/长线与伏笔.md').write_text(
            '| P001 | 伏笔 | C001 | 读者知 | C030 | 未回收 |\n',
            encoding='utf-8',
        )
        (self.book / '参考/借用.md').write_text(
            '# 拆书借用\n对照样本出处为外部作品 C500。\n',
            encoding='utf-8',
        )
        code_ser, out_ser, _ = self._run('audit-refs', '--mode', 'serialized', '--json')
        self.assertEqual(code_ser, 0, out_ser)
        self.assertEqual(json.loads(out_ser)['overflow_count'], 0)

        code_cmp, out_cmp, _ = self._run('audit-refs', '--mode', 'complete', '--json')
        self.assertEqual(code_cmp, 1)
        cmp_data = json.loads(out_cmp)
        self.assertEqual(cmp_data['overflow_count'], 2)
        self.assertFalse(any('借用' in f['file'] for f in cmp_data['findings']))

    def test_profile_telemetry_phrase_shift_panels_and_book_yaml_warnings(self):
        # 5 baseline chapters with varied length (higher CV), ellipsis breathing, and natural openers
        base_lengths = [1, 2, 3, 2, 4]
        for idx, mult in enumerate(base_lengths, 1):
            body = (
                '“先等等……”老周摆手说道。\n'
                + ('随后他们转身走进后院，只是铁门还没锁好，这些账册都摊在石桌上。\n' * (mult * 3))
                + f'【技能熟练度：大师20.{idx}%+0.1%】\n'
            )
            (self.book / f'正文/C{idx:03d}.md').write_text(f'# 第{idx}章 基准{idx}\n\n{body}', encoding='utf-8')

        # 5 target chapters in draft dir with flat length (low CV), time-stamp openings, and sticker phrase spam
        draft_dir = self.book / '草稿/act_draft'
        draft_dir.mkdir(parents=True, exist_ok=True)
        unique_lines = [
            '他推开码头铁闸，清点了三箱旧铁料。',
            '掌柜翻过泛黄契约，把印泥盒挪到桌角。',
            '巡逻船鸣笛靠岸，工人扛着麻袋走过木桥。',
            '学徒端来两碗热茶，顺手擦净案台水渍。',
            '老账房摘下眼镜，把算盘珠子拨得噼啪响。',
        ]
        for idx in range(6, 11):
            body = (
                f'次日清晨八点，阳光照在街面。\n'
                f'陆沉温和地说道：“第{idx}批货按规矩核验。”\n'
                f'{unique_lines[idx - 6]}\n'
                f'陆沉温和地说道：“其余事宜明日再议。”\n'
                f'【技能熟练度：大师21.{idx - 5}%+0.1%】\n'
            )
            (draft_dir / f'C{idx:03d}.md').write_text(f'# 第{idx}章 样稿{idx}\n\n{body}', encoding='utf-8')

        c_code, c_out, _ = self._run('stats', 'C006-C010', '--dir', '草稿/act_draft', '--compare', 'C001-C005', '--json')
        self.assertEqual(c_code, 0)
        cj = json.loads(c_out)
        self.assertIn('punctuation', cj['profile'])
        self.assertIn('openings', cj['profile'])
        self.assertEqual(cj['profile']['openings']['time_weather_pct'], 100.0)
        self.assertEqual(cj['baseline_profile']['openings']['dialogue_open_pct'], 100.0)
        self.assertLess(cj['comparison']['han_cv_ratio'], 0.5)
        self.assertGreater(cj['comparison']['time_weather_open_delta'], 80.0)
        self.assertIn('phrase_shift', cj)
        over_phrases = [x['phrase'] for x in cj['phrase_shift']['overused_4grams']]
        self.assertTrue(any('温和' in p or '和地说道' in p for p in over_phrases), over_phrases)
        under_openers = [x['opener'] for x in cj['phrase_shift']['underused_openers']]
        self.assertTrue(any(o in under_openers for o in ('随后', '只是', '这些')), under_openers)

        # Chinese numeral date / evening / elapsed-days openings are caught accurately
        cn_open_prof = workbench.compute_rhythm_profile([
            '# 第1章\n\n十月十四日夜里十一点半，港口起雾。\n',
            '# 第2章\n\n五天时间，转眼过去。\n',
            '# 第3章\n\n晚上十点半，老码头黑得像锅底。\n',
            '# 第4章\n\n二号闸门的液压表指针死死顶在红区。\n',
        ])
        self.assertEqual(cn_open_prof['openings']['time_weather_pct'], 75.0)

        # Text rendering includes punctuation, openings, and phrase shift lines
        t_code, t_out, _ = self._run('stats', 'C006-C010', '--dir', '草稿/act_draft', '--compare', 'C001-C005')
        self.assertEqual(t_code, 0)
        self.assertIn('标点呼吸万字', t_out)
        self.assertIn('叹号', t_out)
        self.assertIn('章首起手形态', t_out)
        self.assertIn('过高频复现词', t_out)

        # compute_phrase_shift splits clauses on …… and ； accurately
        ell_base = ['# 第1章\n\n停了一下……随后他推门进去；只是灯还没亮。'] * 5
        ell_cur = ['# 第6章\n\n停了一下……他直接推门进去；屋里一片漆黑。'] * 5
        ell_shift = workbench.compute_phrase_shift(ell_cur, ell_base)
        self.assertIsNotNone(ell_shift)
        ell_under = [x['opener'] for x in ell_shift['underused_openers']]
        self.assertTrue(any(o in ell_under for o in ('随后', '只是')), ell_under)

        # trace --panels with range and optional keyword filter
        p_code, p_out, _ = self._run('trace', '--panels', 'C002-C004', '--json')
        self.assertEqual(p_code, 0)
        pj = json.loads(p_out)
        self.assertTrue(pj['panels_mode'])
        self.assertEqual(pj['hit_count'], 3)
        self.assertEqual([m['file'] for m in pj['matches']], ['正文/C002.md', '正文/C003.md', '正文/C004.md'])

        pk_code, pk_out, _ = self._run('trace', '大师20.3', 'C001-C005', '--panels', '--json')
        self.assertEqual(pk_code, 0)
        self.assertEqual(json.loads(pk_out)['hit_count'], 1)

        # book.yaml non-standard alias key warnings across audit-refs, stats, trace, and export
        (self.book / 'book.yaml').write_text('title: 测试\npace: fast\npublished_through: C003\n', encoding='utf-8')
        a_code, a_out, _ = self._run('audit-refs', '--json')
        self.assertEqual(a_code, 0)
        aj = json.loads(a_out)
        warn_keys = {w['key']: w['suggested'] for w in aj['config_warnings']}
        self.assertEqual(warn_keys.get('pace'), 'rhythm')
        self.assertEqual(warn_keys.get('published_through'), 'published_chapter')

        _, _, s_err = self._run('stats')
        self.assertIn('非标准键名 "pace"', s_err)
        _, _, tr_err = self._run('trace', '--panels', 'C001-C002')
        self.assertIn('非标准键名 "pace"', tr_err)
        _, _, ex_err = self._run('export', 'C001-C002', '--out', '导出/alias_check.txt')
        self.assertIn('非标准键名 "pace"', ex_err)

    def test_four_state_dialogue_chapters_dir_alias_and_audit_summary(self):
        # Chapter mixing all 4 dialogue transition states: 1 period-action inline, 1 period-action prev-line,
        # 1 bare turn, 1 explicit-colon, 1 action-colon -> 5 turns total (40% / 20% / 20% / 20%)
        sample = (
            '# 第1章 四态对白\n\n'
            '她把茶杯搁在桌上。“签吧。”\n'
            '“我凭什么签？”\n'
            '他反手推过一份红头备案折页。\n'
            '“凭这个。”\n'
            '掌柜脸色发白，问道：“这是哪儿来的？”\n'
            '旁边的伙计缩了缩脖子：“我什么都没看见。”\n'
        )
        prof = workbench.compute_rhythm_profile([sample])
        dlg = prof['dialogue']
        self.assertEqual(dlg['turn_count'], 5)
        self.assertEqual(dlg['period_action_pct'], 40.0)
        self.assertEqual(dlg['bare_turn_pct'], 20.0)
        self.assertEqual(dlg['explicit_colon_pct'], 20.0)
        self.assertEqual(dlg['action_colon_pct'], 20.0)
        self.assertEqual(dlg['explicit_tag_pct'], 50.0)
        self.assertAlmostEqual(
            dlg['period_action_pct'] + dlg['bare_turn_pct'] + dlg['explicit_colon_pct'] + dlg['action_colon_pct'],
            100.0,
            places=1,
        )

        # --chapters-dir alias works identically to --dir across stats / qa / audit-refs / export
        alt_dir = self.book / '草稿/act_alias'
        alt_dir.mkdir(parents=True, exist_ok=True)
        (alt_dir / 'C001.md').write_text(sample, encoding='utf-8')
        (alt_dir / 'C002.md').write_text('# 第2章 续接\n\n他合上折页起身离开。\n【声望+10】\n', encoding='utf-8')
        (self.book / '记忆/状态账.md').write_text(
            '# 动态状态账\n'
            '## 一、即时热态\n'
            '- 截至：C002。\n'
            '## 二、长线不可逆后果与唯一里程碑\n'
            '- 里程碑：C001 亮折页，C002 离场。\n'
            '- 异常引用：C009 未落位。\n'
            '## 三、伏笔台账\n'
            '| F01 | 暗线伏笔 | C001 | 读者知 | C050 | 未回收 |\n'
            '## 四、阶段快照\n'
            '### 截至 C002（第1幕快照）\n'
            '- 已确认落袋。\n',
            encoding='utf-8',
        )

        s_code, s_out, _ = self._run('stats', '--chapters-dir', '草稿/act_alias', '--profile', '--json')
        self.assertEqual(s_code, 0)
        sj = json.loads(s_out)
        self.assertEqual(sj['chapter_count'], 2)
        self.assertEqual(sj['profile']['dialogue']['period_action_pct'], 40.0)

        q_code, q_out, _ = self._run('qa', '--chapters-dir', '草稿/act_alias', '--json')
        self.assertEqual(q_code, 0)
        self.assertEqual(json.loads(q_out)['summary']['chapter_count'], 2)

        tr_code, tr_out, _ = self._run('trace', '--panels', '--chapters-dir', '草稿/act_alias', '--json')
        self.assertEqual(tr_code, 0)
        self.assertEqual(json.loads(tr_out)['hit_count'], 1)

        e_code, _, _ = self._run('export', '--chapters-dir', '草稿/act_alias', '--out', '导出/alias_out.txt')
        self.assertEqual(e_code, 0)
        self.assertTrue((self.book / '导出/alias_out.txt').is_file())

        # audit-refs serialized mode skips planned future refs inside ## 三、伏笔台账 (C050)
        # while still catching true overflow in ## 二 (C009); complete mode catches both (2)
        a_code, a_out, _ = self._run('audit-refs', '--chapters-dir', '草稿/act_alias', '--summary', '--json')
        self.assertEqual(a_code, 1)
        aj = json.loads(a_out)
        self.assertEqual(aj['overflow_count'], 1)
        self.assertEqual(aj['findings'][0]['token'], 'C009')
        self.assertEqual(sorted(aj['ref_summary'].keys()), ['C001', 'C002'])
        self.assertEqual(aj['ref_summary']['C001'][0]['file'], '记忆/状态账.md')

        ac_code, ac_out, _ = self._run('audit-refs', '--chapters-dir', '草稿/act_alias', '--mode', 'complete', '--json')
        self.assertEqual(ac_code, 1)
        self.assertEqual(json.loads(ac_out)['overflow_count'], 2)

        # Text rendering of --summary and diagnostic disclaimer
        t_code, t_out, _ = self._run('stats', '--chapters-dir', '草稿/act_alias', '--profile')
        self.assertEqual(t_code, 0)
        self.assertIn('非写作硬指标', t_out)
        self.assertIn('句号动作', t_out)

        at_code, at_out, _ = self._run('audit-refs', '--chapters-dir', '草稿/act_alias', '--summary')
        self.assertEqual(at_code, 1)
        self.assertIn('卷内引用汇总', at_out)

    def test_seams_panel_regression_split_foreshadow_and_raw_txt_split(self):
        # 1. qa --seams detects rewind overlap and time/weather opening
        (self.book / '正文/C001.md').write_text(
            '# 第1章 试炉\n\n韩烬扛起黑铁大锤砸在石案上。\n铁皮契书当场震裂成两截。\n【听火熟练度：45.5%】\n【剩余次数：2】\n',
            encoding='utf-8',
        )
        (self.book / '正文/C002.md').write_text(
            '# 第2章 续接\n\n次日清晨八点，铁皮契书当场震裂成两截，众人面面相觑。\n老耿扛着牛皮风箱走进院子。\n【听火熟练度：42.0%】\n【剩余次数：1】\n',
            encoding='utf-8',
        )
        q_code, q_out, _ = self._run('qa', 'C001-C002', '--seams', '--json')
        self.assertEqual(q_code, 0)
        qj = json.loads(q_out)
        self.assertEqual(len(qj['seams']), 1)
        flags_joined = ' '.join(qj['seams'][0]['flags'])
        self.assertIn('时间或气象起手', flags_joined)
        self.assertIn('重合短语', flags_joined)

        # Text rendering for --seams
        qt_code, qt_out, _ = self._run('qa', 'C001-C002', '--seams')
        self.assertEqual(qt_code, 0)
        self.assertIn('去章题直连接缝预览', qt_out)

        # 2. trace --panels flags monotonic regression on 听火熟练度 (45.5 -> 42.0), ignores volatile 剩余次数 (2 -> 1)
        p_code, p_out, _ = self._run('trace', '--panels', 'C001-C002', '--json')
        self.assertEqual(p_code, 0)
        pj = json.loads(p_out)
        self.assertEqual(len(pj['panel_anomalies']), 1)
        self.assertEqual(pj['panel_anomalies'][0]['metric'], '听火熟练度')

        # 3. audit-refs serialized mode STILL catches overflow in ## 二/四 of split 记忆/长线与伏笔.md while skipping ## 三
        (self.book / '记忆/长线与伏笔.md').write_text(
            '# 长线与伏笔\n'
            '## 二、长线不可逆后果与唯一里程碑\n'
            '- 误写旧号：C018 破炉。\n'
            '## 三、伏笔台账\n'
            '| F01 | 未来回收伏笔 | C001 | 读者知 | C080 | 未回收 |\n'
            '## 四、阶段快照\n'
            '### 截至 C002\n- 正常。\n',
            encoding='utf-8',
        )
        a_code, a_out, _ = self._run('audit-refs', '--mode', 'serialized', '--json')
        self.assertEqual(a_code, 1)
        aj = json.loads(a_out)
        self.assertEqual(aj['overflow_count'], 1)
        self.assertEqual(aj['findings'][0]['token'], 'C018')

        # 4. split subcommand: GB18030 raw TXT dry-run + safe split + source zero-mutation + overwrite guard
        raw_txt = Path(self.tmp.name) / 'raw_book.txt'
        raw_content = (
            '作品简介：这是一本旧书的序言。\n\n'
            '第一卷 孤峡起炉\n\n'
            '第一章 破晓\n炉火亮了，韩烬推开铁门。\n\n'
            '第二章 断炭\n老耿抬来牛皮风箱。\n'
        )
        raw_bytes = raw_content.encode('gb18030')
        raw_txt.write_bytes(raw_bytes)

        sd_code, sd_out, _ = self._run('split', str(raw_txt), '--out', '草稿/raw_in', '--dry-run', '--json')
        self.assertEqual(sd_code, 0)
        sdj = json.loads(sd_out)
        self.assertEqual(sdj['encoding'], 'gb18030')
        self.assertEqual(sdj['chapter_count'], 2)
        self.assertEqual(len(sdj['volumes']), 1)
        self.assertGreater(sdj['preface_han'], 5)
        self.assertFalse((self.book / '草稿/raw_in').exists())

        sp_code, sp_out, _ = self._run('split', str(raw_txt), '--out', '草稿/raw_in', '--json')
        self.assertEqual(sp_code, 0)
        spj = json.loads(sp_out)
        self.assertEqual(spj['written'], 2)
        self.assertTrue((self.book / '草稿/raw_in/C001.md').is_file())
        self.assertIn('# 第1章 破晓', (self.book / '草稿/raw_in/C001.md').read_text(encoding='utf-8'))
        # Raw source untouched byte-for-byte
        self.assertEqual(raw_txt.read_bytes(), raw_bytes)

        # Duplicate write without --overwrite returns 2; with --overwrite returns 0
        sp_dup, _, _ = self._run('split', str(raw_txt), '--out', '草稿/raw_in')
        self.assertEqual(sp_dup, 2)
        sp_ovw, _, _ = self._run('split', str(raw_txt), '--out', '草稿/raw_in', '--overwrite')
        self.assertEqual(sp_ovw, 0)

        # Duplicate chapter numbers in raw TXT are blocked with unified exit code 1 & JSON contract
        bad_raw = Path(self.tmp.name) / 'dup_book.txt'
        bad_raw.write_text('第一章 一\n甲\n第一章 二\n乙\n', encoding='utf-8')
        sb_code, sb_out, _ = self._run('split', str(bad_raw), '--out', '草稿/bad_in', '--json')
        self.assertEqual(sb_code, 1)
        sbj = json.loads(sb_out)
        self.assertEqual(sbj['written'], 0)
        self.assertEqual(sbj['duplicates'], [1])
        self.assertFalse((self.book / '草稿/bad_in').exists())

        # split --out . (book root) is blocked even when source raw TXT lives outside the book
        sr_code, _, _ = self._run('split', str(raw_txt), '--out', '.')
        self.assertEqual(sr_code, 2)

    def test_bare_h1_legal_clause_punct_snippet_and_per_chapter_stats(self):
        # 1. Bare H1 '# 标题' supported cleanly in split_title & export, while '## 副标题' is NOT a title
        t_bare, b_bare, off_bare = workbench.split_title('# 签字，或者赔十四万\n\n冷库冷风灌进脖子。')
        self.assertEqual((t_bare, b_bare.strip(), off_bare), ('签字，或者赔十四万', '冷库冷风灌进脖子。', 2))
        t_h2, _, _ = workbench.split_title('## 残留小标题\n\n正文段落。')
        self.assertEqual(t_h2, '')
        res_bare_todo = workbench.inspect_detailed('# TODO 未定章题\n\n正文内容。', rhythm='fast')
        self.assertTrue(any(h['type'] == 'residue' and h['line'] == 1 for h in res_bare_todo['hard']))

        (self.book / 'book.yaml').write_text('rhythm: layered\n', encoding='utf-8')
        (self.book / '正文/C001.md').write_text(
            '# 少了八十四公分\n\n'
            '按《年度冷链仓储主协议》第七章第十四条与依协议第三章第二款核查，这堵墙算违建。\n'
            '咚。\n',
            encoding='utf-8',
        )
        (self.book / '正文/C002.md').write_text(
            '# 门框后的空腔\n\n'
            '砰。门锁裂开，他在第七章说过的那句话果然应验！\n',
            encoding='utf-8',
        )

        # 2. Legal/contract clauses exempt from fourth_wall; real '他在第七章' caught;
        #    solo '咚。' exempt under layered while inline '砰。' caught with matched snippet
        q_code, q_out, _ = self._run('qa', '--json')
        self.assertEqual(q_code, 0)
        qj = json.loads(q_out)
        c1_hints = qj['chapters'][0]['hints']
        c2_hints = qj['chapters'][1]['hints']
        self.assertEqual(c1_hints, [])
        c2_types = {h['type']: h['message'] for h in c2_hints}
        self.assertIn('fourth_wall', c2_types)
        self.assertIn('第七章', c2_types['fourth_wall'])
        self.assertIn('punct', c2_types)
        self.assertIn('（命中：砰。）', c2_types['punct'])

        # Fast rhythm also exempts cold solo SFX lines and rhythmic '、' chains, while still flagging inline '砰。'
        q_fast_exempt = workbench.inspect_detailed('# 第1章\n\n咚。\n\n啪、啪、啪。\n\n“咚、咚。”他敲响话筒。\n', rhythm='fast')
        self.assertEqual([h['message'] for h in q_fast_exempt['hints'] if h['type'] == 'punct'], [])
        q_fast_inline = workbench.inspect_detailed('# 第1章\n\n砰。门锁裂开！\n', rhythm='fast')
        self.assertEqual([h['message'] for h in q_fast_inline['hints'] if h['type'] == 'punct'], ['第3行标点待复核（命中：砰。）'])

        # Export strips bare H1 cleanly without leaking '# '
        ex_code, _, _ = self._run('export', '--out', '导出/裸标题检查.txt')
        self.assertEqual(ex_code, 0)
        ex_txt = (self.book / '导出/裸标题检查.txt').read_text(encoding='utf-8')
        self.assertIn('第一章 少了八十四公分', ex_txt)
        self.assertNotIn('# 少了八十四公分', ex_txt)

        # 3. stats --per-chapter outputs per-chapter counts in both text and JSON
        st_code, st_txt, _ = self._run('stats', '--per-chapter')
        self.assertEqual(st_code, 0)
        self.assertIn('C001｜', st_txt)
        self.assertIn('C002｜', st_txt)
        sj_code, sj_txt, _ = self._run('stats', '--per-chapter', '--json')
        self.assertEqual(sj_code, 0)
        self.assertEqual([x['cid'] for x in json.loads(sj_txt)['per_chapter']], ['C001', 'C002'])

        # 4. audit-refs serialized mode prints next-chapter phrasing hint on overflow
        (self.book / '记忆/状态账.md').write_text('# 状态账\n- 供 C003 承接。\n', encoding='utf-8')
        ar_code, ar_txt, _ = self._run('audit-refs', '--mode', 'serialized')
        self.assertEqual(ar_code, 1)
        self.assertIn('提示：状态账热态区', ar_txt)

    def test_audit_fixes_regression_suite(self):
        # 1. No-space chapter headings in split and filenames, while ignoring story phrases
        parsed = workbench.parse_raw_txt_chapters(
            '第一章破晓\n第一回合开始了。\n第一章程如下。\n第2章开局\n炉火亮了。\n'
        )
        self.assertEqual([(e['chapter'], e['title']) for e in parsed['entries']], [(1, '破晓'), (2, '开局')])
        self.assertEqual(workbench.chapter_number(Path('第一章破晓.md')), 1)
        self.assertEqual(workbench.chapter_number(Path('第12章破晓.md')), 12)
        self.assertEqual(workbench.split_title('第一章破晓\n正文。')[0], '破晓')

        # 2. audit-refs: ### subheadings inside ## 三、伏笔台账 stay skipped; 第50回合/第30章程 ignored
        (self.book / '正文/C001.md').write_text('# 第1章 试炉\n\n他推开铁门。\n', encoding='utf-8')
        (self.book / '记忆/状态账.md').write_text(
            '# 状态账\n'
            '## 一、热态区\n'
            '- 按协议第30章程办理，第50回合分出胜负。\n'
            '## 三、伏笔台账\n'
            '### 第一卷待收\n'
            '- F01：计划 C050 回收。\n'
            '## 四、阶段快照\n'
            '- 正常截至 C001。\n',
            encoding='utf-8',
        )
        ar_code, ar_out, _ = self._run('audit-refs', '--mode', 'serialized', '--json')
        self.assertEqual(ar_code, 0, ar_out)
        self.assertEqual(json.loads(ar_out)['overflow_count'], 0)

        # 3. trace --panels: Lv./tier/long-line regression, fraction progress exempt, --dir 正文 excludes 旧版/
        old_dir = self.book / '正文/旧版'
        old_dir.mkdir(parents=True, exist_ok=True)
        (old_dir / 'C001.md').write_text('# 第1章 旧\n\n【战力：999】\n', encoding='utf-8')
        long_pad = '说明' * 90
        (self.book / '正文/C001.md').write_text(
            '# 第1章 一\n\n'
            '【技能：Lv.3｜境界：炼气4层｜技能熟练度：大师25.5%+0.1%｜实话听诊 Lv.2 进度：1/2】\n'
            f'【{long_pad}｜隐藏分：80】\n',
            encoding='utf-8',
        )
        (self.book / '正文/C002.md').write_text(
            '# 第2章 二\n\n'
            '【技能：Lv.2｜境界：炼气3层｜技能熟练度：大师21.0%+0.1%｜实话听诊 Lv.3 进度：0/5】\n'
            f'【{long_pad}｜隐藏分：70】\n',
            encoding='utf-8',
        )
        tp_code, tp_out, _ = self._run('trace', '--panels', '--dir', '正文', '--json')
        self.assertEqual(tp_code, 0)
        tpj = json.loads(tp_out)
        self.assertFalse(any('旧版' in m['file'] for m in tpj['matches']))
        reg_metrics = {a['metric'] for a in tpj['panel_anomalies']}
        self.assertEqual(reg_metrics, {'技能', '境界', '技能熟练度', '隐藏分'})

        # 4. qa: inline PUNCT_SFX does not mask unclosed quotes; bare H1 inside body & 「」/《》 caught; multiline RESIDUE
        det = workbench.inspect_detailed(
            '# 第1章 合并\n\n'
            '砰。他喊道：“快跑\n\n'
            '# 门框后的空腔\n\n'
            '他心里嘀咕「不对。\n\n'
            '他翻开《残卷。\n',
            rhythm='fast',
        )
        msgs = [h['message'] for h in det['hints']]
        self.assertTrue(any('命中：砰。' in m for m in msgs), msgs)
        self.assertTrue(any('双引号未闭合' in m for m in msgs), msgs)
        self.assertTrue(any(h['type'] == 'markdown_leak' and h['line'] == 5 for h in det['hints']), det['hints'])
        self.assertTrue(any('直角引号未闭合' in m for m in msgs), msgs)
        self.assertTrue(any('书名号未闭合' in m for m in msgs), msgs)
        self.assertIsNotNone(workbench.RESIDUE.search('正文首行\n```python\npass\n'))

        # 5. Non-default --dir without chapter span starts continuity check from min(found), not 1
        act2 = self.book / '草稿/act_02'
        act2.mkdir(parents=True, exist_ok=True)
        (act2 / 'C051.md').write_text('# 第51章 起\n\n他推开门，风声灌进屋里。\n', encoding='utf-8')
        (act2 / 'C052.md').write_text('# 第52章 承\n\n灶火刚亮，锅盖响了一声。\n', encoding='utf-8')
        q2_code, q2_out, _ = self._run('qa', '--dir', '草稿/act_02', '--json')
        self.assertEqual(q2_code, 0, q2_out)
        self.assertEqual(json.loads(q2_out)['summary']['missing'], [])

        # 6. load_book_config ignores indented nested keys and tab-delimited comments
        (self.book / 'book.yaml').write_text(
            'rhythm: fast\t# 快爽\n'
            'meta:\n'
            '  nested_key: foo\n',
            encoding='utf-8',
        )
        cfg = workbench.load_book_config(self.book)
        self.assertEqual(cfg.get('rhythm'), 'fast')
        self.assertNotIn('nested_key', cfg)

    def test_v110_panel_metrics_scene_breaks_and_profile_fields(self):
        # 1. Panel metrics: fractions keep numerator, thousands commas, 万 scaling, exact volatile keys, per-dir scope
        (self.book / '正文/C001.md').write_text(
            '# 第1章 一\n\n'
            '【经验值：1500/3000｜修为：800｜战力：12000｜真元：500｜寿命：89天｜先天灵根：9】\n'
            f'【{"说明" * 40}】\n'
            f'【短信：{"今晚别回家" * 20}】\n',
            encoding='utf-8',
        )
        (self.book / '正文/C002.md').write_text(
            '# 第2章 二\n\n【经验值：1000/2000｜修为：1,200｜战力：3.5万｜真元：300｜寿命：80天｜先天灵根：7】\n',
            encoding='utf-8',
        )
        (self.book / '草稿').mkdir(parents=True, exist_ok=True)
        (self.book / '草稿/C003.md').write_text('# 第3章 三\n\n【修为：100】\n', encoding='utf-8')
        tp_code, tp_out, _ = self._run('trace', '--panels', '--dir', '正文', '--dir', '草稿', '--json')
        self.assertEqual(tp_code, 0)
        tpj = json.loads(tp_out)
        self.assertEqual({a['metric'] for a in tpj['panel_anomalies']}, {'经验值', '真元', '先天灵根'})
        exp = next(a for a in tpj['panel_anomalies'] if a['metric'] == '经验值')
        self.assertEqual((exp['prev_value'], exp['cur_value']), (1500.0, 1000.0))
        self.assertEqual([(lp['file'], lp['line']) for lp in tpj['long_panels']], [('正文/C001.md', 4)])

        # 2. Scene-break lines are neither markdown/bold leaks nor rhythm context
        det = workbench.inspect_detailed(
            '# 第4章 切\n\n他推门进去。\n\n* * *\n\n** **\n\n- - -\n\n……\n\n她回头看了一眼。\n', rhythm='fast'
        )
        self.assertEqual(det['hints'], [])
        rh = workbench._scan_chapter_rhythm('# 第5章 切\n\n“你好。”\n\n* * *\n\n“走吧。”\n\n……\n\n“嗯。”\n')
        self.assertEqual((rh['period_action'], rh['bare_turn'], rh['ellipsis']), (0, 3, 0))

        # 3. Profile: long_ge60_pct and orthogonal standalone_pct (four states still sum to 100)
        long_para = '他把扳手压进轮毂缝里，手腕一拧，锈死的螺母发出一声闷响，整条街的狗都跟着叫了起来，没人出来看。' * 2
        prof = workbench.compute_rhythm_profile([
            '# 第6章 段\n\n'
            f'{long_para}\n\n'
            '他抬头。“谁？”\n\n'
            '“我。”\n\n'
            '他大骂：“滚！”\n\n'
            '她吩咐：“关门。”\n\n'
            '墙上写着：“禁止停车。”\n\n'
            '她憋了半天才挤出一句：“行。”\n'
        ])
        self.assertAlmostEqual(prof['paragraph']['long_ge60_pct'], round(100 / 7, 1))
        d = prof['dialogue']
        self.assertAlmostEqual(d['standalone_pct'], round(100 / 6, 1))
        self.assertEqual(d['action_colon_pct'], 0.0)
        self.assertAlmostEqual(
            d['period_action_pct'] + d['bare_turn_pct'] + d['explicit_colon_pct'] + d['action_colon_pct'], 100.0, delta=0.2
        )

        # 4. Fourth-wall: ledger/theatre senses exempt, real meta phrasing still caught
        for ok in ('本卷账目对不上。', '上一幕戏还没唱完。', '本幕剧到此为止。'):
            self.assertIsNone(workbench.FOURTH_WALL_RE.search(ok), ok)
        for bad in ('本章剧情到此结束。', '本卷剧情高潮。'):
            self.assertIsNotNone(workbench.FOURTH_WALL_RE.search(bad), bad)

        # 5. Low-dialogue hint no longer equates low dialogue with battle-report prose
        low = workbench.inspect_detailed('# 第7章 静\n\n' + '他把铁皮剪开，压平，再敲出一道边。\n\n' * 80, rhythm='fast')
        msg = next(h['message'] for h in low['hints'] if h['type'] == 'low_dialogue')
        self.assertIn('不等于战报腔', msg)


class WorkbenchAuditV111Test(unittest.TestCase):
    """Regression tests for the v1.1 CLI audit (title/split heuristics, export/split guards, trace order)."""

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

    def test_p0_1_heading_less_prose_line_is_not_title(self):
        for prose in ('第一节课下课铃响了，他还趴在桌上！', '第三章的内容…', '第一节 回忆', '第三章说完了！', '第三章的事'):
            t, body, off = workbench.split_title(prose + '\n他抬起头。')
            self.assertEqual((t, off), ('', 1), prose)
            self.assertIn(prose, body)
        self.assertEqual(workbench.split_title('# 第一节 回忆\n正文。')[0], '回忆')
        self.assertEqual(workbench.split_title('第一章 谁敢来！\n正文。')[0], '谁敢来！')
        self.assertEqual(workbench.split_title('第一章破晓\n正文。')[0], '破晓')
        self.assertEqual(workbench.split_title('第十二章 重生，回到十八岁\n正文。')[0], '重生，回到十八岁')
        self.assertEqual(workbench.split_title('第十二章 他说完，\n正文。')[0], '')
        (self.book / '正文/C001.md').write_text('第一节课下课铃响了，他还趴在桌上！\n同桌推了他一把。\n', encoding='utf-8')
        code, _, _ = self._run('export', '--out', '导出/a.txt')
        self.assertEqual(code, 0)
        self.assertTrue((self.book / '导出/a.txt').read_text(encoding='utf-8').startswith('第一章\n\n第一节课下课铃响了，'))

    def test_p0_2_split_ignores_prose_lines_with_chapter_tokens(self):
        parsed = workbench.parse_raw_txt_chapters(
            '第一章破晓\n第三节课开始了，\n第三章的内容很重要\n第一节课下课铃响了，他还趴在桌上！\n'
            '第2章开局\n第三章，他想\n第二节课\n炉火亮了。\n第三章 重生，回到十八岁\n他睁开眼。\n'
        )
        self.assertEqual(
            [(e['chapter'], e['title']) for e in parsed['entries']], [(1, '破晓'), (2, '开局'), (3, '重生，回到十八岁')]
        )
        self.assertIn('第三节课开始了，', parsed['entries'][0]['body'])
        self.assertIn('第二节课', parsed['entries'][1]['body'])

    def test_p0_3_export_overwrite_only_inside_export_dir(self):
        (self.book / '正文/C001.md').write_text('# 第1章 起\n\n他推开门。\n', encoding='utf-8')
        raw = self.book / '原稿.txt'
        raw.write_text('第一章 起\n他推开门。\n', encoding='utf-8')
        code, _, err = self._run('export', '--out', '原稿.txt', '--overwrite')
        self.assertEqual(code, 2)
        self.assertIn('仅允许覆盖作品目录 导出/', err)
        self.assertEqual(raw.read_text(encoding='utf-8'), '第一章 起\n他推开门。\n')
        outside = self._raw('外部原稿.txt', '第一章 起\n原文。\n')
        code_o, _, _ = self._run('export', '--out', str(outside), '--allow-outside', '--overwrite')
        self.assertEqual(code_o, 2)
        self.assertEqual(outside.read_text(encoding='utf-8'), '第一章 起\n原文。\n')
        self.assertEqual(self._run('export', '--out', '导出/成稿.txt')[0], 0)
        self.assertEqual(self._run('export', '--out', '导出/成稿.txt', '--overwrite')[0], 0)

    def test_p1_4_split_conflict_by_chapter_number_not_filename(self):
        out_dir = self.book / '草稿/raw'
        out_dir.mkdir(parents=True)
        (out_dir / '第1章.md').write_text('# 第1章 旧稿\n\n旧。\n', encoding='utf-8')
        raw = self._raw('raw.txt', '第一章 起\n新。\n第二章 承\n新二。\n')
        for extra in ((), ('--overwrite',)):
            code, _, err = self._run('split', str(raw), '--out', '草稿/raw', *extra)
            self.assertEqual(code, 2, err)
            self.assertIn('同章号但不同文件名', err)
        self.assertEqual(sorted(p.name for p in out_dir.iterdir()), ['第1章.md'])
        code_new, _, _ = self._run('split', str(raw), '--out', '草稿/fresh_missing_dir', '--dry-run')
        self.assertEqual(code_new, 0)
        self.assertFalse((self.book / '草稿/fresh_missing_dir').exists())

    def test_p1_5_chapter_zero_explicit_in_split_and_stats(self):
        (self.book / '正文/C000.md').write_text('# 楔子\n\n雨夜。\n', encoding='utf-8')
        (self.book / '正文/C001.md').write_text('# 第1章 起\n\n他推开门。\n', encoding='utf-8')
        for cmd in ('stats', 'qa', 'export'):
            code, _, err = self._run(cmd)
            self.assertEqual(code, 2, cmd)
            self.assertIn('章号 0 不纳入章节序列：C000.md', err)
        raw = self._raw('raw0.txt', '第0章 楔子\n雨夜里有人敲门。\n第一章 起\n他推开门。\n')
        code, out, _ = self._run('split', str(raw), '--out', '草稿/z', '--dry-run', '--json')
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual((data['chapter_count'], data['preface_han']), (1, 0))
        self.assertEqual([(z['line'], z['title']) for z in data['zero_chapters']], [(1, '楔子')])
        self.assertGreater(data['zero_chapters'][0]['han'], 0)
        _, t_out, _ = self._run('split', str(raw), '--out', '草稿/z', '--dry-run')
        self.assertIn('第0章/楔子跳过（第1行', t_out)

    def test_p1_6_split_volume_preface_not_appended_to_previous_chapter(self):
        raw = self._raw('vol.txt', '第一章 甲\n正文一。\n第二卷 风起\n卷首引言写在这里\n第二章 乙\n正文二。\n')
        parsed = workbench.parse_raw_txt_chapters(raw.read_text(encoding='utf-8'))
        self.assertNotIn('卷首引言', parsed['entries'][0]['body'])
        self.assertEqual(parsed['volumes'][0]['preface_han'], workbench.count_han('卷首引言写在这里'))
        code, out, _ = self._run('split', str(raw), '--out', '草稿/v', '--dry-run', '--json')
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)['volume_preface_han'], 8)
        _, t_out, _ = self._run('split', str(raw), '--out', '草稿/v', '--dry-run')
        self.assertIn('卷标后引言跳过（未并入任何章）：第二卷 风起 8 汉字', t_out)

    def test_p1_7_trace_panels_sorted_by_chapter_within_top_folder(self):
        for vol, n, val in (('第二卷', 2, 10), ('第三卷', 3, 20)):
            d = self.book / '正文' / vol
            d.mkdir(parents=True)
            (d / f'C{n:03d}.md').write_text(f'# 第{n}章 x\n\n【修为：{val}】\n', encoding='utf-8')
        code, out, _ = self._run('trace', '--panels', '--json')
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual([m['file'] for m in data['matches']], ['正文/第二卷/C002.md', '正文/第三卷/C003.md'])
        self.assertEqual(data['panel_anomalies'], [])

    def test_p1_8_export_preview_prints_only(self):
        (self.book / '正文/C001.md').write_text('# 第1章 起\n\n他推开门。\n', encoding='utf-8')
        code, out, err = self._run('export', '--preview')
        self.assertEqual(code, 0)
        self.assertIn('第一章 起\n\n他推开门。', out)
        self.assertIn('未写入任何文件', err)
        self.assertFalse((self.book / '导出').exists())
        self.assertEqual(self._run('export')[0], 0)
        (self.book / '正文/C003.md').write_text('# 第3章 转\n\n他走了。\n', encoding='utf-8')
        self.assertEqual(self._run('export', '--preview')[0], 1)

    def test_p1_9_split_reads_book_yaml_and_no_config(self):
        (self.book / 'book.yaml').write_text('chapters_dir: 草稿/act_x\n', encoding='utf-8')
        raw = self._raw('cfg.txt', '第一章 起\n他推开门。\n')
        code, out, _ = self._run('split', str(raw), '--json')
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)['out_dir'], '草稿/act_x')
        self.assertTrue((self.book / '草稿/act_x/C001.md').is_file())
        code_n, out_n, _ = self._run('split', str(raw), '--no-config', '--json')
        self.assertEqual(code_n, 0)
        self.assertEqual(json.loads(out_n)['out_dir'], '正文')

    def test_p1_11_trace_chapters_only_honors_dir(self):
        (self.book / '正文/C001.md').write_text('# 第1章 起\n\n青霜剑。\n', encoding='utf-8')
        alt = self.book / '草稿/act'
        alt.mkdir(parents=True)
        (alt / 'C005.md').write_text('# 第5章 转\n\n青霜剑出鞘。\n', encoding='utf-8')
        code, out, _ = self._run('trace', '青霜剑', '--chapters-only', '--dir', '草稿/act', '--json')
        self.assertEqual(code, 0)
        self.assertEqual([m['file'] for m in json.loads(out)['matches']], ['草稿/act/C005.md'])

    def test_p2_13_14_line_numbers_and_lowercase_todo(self):
        det = workbench.inspect_detailed('# 第1章 甲\n\n他说\x0c完了，\u2028又停住。\nTODO 补写\n', rhythm='steady')
        self.assertEqual([(h['type'], h['line']) for h in det['hard']], [('residue', 4)])
        low = workbench.inspect_detailed('# 第1章 甲\n\n他把 todo 清单和 tbd 标签扔进纸篓。\n', rhythm='steady')
        self.assertEqual(low['hard'], [])
        self.assertIsNotNone(workbench.RESIDUE.search('还有 FIXME'))
        self.assertIsNotNone(workbench.RESIDUE.search('<!-- 注释'))

    def test_p2_15_split_first_last_use_min_max(self):
        raw = self._raw('order.txt', '第三章 丙\n三。\n第一章 甲\n一。\n第二章 乙\n二。\n')
        code, out, _ = self._run('split', str(raw), '--out', '草稿/o', '--dry-run', '--json')
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual((data['first_chapter'], data['last_chapter']), (1, 3))
        _, t_out, _ = self._run('split', str(raw), '--out', '草稿/o', '--dry-run')
        self.assertIn('（C001–C003）', t_out)

    def test_p2_16_stats_compare_reports_missing_baseline(self):
        for n in (1, 2):
            (self.book / f'正文/C{n:03d}.md').write_text(f'# 第{n}章 x\n\n他推开门，风灌进来。\n', encoding='utf-8')
        code, out, _ = self._run('stats', 'C001-C002', '--compare', 'C001-C005', '--json')
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)['baseline_missing'], [3, 4, 5])
        _, t_out, _ = self._run('stats', 'C001-C002', '--compare', 'C001-C005')
        self.assertIn('基准章区 C001-C005 缺 3 章', t_out)
        code_d, _, err_d = self._run('stats', '--compare-dir', '正文')
        self.assertEqual(code_d, 2)
        self.assertIn('--compare-dir 须与 --compare', err_d)

    def test_c1_c10_audit_remediations(self):
        # C1: split --overwrite must not overwrite its own source file; book.yaml alias warns even with --out
        (self.book / 'book.yaml').write_text('pace: fast\n', encoding='utf-8')
        act_dir = self.book / '草稿/act_self'
        act_dir.mkdir(parents=True)
        self_src = act_dir / 'C001.md'
        self_src.write_text('第一章 起\n一。\n第二章 落\n二。\n', encoding='utf-8')
        code_s, _, err_s = self._run('split', '草稿/act_self/C001.md', '--out', '草稿/act_self', '--overwrite')
        self.assertEqual(code_s, 2)
        self.assertIn('禁止覆写原件', err_s)
        self.assertIn('pace', err_s)
        self.assertIn('第二章 落', self_src.read_text(encoding='utf-8'))

        # C2: plain_title_ok allows two-part Tomato titles with internal ？！ when separated
        for title_line, exp in (
            ('第一章 退婚？你也配！', '退婚？你也配！'),
            ('第二章 什么？我成反派了！', '什么？我成反派了！'),
            ('第三章 杀！一个不留', '杀！一个不留'),
        ):
            self.assertEqual(workbench.split_title(title_line + '\n正文。')[0], exp)
        parsed_q = workbench.parse_raw_txt_chapters('第一章 退婚？你也配！\n甲。\n第二章 杀！一个不留\n乙。\n')
        self.assertEqual([(e['chapter'], e['title']) for e in parsed_q['entries']], [(1, '退婚？你也配！'), (2, '杀！一个不留')])

        # C3 & C4: denominator 万 does not scale numerator; volatile unit boundary; case-insensitive SAN
        (self.book / '正文/C001.md').write_text(
            '# 第1章 初\n\n【经验值：1000/2万｜战力：1000 天赋：S｜San值：80】\n',
            encoding='utf-8',
        )
        (self.book / '正文/C002.md').write_text(
            '# 第2章 进\n\n【经验值：1500/2000｜战力：800 天赋：S｜san值：60】\n',
            encoding='utf-8',
        )
        code_p, out_p, _ = self._run('trace', '--panels', '--json')
        self.assertEqual(code_p, 0)
        anoms = json.loads(out_p)['panel_anomalies']
        self.assertEqual(len(anoms), 1)
        self.assertEqual(anoms[0]['metric'], '战力')
        self.assertEqual((anoms[0]['prev_value'], anoms[0]['cur_value']), (1000.0, 800.0))

        # C5: multi --dir under same top folder keeps separate scopes and sorts per --dir
        for sub, vals in (('act_01', (100, 200)), ('act_02', (80, 150))):
            d = self.book / '草稿' / sub
            d.mkdir(parents=True)
            for idx, v in enumerate(vals, 1):
                (d / f'C{idx:03d}.md').write_text(f'# 第{idx}章 x\n\n【战力：{v}】\n', encoding='utf-8')
        code_m, out_m, _ = self._run('trace', '--panels', '--dir', '草稿/act_01', '--dir', '草稿/act_02', '--json')
        self.assertEqual(code_m, 0)
        dm = json.loads(out_m)
        self.assertEqual(
            [m['file'] for m in dm['matches']],
            ['草稿/act_01/C001.md', '草稿/act_01/C002.md', '草稿/act_02/C001.md', '草稿/act_02/C002.md'],
        )
        self.assertEqual(dm['panel_anomalies'], [])
        self.assertNotIn('_scope', dm['matches'][0])

        # C6: unheaded 第N节 ignored in split; prose volume-like line ignored
        parsed_v = workbench.parse_raw_txt_chapters(
            '第一章 开端\n第一节 回忆\n他翻开账本。\n第一卷 居然丢了一半，\n随后他跑出书房。\n第二章 后续\n正文。\n'
        )
        self.assertEqual([(e['chapter'], e['title']) for e in parsed_v['entries']], [(1, '开端'), (2, '后续')])
        self.assertIn('第一节 回忆', parsed_v['entries'][0]['body'])
        self.assertIn('随后他跑出书房。', parsed_v['entries'][0]['body'])
        self.assertEqual(parsed_v['volumes'], [])

        # C7: partial draft baseline stays in draft dir rather than crashing on empty 正文 span
        draft_cmp = self.book / '草稿/act_cmp'
        draft_cmp.mkdir(parents=True)
        for n in (51, 52, 53, 55, 56):
            (draft_cmp / f'C{n:03d}.md').write_text(f'# 第{n}章 x\n\n他推开门。\n', encoding='utf-8')
        (self.book / '正文/C001.md').write_text('# 第1章 起\n\n正文。\n', encoding='utf-8')
        code_c, out_c, _ = self._run('stats', 'C055-C056', '--dir', '草稿/act_cmp', '--compare', 'C051-C054', '--json')
        self.assertEqual(code_c, 0)
        dc = json.loads(out_c)
        self.assertEqual(dc['baseline_missing'], [54])
        self.assertEqual(dc['baseline_profile']['chapter_count'], 3)

        # C8, C9, C10: CJK-adjacent TODO/FIXME, symmetric FOURTH_WALL_RE, trace \u2028 line numbers, # 第一章程
        for tok in ('TODO补写', '此处FIXME', '第3章TBD'):
            self.assertIsNotNone(workbench.RESIDUE.search(tok), tok)
        for safe_fw in ('第一卷账目对不上。', '第一幕戏还没唱完。', '第二幕剧到此为止。', '本卷轴展开。'):
            self.assertIsNone(workbench.FOURTH_WALL_RE.search(safe_fw), safe_fw)
        self.assertIsNotNone(workbench.FOURTH_WALL_RE.search('第二幕剧情开始。'))
        (self.book / '正文/C003.md').write_text('# 第3章\n\n他说\x0c完了，\u2028又停住。\nTODO补写\n', encoding='utf-8')
        code_t, out_t, _ = self._run('trace', 'TODO补写', '--chapters-only', '--json')
        self.assertEqual(code_t, 0)
        self.assertEqual(json.loads(out_t)['matches'][0]['line'], 4)
        self.assertEqual(workbench.split_title('# 第一章程\n\n正文。')[0], '第一章程')
        self.assertEqual(workbench.split_title('# 第一章的秘密\n\n正文。')[0], '第一章的秘密')
        out_raw = self.book / '外置.txt'
        out_raw.write_text('已有。', encoding='utf-8')
        code_e, _, err_e = self._run('export', 'C001', '--out', '外置.txt')
        self.assertEqual(code_e, 2)
        self.assertNotIn('--overwrite', err_e)


if __name__ == '__main__':
    unittest.main()
