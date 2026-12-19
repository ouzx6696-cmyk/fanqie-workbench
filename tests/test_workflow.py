"""Book-level handoffs using the actual CLI in a disposable library."""
import json
import tempfile
import unittest
from pathlib import Path

from _helpers import run_cli


class WorkflowTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.book = Path(tmp.name)
        self.cli('init', '--stage', 'seed')

    def cli(self, *args, code=0):
        r = run_cli('-C', str(self.book), *args, '--json')
        self.assertEqual(r.returncode, code, (args, r.stderr, r.stdout[:300]))
        return json.loads(r.stdout)

    def put(self, name, text):
        path = self.book / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf8')

    def prepare(self):
        self.put('设定/风味契约.md', '## 叙述目光与实物落点\n- 先看库房的交班签条。\n')
        self.put('大纲/全书规划.md', '### 第1幕 失签（C001-C005）\n- 开始时的处境：交班。\n' +
                 ''.join(f'### C{i:03d}\n- 核心主戏：核第{i}笔账。\n' for i in range(1, 7)))
        for i in range(1, 4):
            self.put(f'正文/C{i:03d}.md', f'# 第{i}章 交班\n\n她把手里的两把钥匙分开，仔细核对尾端的铜牌。\n')
        self.put('设定/作品设定.md', '## 原生样段\n### 切片 1（来源：C001）\n她把手里的两把钥匙分开，仔细核对尾端的铜牌。\n')

    def test_two_candidates_then_accept_b_and_resume(self):
        self.prepare()
        for intent, action in [('write', 'initialize_state'), ('draft', 'draft'), ('review', 'review'),
                               ('library', 'library'), ('plan', 'plan')]:
            status = self.cli('status', '--intent', intent)['routing']
            pack = self.cli('pack', 'C004', '--intent', intent)['meta']['routing']
            self.assertEqual(status, pack)
            self.assertEqual(action, status['action'])
            self.assertIsNone(status['adopt_command'])
        self.assertFalse((self.book / '记忆/状态账.md').exists())
        self.cli('init', '--stage', 'serial')
        self.put('记忆/状态账.md', '## 本幕热态\n- 截至章号与所属卷幕：C003 第一幕\n')
        self.assertEqual(self.cli('status', '--intent', 'adopt')['routing']['action'], 'prepare_adoption')
        self.put('草稿/A/C004.md', '# 第4章 交班\n\n林渊敲了敲门。\n')
        self.put('草稿/B/C004.md', '# 第4章 领条\n\n库管把一张签过名的领条推给她。\n')
        for switches, code in [((), 0), (('--strict-single',), 0), (('--strict',), 1)]:
            self.cli('check', 'C004', '--dir', '草稿/A', '--hygiene', *switches, code=code)
        self.cli('adopt', 'C004', '--from', '草稿/A/C004.md', code=1)
        args = ('adopt', 'C004', '--from', '草稿/B/C004.md', '--receipt', '草稿/证据/B.json')
        self.assertFalse(self.cli(*args, '--dry-run')['adopted'])
        self.assertFalse((self.book / '正文/C004.md').exists())
        self.assertFalse((self.book / '草稿/证据/B.json').exists())
        self.assertTrue(self.cli(*args)['adopted'])
        self.assertIn('领条', (self.book / '正文/C004.md').read_text('utf8'))
        self.assertEqual(self.cli('status')['routing']['action'], 'sync_ledger')
        self.put('记忆/状态账.md', '## 本幕热态\n- 截至章号与所属卷幕：C004 第一幕\n')
        self.assertEqual(self.cli('status')['routing']['action'], 'draft')
        self.cli('pack', 'C004', '--out', '草稿/pack_C004.md')
        fresh = self.cli('pack', 'C005')
        self.assertFalse(fresh['meta']['delta_mode'])
        self.assertIn('铜牌', fresh['layers'][0]['content'])

    def test_boundary_requires_settlement_and_scope(self):
        self.prepare()
        for n in (4, 5):
            self.put(f'正文/C00{n}.md', f'# 第{n}章 结清\n\n工钱结清了。\n')
        self.put('大纲/全书规划.md', '### 第1幕 交班（C001-C005）\n- 开始时的处境：交班。\n### C006\n- 核心主戏：上船。\n')
        snapshot = '## 本幕热态\n- 截至章号与所属卷幕：C005\n## 阶段快照\n### 截至 C005\n'
        self.put('记忆/状态账.md', snapshot)
        self.assertEqual(self.cli('status', '--target', 'C006', '--cross-act')['routing']['action'], 'settle')
        self.put('记忆/状态账.md', snapshot + '- 结算完成：C005\n')
        self.assertEqual(self.cli('status')['routing']['action'], 'confirm_scope')
        self.assertEqual(self.cli('pack', 'C006', '--cross-act')['meta']['routing']['action'], 'draft')

    def test_config_and_continuity(self):
        self.assertIsNone(self.cli('status')['next_command'])
        self.assertEqual(self.cli('pack', 'C001')['meta']['routing']['action'], 'fill_flavor')
        self.prepare()
        self.put('正文/C002.md', '# 第2章 空章\n')
        status = self.cli('status', '--intent', 'adopt')
        self.assertEqual(status['progress']['continuous_to'], 1)
        self.assertEqual(status['routing']['action'], 'verify_continuity')
        self.assertIsNone(status['routing']['adopt_command'])

    def test_missing_outline_blocks_formal_intents_but_draft_stays_advisory(self):
        self.put('设定/风味契约.md', '## 叙述目光与实物落点\n- 先看交班签条。\n')
        draft = self.cli('status', '--intent', 'draft')['routing']
        self.assertEqual((draft['task'], draft['action']), ('opening', 'draft'))
        self.assertEqual(draft['next_command'], 'pack C001 --intent draft')
        formal = self.cli('status', '--intent', 'write')['routing']
        self.assertEqual((formal['task'], formal['action']), ('plan', 'outline'))
        self.assertIsNone(formal['next_command'])

    def test_unknown_sample_provenance_is_advisory(self):
        self.prepare()
        self.put('设定/作品设定.md',
                 '## 原生样段\n她把手里的两把钥匙分开，仔细核对尾端的铜牌。\n')
        progress = self.cli('status', '--intent', 'write')['progress']
        self.assertTrue(progress['samples_locked'])
        self.assertFalse(progress['samples_verified'])
        self.assertEqual(progress['samples_status'], 'unverified')
        self.assertEqual(progress['samples_unsourced'], 1)
        packed = self.cli('pack', 'C004')
        self.assertFalse(packed['meta']['samples_verified'])
        self.assertTrue(packed['meta']['warnings'].get('sample_provenance'))
        self.assertEqual(packed['meta']['routing']['action'], 'initialize_state')

    def test_published_range_blocks_write_but_allows_review(self):
        self.prepare()
        self.put('book.yaml',
                 'title: 交班\ngenre: 都市\ncarrier: mobile\nrhythm: steady\n'
                 'chapters_dir: 正文\npublished_chapter: 1\n')
        blocked = self.cli('status', '--target', 'C001', '--intent', 'adopt')['routing']
        self.assertEqual(blocked['action'], 'blocked_published')
        self.assertIsNone(blocked['next_command'])
        self.assertIsNone(blocked['adopt_command'])
        self.assertEqual(self.cli('status', '--target', 'C001', '--intent', 'review')['routing']['action'],
                         'review')
