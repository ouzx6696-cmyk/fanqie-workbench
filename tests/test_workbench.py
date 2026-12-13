#!/usr/bin/env python3
"""Comprehensive deterministic CLI regression suite covering all 7 commands, edge cases, and security guards."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts/workbench.py'
sys.path.insert(0, str(ROOT / 'scripts'))
from _wb.common import load_book_config, parse_cn_int  # noqa: E402
from _wb.inspect import inspect_hygiene  # noqa: E402
from _wb.io_ops import parse_raw_txt_chapters  # noqa: E402
from _wb.rules import ALL_DIAGNOSTIC_CODES  # noqa: E402


def run_cli(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, '-B', str(SCRIPT), *args],
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        encoding='utf-8',
    )


class WorkbenchCLITest(unittest.TestCase):
    def test_parse_cn_int_valid_and_invalid_forms(self):
        self.assertEqual(parse_cn_int('12'), 12)
        self.assertEqual(parse_cn_int('十'), 10)
        self.assertEqual(parse_cn_int('十一'), 11)
        self.assertEqual(parse_cn_int('一百十一'), 111)
        self.assertEqual(parse_cn_int('一千零十二'), 1012)
        self.assertEqual(parse_cn_int('一万零二十'), 10020)
        self.assertEqual(parse_cn_int('二零二六'), 2026)
        for bad in ('', '一二十', '十十', '零十', '二百三百', '二千零', '万', '²', '2²'):
            self.assertIsNone(parse_cn_int(bad), f'Should reject invalid numeral: {bad}')

    def test_init_progressive_non_overwriting_and_occupied_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / '新书'
            r_dry = run_cli('-C', str(book), 'init', '--stage', 'seed', '--dry-run', '--json')
            self.assertEqual(r_dry.returncode, 0, r_dry.stderr)
            self.assertFalse(book.exists())

            r_seed = run_cli('-C', str(book), 'init', '--stage', 'seed', '--json')
            self.assertEqual(r_seed.returncode, 0, r_seed.stderr)
            self.assertEqual(set(json.loads(r_seed.stdout)['created_files']), {'book.yaml', '设定/作品设定.md', '设定/人物.md', '大纲/全书规划.md'})

            bible = book / '设定/作品设定.md'
            bible.write_text('# 自定义设定\n', encoding='utf-8')
            r_ser = run_cli('-C', str(book), 'init', '--stage', 'serial', '--json')
            self.assertEqual(r_ser.returncode, 0, r_ser.stderr)
            sdata = json.loads(r_ser.stdout)
            self.assertIn('设定/作品设定.md', sdata['skipped_files'])
            self.assertEqual(set(sdata['created_files']), {'记忆/状态账.md'})
            self.assertEqual(bible.read_text(encoding='utf-8'), '# 自定义设定\n')

            # Occupied directory path by regular file & target file occupied by dir must fail
            book2 = Path(tmp) / '占坑书'
            book2.mkdir()
            (book2 / '正文').write_text('not a dir', encoding='utf-8')
            self.assertEqual(run_cli('-C', str(book2), 'init', '--stage', 'seed').returncode, 2)
            book3 = Path(tmp) / '目录占文件书'
            (book3 / '设定/作品设定.md').mkdir(parents=True)
            self.assertEqual(run_cli('-C', str(book3), 'init', '--stage', 'seed').returncode, 2)
            # Symlink target file guard in init (when OS permits symlinks)
            book4 = Path(tmp) / '软链初始化书'
            (book4 / '设定').mkdir(parents=True)
            try:
                os.symlink(book4 / '正文/C001.md', book4 / '设定/作品设定.md')
            except OSError:
                pass
            else:
                self.assertEqual(run_cli('-C', str(book4), 'init', '--stage', 'seed').returncode, 2)
            # Reject Skill root
            self.assertEqual(run_cli('-C', str(ROOT), 'init', '--stage', 'seed').returncode, 2)

    def test_pack_cold_start_precision_layers_and_degradation(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / '书库'
            self.assertEqual(run_cli('-C', str(book), 'init', '--stage', 'seed').returncode, 0)
            # Cold-start pack on empty 正文/ right after init --stage seed must NOT crash
            (book / '大纲/全书规划.md').write_text(
                '# 全书规划\n\n'
                '### 第1幕 起势（C001-C002）\n'
                '- **幕初→幕末状态变更合同**：推 3 日，拿到三仓腰牌。\n\n'
                '### C001-C003 黄金三章汇总\n'
                '- 不应被当成单章 C001。\n\n'
                '### C001初遇\n'
                '- 核心主戏：仓门验封条。\n'
                '- **本场召唤清单**：出场人物：周明（冷面、仓吏）｜关联伏笔：F01\n',
                encoding='utf-8',
            )
            r_cold = run_cli('-C', str(book), 'pack', 'C001', '--json')
            self.assertEqual(r_cold.returncode, 0, r_cold.stderr)
            cold_data = json.loads(r_cold.stdout)
            self.assertTrue(cold_data['meta']['cold_start'])
            self.assertFalse(cold_data['meta']['state_initialized'])
            # Cold-start without state.md must NOT raise false missing_foreshadowing warning
            self.assertNotIn('missing_foreshadowing', cold_data['meta']['warnings'])
            self.assertEqual(cold_data['meta']['included_chapters'], [])
            self.assertTrue(cold_data['meta']['has_act_contract'])
            self.assertEqual(cold_data['meta']['manifest']['characters'], ['周明'])
            l4_cold = dict((x['id'], x['content']) for x in cold_data['layers'])['L4_TARGET_OUTLINE']
            self.assertIn('仓门验封条', l4_cold)
            self.assertNotIn('不应被当成单章', l4_cold)

            # Reject --act-start 0 and escaping --dir
            self.assertEqual(run_cli('-C', str(book), 'pack', 'C001', '--act-start', '0').returncode, 2)
            self.assertEqual(run_cli('-C', str(book), 'pack', 'C001', '--dir', '../outside').returncode, 2)

            # Upgrade to serial & verify L0 multi-line scale + locked boundary + no unsummoned rule leak
            self.assertEqual(run_cli('-C', str(book), 'init', '--stage', 'serial').returncode, 0)
            (book / '设定/作品设定.md').write_text(
                '# 持久化设定集\n\n'
                '## 一、创作基因与锁定边界\n'
                '- 锁定边界：全书禁修仙超凡，统一分节符 ***。\n\n'
                '## 二、世界刻度与硬规则\n'
                '- **唯一换算公式**：\n'
                '  - 银钱：1 两白银 = 1000 文铜钱\n'
                '  - 官阶：从九品典史 < 正八品县丞\n\n'
                '### 验仓封条规矩\n'
                '- 触发条件与作用范围：开仓必须核对骑缝朱印。\n\n'
                '### 绝密私盐税则\n'
                '- 货币折算与境界禁令：本条未被召唤，绝不能漏入 L0。\n\n'
                '## 三、本书原生品味样段\n'
                '### 切片 1（来源：C001）\n'
                '灯油结了焦花，曹德昌把账册往桌角一推。\n',
                encoding='utf-8',
            )
            (book / '设定/人物.md').write_text(
                '# 持久化人物库\n\n'
                '## 一、核心人物与主要对手\n\n'
                '### 周明远（主角）\n- 身份：县衙仓吏。\n\n'
                '### 周明（堂弟）\n- 身份：绸缎铺学徒。\n\n'
                '## 二、常驻小人物名录\n\n'
                '| 姓名与称呼 | 身份与营生 | 在乎什么 | 说话特征 |\n'
                '|---|---|---|---|\n'
                '| 钱老栓 | 守仓老卒 | 怕断冬炭 | 提过周明 |\n'
                '| 孙三 | 门房 | 怕丢差事 | 爱打听 |\n',
                encoding='utf-8',
            )
            (book / '记忆/状态账.md').write_text(
                '# 动态状态账\n\n'
                '## 一、本幕热态基线\n'
                '- 截至章号：C002\n\n'
                '## 二、不可逆后果与里程碑\n\n'
                '| 事实 | 来源 | 影响 | 变动 |\n|---|---|---|---|\n'
                '| 曹德昌交出三仓钥匙 | C002 | 实权易手 | |\n\n'
                '## 三、伏笔台账\n\n'
                '| ID | 内容 | 埋设章 | 谁知道 | 预计回收 | 实际回收 |\n|---|---|---|---|---|---|\n'
                '| F01 | 气窗暗缝谷糠 | C001 | 读者与周明远 | 1卷2幕 | |\n'
                '| F010 | 府城私印 | C002 | 仅反派 | 2卷 | |\n\n'
                '## 四、阶段快照\n\n'
                '### 截至 C002（第1卷第1幕末）\n'
                '- 阶段关键选择与不可逆后果：公堂劈封条立威。\n\n'
                '### 截至 C000（预留空白模板）\n'
                '- 阶段关键选择与不可逆后果：\n',
                encoding='utf-8',
            )
            # Abandoned outline file should be ignored in favor of 第1卷.md
            (book / '大纲/废弃第1卷.md').write_text('### C003\n- 废弃内容\n', encoding='utf-8')
            (book / '大纲/第1卷.md').write_text(
                '# 第1卷\n\n'
                '## 三、单幕幕纲\n\n'
                '### 第1幕 三百石陈米（C001-C002）\n- 略\n\n'
                '### 第2幕 府城暗账（C003-C004）\n'
                '- **幕初→幕末状态变更合同**：跨 5 日，禁提前揭晓知府身份。\n\n'
                '## 四、单章轻章纲与本场召唤清单\n\n'
                '### C003（第1卷 第2幕）\n'
                '- 核心主戏：周明与钱老栓暗查气窗。\n'
                '- **本场召唤清单**：\n'
                '  - 出场人物：周明（设定/人物.md）、钱老栓、不存在的甲\n'
                '  - 动用规则与器物：验仓封条规矩、缺席规则\n'
                '  - 关联伏笔：F01、F03（新埋）、F99\n'
                '  - **状态关注：**身无分文\n',
                encoding='utf-8',
            )
            for idx in (1, 2):
                (book / '正文' / f'C00{idx}.md').write_text(f'# 第{idx}章 标题{idx}\n\n仓门铁锁咔哒一声。\n', encoding='utf-8')

            r = run_cli('-C', str(book), 'pack', 'C003', '--json')
            self.assertEqual(r.returncode, 0, r.stderr)
            payload = json.loads(r.stdout)
            meta = payload['meta']
            lmap = {x['id']: x['content'] for x in payload['layers']}
            self.assertEqual(
                [x['id'] for x in payload['layers']],
                ['L0_BOOK_CONSTANTS', 'L1_ACT_STATE', 'L2_ACT_PROSE', 'L3_SUMMONED', 'L4_TARGET_OUTLINE'],
            )
            self.assertEqual(meta['title'], '作品名称')
            self.assertFalse(meta['cold_start'])
            self.assertEqual(meta['act_start'], 'C003')
            self.assertEqual(meta['included_chapters'], ['C002'])
            self.assertEqual(meta['manifest']['state_focus'], '身无分文')
            self.assertEqual(meta['warnings']['missing_characters'], ['不存在的甲'])
            self.assertEqual(meta['warnings']['missing_rules'], ['缺席规则'])
            self.assertEqual(meta['warnings']['missing_foreshadowing'], ['F99'])
            # L0 checks: locked boundary + multi-line scale present; unsummoned rule NOT leaked
            self.assertIn('全书禁修仙超凡', lmap['L0_BOOK_CONSTANTS'])
            self.assertIn('1 两白银 = 1000 文铜钱', lmap['L0_BOOK_CONSTANTS'])
            self.assertNotIn('绝密私盐税则', lmap['L0_BOOK_CONSTANTS'])
            # L1 checks: act contract + irreversible log + snapshot (act-static placed BEFORE dynamic L3)
            self.assertIn('禁提前揭晓知府身份', lmap['L1_ACT_STATE'])
            self.assertIn('曹德昌交出三仓钥匙', lmap['L1_ACT_STATE'])
            self.assertIn('公堂劈封条立威', lmap['L1_ACT_STATE'])
            # L2 checks: monotonic act prose
            self.assertIn('仓门铁锁咔哒一声', lmap['L2_ACT_PROSE'])
            # L3 checks: exact 周明 matched (not 周明远) + exact F01 (not F010)
            self.assertIn('### 周明（堂弟）', lmap['L3_SUMMONED'])
            self.assertNotIn('### 周明远（主角）', lmap['L3_SUMMONED'])
            self.assertIn('F01', lmap['L3_SUMMONED'])
            self.assertNotIn('F010', lmap['L3_SUMMONED'])

            # Ultra-long act degradation with accurate loaded_han vs total_act_han
            for idx in range(3, 11):
                (book / '正文' / f'C{idx:03d}.md').write_text(f'# 第{idx}章\n\n' + '一二三四五六七八九十。' * 30 + '\n', encoding='utf-8')
            r_deg = run_cli('-C', str(book), 'pack', 'C011', '--act-start', 'C001', '--max-act-han', '1000', '--json')
            self.assertEqual(r_deg.returncode, 0, r_deg.stderr)
            dmeta = json.loads(r_deg.stdout)['meta']
            self.assertTrue(dmeta['degraded'])
            self.assertLessEqual(dmeta['loaded_han'], 1000)
            self.assertLess(dmeta['loaded_han'], dmeta['total_act_han'])
            self.assertEqual(len(dmeta['included_chapters']), 3)

            # --no-prose omits full prose body while listing chapter file paths in L2_ACT_PROSE
            r_np = run_cli('-C', str(book), 'pack', 'C003', '--no-prose', '--json')
            self.assertEqual(r_np.returncode, 0, r_np.stderr)
            np_data = json.loads(r_np.stdout)
            self.assertTrue(np_data['meta']['no_prose'])
            self.assertEqual(np_data['meta']['loaded_han'], 0)
            self.assertEqual(np_data['meta']['prose_files'], ['正文/C002.md'])
            np_layers = {x['id']: x['content'] for x in np_data['layers']}
            self.assertIn('正文/C002.md', np_layers['L2_ACT_PROSE'])

            # --out writes losslessly inside 草稿/ with exact layer_ranges and blocks writing outside 草稿/
            r_out = run_cli('-C', str(book), 'pack', 'C003', '--out', '草稿/pack_C003.md', '--json')
            self.assertEqual(r_out.returncode, 0, r_out.stderr)
            out_meta = json.loads(r_out.stdout)['meta']
            self.assertEqual(out_meta['out'], '草稿/pack_C003.md')
            self.assertIn('L0', out_meta['layer_ranges'])
            self.assertIn('L4', out_meta['layer_ranges'])
            pack_txt = (book / '草稿/pack_C003.md').read_text(encoding='utf-8')
            self.assertIn('<!-- L0_BOOK_CONSTANTS -->', pack_txt)
            self.assertIn('<!-- L4_TARGET_OUTLINE -->', pack_txt)
            self.assertEqual(run_cli('-C', str(book), 'pack', 'C003', '--out', '正文/bad_pack.md').returncode, 2)

            # L0 native sample hygiene lint catches 1st/2nd-order cliches
            bible_p = book / '设定/作品设定.md'
            bible_p.write_text(
                bible_p.read_text(encoding='utf-8')
                + '\n冷气瞬间消散。他拍桌道：“账目不对！”\n她冷声道：“你敢查？”\n',
                encoding='utf-8',
            )
            r_sh = run_cli('-C', str(book), 'pack', 'C003', '--no-prose', '--json')
            self.assertEqual(r_sh.returncode, 0, r_sh.stderr)
            sh_warns = json.loads(r_sh.stdout)['meta']['warnings'].get('sample_hygiene', [])
            self.assertTrue(any('瞬间' in w for w in sh_warns))

            # Plain prose under ## 原生样段 (without ###) MUST load L0;
            # unfilled placeholder MUST stay cold_start without pointing to examples
            (book / '设定/作品设定.md').write_text(
                '# 设定\n\n## 原生样段\n\n（待黄金三章定稿后锁定入库）\n',
                encoding='utf-8',
            )
            r_cs = run_cli('-C', str(book), 'pack', 'C003', '--no-prose')
            self.assertEqual(r_cs.returncode, 0, r_cs.stderr)
            self.assertIn('锁定 L0', r_cs.stderr)
            self.assertNotIn('examples', r_cs.stderr)

            (book / '设定/作品设定.md').write_text(
                '# 设定\n\n## 原生样段\n\n'
                '海面早就冻出一层糊涂冰，三号废泊位却自己漂进来一条船。老赵把半包烟拍在柜台上，没多说半句废话。\n',
                encoding='utf-8',
            )
            r_plain_l0 = run_cli('-C', str(book), 'pack', 'C003', '--no-prose', '--json')
            self.assertEqual(r_plain_l0.returncode, 0, r_plain_l0.stderr)
            d_plain_l0 = json.loads(r_plain_l0.stdout)
            self.assertFalse(d_plain_l0['meta']['cold_start'])
            self.assertTrue(any(l['id'] == 'L0_BOOK_CONSTANTS' and '三号废泊位' in l['content'] for l in d_plain_l0['layers']))

    def test_stats_check_hygiene_title_unicode_yaml_and_merge_dirs(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / '连载'
            (book / '正文').mkdir(parents=True)
            # Unicode superscript in book.yaml must not crash with ValueError
            (book / 'book.yaml').write_text(
                'title: ²\nchapters_dir: 正文\ndaily_target: 100\npublished_chapter: C001\nignore_names: 老周\n',
                encoding='utf-8',
            )
            (book / '正文/C001.md').write_text('# 第1章 开场\n\n老周把账本拍在柜台上。\n\n“三十两。”\n', encoding='utf-8')
            (book / '正文/C002.md').write_text(
                '# 第2章 第一卷陆沉归来\n\n他唇角勾起，指节微微发白，说这不是误会而是陷阱。\n\nTODO待补\n\n“未闭合引号\n',
                encoding='utf-8',
            )
            (book / '正文/C004.md').write_text('# 第4章 跳章\n\n正文四。\n', encoding='utf-8')
            (book / '正文/C005.md').write_text(
                '# 第5章 遥测检验\n\n'
                '冷气猛地消散，门锁骤然弹开，他冷笑一声。\n\n'
                '甲说道：“第一句。”\n'
                '乙问道：“第二句？”\n'
                '丙笑道：“第三句。”\n'
                '“第四句。”\n'
                '“第五句。”\n',
                encoding='utf-8',
            )

            # stats detects missing C003 (exit 1) and rejects span + --published (exit 2)
            rs = run_cli('-C', str(book), 'stats', '--per-chapter', '--json')
            self.assertEqual(rs.returncode, 1)
            self.assertEqual(json.loads(rs.stdout)['missing'], [3])
            self.assertEqual(run_cli('-C', str(book), 'stats', 'C001-C002', '--published', '1').returncode, 2)

            # check catches title fourth_wall + title AI name + 唇角勾起 + residue + unclosed quote
            rc = run_cli('-C', str(book), 'check', 'C001-C002', '--seams', '--hygiene', '--json')
            self.assertEqual(rc.returncode, 1)  # TODO residue hard error
            cdata = json.loads(rc.stdout)
            self.assertEqual(cdata['chapters'][0]['hygiene']['issues'], [])
            hyg_c2 = cdata['chapters'][1]['hygiene']['issues']
            c2_pairs = {(x['code'], x.get('match')) for x in hyg_c2}
            self.assertIn(('first_order_cliche', '唇角勾起'), c2_pairs)
            self.assertIn(('fourth_wall', '第一卷'), c2_pairs)
            self.assertIn(('ai_collapsed_name', '陆沉'), c2_pairs)

            # check --hygiene flags 2nd-order repeats and emits slimmed core rhythm metrics (no v3/v4 zombie keys)
            rc5 = run_cli('-C', str(book), 'check', 'C005', '--hygiene', '--json')
            self.assertEqual(rc5.returncode, 0, rc5.stderr)
            hyg5 = json.loads(rc5.stdout)['chapters'][0]['hygiene']
            hyg5_codes = {x['code'] for x in hyg5['issues']}
            self.assertIn('second_order_density', hyg5_codes)
            self.assertEqual(hyg5['rhythm']['second_order_count'], 3)
            self.assertGreater(hyg5['rhythm']['second_order_per_1k'], 3.0)
            for zombie_key in ('questions_per_1k', 'colon_dialogue_pct', 'avg_sent_han', 'short_para_pct', 'long_para_pct'):
                self.assertNotIn(zombie_key, hyg5['rhythm'])

            # Natural buildup paragraphs pass cleanly without false para_brick_wall
            natural_paras = ['这是一段约四十五字的自然蓄力叙事段落，先把市井人情与现场气味写透写顺，不硬切成干瘪电报。'] * 12
            (book / '正文/C006.md').write_text('# 第6章 自然蓄力\n\n' + '\n\n'.join(natural_paras) + '\n', encoding='utf-8')
            rc6 = run_cli('-C', str(book), 'check', 'C006', '--hygiene', '--no-config', '--json')
            t6 = {x['code'] for x in json.loads(rc6.stdout)['chapters'][0]['hygiene']['issues']}
            self.assertNotIn('para_brick_wall', t6)

            # Extreme brick-wall chapter, 猛地/骤然, dash_dense, 承接上章 -> all emitted codes in ALL_DIAGNOSTIC_CODES
            brick = '这是一段超过百字的厚砖块生肉正文，写着主角在雨夜里猛地攥着欠条又骤然摁住抽屉，承接上章继续把整条老街的拆迁底细、银行流水、家族恩怨与商铺地契全塞进同一个长段里反复交代——第一夹注——第二夹注——第三夹注——第四夹注。'
            (book / '正文/C007.md').write_text(
                '# 第7章 过渡水章\n\n'
                + '\n\n'.join([brick] * 5)
                + '\n\n甲道：“一。”\n乙道：“二。”\n丙道：“三。”\n',
                encoding='utf-8',
            )
            rc7 = run_cli('-C', str(book), 'check', 'C007', '--hygiene', '--no-config', '--json')
            hyg7 = json.loads(rc7.stdout)['chapters'][0]['hygiene']
            t7 = {x['code'] for x in hyg7['issues']}
            self.assertIn('para_brick_wall', t7)
            self.assertIn('second_order_density', t7)
            self.assertIn('dash_dense', t7)
            self.assertIn('fourth_wall', t7)
            self.assertTrue(t7.issubset(set(ALL_DIAGNOSTIC_CODES)))

            # --merge-dirs with --dir rejected; conflict reports exact file paths & respects chapter span
            (book / '草稿/act_01').mkdir(parents=True)
            (book / '草稿/act_02').mkdir(parents=True)
            (book / '草稿/act_01/C010.md').write_text('# 第10章 甲\n\n推门入室。\n', encoding='utf-8')
            (book / '草稿/act_02/C010.md').write_text('# 第10章 冲突\n\n重号。\n', encoding='utf-8')
            (book / '草稿/act_02/C011.md').write_text('# 第11章 乙\n\n灯火通明。\n', encoding='utf-8')
            self.assertEqual(run_cli('-C', str(book), 'check', '--dir', '正文', '--merge-dirs', '草稿/act_01').returncode, 2)
            # Filtering to C011-C011 excludes out-of-range duplicate C010
            self.assertEqual(run_cli('-C', str(book), 'check', 'C011-C011', '--merge-dirs', '草稿/act_01', '草稿/act_02').returncode, 0)
            rm_dup = run_cli('-C', str(book), 'check', '--merge-dirs', '草稿/act_01', '草稿/act_02', '--json')
            self.assertEqual(rm_dup.returncode, 1)
            dup_map = json.loads(rm_dup.stdout)['summary']['duplicate_files']
            self.assertEqual(dup_map['C010'], ['草稿/act_01/C010.md', '草稿/act_02/C010.md'])

    def test_export_and_split_security_boundaries(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            book = tmp_p / '完本'
            (book / '正文').mkdir(parents=True)
            (book / '正文/C001.md').write_text('# 破晓\n\n第一句正文。\n', encoding='utf-8')
            (book / '正文/C002.md').write_text('# 第2章 夜雨\n\n第二句正文。\n', encoding='utf-8')

            # Export JSON + preview conflict + dry-run JSON + preview output + atomic overwrite
            self.assertEqual(run_cli('-C', str(book), 'export', '--preview', '--json').returncode, 2)
            r_dry = run_cli('-C', str(book), 'export', '--dry-run', '--json')
            self.assertEqual(r_dry.returncode, 0, r_dry.stderr)
            dry_data = json.loads(r_dry.stdout)
            self.assertTrue(dry_data['ok'])
            self.assertTrue(dry_data['dry_run'])
            self.assertFalse(dry_data['exported'])
            self.assertEqual(dry_data['chapter_count'], 2)
            self.assertFalse((book / '导出/成稿.txt').exists())
            r_prev = run_cli('-C', str(book), 'export', '--preview')
            self.assertEqual(r_prev.returncode, 0, r_prev.stderr)
            self.assertIn('第一章 破晓', r_prev.stdout)

            r_ej = run_cli('-C', str(book), 'export', '--number-format', 'arabic', '--out', '导出/成稿.txt', '--json')
            self.assertEqual(r_ej.returncode, 0, r_ej.stderr)
            self.assertTrue(json.loads(r_ej.stdout)['exported'])
            self.assertEqual(run_cli('-C', str(book), 'export', '--out', '导出/成稿.txt', '--overwrite').returncode, 0)
            self.assertEqual(run_cli('-C', str(book), 'export', '--out', '正文/坏导出.txt').returncode, 2)

            # Raw GB18030 TXT: C3 货架 & C4 炸药 must NOT be mis-split as chapters; CWD fallback works
            raw_path = tmp_p / 'raw_gb.txt'
            raw_content = (
                '简介内容。\n'
                '第0章 楔子\n楔子文字。\n'
                '第一卷 初出茅庐\n'
                '第一章 起势\n正文一。\nC3 货架\nC4 炸药\n'
                '第三章 跳号\n正文三。\n'
            )
            raw_bytes = raw_content.encode('gb18030')
            raw_path.write_bytes(raw_bytes)

            r_sp = run_cli('-C', str(book), 'split', 'raw_gb.txt', '--out', '草稿/切分', '--json', cwd=tmp_p)
            self.assertEqual(r_sp.returncode, 1)  # missing C002 blocks default split
            sdata = json.loads(r_sp.stdout)
            self.assertFalse(sdata['ok'])
            self.assertEqual(sdata['chapter_count'], 2)
            self.assertEqual(sdata['written'], 0)

            r_sp_gap = run_cli('-C', str(book), 'split', 'raw_gb.txt', '--out', '草稿/切分', '--allow-gaps', '--json', cwd=tmp_p)
            self.assertEqual(r_sp_gap.returncode, 0, r_sp_gap.stderr)
            sdata_gap = json.loads(r_sp_gap.stdout)
            self.assertTrue(sdata_gap['ok'])
            self.assertEqual(sdata_gap['written'], 2)
            c1_txt = (book / '草稿/切分/C001.md').read_text(encoding='utf-8')
            self.assertIn('C3 货架', c1_txt)
            self.assertIn('C4 炸药', c1_txt)
            self.assertEqual(raw_path.read_bytes(), raw_bytes)

            # Duplicate chapters in raw TXT must block with zero files written
            dup_raw = tmp_p / 'dup.txt'
            dup_raw.write_text('第一章 甲\n内容一。\n第一章 乙\n内容二。\n', encoding='utf-8')
            r_dup = run_cli('-C', str(book), 'split', str(dup_raw), '--out', '草稿/重号测试', '--json')
            self.assertEqual(r_dup.returncode, 1)
            self.assertEqual(json.loads(r_dup.stdout)['written'], 0)
            self.assertFalse((book / '草稿/重号测试').exists())

            # Target filename occupied by subdirectory must be blocked cleanly before writing
            (book / '草稿/子目录冲突/C001.md').mkdir(parents=True)
            self.assertEqual(run_cli('-C', str(book), 'split', str(raw_path), '--out', '草稿/子目录冲突', '--overwrite').returncode, 2)

            # Symlink overwrite guard (executed when platform allows creating symlinks)
            sym_dir = book / '草稿/软链测试'
            sym_dir.mkdir(parents=True)
            sym_target = sym_dir / 'C001.md'
            try:
                os.symlink(book / '正文/C001.md', sym_target)
            except OSError:
                pass
            else:
                r_sym = run_cli('-C', str(book), 'split', str(raw_path), '--out', '草稿/软链测试', '--overwrite')
                self.assertEqual(r_sym.returncode, 2)
                self.assertIn('第一句正文', (book / '正文/C001.md').read_text(encoding='utf-8'))

    def test_builtin_templates_end_to_end_pack(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / '模板实测书'
            r_init = run_cli('-C', str(book), 'init', '--stage', 'serial', '--json')
            self.assertEqual(r_init.returncode, 0, r_init.stderr)

            # Fill minimal real values directly into generated builtin V6 templates
            bible_p = book / '设定/作品设定.md'
            bible_txt = bible_p.read_text(encoding='utf-8')
            bible_txt = bible_txt.replace(
                '- 能力、代价和不能越过的限制：',
                '- 能力、代价和不能越过的限制：冷库不凭空生粮生水，排热口必须外排。',
            ).replace(
                '- 必要的时间、资源或数值换算：',
                '- 必要的时间、资源或数值换算：1 吨纯钢 = 10 单位冷核热容。',
            ).replace(
                '### [规则或势力名称]',
                '### 吞铁排热铁律',
            ).replace(
                '- 在什么条件下起作用：',
                '- 在什么条件下起作用：吞噬金属须保持排风畅通。',
            )
            bible_p.write_text(bible_txt, encoding='utf-8')

            cast_p = book / '设定/人物.md'
            cast_txt = cast_p.read_text(encoding='utf-8').replace(
                '### [姓名]（身份与立场）',
                '### 许岩（主角）',
            )
            cast_p.write_text(cast_txt, encoding='utf-8')

            state_p = book / '记忆/状态账.md'
            state_txt = state_p.read_text(encoding='utf-8').replace(
                '- 仍然有效的约定与生活微承诺：',
                '- 仍然有效的约定与生活微承诺：一阶冷库 10㎡，距二阶差 15 吨废钢。',
            )
            state_p.write_text(state_txt, encoding='utf-8')

            out_p = book / '大纲/全书规划.md'
            out_txt = out_p.read_text(encoding='utf-8').replace(
                '- 核心主戏：',
                '- 核心主戏：许岩撬开废弃冷库，吞下第一吨废钢。',
            ).replace(
                '  - 出场人物：',
                '  - 出场人物：许岩',
            ).replace(
                '  - 动用规则与器物：',
                '  - 动用规则与器物：吞铁排热铁律',
            ).replace(
                '  - 状态关注：',
                '  - 状态关注：排热口冒白烟',
            )
            out_p.write_text(out_txt, encoding='utf-8')

            rp = run_cli('-C', str(book), 'pack', 'C001', '--json')
            self.assertEqual(rp.returncode, 0, rp.stderr)
            pdata = json.loads(rp.stdout)
            lmap = {x['id']: x['content'] for x in pdata['layers']}
            self.assertEqual(pdata['meta']['warnings'], {})
            self.assertIn('冷库不凭空生粮生水', lmap['L0_BOOK_CONSTANTS'])
            self.assertIn('1 吨纯钢 = 10 单位冷核热容', lmap['L0_BOOK_CONSTANTS'])
            self.assertIn('距二阶差 15 吨废钢', lmap['L1_ACT_STATE'])
            # Unfilled template bullets must not leak into L0/L1 as noise
            self.assertNotIn('时间锚点', lmap['L1_ACT_STATE'])
            self.assertNotIn('读者为哪种感受回来', lmap['L0_BOOK_CONSTANTS'])

            # Filled 创作基因 (tone red line / POV) must reach the writer via L0
            bible_p.write_text(
                bible_p.read_text(encoding='utf-8').replace(
                    '- 读者为哪种感受回来，什么会破坏这种乐趣：',
                    '- 读者为哪种感受回来，什么会破坏这种乐趣：第一人称囤货爽，禁绝症苦情。',
                ),
                encoding='utf-8',
            )
            rp2 = run_cli('-C', str(book), 'pack', 'C001', '--json')
            l0_2 = {x['id']: x['content'] for x in json.loads(rp2.stdout)['layers']}['L0_BOOK_CONSTANTS']
            self.assertIn('第一人称囤货爽', l0_2)

            # Blank chapter brief must raise an outline warning instead of packing silently
            out_p.write_text(
                out_p.read_text(encoding='utf-8').replace('许岩撬开废弃冷库，吞下第一吨废钢。', ''),
                encoding='utf-8',
            )
            rp3 = run_cli('-C', str(book), 'pack', 'C001', '--json')
            self.assertIn('missing_outline', json.loads(rp3.stdout)['meta']['warnings'])
            self.assertIn('### 吞铁排热铁律', lmap['L3_SUMMONED'])
            self.assertIn('### 许岩（主角）', lmap['L3_SUMMONED'])
            self.assertIn('### C001', lmap['L4_TARGET_OUTLINE'])

    def test_v5_vitality_radar_paired_dash_xiaoman_drift_and_l0_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / 'v5雷达实测书'
            self.assertEqual(run_cli('-C', str(book), 'init', '--stage', 'serial').returncode, 0)

            # 1) Normal single-sided dialogue/SFX dashes must NOT trigger dash_dense; 林小满 triggers ai_collapsed_name
            c1 = (
                '# 第1章 正常破折号与坍缩名\n\n'
                '“等一下——你刚才说啥来着？”\n\n'
                '“我说——”林小满端着热腾腾的豆浆晃过来，“这单房租差点没凑齐呢！”\n\n'
                '滋啦——油锅爆出香气。\n\n'
                '砰——大门被推开了。\n\n'
                '“哎呀——别急嘛！”他笑着把包子递过去，热气腾腾的，吃起来可真香啊。\n'
            )
            (book / '正文/C001.md').write_text(c1, encoding='utf-8')
            r1 = run_cli('-C', str(book), 'check', 'C001', '--hygiene', '--json')
            self.assertEqual(r1.returncode, 0, r1.stderr)
            h1 = json.loads(r1.stdout)['chapters'][0]['hygiene']
            t1 = {x['code'] for x in h1['issues']}
            self.assertNotIn('dash_dense', t1)
            self.assertIn('ai_collapsed_name', t1)
            # Exempting 林小满 via --ignore-names clears ai_collapsed_name
            r1_ig = run_cli('-C', str(book), 'check', 'C001', '--hygiene', '--ignore-names', '林小满', '--json')
            self.assertEqual(json.loads(r1_ig.stdout)['chapters'][0]['hygiene']['issues'], [])

            # 2) Advisory vitality_hints catches dehydration/flat/semi-classical/low-dialogue without blocking exit code
            dry_para = '城主入堂审簿，闻言默然颔首，遂令差役旋即封库，微哂未置可否，俄顷径自离席。'
            c2 = '# 第2章 脱水半文言样本\n\n' + '\n\n'.join([dry_para] * 28) + '\n'
            (book / '正文/C002.md').write_text(c2, encoding='utf-8')
            r2 = run_cli('-C', str(book), 'check', 'C002', '--hygiene', '--json')
            self.assertEqual(r2.returncode, 0, r2.stderr)
            h2 = json.loads(r2.stdout)['chapters'][0]['hygiene']
            vh_codes = {x['code'] for x in h2['vitality_hints']}
            self.assertIn('colloq_dehydration', vh_codes)
            self.assertNotIn('modal_flat', vh_codes)  # Disabled per-chapter in v5.1
            self.assertIn('semi_classical_hardening', vh_codes)
            self.assertIn('low_dialogue_share', vh_codes)
            self.assertTrue(vh_codes.issubset(set(ALL_DIAGNOSTIC_CODES)))

            # 3) Multi-chapter (>=3) drift_trend summary detects expansion + dehydration drift
            c3 = '# 第3章 继续漂移\n\n' + '\n\n'.join([dry_para * 2] * 14) + '\n'
            (book / '正文/C003.md').write_text(c3, encoding='utf-8')
            r_all = run_cli('-C', str(book), 'check', 'C001-C003', '--hygiene', '--ignore-names', '林小满', '--json')
            self.assertEqual(r_all.returncode, 0, r_all.stderr)
            dt = json.loads(r_all.stdout)['summary'].get('drift_trend')
            self.assertIsNotNone(dt)
            self.assertEqual((dt['from_cid'], dt['to_cid']), ('C001', 'C003'))
            self.assertIn('段长膨胀', dt['flags'])
            self.assertIn('口语脱水', dt['flags'])

            # 4) pack L0 native sample vitality guard catches dehydrated/thick L0 samples
            bible_p = book / '设定/作品设定.md'
            bible_txt = bible_p.read_text(encoding='utf-8').replace(
                '### 切片 1（来源：C001）',
                '### 切片 1（来源：C001）\n' + dry_para * 4,
            )
            bible_p.write_text(bible_txt, encoding='utf-8')
            rp = run_cli('-C', str(book), 'pack', 'C002', '--json')
            self.assertEqual(rp.returncode, 0, rp.stderr)
            sh_warns = json.loads(rp.stdout)['meta']['warnings'].get('sample_hygiene', [])
            self.assertTrue(any('段均偏厚' in w for w in sh_warns), sh_warns)
            self.assertTrue(any('口语结构偏干' in w for w in sh_warns), sh_warns)

    def test_v5_corner_quotes_brief_strict_xiaoman_and_windowed_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / 'v5细节回归书'
            self.assertEqual(run_cli('-C', str(book), 'init', '--stage', 'serial').returncode, 0)

            # 1) Corner quotes 「」/『』 counted as dialogue; semi-classical inside 「」 ignored; 甚至/第一卷宗 no false positive
            c1 = (
                '# 第1章 卷宗与直角引号\n\n'
                '他翻开第一卷宗，甚至连茶都没顾上喝，大小满地都是碎纸。\n\n'
                '「岂敢违抗？我这就去办呀！」\n\n'
                '『咋这么急呢，先把门锁上呗。』\n'
            )
            (book / '正文/C001.md').write_text(c1, encoding='utf-8')
            r1 = run_cli('-C', str(book), 'check', 'C001', '--hygiene', '--strict', '--json')
            self.assertEqual(r1.returncode, 0, r1.stderr)
            h1 = json.loads(r1.stdout)['chapters'][0]['hygiene']
            self.assertEqual(h1['issues'], [])
            self.assertGreater(h1['rhythm']['dialogue_para_pct'], 60.0)
            self.assertEqual(h1['rhythm']['semi_classical_per_10k'], 0.0)
            self.assertGreater(h1['rhythm']['modal_colloq_per_1k'], 0.0)

            # 2) Expanded *小满 matching + --strict blocking exit code 1 + --ignore-names 小满 exemption
            c2 = '# 第2章 坍缩名严检\n\n赵小满端着饭盒推开门。\n'
            (book / '正文/C002.md').write_text(c2, encoding='utf-8')
            r2_strict = run_cli('-C', str(book), 'check', 'C002', '--hygiene', '--strict', '--json')
            self.assertEqual(r2_strict.returncode, 1)
            r2_ig = run_cli('-C', str(book), 'check', 'C002', '--hygiene', '--strict', '--ignore-names', '小满', '--json')
            self.assertEqual(r2_ig.returncode, 0, r2_ig.stderr)

            # 3) --brief MUST NOT swallow Track 2 vitality_hints, and --strict still exits 0 for Track 2 only
            dry_para = '城主入堂审簿，闻言登时复又颔首，岂能皆信，遂令差役旋即封库，微哂未置可否。'
            c3 = '# 第3章 纯生命力灯\n\n' + '\n\n'.join([dry_para] * 28) + '\n'
            (book / '正文/C003.md').write_text(c3, encoding='utf-8')
            r3_brief = run_cli('-C', str(book), 'check', 'C003', '--brief', '--hygiene', '--strict', '--json')
            self.assertEqual(r3_brief.returncode, 0, r3_brief.stderr)
            d3 = json.loads(r3_brief.stdout)
            self.assertEqual(d3['summary']['vitality_flagged'], 1)
            self.assertEqual(len(d3['chapters']), 1)
            self.assertIn('semi_classical_hardening', {x['code'] for x in d3['chapters'][0]['hygiene']['vitality_hints']})

            # 4) Windowed drift_trend on >=6 chapters (window_size == 3)
            lively_para = '“哎呀，这碗面咋这么香呢！”他吸溜了一大口，热汤顺着嗓子眼暖到了胃里。'
            for idx in (1, 2, 3):
                (book / f'正文/C{idx:03d}.md').write_text(
                    f'# 第{idx}章 鲜活前段\n\n' + '\n\n'.join([lively_para] * 25) + '\n',
                    encoding='utf-8',
                )
            for idx in (4, 5, 6):
                (book / f'正文/C{idx:03d}.md').write_text(
                    f'# 第{idx}章 脱水后段\n\n' + '\n\n'.join([dry_para * 2] * 14) + '\n',
                    encoding='utf-8',
                )
            r6 = run_cli('-C', str(book), 'check', 'C001-C006', '--hygiene', '--json')
            self.assertEqual(r6.returncode, 0, r6.stderr)
            dt6 = json.loads(r6.stdout)['summary']['drift_trend']
            self.assertEqual(dt6['window_size'], 3)
            self.assertIn('段长膨胀', dt6['flags'])
            self.assertIn('口语脱水', dt6['flags'])

            # 5) Single-chapter para_thick advisory respects historical genre (48 vs 52)
            mid_para = '这是一段恰好五十个汉字的自然蓄力叙事段落，先把整条老街的市井人情、街坊议论和现场动静交代清楚，顺便带出人物脾气。'
            (book / '正文/C007.md').write_text('# 第7章 中段测试\n\n' + '\n\n'.join([mid_para] * 20) + '\n', encoding='utf-8')
            r7_fast = run_cli('-C', str(book), 'check', 'C007', '--hygiene', '--no-config', '--json')
            vh7_fast = {x['code'] for x in json.loads(r7_fast.stdout)['chapters'][0]['hygiene']['vitality_hints']}
            self.assertIn('para_thick', vh7_fast)
            (book / 'book.yaml').write_text('genre: 历史权谋\nrhythm: fast\nchapters_dir: 正文\n', encoding='utf-8')
            r7_hist = run_cli('-C', str(book), 'check', 'C007', '--hygiene', '--json')
            vh7_hist = {x['code'] for x in json.loads(r7_hist.stdout)['chapters'][0]['hygiene']['vitality_hints']}
            self.assertNotIn('para_thick', vh7_hist)

    def test_v51_split_sequentiality_preface_duplicates_encoding_and_extras(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            book = tmp_p / '切分回归书'
            self.assertEqual(run_cli('-C', str(book), 'init', '--stage', 'serial').returncode, 0)

            # K1 + H1 + H2 + M1 + M2 + M7 + --strip-notes combined raw TXT
            raw_a = tmp_p / 'case_a.txt'
            raw_a.write_text(
                '这是卷首简介内容，保留不能丢。\n'
                '第0章 楔子\n楔子里的故事。\n'
                '第一卷 风起\n这是卷首语。\n'
                '第1章 我们是假面小……\n'
                '正文第一段。\n'
                '第三章写完了他才睡。\n'
                'C919 客机起飞了。\n'
                '### 第5章 小标题\n'
                '小标题后面的正文。\n'
                '----------------------------------------\n'
                '作者有话说：求月票求助力！\n'
                '第２章 感谢你送来的人头；让我大胆胡说一下\n'
                '全角数字和分号标题的正文。\n'
                '\ufeff第3章 拼接处带BOM。\n'
                '中段带BOM和句号结尾章题的正文。\n'
                '番外一 师父的往事\n'
                '师父年轻时候的事。\n'
                '完本感言\n'
                '感谢大家一路陪伴。\n',
                encoding='utf-8',
            )
            r_a = run_cli('-C', str(book), 'split', str(raw_a), '--out', '草稿/a', '--strip-notes', '--json')
            self.assertEqual(r_a.returncode, 0, r_a.stdout + r_a.stderr)
            da = json.loads(r_a.stdout)
            self.assertTrue(da['ok'])
            self.assertEqual(da['chapter_count'], 3)
            self.assertEqual(da['missing'], [])
            self.assertEqual(da['written'], 3)
            self.assertIn('楔子.md', da['extra_files_written'])
            self.assertIn('卷01_卷首.md', da['extra_files_written'])
            self.assertIn('番外01.md', da['extra_files_written'])
            self.assertIn('附录01.md', da['extra_files_written'])
            c1 = (book / '草稿/a/C001.md').read_text(encoding='utf-8')
            self.assertIn('第三章写完了他才睡', c1)
            self.assertIn('C919 客机起飞了', c1)
            self.assertIn('### 第5章 小标题', c1)
            self.assertNotIn('求月票求助力', c1)
            self.assertNotIn('----------------------------------------', c1)
            self.assertIn('楔子里的故事', (book / '草稿/a/楔子.md').read_text(encoding='utf-8'))

            # K2: per-volume chapter reset auto-offset (Case B)
            raw_b = tmp_p / 'case_b.txt'
            raw_b.write_text(
                '第一卷 启程\n第1章 甲\n内容一。\n第2章 乙\n内容二。\n'
                '第二卷 破局\n第1章 丙\n内容三。\n第2章 丁\n内容四。\n',
                encoding='utf-8',
            )
            r_b = run_cli('-C', str(book), 'split', str(raw_b), '--out', '草稿/b', '--json')
            self.assertEqual(r_b.returncode, 0, r_b.stdout)
            db = json.loads(r_b.stdout)
            self.assertEqual(db['chapter_count'], 4)
            self.assertEqual(db['duplicates'], [])
            self.assertTrue(db['volume_resets'])

            # K2: --on-duplicate sequential & suffix + dry-run duplicate_details
            raw_dup = tmp_p / 'dup2.txt'
            raw_dup.write_text('第1章 甲\n内容甲。\n第1章 乙\n内容乙。\n第2章 丙\n内容丙。\n', encoding='utf-8')
            r_dry = run_cli('-C', str(book), 'split', str(raw_dup), '--dry-run', '--json')
            self.assertEqual(r_dry.returncode, 1)
            dd = json.loads(r_dry.stdout)
            self.assertEqual(len(dd['duplicate_details']), 1)
            self.assertEqual(len(dd['duplicate_details'][0]['occurrences']), 2)

            r_seq = run_cli('-C', str(book), 'split', str(raw_dup), '--out', '草稿/seq', '--on-duplicate', 'sequential', '--json')
            self.assertEqual(r_seq.returncode, 0, r_seq.stdout)
            self.assertEqual(json.loads(r_seq.stdout)['written'], 3)
            self.assertTrue((book / '草稿/seq/C003.md').is_file())

            r_sfx = run_cli('-C', str(book), 'split', str(raw_dup), '--out', '草稿/sfx', '--on-duplicate', 'suffix', '--json')
            self.assertEqual(r_sfx.returncode, 0, r_sfx.stdout)
            self.assertTrue((book / '草稿/sfx/C001b.md').is_file())

            # M3: empty chapter blocked by default, allowed with --allow-empty
            raw_empty = tmp_p / 'empty_ch.txt'
            raw_empty.write_text('第1章 空章\n\n第2章 正常\n有内容。\n', encoding='utf-8')
            r_eb = run_cli('-C', str(book), 'split', str(raw_empty), '--out', '草稿/eb', '--json')
            self.assertEqual(r_eb.returncode, 1)
            self.assertEqual(json.loads(r_eb.stdout)['written'], 0)
            self.assertEqual(json.loads(r_eb.stdout)['empty_chapters'], [1])
            r_ea = run_cli('-C', str(book), 'split', str(raw_empty), '--out', '草稿/ea', '--allow-empty', '--json')
            self.assertEqual(r_ea.returncode, 0, r_ea.stdout)
            self.assertEqual(json.loads(r_ea.stdout)['written'], 2)

            # M4: UTF-16 BOM, sparse bad-byte UTF-8 recovery, Big5 rejection
            raw_u16 = tmp_p / 'u16.txt'
            raw_u16.write_bytes('第1章 宽字节\n这是宽字节正文。\n'.encode('utf-16'))
            r_u16 = run_cli('-C', str(book), 'split', str(raw_u16), '--dry-run', '--json')
            self.assertEqual(r_u16.returncode, 0, r_u16.stdout)
            self.assertEqual(json.loads(r_u16.stdout)['encoding'], 'utf-16')

            raw_corrupt = tmp_p / 'corrupt.txt'
            good_bytes = ('第1章 坏字节\n' + '这是正常的中文正文句子。\n' * 30).encode('utf-8')
            raw_corrupt.write_bytes(good_bytes[:50] + b'\xff' + good_bytes[50:])
            r_cor = run_cli('-C', str(book), 'split', str(raw_corrupt), '--dry-run', '--json')
            self.assertEqual(r_cor.returncode, 0, r_cor.stdout)
            d_cor = json.loads(r_cor.stdout)
            self.assertEqual(d_cor['encoding'], 'utf-8-sig(recovered)')
            self.assertGreaterEqual(d_cor['garble_count'], 1)

            raw_big5 = tmp_p / 'big5.txt'
            raw_big5.write_bytes(('第一章 繁體測試\n這是一段很長的繁體中文小說內容，用來測試編碼偵測會不會誤判。\n' * 5).encode('big5'))
            r_b5 = run_cli('-C', str(book), 'split', str(raw_big5), '--dry-run', '--json')
            self.assertEqual(r_b5.returncode, 2)
            err_b5 = json.loads(r_b5.stdout)
            self.assertFalse(err_b5['ok'])
            self.assertIn('Big5', err_b5['error']['message'])

    def test_v51_title_matching_fanqie_count_scan_and_export_extras(self):
        # L1/L2 numeral and Han checks
        self.assertEqual(parse_cn_int('一百五'), 150)
        self.assertEqual(parse_cn_int('一百一'), 110)
        self.assertEqual(parse_cn_int('廿一'), 21)
        self.assertEqual(parse_cn_int('卅二'), 32)
        self.assertEqual(parse_cn_int('壹拾贰'), 12)
        self.assertEqual(parse_cn_int('２３'), 23)

        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / '标题与计数书'
            (book / '正文').mkdir(parents=True)
            # M5: C3 货架 not swallowed; plain 第1章 我们是假面小…… stripped cleanly; M6 mismatch caught
            (book / '正文/C001.md').write_text('第1章 我们是假面小……\n\nC3 货架上摆着工具。\n……\n※\n----------------------------------------\n', encoding='utf-8')
            (book / '正文/C002.md').write_text('# 第7章 错号标题\n\n正文二〇二六。\n', encoding='utf-8')
            (book / '正文/C003.md').write_text('第3章里他死了。\n\n后续正文。\n', encoding='utf-8')
            # M11: non-chapter files (date, decimal, backup, C000) must be safely ignored
            (book / '正文/2026-12-10 日记.md').write_text('日记。\n', encoding='utf-8')
            (book / '正文/1.5 修订.md').write_text('修订。\n', encoding='utf-8')
            (book / '正文/001-旧版.md').write_text('旧版。\n', encoding='utf-8')
            (book / '正文/C000.md').write_text('楔子。\n', encoding='utf-8')
            (book / '正文/楔子.md').write_text('# 楔子\n\n前传正文。\n', encoding='utf-8')
            (book / '正文/番外01.md').write_text('# 番外一\n\n番外正文。\n', encoding='utf-8')

            rc = run_cli('-C', str(book), 'check', '--json')
            self.assertEqual(rc.returncode, 0, rc.stdout + rc.stderr)
            cd = json.loads(rc.stdout)
            self.assertEqual(cd['summary']['chapter_count'], 3)
            # M8: 40 hyphens must NOT inflate fanqie count of C001
            self.assertLess(cd['chapters'][0]['fanqie'], 25)
            # M6: C002 heading number mismatch detected
            c2_hint_types = {h['type'] for h in cd['chapters'][1]['hints']}
            self.assertIn('heading_number_mismatch', c2_hint_types)

            # Export --dry-run alias + --include-extras + no duplicate title on C001 + no swallowed first line on C003
            r_prev = run_cli('-C', str(book), 'export', '--dry-run', '--include-extras')
            self.assertEqual(r_prev.returncode, 0, r_prev.stderr)
            self.assertIn('前传正文', r_prev.stdout)
            self.assertIn('第一章 我们是假面小……', r_prev.stdout)
            self.assertNotIn('第1章 我们是假面小……', r_prev.stdout)
            self.assertIn('C3 货架上摆着工具', r_prev.stdout)
            self.assertIn('第3章里他死了', r_prev.stdout)
            self.assertIn('番外正文', r_prev.stdout)

    def test_v51_pack_self_checks_budget_and_tail_summary(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / '装包自检书'
            self.assertEqual(run_cli('-C', str(book), 'init', '--stage', 'serial').returncode, 0)
            (book / '设定/人物.md').write_text('# 人物\n\n## 核心\n\n### 宁致远（主角）\n- 身份：修鞋匠。\n', encoding='utf-8')
            # Wrong act heading level (## 第1幕) + wrong chapter heading level (## C002)
            (book / '大纲/全书规划.md').write_text(
                '# 规划\n\n'
                '## 第1幕 错层级幕（C001-C004）\n- 合同。\n\n'
                '### C001\n- 核心主戏：修鞋。\n- **本场召唤清单**：\n  - 出场角色：宁致远、宁\n\n'
                '## C002\n- 核心主戏：错层级章纲。\n\n'
                '### C003\n- 核心主戏：空清单标签。\n- **本场召唤清单**：\n  - 演员表：张三\n',
                encoding='utf-8',
            )
            r1 = run_cli('-C', str(book), 'pack', 'C001', '--json')
            d1 = json.loads(r1.stdout)['meta']
            # Manifest synonym 出场角色 works; single-char 宁 is NOT silently matched to 宁致远
            self.assertIn('宁致远', d1['manifest']['characters'])
            self.assertIn('宁', d1['warnings'].get('missing_characters', []))
            self.assertTrue(any('###' in w for w in d1['warnings'].get('structure_drift', [])))

            r2 = run_cli('-C', str(book), 'pack', 'C002', '--json')
            d2 = json.loads(r2.stdout)['meta']
            self.assertTrue(any('###' in w for w in d2['warnings'].get('structure_drift', [])))

            r3 = run_cli('-C', str(book), 'pack', 'C003', '--json')
            d3 = json.loads(r3.stdout)['meta']
            self.assertTrue(d3['warnings'].get('empty_manifest'))

            # Progressive --budget-tokens & old-book tail summary skipping separators + author notes
            for idx in range(1, 6):
                (book / f'正文/C00{idx}.md').write_text(
                    f'# 第{idx}章 旧书第{idx}章\n\n'
                    + '老街下雨的夜里他修完最后一只鞋，抬头看见门外站着穿雨衣的人。\n\n' * 15
                    + '----------------------------------------\n'
                    + '作者有话说：求助力加更！\n',
                    encoding='utf-8',
                )
            r_bud = run_cli('-C', str(book), 'pack', 'C006', '--act-start', 'C001', '--budget-tokens', '1800', '--json')
            self.assertEqual(r_bud.returncode, 0, r_bud.stderr)
            pb = json.loads(r_bud.stdout)
            self.assertTrue(pb['meta']['degraded'])
            l2 = {x['id']: x['content'] for x in pb['layers']}['L2_ACT_PROSE']
            self.assertIn('渐进降级摘要', l2)
            self.assertIn('穿雨衣的人', l2)
            self.assertNotIn('末段：----', l2)

    def test_v51_exit_codes_json_errors_filters_and_hygiene_recalibration(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / '契约回归书'
            (book / '正文').mkdir(parents=True)
            # M9: --strict without --hygiene returns exit 2 + valid JSON error
            r_st = run_cli('-C', str(book), 'check', '--strict', '--json')
            self.assertEqual(r_st.returncode, 2)
            self.assertFalse(json.loads(r_st.stdout)['ok'])
            self.assertEqual(json.loads(r_st.stdout)['error']['code'], 'invalid_args')

            # M9: single-dir duplicate chapter returns exit 1 + valid JSON error
            (book / '正文/C001.md').write_text('# 第1章 甲\n\n正文。\n', encoding='utf-8')
            (book / '正文/第1章.md').write_text('# 第1章 乙\n\n正文。\n', encoding='utf-8')
            r_dup = run_cli('-C', str(book), 'check', '--json')
            self.assertEqual(r_dup.returncode, 1)
            self.assertEqual(json.loads(r_dup.stdout)['error']['code'], 'duplicate_chapter')
            (book / '正文/第1章.md').unlink()

            # M9: stats with empty chapter returns exit 1
            (book / '正文/C002.md').write_text('# 第2章 空稿\n\n', encoding='utf-8')
            r_empty_stats = run_cli('-C', str(book), 'stats', '--json')
            self.assertEqual(r_empty_stats.returncode, 1)
            self.assertEqual(json.loads(r_empty_stats.stdout)['empty_chapters'], [2])

            # L5 + L9 + L10 + L11 + ai_tone_density
            (book / '正文/C002.md').write_text(
                '# 第2章 完本感言\n\n第一卷写完了，谢谢全书读者。宪法第三章也这么写。\n\n"直引号对话也能识别。"\n',
                encoding='utf-8',
            )
            (book / '正文/C003.md').write_text(
                '# 第3章 腔调测试\n\n空气仿佛在这一刻凝固，他一字一顿地说道，语气不容置疑，命运的齿轮拉开了序幕。\n',
                encoding='utf-8',
            )
            r_c2 = run_cli('-C', str(book), 'check', 'C002', '--hygiene', '--json')
            h2 = json.loads(r_c2.stdout)['chapters'][0]['hygiene']
            self.assertEqual(h2['issues'], [])  # 完本感言 exempts fourth_wall; 全书 & 宪法第三章 don't false-trigger
            self.assertGreater(h2['rhythm']['dialogue_para_pct'], 0.0)  # ASCII straight quotes counted

            r_sum = run_cli('-C', str(book), 'check', '--hygiene', '--summary-only', '--json')
            ds = json.loads(r_sum.stdout)
            self.assertEqual(ds['chapters'], [])
            self.assertIn('ai_tone_density', ds['summary']['code_counts'])

            r_flt = run_cli('-C', str(book), 'check', '--hygiene', '--brief', '--codes', 'ai_tone_density', '--limit', '1', '--json')
            df = json.loads(r_flt.stdout)
            self.assertEqual(len(df['chapters']), 1)
            self.assertEqual(df['chapters'][0]['cid'], 'C003')

            # L11: --merge-dirs deduplicates identical directory arguments
            r_md = run_cli('-C', str(book), 'check', '--merge-dirs', '正文', '正文', '--json')
            self.assertEqual(r_md.returncode, 0, r_md.stdout)
            self.assertEqual(json.loads(r_md.stdout)['summary']['duplicates'], [])

    def test_v52_split_sequential_author_typos_and_negative_guards(self):
        raw = (
            '第1章 正常开篇\n'
            '这是第一章正文。他站在巷口听见雨声。\n'
            '第99 个方案写得太草率了，根本不能直接照搬。\n'
            '99章那年大家还没搬出老城。\n'
            '第2章《括号紧贴无空格》\n'
            '这是第二章正文，验证开括号紧贴章字被视作有效分隔。\n'
            '第3 漏打章字的标题\n'
            '这是第三章正文，验证严格连续序号下漏打章字可无损召回。\n'
            '第4篇 误用篇字代章\n'
            '这是第四章正文，验证严格连续序号下篇字可无损召回。\n'
            '5章 漏打第字的标题\n'
            '这是第五章正文，验证严格连续序号下漏打第字可无损召回。\n'
            '第6章 正常收尾\n'
            '这是第六章正文，验证后续章节继续正常切分。\n'
        )
        res = parse_raw_txt_chapters(raw)
        nums = [e['chapter'] for e in res['entries']]
        titles = [e['title'] for e in res['entries']]
        self.assertEqual(nums, [1, 2, 3, 4, 5, 6], f'Unexpected split chapters: {nums} / {titles}')
        self.assertEqual(titles[1], '《括号紧贴无空格》')
        self.assertEqual(titles[2], '漏打章字的标题')
        self.assertEqual(titles[3], '误用篇字代章')
        self.assertEqual(titles[4], '漏打第字的标题')

        # Negative guard: non-sequential prose lines must NEVER split
        prose_noise = (
            '第1章 首章\n'
            '第2 个想法听起来不错，但他摇头拒绝了。\n'
            '第10 远跳漏章字不是章节。\n'
            '20章 远跳漏第字也不是章节。\n'
            '第2章 次章\n'
            '次章正文。\n'
        )
        res_neg = parse_raw_txt_chapters(prose_noise)
        self.assertEqual([e['chapter'] for e in res_neg['entries']], [1, 2])

    def test_v531_pack_early_ai_collapsed_name_warning(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / '坍缩名早检'
            self.assertEqual(run_cli('-C', str(book), 'init', '--stage', 'seed', '--json').returncode, 0)
            (book / '设定/人物.md').write_text(
                '# 人物库\n\n## 核心人物\n\n### 沈砚（定位：主角）\n- 身份与处境：审计师\n\n'
                '## 常驻小人物名录\n\n| 姓名与称呼 | 身份 |\n|---|---|\n| 陆沉 | 路人 |\n',
                encoding='utf-8',
            )
            (book / '大纲/全书规划.md').write_text(
                '# 规划\n\n## 单幕幕纲\n\n### 第1幕 起势（C001-C005）\n- 幕型：开局\n\n'
                '## 单章轻章纲\n\n### C001（第1卷 第1幕）\n- 核心主戏：主角初登场查账破局。\n'
                '- 本场召唤清单：\n  - 出场人物：沈砚\n',
                encoding='utf-8',
            )
            r_warn = run_cli('-C', str(book), 'pack', 'C001', '--json')
            self.assertEqual(r_warn.returncode, 0, r_warn.stderr)
            warns = json.loads(r_warn.stdout)['meta']['warnings']
            self.assertIn('ai_collapsed_names', warns)
            self.assertIn('沈砚', warns['ai_collapsed_names'])
            self.assertIn('陆沉', warns['ai_collapsed_names'])

            # Respect book.yaml ignore_names
            cfg_p = book / 'book.yaml'
            cfg_p.write_text(cfg_p.read_text(encoding='utf-8') + '\nignore_names: 沈砚,陆沉\n', encoding='utf-8')
            r_ok = run_cli('-C', str(book), 'pack', 'C001', '--json')
            self.assertEqual(r_ok.returncode, 0, r_ok.stderr)
            self.assertNotIn('ai_collapsed_names', json.loads(r_ok.stdout)['meta']['warnings'])

    def test_v540_single_asterisk_italic_leak_and_matrix_pack(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / '微观戏剧回归书'
            self.assertEqual(run_cli('-C', str(book), 'init', '--stage', 'seed', '--json').returncode, 0)

            # 1) Single-asterisk italic leak is caught; * * * divider & arithmetic 2 * 3 * 4 have zero false positives
            (book / '正文/C001.md').write_text(
                '# 第1章 纸条\n\n他抖开雨衣兜里的湿纸条，上头歪歪斜斜写着一行字。\n\n*别跳窗，原件在他包里。*\n',
                encoding='utf-8',
            )
            (book / '正文/C002.md').write_text(
                '# 第2章 账房\n\n他在草稿纸上顺手算了笔账，2 * 3 * 4 刚好二十四两。\n\n* * *\n\n后院铁门吱呀一声推开了。\n',
                encoding='utf-8',
            )
            rc = run_cli('-C', str(book), 'check', 'C001-C002', '--json')
            self.assertEqual(rc.returncode, 0, rc.stdout + rc.stderr)
            ch_by_id = {c['cid']: c for c in json.loads(rc.stdout)['chapters']}
            c1_hints = ch_by_id['C001']['hints']
            self.assertEqual([h['type'] for h in c1_hints], ['markdown_leak'])
            self.assertIn('斜体星号', c1_hints[0]['message'])
            self.assertEqual(ch_by_id['C002']['hints'], [])

            # 2) New v5.4 template fields (戏剧悖论三问 & 多方私心矩阵) pass cleanly through pack L0 & L1
            (book / '设定/作品设定.md').write_text(
                '# 作品设定\n\n## 创作基因\n'
                '- 主驱动赛道与人称视角：都市脑洞快爽，第三人称\n'
                '- 活设定戏剧悖论三问（日常玩法 / 危机两难 / 人际反差与副作用）：收旧账必当场返还半成真话，既能揭穿骗局又容易把自家底牌漏给债主。\n\n'
                '## 锁定边界\n- 物理禁区：仅对纸面契约生效。\n\n'
                '## 世界刻度\n- **唯一换算公式**：一笔旧账换一次十秒测谎。\n',
                encoding='utf-8',
            )
            (book / '设定/人物.md').write_text(
                '# 人物库\n\n## 核心人物\n\n### 周铁柱（主角）\n- 身份：修表摊老板。\n',
                encoding='utf-8',
            )
            (book / '大纲/全书规划.md').write_text(
                '# 故事三级规划\n\n## 单幕幕纲\n\n'
                '### 第1幕 赊账破冰（C001-C006）\n'
                '- 幕型与玩法标签：开局破冰｜当铺对账\n'
                '- 核心局势与利益碰撞：周铁柱被迫接手老舅烂账。\n'
                '- 多方私心矩阵（各方隐瞒 / 彼此误判 / 第三方搅脏节点）：大伯瞒了真借条藏在表壳里；债主误判周铁柱手里有备份；房东中途带人封门搅脏全场。\n'
                '- **幕初→幕末状态变更合同**：从被堵门逼债到反咬债主签下十倍违约金。\n\n'
                '## 单章轻章纲\n\n'
                '### C001（第1卷 第1幕）\n'
                '- 接续与视角：开篇，周铁柱视角\n'
                '- 章题：表壳里的真借条\n'
                '- 核心主戏（40–70 字纯因果）：债主上门抄摊，周铁柱借修表拖延撞出大伯藏匿真借条。\n'
                '- **本场召唤清单**：\n'
                '  - 出场人物：周铁柱\n',
                encoding='utf-8',
            )
            rp = run_cli('-C', str(book), 'pack', 'C001', '--json')
            self.assertEqual(rp.returncode, 0, rp.stderr)
            pd = json.loads(rp.stdout)
            layers = {x['id']: x['content'] for x in pd['layers']}
            self.assertIn('戏剧悖论三问', layers['L0_BOOK_CONSTANTS'])
            self.assertIn('收旧账必当场返还半成真话', layers['L0_BOOK_CONSTANTS'])
            self.assertIn('多方私心矩阵', layers['L1_ACT_STATE'])
            self.assertIn('房东中途带人封门搅脏全场', layers['L1_ACT_STATE'])
            # C001 & C002 exist in 正文/ from step 1, so repacking C001 accurately flags rewrite_spoiler_risk
            self.assertEqual(list(pd['meta']['warnings'].keys()), ['rewrite_spoiler_risk'])

    def test_v550_voice_baseline_takeover_overdue_fs_hygiene_and_seams(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / '统合闭环书'
            self.assertEqual(run_cli('-C', str(book), 'init', '--stage', 'serial', '--json').returncode, 0)
            (book / '设定/作品设定.md').write_text(
                '# 作品设定\n\n## 创作基因\n- 赛道：都市轻喜\n\n'
                '## 原生样段\n\n'
                '他猛地拍了下柜台，笑着把旧账本推回去：“你别拿去年那套唬我。”\n\n'
                '“谁唬你了，账上清清楚楚呢。”\n',
                encoding='utf-8',
            )
            (book / '记忆/状态账.md').write_text(
                '# 动态状态账\n\n## 本幕热态\n- 截至章号：C011\n\n'
                '## 伏笔台账\n\n'
                '| ID | 铺垫内容与当下用途 | 埋设章 | 谁知道 / 读者知道 | 预计回收 | 实际回收 |\n'
                '|---|---|---|---|---|---|\n'
                '| F01 | 铁皮盒暗格钥匙 | C002 | 读者知道 | 第2幕（C008-C010） | |\n'
                '| F02 | 已核销旧账 | C003 | 双方知道 | C006 | C006 |\n'
                '| F03 | 远期终局线索 | C004 | 读者知道 | C030 | 待收 |\n'
                '| F04 | 模糊时间描述 | C005 | 读者知道 | 卷末 | |\n'
                '| F05 | 卷级描述不可误报 | C005 | 读者知道 | 第1卷 | |\n'
                '| F06 | 幕级描述不可误报 | C005 | 读者知道 | 第2幕 | |\n'
                '| F07 | 中文数字章号逾期 | C002 | 读者知道 | 第8-9章 | 待收 |\n',
                encoding='utf-8',
            )
            (book / '大纲/全书规划.md').write_text(
                '# 规划\n\n## 单幕幕纲\n\n### 第2幕 中盘起势（C009-C015）\n- 幕型：主战\n\n'
                '## 单章轻章纲\n\n### C012（第1卷 第2幕）\n- 核心主戏：核对铁皮盒旧账。\n',
                encoding='utf-8',
            )

            # Build 3 chapters first (<4): voice_baseline must stay None
            ch_body = (
                '他把茶杯往桌上一墩，斜眼瞧着门口那个穿灰夹克的瘦子，心里盘算着今天这笔账怎么算才不亏。\n\n'
                '“你来得倒巧，我刚准备关门呢。”\n\n'
                '“别装了，上次那批货的尾款今天必须清了。”\n\n'
                '偏偏这时候后院铁门吱呀响了一声，大黄狗摇着尾巴窜出来，叼着一只破胶鞋就往瘦子裤脚蹭。\n\n'
                '“哎哟喂，你这狗怎么还认熟人呐！”\n\n'
            ) * 7
            for i in range(1, 4):
                (book / f'正文/C{i:03d}.md').write_text(f'# 第{i}章 铺垫{i}\n\n{ch_body}', encoding='utf-8')

            r_s3 = run_cli('-C', str(book), 'stats', '--json')
            self.assertEqual(r_s3.returncode, 0, r_s3.stderr)
            self.assertIsNone(json.loads(r_s3.stdout)['voice_baseline'])

            # Add C004 (==4 chapters): voice_baseline activates early for the 10k->20k opening window
            (book / '正文/C004.md').write_text(f'# 第4章 铺垫4\n\n{ch_body}', encoding='utf-8')
            r_s4 = run_cli('-C', str(book), 'stats', '--json')
            self.assertEqual(r_s4.returncode, 0, r_s4.stderr)
            vb4 = json.loads(r_s4.stdout)['voice_baseline']
            self.assertIsNotNone(vb4)
            self.assertEqual(vb4['window_chapters'], 4)

            # Add C005..C011 (>=10 chapters): voice_baseline caps at 10 chapters; overdue F01 detected
            for i in range(5, 12):
                (book / f'正文/C{i:03d}.md').write_text(f'# 第{i}章 铺垫{i}\n\n{ch_body}', encoding='utf-8')

            r_s11 = run_cli('-C', str(book), 'stats', '--json')
            self.assertEqual(r_s11.returncode, 0, r_s11.stderr)
            vb = json.loads(r_s11.stdout)['voice_baseline']
            self.assertIsNotNone(vb)
            self.assertEqual(vb['window_chapters'], 10)
            self.assertGreater(vb['bare_dialogue_pct'], 50.0)

            r_s11_txt = run_cli('-C', str(book), 'stats')
            self.assertIn('声线基准（近10章实测）', r_s11_txt.stdout)

            r_p12 = run_cli('-C', str(book), 'pack', 'C012', '--json')
            self.assertEqual(r_p12.returncode, 0, r_p12.stderr)
            p12 = json.loads(r_p12.stdout)
            l0_txt = {x['id']: x['content'] for x in p12['layers']}['L0_BOOK_CONSTANTS']
            self.assertIn('声线基准（近10章实测）', l0_txt)
            self.assertIsNotNone(p12['meta']['voice_baseline'])
            # F01 & F07 overdue; F02 collected, F03 future, F04/F05/F06 (卷末/第1卷/第2幕) must NOT warn
            overdue = p12['meta']['warnings'].get('overdue_foreshadowing', [])
            self.assertEqual(len(overdue), 2, overdue)
            self.assertTrue(any('F01' in x for x in overdue))
            self.assertTrue(any('F07' in x for x in overdue))
            # New book (published_chapter=0) warns second-order '猛地' in L0 sample
            self.assertTrue(any('二阶套词' in w for w in p12['meta']['warnings'].get('sample_hygiene', [])))

            # Non-integer published_chapter in book.yaml must never crash pack
            cfg_p = book / 'book.yaml'
            orig_cfg = cfg_p.read_text(encoding='utf-8')
            cfg_p.write_text(orig_cfg.replace('published_chapter: 0', 'published_chapter: 未发'), encoding='utf-8')
            r_p12_str = run_cli('-C', str(book), 'pack', 'C012', '--json')
            self.assertEqual(r_p12_str.returncode, 0, r_p12_str.stderr)

            # Takeover mode (published_chapter >= 20) exempts second-order warning on L0 sample
            cfg_p.write_text(orig_cfg.replace('published_chapter: 0', 'published_chapter: 25'), encoding='utf-8')
            r_p12_tk = run_cli('-C', str(book), 'pack', 'C012', '--json')
            self.assertEqual(r_p12_tk.returncode, 0, r_p12_tk.stderr)
            sh_tk = json.loads(r_p12_tk.stdout)['meta']['warnings'].get('sample_hygiene', [])
            self.assertFalse(any('二阶套词' in w for w in sh_tk))

            # Track-2 excl_overuse & wide-tier >=80-han para_thick guard
            excl_text = '# 第1章 假嗨\n\n' + ('他大喊一声太强了！简直不可思议！大家都疯了！\n\n' * 45)
            h_excl = inspect_hygiene(excl_text, rhythm_mode='fast', genre='都市')
            self.assertIn('excl_overuse', [x['code'] for x in h_excl['vitality_hints']])

            long_para = '城头上的寒风吹得旗帜猎猎作响，守军校尉扶着女墙往下望去，只见护城河对岸灯火连成一片，运粮车队吱呀呀碾过石板桥，车辙里积满了昨夜未融的残雪，远处鼓角声隐隐传来，众人心头都沉甸甸的却无人敢先开口。\n\n'
            mid_para = '他把油灯拨亮了些，仔细端详着案头那封盖着火漆的密信，心里把各路兵马的粮草账又默算了一遍，越算眉头皱得越紧。\n\n'
            short_para = '“来人了，快把火把压低些，别让对岸的哨兵瞧见咱们的动静。”他低声说了一句。\n\n'
            wide_text = '# 第1章 宽档漂移\n\n' + (long_para * 5) + (mid_para * 10) + (short_para * 10)
            h_wide = inspect_hygiene(wide_text, rhythm_mode='steady', genre='历史')
            self.assertEqual(h_wide['issues'], [])  # Must stay Track-2 advisory, not Track-1 brick
            self.assertIn('para_thick', [x['code'] for x in h_wide['vitality_hints']])

            # --seams lightweight homogeneity hints (3 consecutive time-jumps + template ending)
            seams_book = Path(tmp) / '接缝同质书'
            (seams_book / '正文').mkdir(parents=True)
            (seams_book / '正文/C001.md').write_text('# 第1章 甲\n\n次日清晨，他推门走出客栈。\n\n一切才刚刚开始。\n', encoding='utf-8')
            (seams_book / '正文/C002.md').write_text('# 第2章 乙\n\n三天后，城门外的告示换了新纸。\n\n他收起玉佩转身离去。\n', encoding='utf-8')
            (seams_book / '正文/C003.md').write_text('# 第3章 丙\n\n转眼又是半月，河面结了薄冰。\n\n窗外雪花越下越大。\n', encoding='utf-8')
            r_sm = run_cli('-C', str(seams_book), 'check', '--seams', '--json')
            self.assertEqual(r_sm.returncode, 0, r_sm.stderr)
            sm_hints = json.loads(r_sm.stdout)['seam_hints']
            kinds = {x['kind'] for x in sm_hints}
            self.assertIn('consecutive_time_jump', kinds)
            self.assertIn('template_ending', kinds)

    def test_v560_budget_prose_tail_yaml_indent_voice_drift_and_cid_leak(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / 'v560验证书'
            self.assertEqual(run_cli('-C', str(book), 'init', '--stage', 'serial').returncode, 0)
            # 1) book.yaml edge cases: empty known scalar, quoted empty scalar, --- reset, indented nested isolation, YAML [...] list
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
                'ignore_names: [老周, 沉]\n',
                encoding='utf-8',
            )
            self.assertEqual(load_book_config(book).get('rhythm'), 'steady')

            (book / '大纲/全书规划.md').write_text(
                '# 规划\n\n### 第1幕 首幕（C001-C004）\n- 合同。\n\n'
                '### C001\n- 核心主戏：主角把铜钥匙交给了楼管。\n- **本场召唤清单**：\n  - 出场人物：沈岸、老周、陆沉\n\n'
                '### C002\n- 核心主戏：追查钥匙去向。\n- **本场召唤清单**：\n  - 出场人物：沈岸\n\n'
                '### C003\n- 核心主戏：核对封签。\n- **本场召唤清单**：\n  - 出场人物：沈岸、老周、陆沉\n',
                encoding='utf-8',
            )
            (book / '设定/人物.md').write_text('# 人物\n\n### 沈岸（主角）\n- 身份：值班员。\n', encoding='utf-8')
            # Long penultimate line + short critical ending hook + multi-line author note
            (book / '正文/C001.md').write_text(
                '# 第1章 空柜\n\n'
                '她从值班室一路跑到潮湿发冷的门厅时，楼管摆摆手没接那把铜钥匙，她只好把钥匙投进墙角失物箱里，窗外一辆黑色面包车正缓缓停稳。\n\n'
                '“门外站着死去三年的大哥。”\n\n'
                '作者有话说：\n'
                '明天上架求首订，多谢各位老板支持！\n',
                encoding='utf-8',
            )
            (book / '正文/C002.md').write_text(
                '# 第2章 门响\n\n半夜走廊里响起脚步声，门板被轻轻敲了三下。\n',
                encoding='utf-8',
            )
            # Budget degradation: actual prose tail preserved (ending hook NOT truncated, author note stripped, stale outline NEVER used)
            r_pack = run_cli('-C', str(book), 'pack', 'C003', '--budget-tokens', '100', '--json')
            self.assertEqual(r_pack.returncode, 0, r_pack.stderr)
            self.assertIn('前导空格', r_pack.stderr)
            p3 = json.loads(r_pack.stdout)
            l2_txt = {x['id']: x['content'] for x in p3['layers']}['L2_ACT_PROSE']
            self.assertIn('正文末段（非完整事实摘要）', l2_txt)
            self.assertIn('“门外站着死去三年的大哥。”', l2_txt)
            self.assertNotIn('交给了楼管', l2_txt)
            self.assertNotIn('求首订', l2_txt)
            # Unified ignore_names: [老周, 沉] exempts 老周 but does NOT wrongly exempt 陆沉
            ai_warns = p3['meta']['warnings'].get('ai_collapsed_names', [])
            self.assertNotIn('老周', ai_warns)
            self.assertIn('陆沉', ai_warns)

            # 2) Cxxx engineering chapter-ID leak (incl. C1000+, lowercase, parens, 伏笔) caught; real locker/plane IDs safe
            for leaked in (
                '他打开C017那格柜门，发现封签号和C004记下的那串数字完全对得上。',
                '详见C1005里的线索，别忘回收。',
                '这处细节（C004）早就埋好了。',
                '关于c004的伏笔终于揭晓。',
                'C004中他提到过这件事。',
            ):
                h_l = inspect_hygiene(f'# 第3章 核对\n\n{leaked}\n', rhythm_mode='steady', genre='悬疑')
                self.assertIn('fourth_wall', [x['code'] for x in h_l['issues']], leaked)
            for safe in (
                '他走到C017那格柜门前，又回C017拿了钥匙，指示灯一直亮着。',
                '他在储物柜C017里写了一行字，又觉得C130里说不定有降落伞。',
            ):
                h_s = inspect_hygiene(f'# 第3章 核对\n\n{safe}\n', rhythm_mode='steady', genre='悬疑')
                self.assertNotIn('fourth_wall', [x['code'] for x in h_s['issues']], safe)

            # 3) voice_baseline must NOT leak future chapters when repacking an early chapter on a >=10-ch book
            for idx in range(3, 13):
                (book / f'正文/C{idx:03d}.md').write_text(
                    f'# 第{idx}章 后续\n\n“没问题。”他点点头推开铁门走了出去。\n', encoding='utf-8'
                )
            r_early = run_cli('-C', str(book), 'pack', 'C003', '--json')
            self.assertEqual(r_early.returncode, 0, r_early.stderr)
            self.assertIsNone(json.loads(r_early.stdout)['meta']['voice_baseline'])

    def test_v610_spoiler_isolation_window_register_fourth_wall_and_seams(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / 'v610全景回归书'
            self.assertEqual(run_cli('-C', str(book), 'init', '--stage', 'serial', '--json').returncode, 0)

            # 1) register=plain decouples vernacular xianxia from archaic semi-classical ceiling; chapter_words active
            (book / 'book.yaml').write_text(
                'title: 白话苟道测试\n'
                'genre: 长生修仙\n'
                'rhythm: slow\n'
                'register: plain\n'
                'chapter_words: 1000\n'
                'chapters_dir: 正文\n'
                'daily_target: 6000\n'
                'published_chapter: 0\n',
                encoding='utf-8',
            )
            (book / '设定/作品设定.md').write_text(
                '# 作品设定\n\n## 创作基因\n- 白话烟火修仙，禁酸腔。\n\n'
                '## 锁定边界\n- 每年仅加 1 点。\n\n'
                '## 世界刻度\n- 1 两银子 = 1000 文钱。\n\n'
                '## 规则与势力\n\n### 黑风堂\n- 城外暗桩极多。\n',
                encoding='utf-8',
            )
            (book / '设定/人物.md').write_text(
                '# 人物库\n\n## 核心人物\n\n'
                '### 季禾（主角）\n'
                '- 常用称呼：禾哥\n'
                '- 目前能动用的筹码：1 点力量。\n'
                '- 远期演进与未揭底牌（仅构盘可见，不入写手包）：C008 潜入宗门偷走筑基玉简。\n',
                encoding='utf-8',
            )
            (book / '记忆/状态账.md').write_text(
                '# 动态状态账\n\n## 本幕热态\n- 截至章号：C004\n\n'
                '## 伏笔台账\n\n'
                '| ID | 铺垫内容与当下用途 | 埋设章 | 谁知道 / 读者知道 | 预计回收 | 实际回收 |\n'
                '|---|---|---|---|---|---|\n'
                '| F01 | 断耳青驴护主 | C001 | 读者知道 | C008 | 待收 |\n',
                encoding='utf-8',
            )
            (book / '大纲/全书规划.md').write_text(
                '# 故事规划\n\n## 单幕幕纲\n\n'
                '### 第1幕 苟出山村（C001-C008）\n'
                '- 开始时的处境与已知事实：刚满一年。\n'
                '- 幕初→幕末状态变更合同（预计，仅构盘与幕末 2 章可见，早章写手包自动剥离）：C008 夺取黑风堂令牌入城。\n\n'
                '## 单章轻章纲\n\n'
                '### C001\n'
                '- 核心主戏：加点震裂手骨。\n'
                '- 本场召唤清单：\n'
                '  - 出场人物：季禾\n'
                '  - 关联伏笔：F01\n\n'
                '### C005\n'
                '- 核心主戏：荒山反杀探子。\n'
                '- 本场召唤清单：\n'
                '  - 出场人物：季禾\n'
                '  - 关联伏笔：F01\n\n'
                '### C007\n'
                '- 核心主戏：幕末入城。\n'
                '- 本场召唤清单：\n'
                '  - 出场人物：季禾\n',
                encoding='utf-8',
            )

            # Pack C001: future act contract & future cast evolution stripped; ## 世界刻度 & ### 关联伏笔 preserved
            rp1 = run_cli('-C', str(book), 'pack', 'C001', '--json')
            self.assertEqual(rp1.returncode, 0, rp1.stderr)
            d1 = json.loads(rp1.stdout)
            l1_map = {x['id']: x['content'] for x in d1['layers']}
            self.assertTrue(d1['meta']['act_contract_stripped'])
            self.assertIn('## 世界刻度', l1_map['L0_BOOK_CONSTANTS'])
            self.assertNotIn('夺取黑风堂令牌', l1_map['L1_ACT_STATE'])
            self.assertNotIn('偷走筑基玉简', l1_map['L3_SUMMONED'])
            self.assertIn('### 关联伏笔', l1_map['L3_SUMMONED'])

            # Pack C007 (within last 2 chapters of C001-C008): act contract automatically revealed
            rp7 = run_cli('-C', str(book), 'pack', 'C007', '--json')
            self.assertEqual(rp7.returncode, 0, rp7.stderr)
            d7 = json.loads(rp7.stdout)
            self.assertFalse(d7['meta']['act_contract_stripped'])
            self.assertIn('夺取黑风堂令牌', {x['id']: x['content'] for x in d7['layers']}['L1_ACT_STATE'])

            # 2) L2 sliding window default=3 compresses C001 when packing C005
            for idx in range(1, 5):
                (book / f'正文/C{idx:03d}.md').write_text(
                    f'# 第{idx}章 章节{idx}\n\n' + (f'第{idx}章日常白话场景，他牵着驴沿山道慢慢走过去，一路上脚底全是松针。\n\n' * 30),
                    encoding='utf-8',
                )
            rp5 = run_cli('-C', str(book), 'pack', 'C005', '--json')
            self.assertEqual(rp5.returncode, 0, rp5.stderr)
            d5 = json.loads(rp5.stdout)
            self.assertEqual(d5['meta']['included_chapters'], ['C002', 'C003', 'C004'])
            self.assertEqual(d5['meta']['summarized_chapters'], ['C001'])

            # 3) FOURTH_WALL_RE bidirectional fix: catches bare 'C001 诊所', exempts in-world laws & regulations
            h_leak = inspect_hygiene('# 第4章 查物\n\n他从帆布腰包里掏出 C001 诊所里崩断的那半截锈钢锯。\n', genre='悬疑')
            self.assertIn('fourth_wall', [x['code'] for x in h_leak['issues']])

            h_law = inspect_hygiene(
                '# 第1章 考核\n\n胡奎咳嗽一声，念起《极光城巡夜司外城考核暂行条例》第三章到第七章，又特意重读了第三章第一条。老周目玩家压根没听。\n',
                genre='都市高武',
            )
            self.assertNotIn('fourth_wall', [x['code'] for x in h_law['issues']])
            self.assertNotIn('ai_collapsed_name', [x['code'] for x in h_law['issues']])

            # 4) First-order near-variants caught
            h_var = inspect_hygiene('# 第5章 谈价\n\n他喉结微动，嘴角挑起一抹冷弧，眼里闪过一抹贪婪的笑意。\n', genre='都市')
            self.assertIn('first_order_cliche', [x['code'] for x in h_var['issues']])

            # 5) Vernacular xianxia with register=plain catches archaic prose (<=15/10k ceiling, >=800 han)
            archaic_ch = '# 第5章 酸腔\n\n' + ('闻言他微蹙眉头，默然颔首，旋即径自沉声道，颇觉不妥，遂拂袖而去。\n\n' * 35)
            (book / '正文/C005.md').write_text(archaic_ch, encoding='utf-8')
            rc5 = run_cli('-C', str(book), 'check', 'C005', '--hygiene', '--json')
            vh5 = {x['code'] for x in json.loads(rc5.stdout)['chapters'][0]['hygiene']['vitality_hints']}
            self.assertIn('semi_classical_hardening', vh5)

            # 6) Multi-paragraph Chinese quotation zero false positive + seam_echo detection
            (book / '正文/C006.md').write_text(
                '# 第6章 多段话\n\n'
                '“第一段话还没说完；\n\n'
                '中间这段继续补充条件。\n\n'
                '最后一段才把引号收住。”\n\n'
                '他把那块生锈的铁牌重重拍在红木茶桌上发出闷响。\n',
                encoding='utf-8',
            )
            (book / '正文/C007.md').write_text(
                '# 第7章 复读测试\n\n'
                '他把那块生锈的铁牌重重拍在红木茶桌上发出闷响，屋里众人吓了一跳。\n',
                encoding='utf-8',
            )
            rc67 = run_cli('-C', str(book), 'check', 'C006-C007', '--seams', '--json')
            d67 = json.loads(rc67.stdout)
            self.assertEqual(d67['chapters'][0]['hints'], [])
            self.assertTrue(any(sh['kind'] == 'seam_echo' for sh in d67['seam_hints']))

    def test_v620_audit_fixes_thresholds_and_regression_locks(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            # E01 + E03: collapse consecutive empty duplicate headings; block gaps unless --allow-gaps;
            # block suffix export unless --ignore-suffix; block bad extras; verify read-back; JSON on invalid args.
            b1 = tmp_p / 'e01_e03_book'
            self.assertEqual(run_cli('-C', str(b1), 'init', '--stage', 'serial', '--json').returncode, 0)
            raw_empty_dup = tmp_p / 'empty_dup.txt'
            raw_empty_dup.write_text(
                '第1章 重复空题\n第1章 重复空题\n正文第一段在这里。\n第2章 正常\n正文第二段。\n',
                encoding='utf-8',
            )
            r_edup = run_cli('-C', str(b1), 'split', str(raw_empty_dup), '--out', '草稿/edup', '--json')
            self.assertEqual(r_edup.returncode, 0, r_edup.stdout)
            d_edup = json.loads(r_edup.stdout)
            self.assertEqual(d_edup['chapter_count'], 2)
            self.assertEqual(d_edup['duplicates'], [])
            self.assertEqual(len(d_edup['collapsed_duplicate_headings']), 1)

            # Suffix file blocks default export, allowed via --ignore-suffix; bad extra blocks --include-extras
            (b1 / '正文/C001.md').write_text('# 第1章 甲\n\n第一段正经话。\n', encoding='utf-8')
            (b1 / '正文/C002.md').write_text('# 第2章 乙\n\n第二段正经话。\n', encoding='utf-8')
            (b1 / '正文/C002b.md').write_text('# 第2章 迟单副章\n\n遗漏段落。\n', encoding='utf-8')
            (b1 / '正文/番外01.md').write_text('# 番外一\n\n【待补】这里空着。\n', encoding='utf-8')
            r_ex_sfx = run_cli('-C', str(b1), 'export', '--dry-run', '--json')
            self.assertEqual(r_ex_sfx.returncode, 1)
            self.assertEqual(json.loads(r_ex_sfx.stdout)['unexported_suffix_files'], ['C002b.md'])

            r_ex_bad_extra = run_cli('-C', str(b1), 'export', '--ignore-suffix', '--include-extras', '--dry-run', '--json')
            self.assertEqual(r_ex_bad_extra.returncode, 1)
            self.assertTrue(json.loads(r_ex_bad_extra.stdout)['bad_extras'])

            r_ex_ok = run_cli('-C', str(b1), 'export', '--ignore-suffix', '--json')
            self.assertEqual(r_ex_ok.returncode, 0, r_ex_ok.stdout)
            self.assertTrue(json.loads(r_ex_ok.stdout)['verified'])
            # Existing target fails dry-run too when --overwrite omitted (E03)
            r_ex_conflict = run_cli('-C', str(b1), 'export', '--ignore-suffix', '--dry-run', '--json')
            self.assertEqual(r_ex_conflict.returncode, 2)
            self.assertEqual(json.loads(r_ex_conflict.stdout)['error']['code'], 'file_exists')

            # JSON error output on argparse failure (E03)
            r_arg_err = run_cli('-C', str(b1), 'check', '--limit', '0', '--json')
            self.assertEqual(r_arg_err.returncode, 2)
            self.assertFalse(json.loads(r_arg_err.stdout)['ok'])

            # E02: --codes filter must NEVER weaken --strict exit code; unknown --codes exits 2
            (b1 / '正文/C003.md').write_text(
                '# 第3章 严检过滤\n\n他指节发白，喉结滚了滚，眼里闪过一抹冷光，又觉得空气仿佛凝固了。\n',
                encoding='utf-8',
            )
            r_strict_filter = run_cli('-C', str(b1), 'check', 'C003', '--hygiene', '--strict', '--codes', 'para_thick', '--json')
            self.assertEqual(r_strict_filter.returncode, 1)
            self.assertEqual(json.loads(r_strict_filter.stdout)['summary']['hygiene_flagged'], 1)
            self.assertEqual(run_cli('-C', str(b1), 'check', 'C003', '--hygiene', '--codes', 'no_such_code', '--json').returncode, 2)

            # V62-04: --strict-single lists 1-hit AI/1st-order & *** while default check stays permissive (<1.5/1k)
            (b1 / '正文/C004.md').write_text(
                '# 第4章 单处精修\n\n他喉结滚了滚，眼底翻涌着怒意，走到桌边坐下。\n\n***\n\n窗外起风了。\n\n'
                + ('他在院子里劈了半捆柴火，收进棚里免得淋雨。\n\n' * 80),
                encoding='utf-8',
            )
            r_ss = run_cli('-C', str(b1), 'check', 'C004', '--hygiene', '--strict-single', '--json')
            self.assertEqual(r_ss.returncode, 0, r_ss.stderr)
            ss_d = json.loads(r_ss.stdout)
            self.assertEqual(ss_d['summary']['strict_single_total'], 3)
            self.assertEqual(ss_d['chapters'][0]['hygiene']['issues'], [])
            self.assertEqual(run_cli('-C', str(b1), 'check', 'C004', '--strict-single').returncode, 2)

            # E09 + V62-05: 0%..100% dialogue pct with punct-only lines, paired dash across quotes, 建国路 vs 建国, chapter_words range
            b2 = tmp_p / 'e09_e10_book'
            self.assertEqual(run_cli('-C', str(b2), 'init', '--stage', 'serial', '--json').returncode, 0)
            (b2 / 'book.yaml').write_text(
                'title: 口径测试\ngenre: 都市\nrhythm: fast\nchapter_words: 400-700\nchapters_dir: 正文\n',
                encoding='utf-8',
            )
            (b2 / '正文/C001.md').write_text(
                '# 第1章 分母与引号\n\n'
                '这是第一段五十来字的正常叙述正文，走在建国路上买早饭，谁也没有搭腔。\n\n'
                '“……”\n\n“——”\n\n“？”\n\n'
                '“你先把门——” / “——先听我说完。”\n\n'
                + ('他在铺子前头整理货架，把今天要卖的杂粮袋子一一摆正，顺手擦掉柜台木板上的灰尘。\n\n' * 12),
                encoding='utf-8',
            )
            r_b2 = run_cli('-C', str(b2), 'check', 'C001', '--hygiene', '--strict', '--json')
            self.assertEqual(r_b2.returncode, 0, r_b2.stdout + r_b2.stderr)
            h_b2 = json.loads(r_b2.stdout)['chapters'][0]['hygiene']
            self.assertLessEqual(h_b2['rhythm']['dialogue_para_pct'], 100.0)
            self.assertEqual(h_b2['rhythm']['punct_only_dialogue_lines'], 3)
            self.assertEqual(h_b2['rhythm']['paired_dash_count'], 0)
            self.assertEqual(json.loads(r_b2.stdout)['chapters'][0]['hints'], [])  # ~480 han inside 400-700 range

            # Empty chapter + 3 valid chapters: stats & pack must agree voice_baseline is None; （待填） stays cold_start
            (b2 / '设定/作品设定.md').write_text('# 设定\n\n## 原生样段\n\n（待填）\n', encoding='utf-8')
            (b2 / '正文/C002.md').write_text('# 第2章 二\n\n' + ('老周拎着水壶在巷口走了一圈。\n\n' * 30), encoding='utf-8')
            (b2 / '正文/C003.md').write_text('# 第3章 三\n\n' + ('陈强蹲在台阶上修自行车链条。\n\n' * 30), encoding='utf-8')
            (b2 / '正文/C004.md').write_text('# 第4章 空\n\n', encoding='utf-8')
            st_b2 = json.loads(run_cli('-C', str(b2), 'stats', '--json').stdout)
            pk_b2 = json.loads(run_cli('-C', str(b2), 'pack', 'C005', '--json').stdout)
            self.assertIsNone(st_b2['voice_baseline'])
            self.assertEqual(st_b2['milestones']['continuous_from_c1_chapters'], 3)
            self.assertIsNone(pk_b2['meta']['voice_baseline'])
            self.assertTrue(pk_b2['meta']['cold_start'])
            self.assertTrue(pk_b2['meta']['warnings'].get('missing_prev_chapter'))

            # E05 + E06 + E08: due_foreshadowing window, historical rewrite spoiler shield, targeted >15 log recall, hard budget
            b3 = tmp_p / 'e05_e08_book'
            self.assertEqual(run_cli('-C', str(b3), 'init', '--stage', 'serial', '--json').returncode, 0)
            (b3 / '设定/作品设定.md').write_text('# 设定\n\n## 原生样段\n\n他拧开保温杯抿了口凉茶，目光扫过货箱。\n', encoding='utf-8')
            old_rows = '\n'.join(f'| 事件{i} | C001 | 杂项 | |' for i in range(1, 19))
            (b3 / '记忆/状态账.md').write_text(
                '# 状态账\n\n## 本幕热态\n- 截至章号：C008\n\n'
                '## 不可逆总账\n\n| 事实 | 来源章号 | 持续影响 | 后续变动 |\n|---|---|---|---|\n'
                '| 铜牌背面朝左刻了一道崩口 | C002 | 认主暗记 | |\n'
                + old_rows
                + '\n| 第8章货主真相 | C008 | C008才揭晓 | |\n\n'
                '## 伏笔台账\n\n| ID | 铺垫 | 埋设章 | 谁知道 | 预计回收 | 实际回收 |\n|---|---|---|---|---|---|\n'
                '| F01 | 铜牌缺角 | C002 | 读者知道 | C005-C008 | C008 |\n\n'
                '## 阶段快照\n\n### 截至 C008\n- 关键选择：货主身份曝光。\n',
                encoding='utf-8',
            )
            (b3 / '大纲/全书规划.md').write_text(
                '# 规划\n\n### 第1幕 首幕（C001-C008）\n- 开始处境：缺货。\n\n'
                '### C005\n- 核心主戏：核对铜牌。\n- 本场召唤清单：\n  - 关联伏笔：F01\n  - 状态关注：铜牌\n',
                encoding='utf-8',
            )
            for idx in range(1, 9):
                (b3 / f'正文/C{idx:03d}.md').write_text(
                    f'# 第{idx}章 章{idx}\n\n' + ('老张在仓库点货核对单据。\n\n' * 30), encoding='utf-8'
                )
            r_hist = run_cli('-C', str(b3), 'pack', 'C005', '--budget-tokens', '120', '--json')
            self.assertEqual(r_hist.returncode, 0, r_hist.stderr)
            dh = json.loads(r_hist.stdout)
            hm = dh['meta']
            hlmap = {x['id']: x['content'] for x in dh['layers']}
            self.assertTrue(hm['historical_rewrite'])
            self.assertTrue(hm['over_budget'])
            self.assertGreater(hm['budget_overflow_tokens'], 0)
            self.assertTrue(hm['warnings'].get('rewrite_spoiler_risk'))
            self.assertTrue(hm['warnings'].get('due_foreshadowing'))
            self.assertIn('铜牌背面朝左刻了一道崩口', hlmap['L1_ACT_STATE'])
            self.assertNotIn('第8章货主真相', hlmap['L1_ACT_STATE'])
            self.assertIn('未收·历史回写已遮蔽', hlmap['L3_SUMMONED'])

            r_np_e06 = run_cli('-C', str(b3), 'pack', 'C005', '--no-prose', '--prose-window', '1', '--json')
            d_np_e06 = json.loads(r_np_e06.stdout)
            np_l2 = {x['id']: x['content'] for x in d_np_e06['layers']}['L2_ACT_PROSE']
            self.assertNotIn('正文末段', np_l2)

            # E10 + V62-03 + flatness: U-shape drift peak window, compact seams summary, ending_ai_cliche
            b4 = tmp_p / 'e10_drift_book'
            (b4 / '正文').mkdir(parents=True)
            short_p = '他拉开门看了一眼，人没在，桌上留着一张字条。'
            long_p = '外头下起雨来，陈强拎起麻袋走到院门口把铁栓挂上，回头又瞧了眼灶台上的铜壶，水刚滚开直冒白气。'
            for idx in (1, 2, 5, 6):
                (b4 / f'正文/C{idx:03d}.md').write_text(f'# 第{idx}章 短\n\n' + '\n\n'.join([short_p] * 85) + '\n', encoding='utf-8')
            for idx in (3, 4):
                (b4 / f'正文/C{idx:03d}.md').write_text(f'# 第{idx}章 长\n\n' + '\n\n'.join([long_p] * 45) + '\n', encoding='utf-8')
            (b4 / '正文/C006.md').write_text(
                (b4 / '正文/C006.md').read_text(encoding='utf-8') + '\n十几里外的沈大人，此时还一无所知。\n',
                encoding='utf-8',
            )
            r_u = run_cli('-C', str(b4), 'check', '--hygiene', '--seams', '--summary-only', '--json')
            self.assertEqual(r_u.returncode, 0, r_u.stderr)
            du = json.loads(r_u.stdout)
            self.assertIn('seam_count', du)
            self.assertNotIn('seams', du)
            self.assertTrue(any(sh['kind'] == 'ending_ai_cliche' for sh in du['seam_hints']))
            dt_u = du['summary']['drift_trend']
            self.assertGreater(dt_u['max_window_avg_para'], dt_u['avg_para_han'][1] + 5.0)
            st_u = json.loads(run_cli('-C', str(b4), 'stats', '--json').stdout)
            self.assertTrue(st_u['milestones']['crossed_10k_cid'])

            # Uniform flat-rhythm 6 chapters trigger '节奏板结'
            b5 = tmp_p / 'e10_flat_book'
            (b5 / '正文').mkdir(parents=True)
            flat_p = '他沿着站台边缘走了一圈，摸出半包烟点上火，靠在生锈的铁栏杆边等夜班车。'
            for idx in range(1, 7):
                (b5 / f'正文/C{idx:03d}.md').write_text(
                    f'# 第{idx}章 切菜{idx}\n\n' + '\n\n'.join([flat_p] * 35) + '\n', encoding='utf-8'
                )
            d_flat = json.loads(run_cli('-C', str(b5), 'check', '--hygiene', '--summary-only', '--json').stdout)
            self.assertIn('节奏板结', d_flat['summary']['drift_trend']['flags'])

    def test_v63_drift_health_delta_pack_and_adopt(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)

            # 1) V6.3 relative paragraph bloat (16 -> 25 in fast tier) + bimodal split + cold emotion
            b_rel = tmp_p / 'v63_rel_bimodal_cold'
            (b_rel / '正文').mkdir(parents=True)
            (b_rel / 'book.yaml').write_text('title: 测试\ngenre: 悬疑脑洞\nrhythm: fast\n', encoding='utf-8')
            p_short15 = '老李推门进屋把杯子搁在桌上。'  # 14 han
            p_mid25 = '老李沿着走廊往尽头走，皮鞋踩过积水留下两行湿脚印。'  # 25 han
            p_long105 = (
                '巷口那盏昏黄路灯底下站着个穿灰布雨衣的矮个子男人，手里攥着半截没点着的纸卷，'
                '眼神一直盯着对街二楼那扇拉着半截绿布帘子的小木窗，仿佛里头正有一双眼睛顺着门缝往街角瞄过来似的，过了好一会儿才慢吞吞转过身去。'
            )  # >95 han
            for idx in range(1, 11):
                if idx <= 3:
                    body = '\n\n'.join([p_short15] * 60 + ['“人呢？”老李问。'] * 10)
                else:
                    # ~46% <=10 han micro-lines + ~19% >=95 han bricks + >=25 avg para han + 0 exclamations -> relative bloat + bimodal & cold!
                    body = '\n\n'.join(['老李抬头。'] * 34 + [p_mid25] * 26 + [p_long105] * 14)
                (b_rel / f'正文/C{idx:03d}.md').write_text(f'# 第{idx}章 节{idx}\n\n{body}\n', encoding='utf-8')
            d_rel = json.loads(run_cli('-C', str(b_rel), 'check', '--hygiene', '--summary-only', '--json').stdout)
            dt_flags = set(d_rel['summary']['drift_trend']['flags'])
            self.assertIn('段长膨胀', dt_flags)
            self.assertIn('两极段长畸变', dt_flags)
            self.assertIn('情绪发冷', dt_flags)

            # High exclamation heat (>= 8.0/1k) protects historical/passionate prose from '情绪发冷' even if modal drops >50%
            b_warm = tmp_p / 'v63_warm_excl'
            (b_warm / '正文').mkdir(parents=True)
            (b_warm / 'book.yaml').write_text('title: 热血\ngenre: 历史古代\nrhythm: steady\n', encoding='utf-8')
            w_head = '“好啊！真有你的！这账咱今天非算清不可！”老裴拍案大笑，眼里亮得很。'
            w_tail = '“开门！把账本交出来！谁敢拦我！”陈锋一脚踹开木门，声震屋瓦！'
            for idx in range(1, 11):
                line = w_head if idx <= 3 else w_tail
                (b_warm / f'正文/C{idx:03d}.md').write_text(
                    f'# 第{idx}章 争锋{idx}\n\n' + '\n\n'.join([line] * 40) + '\n',
                    encoding='utf-8',
                )
            d_warm = json.loads(run_cli('-C', str(b_warm), 'check', '--hygiene', '--summary-only', '--json').stdout)
            self.assertNotIn('情绪发冷', d_warm['summary']['drift_trend']['flags'])

            # Healthy book stays 稳定
            b_ok = tmp_p / 'v63_healthy'
            (b_ok / '正文').mkdir(parents=True)
            (b_ok / 'book.yaml').write_text('title: 稳\ngenre: 都市脑洞\nrhythm: fast\n', encoding='utf-8')
            p_ok1 = '“啥玩意儿？你管这叫报废件！”老陈拍着铁皮柜子直乐。'
            p_ok2 = '老李低头看表，指针停在三点一刻，门口雨水顺着屋檐滴滴答答往下淌。'
            for idx in range(1, 11):
                (b_ok / f'正文/C{idx:03d}.md').write_text(
                    f'# 第{idx}章 正常{idx}\n\n' + '\n\n'.join([p_ok1, p_ok2] * 30) + '\n',
                    encoding='utf-8',
                )
            d_ok = json.loads(run_cli('-C', str(b_ok), 'check', '--hygiene', '--summary-only', '--json').stdout)
            self.assertEqual(d_ok['summary']['drift_trend']['flags'], [])

            # 2) Library health + archived cast isolation + pack --delta + adopt
            book = tmp_p / 'v63_full_flow'
            self.assertEqual(run_cli('-C', str(book), 'init', '--stage', 'serial', '--json').returncode, 0)
            (book / 'book.yaml').write_text(
                'title: 船坞\ngenre: 科幻末世\nrhythm: fast\nregister: plain\npublished_chapter: 1\n',
                encoding='utf-8',
            )
            rules_md = '\n'.join(f'### 规则{i}\n- 条件：测试{i}。' for i in range(1, 28))  # 27 > 25
            (book / '设定/作品设定.md').write_text(
                '# 船坞\n\n## 创作基因\n- 核心母题与复利主轴：地球玩家手搓方舟。\n\n## 规则与势力\n'
                + rules_md
                + '\n\n## 原生样段\n\n他拧开油桶往泵里倒了半瓢柴油，冲玩家喊了一声开工。\n',
                encoding='utf-8',
            )
            active_chars = '\n'.join(f'### 角色{i}\n- 立场：活跃{i}。' for i in range(1, 5))
            (book / '设定/人物.md').write_text(
                '# 人物库\n\n## 核心人物\n'
                + active_chars
                + '\n\n## 归档与退场人物\n| 姓名与称呼 | 退场章号与去向 | 留存关系 |\n|---|---|---|\n| 屠三斤 | C002落海退场 | 黑鳍旧账 |\n',
                encoding='utf-8',
            )
            (book / '记忆/状态账.md').write_text(
                '# 状态账\n\n## 本幕热态\n- 截至章号：C002\n',
                encoding='utf-8',
            )
            (book / '大纲/全书规划.md').write_text(
                '# 规划\n\n### 第1幕 首秀（C001-C008）\n- 开始处境：缺人。\n\n'
                '### C002\n- 核心主戏：招工。\n- 本场召唤清单：\n  - 出场人物：角色1\n\n'
                '### C003\n- 核心主戏：扩建。\n- 本场召唤清单：\n  - 出场人物：角色1、屠三斤\n\n'
                '### C004\n- 核心主戏：试航。\n- 本场召唤清单：\n  - 出场人物：角色1\n\n'
                '### C005\n- 核心主戏：巡航。\n- 本场召唤清单：\n  - 出场人物：角色1\n',
                encoding='utf-8',
            )
            for idx, title in ((1, '开张'), (2, '招工'), (3, '扩建')):
                (book / f'正文/C{idx:03d}.md').write_text(
                    f'# 第{idx}章 {title}\n\n' + '\n\n'.join([p_ok1, p_ok2] * 35) + '\n',
                    encoding='utf-8',
                )

            st_h = json.loads(run_cli('-C', str(book), 'stats', '--json').stdout)
            lh = st_h['library_health']
            self.assertEqual(lh['active_rules'], 27)
            self.assertEqual(lh['active_cast'], 4)
            self.assertEqual(lh['archived_cast'], 1)
            self.assertIn('规则膨胀', lh['flags'])

            # pack C003 full -> update hot state -> pack C004 --delta MUST retain act heading in L1
            pk3 = json.loads(run_cli('-C', str(book), 'pack', 'C003', '--out', '草稿/pack_C003.md', '--json').stdout)
            self.assertEqual(pk3['meta']['warnings'].get('missing_characters', []), [])
            self.assertTrue(pk3['meta']['warnings'].get('library_entropy'))
            self.assertIn('屠三斤', (book / '草稿/pack_C003.md').read_text(encoding='utf-8'))

            (book / '记忆/状态账.md').write_text(
                '# 状态账\n\n## 本幕热态\n- 截至章号：C003\n- 新状态：船壳焊完。\n',
                encoding='utf-8',
            )
            pk4_d = json.loads(
                run_cli('-C', str(book), 'pack', 'C004', '--delta', '--out', '草稿/pack_C004.md', '--json').stdout
            )
            self.assertTrue(pk4_d['meta']['delta_mode'])
            self.assertFalse(pk4_d['meta']['delta_fallback'])
            self.assertGreater(pk4_d['meta']['delta_saved_chars'], 500)
            pk4_txt = (book / '草稿/pack_C004.md').read_text(encoding='utf-8')
            self.assertIn('### 第1幕 首秀（C001-C008）', pk4_txt)
            self.assertIn('船壳焊完', pk4_txt)
            self.assertIn('同前包未变', pk4_txt)
            self.assertIn('已读同稿', pk4_txt)

            # pack C001 --delta falls back cleanly on missing prev / act start
            pk1_d = json.loads(run_cli('-C', str(book), 'pack', 'C001', '--delta', '--json').stdout)
            self.assertFalse(pk1_d['meta']['delta_mode'])
            self.assertTrue(pk1_d['meta']['delta_fallback'])

            # adopt: C004 clean candidate + receipt
            cand_dir = book / '草稿/候选'
            cand_dir.mkdir(parents=True, exist_ok=True)
            cand4 = cand_dir / 'C004.md'
            cand4.write_text('# 第4章 试航\n\n' + '\n\n'.join([p_ok1, p_ok2] * 35) + '\n', encoding='utf-8', newline='\n')
            r_dry = run_cli('-C', str(book), 'adopt', 'C004', '--from', '草稿/候选/C004.md', '--dry-run', '--json')
            self.assertEqual(r_dry.returncode, 0, r_dry.stderr)
            self.assertFalse((book / '正文/C004.md').exists())

            r_ad = run_cli(
                '-C', str(book), 'adopt', 'C004', '--from', '草稿/候选/C004.md',
                '--receipt', '草稿/证据/C004.adopt.json', '--json',
            )
            self.assertEqual(r_ad.returncode, 0, r_ad.stderr)
            d_ad = json.loads(r_ad.stdout)
            self.assertTrue(d_ad['adopted'])
            self.assertEqual(d_ad['candidate_sha256'], d_ad['adopted_sha256'])
            self.assertTrue((book / '正文/C004.md').is_file())
            self.assertTrue((book / '草稿/证据/C004.adopt.json').is_file())

            # Chained 3rd-chapter --delta (C005 against folded pack_C004) keeps L1/L2/L3 folded without oscillation
            pk5_d = json.loads(
                run_cli('-C', str(book), 'pack', 'C005', '--delta', '--out', '草稿/pack_C005.md', '--json').stdout
            )
            self.assertTrue(pk5_d['meta']['delta_mode'])
            self.assertGreater(pk5_d['meta']['delta_saved_chars'], 500)
            pk5_txt = (book / '草稿/pack_C005.md').read_text(encoding='utf-8')
            self.assertIn('### 第1幕 首秀（C001-C008）\n> 〔同前包未变', pk5_txt)
            self.assertIn('## 本幕热态\n> 〔同前包未变', pk5_txt)
            self.assertIn('已实读同前包', pk5_txt)
            self.assertIn('C002 招工（', pk5_txt)
            self.assertIn('C003 扩建（', pk5_txt)
            self.assertIn('# 第4章 试航', pk5_txt)

            # adopt: published_chapter=1 locks C001 (exit 2)
            (cand_dir / 'C001.md').write_text('# 第1章 改\n\n' + '\n\n'.join([p_ok1] * 30) + '\n', encoding='utf-8')
            r_pub = run_cli('-C', str(book), 'adopt', 'C001', '--from', '草稿/候选/C001.md', '--backup-existing', '--json')
            self.assertEqual(r_pub.returncode, 2)
            self.assertEqual(json.loads(r_pub.stdout)['error']['code'], 'published_locked')

            # adopt: existing unpublished C002 blocks without --backup-existing, succeeds with --backup-existing
            (cand_dir / 'C002.md').write_text('# 第2章 改\n\n' + '\n\n'.join([p_ok1, p_ok2] * 35) + '\n', encoding='utf-8')
            r_ex = run_cli('-C', str(book), 'adopt', 'C002', '--from', '草稿/候选/C002.md', '--json')
            self.assertEqual(r_ex.returncode, 2)
            r_bak = run_cli(
                '-C', str(book), 'adopt', 'C002', '--from', '草稿/候选/C002.md', '--backup-existing', '--json'
            )
            self.assertEqual(r_bak.returncode, 0, r_bak.stderr)
            self.assertTrue(json.loads(r_bak.stdout)['backup_path'].startswith('正文/旧版/C002_'))

            # adopt: Track-1 AI slop & TODO residue block with exit 1 and accurate blocker codes
            (cand_dir / 'C005.md').write_text(
                '# 第5章 废稿\n\n空气仿佛在这一刻凝固了，他指节微微发白，嘴角勾起一抹弧度，鸦雀无声，倒吸一口凉气。\n',
                encoding='utf-8',
            )
            r_bad = run_cli('-C', str(book), 'adopt', 'C005', '--from', '草稿/候选/C005.md', '--json')
            self.assertEqual(r_bad.returncode, 1)
            self.assertFalse((book / '正文/C005.md').exists())

            # Adopt clean C005, then verify C006 --delta collapses unchanged L0/L1 as whole layers
            (cand_dir / 'C005.md').write_text('# 第5章 巡航\n\n' + '\n\n'.join([p_ok1, p_ok2] * 35) + '\n', encoding='utf-8')
            self.assertEqual(run_cli('-C', str(book), 'adopt', 'C005', '--from', '草稿/候选/C005.md', '--json').returncode, 0)
            pk6_d = json.loads(
                run_cli('-C', str(book), 'pack', 'C006', '--delta', '--out', '草稿/pack_C006.md', '--json').stdout
            )
            self.assertTrue(pk6_d['meta']['delta_mode'])
            pk6_txt = (book / '草稿/pack_C006.md').read_text(encoding='utf-8')
            self.assertIn('整层同前包未变', pk6_txt)
            self.assertIn('C004 试航（', pk6_txt)
            self.assertIn('# 第5章 巡航', pk6_txt)

            (cand_dir / 'C007.md').write_text('# 第7章 残留\n\n正文。\n\nTODO待补\n', encoding='utf-8')
            r_res = run_cli('-C', str(book), 'adopt', 'C007', '--from', '草稿/候选/C007.md', '--json')
            self.assertEqual(r_res.returncode, 1)
            self.assertEqual(json.loads(r_res.stdout)['blockers'][0]['code'], 'residue')

            # adopt: Chinese/colon heading + --strict-single succeeds; --receipt outside 草稿 & --dir 设定 blocked (exit 2)
            (cand_dir / 'C006.md').write_text(
                '# 第六章：巡检\n\n他喉结滚了滚，拎着扳手走进船舱。\n\n' + '\n\n'.join([p_ok1, p_ok2] * 35) + '\n',
                encoding='utf-8',
            )
            r_ss_ad = run_cli('-C', str(book), 'adopt', 'C006', '--from', '草稿/候选/C006.md', '--strict-single', '--json')
            self.assertEqual(r_ss_ad.returncode, 0, r_ss_ad.stdout + r_ss_ad.stderr)
            d_ss_ad = json.loads(r_ss_ad.stdout)
            self.assertTrue(d_ss_ad['adopted'])
            self.assertEqual([x['match'] for x in d_ss_ad['strict_single_hits']], ['喉结滚了滚'])

            r_bad_rec = run_cli('-C', str(book), 'adopt', 'C007', '--from', '草稿/候选/C007.md', '--receipt', '设定/bad.json', '--json')
            self.assertEqual(r_bad_rec.returncode, 2)
            self.assertEqual(json.loads(r_bad_rec.stdout)['error']['code'], 'invalid_receipt_path')

            r_bad_dir = run_cli('-C', str(book), 'adopt', 'C007', '--from', '草稿/候选/C007.md', '--dir', '设定', '--json')
            self.assertEqual(r_bad_dir.returncode, 2)
            self.assertEqual(json.loads(r_bad_dir.stdout)['error']['code'], 'invalid_dest')


if __name__ == '__main__':
    unittest.main()
