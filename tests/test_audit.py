#!/usr/bin/env python3
"""Audit, metrics, seams, voice baseline, drift radar, library health, and merge-dirs tests."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

from _helpers import ROOT, run_cli

sys.path.insert(0, str(ROOT / 'scripts'))
from _wb import ALL_DIAGNOSTIC_CODES, check_chapter, extract_cast_names, inspect_cast_name_typos, inspect_hygiene  # noqa: E402


class AuditAndMetricsTest(unittest.TestCase):
    def test_mechanical_italics_multi_paragraph_quotes_and_fourth_wall_guards(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / '机械与第四面墙书'
            (book / '正文').mkdir(parents=True)
            (book / '正文/C001.md').write_text(
                '# 第1章 纸条\n\n他抖开雨衣兜里的湿纸条。\n\n*别跳窗，原件在他包里。*\n', encoding='utf-8'
            )
            (book / '正文/C002.md').write_text(
                '# 第2章 账房\n\n他在草稿纸上算了笔账，2 * 3 * 4 刚好二十四两。\n\n* * *\n\n后院铁门推开了。\n',
                encoding='utf-8',
            )
            (book / '正文/C003.md').write_text(
                '# 第3章 多段话\n\n“第一段话还没说完；\n\n中间这段继续补充条件。\n\n最后一段才把引号收住。”\n\n他把铁牌拍在桌上。\n',
                encoding='utf-8',
            )
            rc = run_cli('-C', str(book), 'check', 'C001-C003', '--json')
            self.assertEqual(rc.returncode, 0, rc.stdout + rc.stderr)
            ch = {c['cid']: c for c in json.loads(rc.stdout)['chapters']}
            self.assertEqual([h['type'] for h in ch['C001']['hints']], ['markdown_leak'])
            self.assertEqual(ch['C002']['hints'], [])
            self.assertEqual(ch['C003']['hints'], [])

        # Cxxx engineering chapter-ID leaks caught; in-world codes & regulations exempt
        for leaked in (
            '他打开C017那格柜门，发现封签号和C004记下的那串数字完全对得上。',
            '详见C1005里的线索，别忘回收。',
            '这处细节（C004）早就埋好了。',
            '关于c004的伏笔终于揭晓。',
            'C004中他提到过这件事。',
            '他从帆布腰包里掏出 C001 诊所里崩断的那半截锈钢锯。',
        ):
            h = inspect_hygiene(f'# 第3章 核对\n\n{leaked}\n', rhythm_mode='steady', genre='悬疑')
            self.assertIn('fourth_wall', [x['code'] for x in h['issues']], leaked)
        for safe in (
            '他走到C017那格柜门前，又回C017拿了钥匙，指示灯一直亮着。',
            '他在储物柜C017里写了一行字，又觉得C130里说不定有降落伞。',
            '胡奎念起《极光城巡夜司外城考核暂行条例》第三章到第七章，又重读了第三章第一条。老周目玩家压根没听。',
        ):
            h = inspect_hygiene(f'# 第3章 核对\n\n{safe}\n', rhythm_mode='steady', genre='都市高武')
            self.assertNotIn('fourth_wall', [x['code'] for x in h['issues']], safe)
            self.assertNotIn('ai_collapsed_name', [x['code'] for x in h['issues']], safe)

    def test_dual_track_codes_strict_single_codes_filter_register_and_chapter_words(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / '双轨审计书'
            self.assertEqual(run_cli('-C', str(book), 'init', '--stage', 'serial', '--json').returncode, 0)
            (book / 'book.yaml').write_text(
                'title: 口径测试\ngenre: 都市\nrhythm: fast\nchapter_words: 400-700\nchapters_dir: 正文\nignore_names: 老周\n',
                encoding='utf-8',
            )
            # 1) Corner quotes, straight quotes, punct-only dialogue lines, paired dash across quotes, 建国路 safe
            (book / '正文/C001.md').write_text(
                '# 第1章 分母与引号\n\n'
                '这是第一段五十来字的正常叙述正文，走在建国路上买早饭，谁也没有搭腔。\n\n'
                '“……”\n\n“——”\n\n“？”\n\n'
                '“你先把门——” / “——先听我说完。”\n\n'
                '「岂敢违抗？我这就去办呀！」\n\n'
                '"直引号对话也能识别。"\n\n'
                + ('他在铺子前头整理货架，把今天要卖的杂粮袋子一一摆正，顺手擦掉柜台木板上的灰尘。\n\n' * 12),
                encoding='utf-8',
            )
            r1 = run_cli('-C', str(book), 'check', 'C001', '--hygiene', '--strict', '--json')
            self.assertEqual(r1.returncode, 0, r1.stdout + r1.stderr)
            d1 = json.loads(r1.stdout)
            h1 = d1['chapters'][0]['hygiene']
            self.assertEqual(h1['issues'], [])
            self.assertLessEqual(h1['rhythm']['dialogue_para_pct'], 100.0)
            self.assertEqual(h1['rhythm']['punct_only_dialogue_lines'], 3)
            self.assertEqual(h1['rhythm']['paired_dash_count'], 0)
            self.assertEqual(d1['chapters'][0]['hints'], [])
            for zombie_key in ('questions_per_1k', 'colon_dialogue_pct', 'avg_sent_han', 'short_para_pct', 'long_para_pct'):
                self.assertNotIn(zombie_key, h1['rhythm'])

            # 2) Title checks + residue + brick wall + 2nd-order + dash_dense + fourth_wall + --codes must NOT weaken --strict
            brick = '这是一段超过百字的厚砖块生肉正文，写着主角在雨夜里猛地攥着欠条又骤然摁住抽屉，承接上章继续把整条老街的拆迁底细、银行流水、家族恩怨与商铺地契全塞进同一个长段里反复交代——第一夹注——第二夹注——第三夹注——第四夹注。'
            (book / '正文/C002.md').write_text(
                '# 第2章 第一卷陆沉归来\n\n他唇角勾起，指节微微发白，喉结微动，眼里闪过一抹冷光。\n\n'
                + '\n\n'.join([brick] * 5) + '\n',
                encoding='utf-8',
            )
            r2 = run_cli('-C', str(book), 'check', 'C002', '--hygiene', '--strict', '--codes', 'para_thick', '--json')
            self.assertEqual(r2.returncode, 1)
            self.assertEqual(json.loads(r2.stdout)['summary']['hygiene_flagged'], 1)
            self.assertEqual(run_cli('-C', str(book), 'check', 'C002', '--hygiene', '--codes', 'no_such_code', '--json').returncode, 2)

            r2_all = run_cli('-C', str(book), 'check', 'C002', '--hygiene', '--no-config', '--json')
            t2 = {x['code'] for x in json.loads(r2_all.stdout)['chapters'][0]['hygiene']['issues']}
            for expected_code in ('first_order_cliche', 'ai_collapsed_name', 'fourth_wall', 'para_brick_wall', 'second_order_density', 'dash_dense'):
                self.assertIn(expected_code, t2)
            self.assertTrue(t2.issubset(set(ALL_DIAGNOSTIC_CODES)))

            # 3) --strict-single catches 1-hit cliche/AI tone & *** without blocking default Track-1; requires --hygiene on check
            (book / '正文/C003.md').write_text(
                '# 第3章 单处精修\n\n他喉结滚了滚，眼底翻涌着怒意，走到桌边坐下。\n\n***\n\n窗外起风了。\n\n'
                + ('他在院子里劈了半捆柴火，收进棚里免得淋雨。\n\n' * 80),
                encoding='utf-8',
            )
            r_ss = run_cli('-C', str(book), 'check', 'C003', '--hygiene', '--strict-single', '--json')
            self.assertEqual(r_ss.returncode, 0, r_ss.stderr)
            ssd = json.loads(r_ss.stdout)
            self.assertEqual(ssd['summary']['strict_single_total'], 3)
            self.assertEqual(ssd['chapters'][0]['hygiene']['issues'], [])
            self.assertEqual(run_cli('-C', str(book), 'check', 'C003', '--strict-single').returncode, 2)

            # 4) Non-story title exempts fourth_wall; *小满 caught & exempted via --ignore-names 小满
            (book / '正文/C004.md').write_text(
                '# 第4章 完本感言\n\n第一卷写完了，宪法第三章也这么写。\n\n赵小满端着饭盒推开门。\n',
                encoding='utf-8',
            )
            r4_s = run_cli('-C', str(book), 'check', 'C004', '--hygiene', '--strict', '--json')
            self.assertEqual(r4_s.returncode, 1)
            self.assertEqual({x['code'] for x in json.loads(r4_s.stdout)['chapters'][0]['hygiene']['issues']}, {'ai_collapsed_name'})
            r4_ok = run_cli('-C', str(book), 'check', 'C004', '--hygiene', '--strict', '--ignore-names', '小满', '--json')
            self.assertEqual(r4_ok.returncode, 0)

            # 5) Track-2 vitality_hints: --brief shows them, --strict stays exit 0; register=plain overrides archaic genre; excl_overuse & wide >=80%
            dry_para = '城主入堂审簿，闻言登时复又颔首，岂能皆信，遂令差役旋即封库，微哂未置可否。'
            (book / '正文/C005.md').write_text('# 第5章 脱水半文言\n\n' + '\n\n'.join([dry_para] * 28) + '\n', encoding='utf-8')
            (book / 'book.yaml').write_text('genre: 长生修仙\nrhythm: slow\nregister: plain\nchapters_dir: 正文\n', encoding='utf-8')
            r5 = run_cli('-C', str(book), 'check', 'C005', '--brief', '--hygiene', '--strict', '--json')
            self.assertEqual(r5.returncode, 0, r5.stderr)
            d5 = json.loads(r5.stdout)
            vh5 = {x['code'] for x in d5['chapters'][0]['hygiene']['vitality_hints']}
            self.assertIn('colloq_dehydration', vh5)
            self.assertIn('semi_classical_hardening', vh5)
            self.assertIn('low_dialogue_share', vh5)
            self.assertTrue(vh5.issubset(set(ALL_DIAGNOSTIC_CODES)))

            excl_text = '# 第1章 假嗨\n\n' + ('他大喊一声太强了！简直不可思议！大家都疯了！\n\n' * 45)
            self.assertIn('excl_overuse', [x['code'] for x in inspect_hygiene(excl_text, genre='都市')['vitality_hints']])

            long_p = '城头上的寒风吹得旗帜猎猎作响，守军校尉扶着女墙往下望去，只见护城河对岸灯火连成一片，运粮车队吱呀呀碾过石板桥，车辙里积满了昨夜未融的残雪，远处鼓角声隐隐传来，众人心头都沉甸甸的却无人敢先开口。\n\n'
            mid_p = '他把油灯拨亮了些，仔细端详着案头那封盖着火漆的密信，心里把各路兵马的粮草账又默算了一遍，越算眉头皱得越紧。\n\n'
            short_p = '“来人了，快把火把压低些，别让对岸的哨兵瞧见咱们的动静。”他低声说了一句。\n\n'
            h_wide = inspect_hygiene('# 第1章 宽档\n\n' + long_p * 5 + mid_p * 10 + short_p * 10, rhythm_mode='steady', genre='历史')
            self.assertEqual(h_wide['issues'], [])
            self.assertIn('para_thick', [x['code'] for x in h_wide['vitality_hints']])

    def test_seams_voice_baseline_milestones_and_merge_dirs(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / '接缝声线书'
            self.assertEqual(run_cli('-C', str(book), 'init', '--stage', 'serial', '--json').returncode, 0)
            ch_body = (
                '他把茶杯往桌上一墩，斜眼瞧着门口那个穿灰夹克的瘦子，心里盘算着今天这笔账怎么算才不亏。\n\n'
                '“你来得倒巧，我刚准备关门呢。”\n\n'
                '“别装了，上次那批货的尾款今天必须清了。”\n\n'
                '偏偏这时候后院铁门吱呀响了一声，大黄狗摇着尾巴窜出来，叼着一只破胶鞋就往瘦子裤脚蹭。\n\n'
                '“哎哟喂，你这狗怎么还认熟人呐！”\n\n'
            ) * 10
            for i in range(1, 4):
                (book / f'正文/C{i:03d}.md').write_text(f'# 第{i}章 铺垫{i}\n\n{ch_body}', encoding='utf-8')
            self.assertIsNone(json.loads(run_cli('-C', str(book), 'stats', '--json').stdout)['voice_baseline'])

            (book / '正文/C004.md').write_text(f'# 第4章 铺垫4\n\n{ch_body}', encoding='utf-8')
            st4 = json.loads(run_cli('-C', str(book), 'stats', '--json').stdout)
            self.assertEqual(st4['voice_baseline']['window_chapters'], 4)

            for i in range(5, 12):
                (book / f'正文/C{i:03d}.md').write_text(f'# 第{i}章 铺垫{i}\n\n{ch_body}', encoding='utf-8')
            st11 = json.loads(run_cli('-C', str(book), 'stats', '--json').stdout)
            self.assertEqual(st11['voice_baseline']['window_chapters'], 10)
            self.assertTrue(st11['milestones']['crossed_10k_cid'])
            self.assertEqual(run_cli('-C', str(book), 'stats', 'C001-C002', '--published', '1').returncode, 2)

            # Seams: consecutive time jump + template ending + ending_ai_cliche + seam_echo + compact summary
            sbook = Path(tmp) / '接缝检测书'
            (sbook / '正文').mkdir(parents=True)
            (sbook / '正文/C001.md').write_text('# 第1章 甲\n\n次日清晨，他推门走出客栈。\n\n一切才刚刚开始。\n', encoding='utf-8')
            (sbook / '正文/C002.md').write_text('# 第2章 乙\n\n三天后，城门外的告示换了新纸。\n\n他把那块生锈的铁牌重重拍在红木茶桌上发出闷响。\n', encoding='utf-8')
            (sbook / '正文/C003.md').write_text('# 第3章 丙\n\n转眼又是半月，河面结了薄冰。\n\n他把那块生锈的铁牌重重拍在红木茶桌上发出闷响，众人惊起。\n\n十几里外的沈大人，此时还一无所知。\n', encoding='utf-8')
            r_sm = run_cli('-C', str(sbook), 'check', '--seams', '--summary-only', '--json')
            d_sm = json.loads(r_sm.stdout)
            self.assertIn('seam_count', d_sm)
            self.assertNotIn('seams', d_sm)
            kinds = {x['kind'] for x in d_sm['seam_hints']}
            for k in ('consecutive_time_jump', 'template_ending', 'ending_ai_cliche'):
                self.assertIn(k, kinds)

            # --merge-dirs conflict, deduplication, span filter, and --dir mutual exclusion
            (book / '草稿/a1').mkdir(parents=True)
            (book / '草稿/a2').mkdir(parents=True)
            (book / '草稿/a1/C010.md').write_text('# 第10章 甲\n\n推门入室。\n', encoding='utf-8')
            (book / '草稿/a2/C010.md').write_text('# 第10章 冲突\n\n重号。\n', encoding='utf-8')
            (book / '草稿/a2/C011.md').write_text('# 第11章 乙\n\n灯火通明。\n', encoding='utf-8')
            self.assertEqual(run_cli('-C', str(book), 'check', '--dir', '正文', '--merge-dirs', '草稿/a1').returncode, 2)
            self.assertEqual(run_cli('-C', str(book), 'check', 'C011-C011', '--merge-dirs', '草稿/a1', '草稿/a2').returncode, 0)
            self.assertEqual(run_cli('-C', str(book), 'check', '--merge-dirs', '草稿/a1', '草稿/a1', '--json').returncode, 0)
            rm = run_cli('-C', str(book), 'check', '--merge-dirs', '草稿/a1', '草稿/a2', '--json')
            self.assertEqual(rm.returncode, 1)
            self.assertEqual(json.loads(rm.stdout)['summary']['duplicate_files']['C010'], ['草稿/a1/C010.md', '草稿/a2/C010.md'])

    def test_drift_trend_all_flags_warm_guard_and_library_health(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)

            # 1) Relative bloat + bimodal + emotional coldness
            b_rel = tmp_p / 'rel_bimodal_cold'
            (b_rel / '正文').mkdir(parents=True)
            (b_rel / 'book.yaml').write_text('title: 测试\ngenre: 悬疑脑洞\nrhythm: fast\n', encoding='utf-8')
            p_short15 = '老李推门进屋把杯子搁在桌上。'
            p_mid25 = '老李沿着走廊往尽头走，皮鞋踩过积水留下两行湿脚印。'
            p_long105 = (
                '巷口那盏昏黄路灯底下站着个穿灰布雨衣的矮个子男人，手里攥着半截没点着的纸卷，'
                '眼神一直盯着对街二楼那扇拉着半截绿布帘子的小木窗，仿佛里头正有一双眼睛顺着门缝往街角瞄过来似的，过了好一会儿才慢吞吞转过身去。'
            )
            for idx in range(1, 11):
                body = (
                    '\n\n'.join([p_short15] * 60 + ['“人呢？”老李问。'] * 10)
                    if idx <= 3
                    else '\n\n'.join(['老李抬头。'] * 34 + [p_mid25] * 26 + [p_long105] * 14)
                )
                (b_rel / f'正文/C{idx:03d}.md').write_text(f'# 第{idx}章 节{idx}\n\n{body}\n', encoding='utf-8')
            flags_rel = set(json.loads(run_cli('-C', str(b_rel), 'check', '--hygiene', '--summary-only', '--json').stdout)['summary']['drift_trend']['flags'])
            self.assertTrue({'段长膨胀', '两极段长畸变', '情绪发冷'}.issubset(flags_rel), flags_rel)

            # 2) High exclamation heat protects passionate prose from '情绪发冷'
            b_warm = tmp_p / 'warm_excl'
            (b_warm / '正文').mkdir(parents=True)
            (b_warm / 'book.yaml').write_text('title: 热血\ngenre: 历史古代\nrhythm: steady\n', encoding='utf-8')
            for idx in range(1, 11):
                ln = '“好啊！真有你的！这账咱今天非算清不可！”老裴拍案大笑，眼里亮得很。' if idx <= 3 else '“开门！把账本交出来！谁敢拦我！”陈锋一脚踹开木门，声震屋瓦！'
                (b_warm / f'正文/C{idx:03d}.md').write_text(f'# 第{idx}章 争锋{idx}\n\n' + '\n\n'.join([ln] * 40) + '\n', encoding='utf-8')
            self.assertNotIn('情绪发冷', json.loads(run_cli('-C', str(b_warm), 'check', '--hygiene', '--summary-only', '--json').stdout)['summary']['drift_trend']['flags'])

            # 3) Flat rhythm triggers '节奏板结'; U-shape captures peak window; healthy book stays []
            b_flat = tmp_p / 'flat_book'
            (b_flat / '正文').mkdir(parents=True)
            flat_p = '他沿着站台边缘走了一圈，摸出半包烟点上火，靠在生锈的铁栏杆边等夜班车。'
            for idx in range(1, 7):
                (b_flat / f'正文/C{idx:03d}.md').write_text(f'# 第{idx}章 切菜{idx}\n\n' + '\n\n'.join([flat_p] * 35) + '\n', encoding='utf-8')
            self.assertIn('节奏板结', json.loads(run_cli('-C', str(b_flat), 'check', '--hygiene', '--summary-only', '--json').stdout)['summary']['drift_trend']['flags'])

            b_u = tmp_p / 'u_book'
            (b_u / '正文').mkdir(parents=True)
            sp = '他拉开门看了一眼，人没在，桌上留着一张字条。'
            lp = '外头下起雨来，陈强拎起麻袋走到院门口把铁栓挂上，回头又瞧了眼灶台上的铜壶，水刚滚开直冒白气。'
            for idx in (1, 2, 5, 6):
                (b_u / f'正文/C{idx:03d}.md').write_text(f'# 第{idx}章 短\n\n' + '\n\n'.join([sp] * 85) + '\n', encoding='utf-8')
            for idx in (3, 4):
                (b_u / f'正文/C{idx:03d}.md').write_text(f'# 第{idx}章 长\n\n' + '\n\n'.join([lp] * 45) + '\n', encoding='utf-8')
            dt_u = json.loads(run_cli('-C', str(b_u), 'check', '--hygiene', '--summary-only', '--json').stdout)['summary']['drift_trend']
            self.assertGreater(dt_u['max_window_avg_para'], dt_u['avg_para_han'][1] + 5.0)

            # 4) Library health entropy thresholds + placeholder/comment filtering
            b_lh = tmp_p / 'lh_book'
            self.assertEqual(run_cli('-C', str(b_lh), 'init', '--stage', 'serial', '--json').returncode, 0)
            (b_lh / '正文/C001.md').write_text('# 第1章 一\n\n正文一句。\n', encoding='utf-8')
            rules_md = '\n'.join(f'### 规则{i}\n- 条件：测试{i}。' for i in range(1, 28))
            (b_lh / '设定/作品设定.md').write_text('# 设定\n\n## 规则与势力\n' + rules_md + '\n', encoding='utf-8')
            (b_lh / '设定/人物.md').write_text(
                '# 人物\n\n## 核心人物\n### 甲\n- 立场：活跃。\n\n## 归档与退场人物\n'
                '| 姓名与称呼 | 退场 | 关系 |\n|---|---|---|\n| - | - | - |\n| 屠三斤 | C002退场 | 旧账 |\n',
                encoding='utf-8',
            )
            (b_lh / '记忆/状态账.md').write_text('# 状态\n\n## 本幕热态\n<!-- 注释行不计入 -->\n- 截至章号：C001\n', encoding='utf-8')
            lh = json.loads(run_cli('-C', str(b_lh), 'stats', '--json').stdout)['library_health']
            self.assertEqual((lh['active_rules'], lh['active_cast'], lh['archived_cast'], lh['hot_state_lines']), (27, 1, 1, 1))
            self.assertIn('规则膨胀', lh['flags'])

    def test_v7_carrier_decoupling_flavor_clash_and_cool_drift_shield(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / '西幻双层书'
            self.assertEqual(run_cli('-C', str(book), 'init', '--stage', 'serial', '--json').returncode, 0)
            (book / 'book.yaml').write_text(
                'title: 灰雾钟表\ngenre: 西幻奇幻\ncarrier: standard\nrhythm: steady\nregister: translated\nchapters_dir: 正文\n',
                encoding='utf-8',
            )
            (book / '设定/风味契约.md').write_text(
                '# 风味契约\n\n## 叙述目光与实物落点\n- 煤气灯与黄铜齿轮。\n\n'
                '## 破味词禁区\n'
                '- 跨语域破味词：老爷子、两息、物什、违背重力、焊死\n'
                '- 本书专属穿帮词：日内瓦（地球地名）、微米\n'
                '- 豁免词：两息炭火\n',
                encoding='utf-8',
            )
            # 1) ~56-char standard paragraphs + moderate single dashes (4.1/1k) pass standard carrier & translated register cleanly
            std_p1 = '圣米迦勒港的秋雨裹着海腥与煤烟，细密地抽打着钟表街的格子橱窗，墙角那只黄铜气表轻轻一跳，提醒着炉火又多耗去一刻钟的煤气。'
            std_p2 = '“晚上好，小姐。”亚瑟平稳地放下黄铜目镜，注视着对方手套指节残留的银灰松脂味，“这枚怀表恐怕并非寻常损毁，您确定要赶在午夜前修复吗？”'
            std_dash = '然而这枚表壳的重量不对——远比寻常足金猎壳沉了半两，说明内层夹板里藏着别的东西。'
            (book / '正文/C001.md').write_text(
                '# 第1章 灰雾来客\n\n' + '\n\n'.join([std_p1, std_p2] * 12 + [std_dash] * 6) + '\n',
                encoding='utf-8',
            )
            r1 = run_cli('-C', str(book), 'check', 'C001', '--hygiene', '--strict', '--strict-flavor', '--json')
            self.assertEqual(r1.returncode, 0, r1.stdout + r1.stderr)
            h1 = json.loads(r1.stdout)['chapters'][0]['hygiene']
            self.assertEqual(h1['issues'], [])
            self.assertEqual(h1['flavor_clashes'], [])
            self.assertEqual(h1['rhythm']['carrier_tier'], 'standard')
            self.assertIn('reason_per_10k', h1['rhythm'])
            self.assertIn('imagery_per_10k', h1['rhythm'])
            self.assertIn('slang_per_10k', h1['rhythm'])

            # 2) flavor_clash detects banned terms, respects exempt substring, advises by default, blocks with --strict-flavor
            (book / '正文/C002.md').write_text(
                '# 第2章 穿帮测试\n\n'
                '炉里还剩两息炭火，他沉默两息，低头端详着日内瓦大师的怀表，仿佛连齿轮都违背重力一般。\n\n'
                + '\n\n'.join([std_p1, std_p2] * 10) + '\n',
                encoding='utf-8',
            )
            r2_adv = run_cli('-C', str(book), 'check', 'C002', '--hygiene', '--strict', '--json')
            self.assertEqual(r2_adv.returncode, 0, r2_adv.stdout)
            d2 = json.loads(r2_adv.stdout)
            hits2 = [x['match'] for x in d2['chapters'][0]['hygiene']['flavor_clashes']]
            self.assertEqual(hits2, ['两息', '日内瓦', '违背重力'])
            self.assertEqual(d2['summary']['flavor_flagged'], 1)

            r2_blk = run_cli('-C', str(book), 'check', 'C002', '--hygiene', '--strict-flavor', '--json')
            self.assertEqual(r2_blk.returncode, 1)
            self.assertEqual(run_cli('-C', str(book), 'check', 'C002', '--strict-flavor').returncode, 2)

            # 3) Cool translated sci-fi/fantasy over 10 chapters MUST NOT false-trigger '情绪发冷' or '语气发干'
            for idx in range(3, 11):
                (book / f'正文/C{idx:03d}.md').write_text(
                    f'# 第{idx}章 冷静推演{idx}\n\n' + '\n\n'.join([std_p1, std_p2] * 12) + '\n',
                    encoding='utf-8',
                )
            d_all = json.loads(run_cli('-C', str(book), 'check', '--hygiene', '--summary-only', '--json').stdout)
            dt = d_all['summary']['drift_trend']
            self.assertFalse(dt['warm_track'])
            self.assertNotIn('情绪发冷', dt['flags'])
            self.assertNotIn('语气发干', dt['flags'])

    def test_flavor_watch_terms_advisory_and_precedence(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / '审词不禁用书'
            self.assertEqual(run_cli('-C', str(book), 'init', '--stage', 'serial', '--json').returncode, 0)
            (book / 'book.yaml').write_text(
                'title: 灰港钟表\ngenre: 西幻奇幻\ncarrier: standard\nrhythm: steady\nregister: translated\nchapters_dir: 正文\n',
                encoding='utf-8',
            )
            (book / '设定/风味契约.md').write_text(
                '# 风味契约\n\n## 叙述目光与实物落点\n- 黄铜气压表。\n\n'
                '## 破味词禁区\n'
                '- 跨语域破味词：两息、违背重力\n'
                '- 语境复核词（可选）：恍惚、两息、老家伙\n'
                '- 豁免词：恍惚间\n',
                encoding='utf-8',
            )
            filler = '亚瑟擦净单目镜上的雾气，把黄铜怀表推回绿呢垫中央，低头核对发条盒里的铜锈。\n\n' * 12
            (book / '正文/C001.md').write_text(
                '# 第1章 审词测试\n\n他有片刻恍惚，仿佛在恍惚间听见那位老家伙在走廊里咳嗽。\n\n' + filler,
                encoding='utf-8',
            )
            r_watch = run_cli('-C', str(book), 'check', 'C001', '--hygiene', '--strict-flavor', '--json')
            self.assertEqual(r_watch.returncode, 0, r_watch.stdout + r_watch.stderr)
            d_watch = json.loads(r_watch.stdout)
            self.assertEqual(d_watch['summary']['flavor_flagged'], 1)
            self.assertEqual(d_watch['summary']['flavor_hard_flagged'], 0)
            clashes = d_watch['chapters'][0]['hygiene']['flavor_clashes']
            self.assertEqual([(x['match'], x['severity']) for x in clashes], [('恍惚', 'watch'), ('老家伙', 'watch')])

            (book / '正文/C002.md').write_text(
                '# 第2章 硬词优先\n\n表针停了足足两息，他心神有些恍惚。\n\n' + filler,
                encoding='utf-8',
            )
            r_hard = run_cli('-C', str(book), 'check', 'C002', '--hygiene', '--strict-flavor', '--json')
            self.assertEqual(r_hard.returncode, 1)
            d_hard = json.loads(r_hard.stdout)
            self.assertEqual(d_hard['summary']['flavor_hard_flagged'], 1)
            self.assertEqual(
                [(x['match'], x['severity']) for x in d_hard['chapters'][0]['hygiene']['flavor_clashes']],
                [('两息', 'hard'), ('恍惚', 'watch')],
            )

    def test_v711_typography_and_antistiffness_hints(self):
        bad_ch = (
            '# 第1章 投稿踩雷\n\n'
            '门口挂着个招牌★写着欢迎。\n\n'
            '他来了,我就走.然后他问:真的吗?\n\n'
            '街口那人 走 过来又停住了。\n\n'
            '***\n\n'
            '---\n\n'
            '“你来了。”\n\n'
            '“我来了。”\n\n'
            '“你确定？”\n\n'
            '“我确定。”\n\n'
            '“那就走吧。”\n\n'
            '“好。”\n\n'
            '天黑了。\n\n'
            '风起了。\n\n'
            '雨停了。\n\n'
            '灯灭了。\n\n'
            '炉径：五寸三分。\n\n'
            '炉壁：一寸一分。\n\n'
            '炉高：七寸五分。\n\n'
            '炉底：弧形内凹。\n\n'
            '这不是胆小，是谨慎。\n\n'
            '这不是退让，是试探。\n\n'
            '这不是妥协，是筹码。\n'
        )
        res_bad = check_chapter(bad_ch)
        self.assertEqual(res_bad['hard'], [])
        hint_types = {h['type'] for h in res_bad['hints']}
        for expected in (
            'decorative_symbol',
            'halfwidth_punct_mix',
            'mid_sentence_space',
            'mixed_dividers',
            'bare_dialogue_stack',
            'short_frag_run',
            'spec_list_block',
            'symmetric_variant',
        ):
            self.assertIn(expected, hint_types, f'Missing V7.2 hint {expected}: {res_bad["hints"]}')

        good_exempt = (
            '# 第2章 豁免与规范\n\n'
            '他瞄了眼表盘，已经是12:30，温度计稳在3.5度。\n\n'
            '【任务评级：★★★，奖励:100 铜钱】\n\n'
            '炉径：五寸三分。\n\n'
            '炉壁：一寸一分。\n\n'
            '炉高：七寸五分。\n\n'
            '炉底：弧形内凹。\n\n'
            '***\n\n'
            '掌柜慢悠悠记着账本，眼皮也没抬：“镇里不接待外乡人。”\n\n'
            '外乡人局促地搓着手：“我找一件东西，找到就走。”\n\n'
            '掌柜的手一顿，撂下账本：“荒镇没你要找的物件。”\n\n'
            '外乡人不恼，忍不住往茶馆里看：“我知道东西在这。”\n\n'
            '***\n\n'
            '手机弹出几条新短信。\n\n'
            '“到哪了？”\n\n'
            '“刚下桥。”\n\n'
            '“别迟到。”\n\n'
            '“知道了。”\n\n'
            '这不是逃避，而是留了后手。他把账本合上。\n\n'
            '赵管事收了笑：“账面没错。”\n\n'
            '王会计搁下笔：“那我就签了。”\n\n'
            '孙掌柜抬头看他：“先别急着落印。”\n\n'
            '李伙计压低声音：“外头来人查验了。”\n'
        )
        res_good = check_chapter(good_exempt)
        self.assertEqual(res_good['hard'], [])
        self.assertEqual(res_good['hints'], [], f'Unexpected false positive hints: {res_good["hints"]}')

    def test_v72_antidrift_and_cast_typo_hints(self):
        # 1) seq_lead_run & pronoun_stack positive + negative
        seq_bad = (
            '# 第1章 流水账与指代\n\n'
            '接着他拿起桌上的铜杯喝了一口水。\n\n'
            '然后他顺手把账本塞进柜台抽屉里。\n\n'
            '后来他又起身走到门边看了一眼街口。\n\n'
            '王五冲向李四，他挥出一拳，他侧身躲过，他反手又是一剑，他猛地后退半步撞翻了椅子，他的袖口被划开一道口子。\n'
        )
        r_seq = check_chapter(seq_bad)
        self.assertEqual(r_seq['hard'], [])
        seq_types = {h['type'] for h in r_seq['hints']}
        self.assertIn('seq_lead_run', seq_types)
        self.assertIn('pronoun_stack', seq_types)

        seq_ok = (
            '# 第2章 正常过渡\n\n'
            '接着他推开了院门。\n\n'
            '院子里堆着刚卸下的红砖，王五站起身把扳手递给李四，他接过来在掌心掂了掂，他也没多问。\n'
        )
        r_ok = check_chapter(seq_ok)
        self.assertEqual(r_ok['hints'], [], f'False positive on normal prose: {r_ok["hints"]}')

        # 2) extract_cast_names + inspect_cast_name_typos (positive + non-name/dual-cast/ignore exemptions)
        cast_md = (
            '# 人物库\n\n## 核心人物\n\n'
            '### [姓名]（身份与立场）\n- 占位\n\n'
            '### 林枫（主角）\n- 常用称呼：林枫\n\n'
            '### 苏清月（搭档）\n- 常用称呼：苏清月\n'
        )
        names = extract_cast_names(cast_md)
        self.assertEqual(names, ('林枫', '苏清月'))

        typo_prose = (
            '# 第3章 人名微漂移\n\n'
            '林枫穿过林间小道，白天的风声有点大。\n\n'
            '话音未落，林风便悍然拔剑，转身看向一旁的苏青月。\n'
        )
        typos = inspect_cast_name_typos(typo_prose, names)
        self.assertEqual({(t['match'], t['expected']) for t in typos}, {('林风', '林枫'), ('苏青月', '苏清月')})
        # Dual real cast names or ignore_names MUST NOT false-positive
        self.assertEqual(inspect_cast_name_typos(typo_prose, ('林枫', '林风', '苏清月', '苏青月')), [])
        self.assertEqual(inspect_cast_name_typos(typo_prose, names, ignore_names={'林风', '苏青月'}), [])

        # 3) CLI integration: weather_opening in --seams + cast_name_typo in check & adopt (non-blocking)
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / 'V72综合测试书'
            self.assertEqual(run_cli('-C', str(book), 'init', '--stage', 'serial', '--json').returncode, 0)
            (book / '设定/人物.md').write_text(cast_md, encoding='utf-8')
            (book / '正文/C001.md').write_text('# 第1章 晨光\n\n清晨的阳光透过树叶洒在院墙上。林枫拎起木箱出了门。\n', encoding='utf-8')
            (book / '正文/C002.md').write_text('# 第2章 微风\n\n微风拂过长街，林风便停在茶铺门口打量掌柜。\n', encoding='utf-8')
            (book / '正文/C003.md').write_text('# 第3章 夜色\n\n夜色渐沉，苏清月收起账册吹灭油灯。\n', encoding='utf-8')
            rc = run_cli('-C', str(book), 'check', 'C001-C003', '--seams', '--json')
            self.assertEqual(rc.returncode, 0, rc.stdout + rc.stderr)
            dc = json.loads(rc.stdout)
            self.assertIn('consecutive_weather_opening', {x['kind'] for x in dc['seam_hints']})
            c2_types = {h['type'] for h in dc['chapters'][1]['hints']}
            self.assertIn('cast_name_typo', c2_types)

            (book / '草稿/候选').mkdir(parents=True, exist_ok=True)
            (book / '草稿/候选/C004.md').write_text(
                '# 第4章 过门测试\n\n林枫推开库门，话音刚落，林风便回头递来一串钥匙。\n',
                encoding='utf-8',
            )
            ra = run_cli('-C', str(book), 'adopt', 'C004', '--from', '草稿/候选/C004.md', '--dry-run', '--json')
            self.assertEqual(ra.returncode, 0, ra.stdout + ra.stderr)
            da = json.loads(ra.stdout)
            self.assertIn('cast_name_typo', {h['type'] for h in da['hints']})

    def test_v80_minor_cast_currency_and_multiline_brief(self):
        from _wb.outline import extract_cast_names, extract_chapter_brief
        cast_md = (
            '# 人物库\n\n## 核心人物\n\n'
            '### 陈砚（主角）\n- 关系现状：初始。\n\n'
            '### 钱二狗（搭档）\n- 关系现状：初始。\n\n'
            '## 常驻小人物名录\n\n'
            '| 姓名与称呼 | 身份与营生 | 在乎什么 | 说话与动作特征 |\n'
            '|---|---|---|---|\n'
            '| 陈石 | 陈砚幼弟 | 哥哥平安 | 闷声削木棍 |\n'
            '| 卢福（卢老头） | 驿保 | 守法保饭碗 | 右耳背 |\n\n'
            '## 归档与退场人物\n\n| 姓名与称呼 | 退场 | 备注 |\n|---|---|---|\n'
        )
        names = extract_cast_names(cast_md)
        self.assertIn('陈石', names)
        self.assertIn('卢福', names)
        self.assertNotIn('姓名与称呼', names)

        prose_ok = (
            '# 第1章 验符\n\n'
            '收留无符流民，罚钱二十贯，鞭三十。陈石在家削木棍，卢福低头拨灯芯。\n'
        )
        self.assertEqual(inspect_cast_name_typos(prose_ok, names), [])

        prose_bad = '# 第1章 错字\n\n钱二猴凑过来低声劝了一句。\n'
        hits = inspect_cast_name_typos(prose_bad, names)
        self.assertTrue(any(h['match'] == '钱二猴' and h['expected'] == '钱二狗' for h in hits))

        outline_md = (
            '### C001\n'
            '- 章节标题：雨夜验符\n'
            '- 核心主戏：\n'
            '  1. 拍一（驿门验符）：胡老四逐字盘问木符。\n'
            '  2. 拍二（火塘夜谈）：漏出北境大役倒计时。\n'
            '- 本场召唤清单：\n'
            '  - 出场人物：陈砚\n'
        )
        brief = extract_chapter_brief(outline_md, 1)
        self.assertIn('驿门验符', brief)
        self.assertIn('火塘夜谈', brief)


    def test_title_audit_is_opt_in(self):
        from unittest.mock import patch
        from contextlib import redirect_stdout
        from io import StringIO
        from _wb.engine import WorkbenchEngine

        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp)
            (book / '正文').mkdir()
            for n in (1, 2):
                (book / f'正文/C{n:03}.md').write_text(f'# 第{n}章 旧账\n\n门关了。\n', encoding='utf-8')
            output = StringIO()
            with patch('_wb.metrics._read_title_fast') as reader, patch('_wb.metrics._audit_chapter_titles') as audit, redirect_stdout(output):
                self.assertEqual(WorkbenchEngine(book).check('C001', as_json=True), 0)
                reader.assert_not_called()
                audit.assert_not_called()
            summary = json.loads(output.getvalue())['summary']
            self.assertNotIn('duplicate_titles', summary)
            self.assertNotIn('similar_titles', summary)

    def test_title_ref_filename_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / '本卷'
            (book / '正文').mkdir(parents=True)
            (book / '正文/C001.md').write_text('# 第1章 旧账\n\n门关了。\n', encoding='utf-8')
            ref = Path(tmp) / '前卷'
            ref.mkdir()
            names = ['C001 旧账.md', '002.txt', '第一卷 第3章 旧账.txt', '第4章 旧账 备份.txt', 'C００５.md']
            for n, name in enumerate(names, 1):
                (ref / name).write_text(f'# 第{n}章 旧账\n\n旧事。\n', encoding='utf-8')
            result = run_cli('-C', str(book), 'check', '--title-ref', str(ref), '--json')
            self.assertEqual(result.returncode, 0, result.stdout)
            group = json.loads(result.stdout)['summary']['duplicate_titles'][0]
            self.assertEqual([c['chapter'] for c in group['chapters'] if not c['in_target']], [1, 2, 3, 5])

    def test_title_ref_restarted_numbering(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp)
            (book / '正文').mkdir()
            (book / '正文/C001.md').write_text('# 第1章 旧账\n\n门关了。\n', encoding='utf-8')
            ref = book / '合集.txt'
            text = '第一章 远山\n第二卷\n第一章旧账\n'
            ref.write_text(text, encoding='utf-8-sig')
            result = run_cli('-C', str(book), 'check', '--title-ref', str(ref), str(ref), '--json')
            self.assertEqual(result.returncode, 0, result.stdout)
            group = json.loads(result.stdout)['summary']['duplicate_titles'][0]
            self.assertEqual([c['source'] for c in group['chapters']], ['C001', '合集/C001@L3'])
            self.assertEqual(ref.read_text(encoding='utf-8-sig'), text)

    def test_cross_volume_title_audit_and_title_ref(self):
        from _wb.engine import WorkbenchEngine

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            book = tmp_path / '跨卷章题测试'
            (book / '正文').mkdir(parents=True)
            (book / '正文/C001.md').write_text('# 第1章 自证违约\n\n他把纸页压平在桌上。\n', encoding='utf-8')
            (book / '正文/C002.md').write_text('# 第2章 窗台上的白纸\n\n清晨的风吹过旧窗。\n', encoding='utf-8')
            (book / '正文/C003.md').write_text('# 第3章 第四层骑缝封条\n\n棉线在灯下发暗。\n', encoding='utf-8')
            (book / '正文/C004.md').write_text('# 第4章 自证违约！\n\n倒计时停在了最后三分钟。\n', encoding='utf-8')

            r1 = run_cli('-C', str(book), 'check', 'C003-C004', '--titles', '--brief', '--json')
            self.assertEqual(r1.returncode, 0, r1.stdout + r1.stderr)
            d1 = json.loads(r1.stdout)
            dups1 = d1['summary']['duplicate_titles']
            self.assertEqual(len(dups1), 1)
            self.assertEqual(dups1[0]['norm_title'], '自证违约')
            self.assertEqual([c['cid'] for c in dups1[0]['chapters']], ['C001', 'C004'])
            c4_hints = d1['chapters'][0]['hints']
            self.assertTrue(any(h['type'] == 'title_duplicate' for h in c4_hints))

            ext_dir = tmp_path / '第二卷分章'
            ext_dir.mkdir()
            (ext_dir / '第129章 蓝布副册.txt').write_text('第129章 蓝布副册\n\n旧册子放在桌上。\n', encoding='utf-8')
            ext_txt = tmp_path / '第三卷合集.txt'
            ext_txt.write_text('第205章 四层骑缝\n\n封条还没干。\n\n第265章 窗台上的白纸\n\n风声停了。\n', encoding='utf-8')

            r2 = run_cli(
                '-C', str(book), 'check', 'C002-C003',
                '--titles', '--title-ref', str(ext_dir), str(ext_txt), '--json',
            )
            self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)
            d2 = json.loads(r2.stdout)
            dup_norms = {g['norm_title'] for g in d2['summary']['duplicate_titles']}
            self.assertIn('窗台上的白纸', dup_norms)
            sim_msgs = [s['message'] for s in d2['summary']['similar_titles']]
            self.assertTrue(any('四层骑缝' in msg and '第四层骑缝封条' in msg for msg in sim_msgs), sim_msgs)

            rc_eng = WorkbenchEngine(book).check('C003-C004', titles=True, title_refs=[str(ext_txt)], as_json=True)
            self.assertEqual(rc_eng, 0)

            r_miss = run_cli('-C', str(book), 'check', '--title-ref', str(tmp_path / '不存在的卷'), '--json')
            self.assertEqual(r_miss.returncode, 2)
            self.assertEqual(json.loads(r_miss.stdout)['error']['code'], 'title_ref_not_found')


if __name__ == '__main__':
    unittest.main()
