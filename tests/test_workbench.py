#!/usr/bin/env python3
"""Comprehensive deterministic CLI regression suite covering all 6 commands, edge cases, and security guards."""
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
from _wb.common import parse_cn_int  # noqa: E402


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
            l5_cold = dict((x['id'], x['content']) for x in cold_data['layers'])['L5_TARGET_CHAPTER_OUTLINE']
            self.assertIn('仓门验封条', l5_cold)
            self.assertNotIn('不应被当成单章', l5_cold)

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

            r = run_cli('-C', str(book), 'pack', 'C003', '--format', 'json')
            self.assertEqual(r.returncode, 0, r.stderr)
            payload = json.loads(r.stdout)
            meta = payload['meta']
            lmap = {x['id']: x['content'] for x in payload['layers']}
            self.assertFalse(meta['cold_start'])
            self.assertEqual(meta['act_start'], 'C003')
            self.assertEqual(meta['included_chapters'], ['C002'])
            self.assertEqual(meta['manifest']['state_focus'], '身无分文')
            self.assertEqual(meta['warnings']['missing_characters'], ['不存在的甲'])
            self.assertEqual(meta['warnings']['missing_rules'], ['缺席规则'])
            self.assertEqual(meta['warnings']['missing_foreshadowing'], ['F99'])
            # L0 checks: locked boundary + multi-line scale present; unsummoned rule NOT leaked
            self.assertIn('全书禁修仙超凡', lmap['L0_STATIC_STYLE_AND_SCALE'])
            self.assertIn('1 两白银 = 1000 文铜钱', lmap['L0_STATIC_STYLE_AND_SCALE'])
            self.assertNotIn('绝密私盐税则', lmap['L0_STATIC_STYLE_AND_SCALE'])
            # L3 checks: exact 周明 matched (not 周明远)
            self.assertIn('### 周明（堂弟）', lmap['L3_SUMMONED_LORE_AND_CAST'])
            self.assertNotIn('### 周明远（主角）', lmap['L3_SUMMONED_LORE_AND_CAST'])
            # L4 checks: act contract + irreversible log + snapshot + exact F01 (not F010)
            self.assertIn('禁提前揭晓知府身份', lmap['L4_HOT_STATE_AND_FORESHADOWING'])
            self.assertIn('曹德昌交出三仓钥匙', lmap['L4_HOT_STATE_AND_FORESHADOWING'])
            self.assertIn('公堂劈封条立威', lmap['L4_HOT_STATE_AND_FORESHADOWING'])
            self.assertIn('F01', lmap['L4_HOT_STATE_AND_FORESHADOWING'])
            self.assertNotIn('F010', lmap['L4_HOT_STATE_AND_FORESHADOWING'])

            # Ultra-long act degradation with accurate loaded_han vs total_act_han
            for idx in range(3, 11):
                (book / '正文' / f'C{idx:03d}.md').write_text(f'# 第{idx}章\n\n' + '一二三四五六七八九十。' * 30 + '\n', encoding='utf-8')
            r_deg = run_cli('-C', str(book), 'pack', 'C011', '--act-start', 'C001', '--max-act-han', '1000', '--json')
            self.assertEqual(r_deg.returncode, 0, r_deg.stderr)
            dmeta = json.loads(r_deg.stdout)['meta']
            self.assertTrue(dmeta['degraded'])
            self.assertLess(dmeta['loaded_han'], dmeta['total_act_han'])
            self.assertEqual(len(dmeta['included_chapters']), 6)

            # --no-prose omits full prose body while listing chapter file paths
            r_np = run_cli('-C', str(book), 'pack', 'C003', '--no-prose', '--json')
            self.assertEqual(r_np.returncode, 0, r_np.stderr)
            np_data = json.loads(r_np.stdout)
            self.assertTrue(np_data['meta']['no_prose'])
            self.assertEqual(np_data['meta']['loaded_han'], 0)
            self.assertEqual(np_data['meta']['prose_files'], ['正文/C002.md'])
            np_layers = {x['id']: x['content'] for x in np_data['layers']}
            self.assertIn('正文/C002.md', np_layers['L1_ACT_EARLIER_PROSE'])
            self.assertEqual(np_layers['L2_PREVIOUS_CHAPTER'], '')

            # --out writes losslessly inside 草稿/ with exact layer_ranges and blocks writing outside 草稿/
            r_out = run_cli('-C', str(book), 'pack', 'C003', '--out', '草稿/pack_C003.md', '--json')
            self.assertEqual(r_out.returncode, 0, r_out.stderr)
            out_meta = json.loads(r_out.stdout)['meta']
            self.assertEqual(out_meta['out'], '草稿/pack_C003.md')
            self.assertIn('L0', out_meta['layer_ranges'])
            self.assertIn('L5', out_meta['layer_ranges'])
            pack_txt = (book / '草稿/pack_C003.md').read_text(encoding='utf-8')
            self.assertIn('<!-- L0_STATIC_STYLE_AND_SCALE -->', pack_txt)
            self.assertIn('<!-- L5_TARGET_CHAPTER_OUTLINE -->', pack_txt)
            self.assertEqual(run_cli('-C', str(book), 'pack', 'C003', '--out', '正文/bad_pack.md').returncode, 2)

            # L0 native sample hygiene lint catches 1st/2nd-order cliches while allowing natural colon dialogue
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
            self.assertFalse(any('冒号对白' in w for w in sh_warns))

            # Plain prose under ## 三、本书原生品味样段 (without ###) MUST load L0;
            # unfilled placeholder MUST stay cold_start without pointing to examples
            (book / '设定/作品设定.md').write_text(
                '# 设定\n\n## 三、本书原生品味样段\n\n（待黄金三章定稿后锁定入库）\n',
                encoding='utf-8',
            )
            r_cs = run_cli('-C', str(book), 'pack', 'C003', '--no-prose')
            self.assertEqual(r_cs.returncode, 0, r_cs.stderr)
            self.assertIn('锁定 L0', r_cs.stderr)
            self.assertNotIn('examples', r_cs.stderr)

            (book / '设定/作品设定.md').write_text(
                '# 设定\n\n## 三、本书原生品味样段\n\n'
                '海面早就冻出一层糊涂冰，三号废泊位却自己漂进来一条船。老赵把半包烟拍在柜台上，没多说半句废话。\n',
                encoding='utf-8',
            )
            r_plain_l0 = run_cli('-C', str(book), 'pack', 'C003', '--no-prose', '--json')
            self.assertEqual(r_plain_l0.returncode, 0, r_plain_l0.stderr)
            d_plain_l0 = json.loads(r_plain_l0.stdout)
            self.assertFalse(d_plain_l0['meta']['cold_start'])
            self.assertTrue(any(l['id'] == 'L0_STATIC_STYLE_AND_SCALE' and '三号废泊位' in l['content'] for l in d_plain_l0['layers']))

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
                '# 第2章 第一卷陆沉归来\n\n他唇角勾起，说这不是误会而是陷阱。\n\nTODO待补\n\n“未闭合引号\n',
                encoding='utf-8',
            )
            (book / '正文/C004.md').write_text('# 第4章 跳章\n\n正文四。\n', encoding='utf-8')
            (book / '正文/C005.md').write_text(
                '# 第5章 遥测检验\n\n'
                '冷气瞬间消散，门锁瞬间弹开。\n\n'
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
            self.assertIn(('first_order_cliche', '唇角勾起'), {(x['type'], x['match']) for x in hyg_c2})
            self.assertIn(('fourth_wall', '第一卷'), {(x['type'], x['match']) for x in hyg_c2})
            self.assertIn(('ai_collapsed_name', '陆沉'), {(x['type'], x['match']) for x in hyg_c2})

            # check --hygiene flags 2nd-order repeats while allowing natural colon dialogue and normal buildup paragraphs
            rc5 = run_cli('-C', str(book), 'check', 'C005', '--hygiene', '--json')
            self.assertEqual(rc5.returncode, 0, rc5.stderr)
            hyg5 = json.loads(rc5.stdout)['chapters'][0]['hygiene']
            hyg5_types = {x['type'] for x in hyg5['issues']}
            self.assertIn('second_order_density', hyg5_types)
            self.assertNotIn('colon_dialogue_high', hyg5_types)
            self.assertEqual(hyg5['rhythm']['second_order_count'], 2)
            self.assertEqual(hyg5['rhythm']['colon_dialogue_pct'], 60.0)

            # Natural 40-50 han buildup paragraphs pass cleanly without numeric paragraph tax
            natural_paras = ['这是一段约四十五字的自然蓄力叙事段落，先把市井人情与现场气味写透写顺，不硬切成干瘪电报。'] * 12
            (book / '正文/C006.md').write_text('# 第6章 自然蓄力\n\n' + '\n\n'.join(natural_paras) + '\n', encoding='utf-8')
            rc6 = run_cli('-C', str(book), 'check', 'C006', '--hygiene', '--no-config', '--json')
            t6 = {x['type'] for x in json.loads(rc6.stdout)['chapters'][0]['hygiene']['issues']}
            self.assertNotIn('para_brick_wall', t6)
            self.assertNotIn('low_micro_questions', t6)

            # Extreme brick-wall chapter (>55 avg or >25% >=80 han), 死死, dash_dense, 承接上章, avg_sent_han
            brick = '这是一段超过百字的厚砖块生肉正文，写着主角在雨夜里死死攥着欠条又死死摁住抽屉，承接上章继续把整条老街的拆迁底细、银行流水、家族恩怨与商铺地契全塞进同一个长段里反复交代——第一夹注——第二夹注——第三夹注——第四夹注。'
            (book / '正文/C007.md').write_text(
                '# 第7章 过渡水章\n\n'
                + '\n\n'.join([brick] * 5)
                + '\n\n甲道：“一。”\n乙道：“二。”\n丙道：“三。”\n',
                encoding='utf-8',
            )
            rc7 = run_cli('-C', str(book), 'check', 'C007', '--hygiene', '--no-config', '--json')
            hyg7 = json.loads(rc7.stdout)['chapters'][0]['hygiene']
            t7 = {x['type'] for x in hyg7['issues']}
            self.assertIn('para_brick_wall', t7)
            self.assertIn('second_order_density', t7)
            self.assertIn('dash_dense', t7)
            self.assertIn('fourth_wall', t7)
            self.assertNotIn('colon_dialogue_high', t7)
            self.assertGreater(hyg7['rhythm']['avg_sent_han'], 0)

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

            # Export JSON + preview conflict + preview output + atomic overwrite
            self.assertEqual(run_cli('-C', str(book), 'export', '--preview', '--json').returncode, 2)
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
            self.assertEqual(r_sp.returncode, 1)  # missing C002
            sdata = json.loads(r_sp.stdout)
            self.assertEqual(sdata['chapter_count'], 2)
            self.assertEqual(sdata['written'], 2)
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

            # Fill minimal real values directly into generated builtin templates
            bible_p = book / '设定/作品设定.md'
            bible_txt = bible_p.read_text(encoding='utf-8')
            bible_txt = bible_txt.replace(
                '- 锁定边界（手段物理禁区与代价、战力/写实上限、面板极简口径、全书统一分节符）：',
                '- 锁定边界：冷库不凭空生粮生水，排热口必须外排，全书统一分节符 ***。',
            ).replace(
                '- **唯一换算公式**（纪年、货币、境界或职级序列，全书仅此处锁定一次）：',
                '- **唯一换算公式**：1 吨纯钢 = 10 单位冷核热容。',
            ).replace(
                '### [规则或势力名称]',
                '### 吞铁排热铁律',
            ).replace(
                '- 触发条件与作用范围：',
                '- 触发条件与作用范围：吞噬金属须保持排风畅通。',
            )
            bible_p.write_text(bible_txt, encoding='utf-8')

            cast_p = book / '设定/人物.md'
            cast_txt = cast_p.read_text(encoding='utf-8').replace(
                '### [人物姓名]（定位：主角 / 常驻活人搭档 / 首卷贴身宿敌 ｜ 阵营）',
                '### 许岩（主角）',
            )
            cast_p.write_text(cast_txt, encoding='utf-8')

            state_p = book / '记忆/状态账.md'
            state_txt = state_p.read_text(encoding='utf-8').replace(
                '- 赛道核心账即时态（承接作品设定中的 1–2 项核心账）：',
                '- 赛道核心账即时态：一阶冷库 10㎡，距二阶差 15 吨废钢。',
            )
            state_p.write_text(state_txt, encoding='utf-8')

            out_p = book / '大纲/全书规划.md'
            out_txt = out_p.read_text(encoding='utf-8').replace(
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
            self.assertIn('冷库不凭空生粮生水', lmap['L0_STATIC_STYLE_AND_SCALE'])
            self.assertIn('1 吨纯钢 = 10 单位冷核热容', lmap['L0_STATIC_STYLE_AND_SCALE'])
            self.assertIn('### 吞铁排热铁律', lmap['L3_SUMMONED_LORE_AND_CAST'])
            self.assertIn('### 许岩（主角）', lmap['L3_SUMMONED_LORE_AND_CAST'])
            self.assertIn('距二阶差 15 吨废钢', lmap['L4_HOT_STATE_AND_FORESHADOWING'])
            self.assertIn('### C001', lmap['L5_TARGET_CHAPTER_OUTLINE'])


if __name__ == '__main__':
    unittest.main()
