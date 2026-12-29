"""Contract & smoke test suite for 番茄工作台 V10.0."""
from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / 'scripts' / 'workbench.py'
SYNC = ROOT / 'scripts' / 'sync_entry.py'

sys.path.insert(0, str(ROOT / 'scripts'))
from _wb import DOCS, SCHEMA_VERSION, TASKS, VERSION, route
from _wb.audit import inspect_chapter
from _wb.common import split_sections
from _wb.rules import FlavorContract, HYGIENE_CODES, VITALITY_CODES


def run_py(script: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, '-B', '-X', 'utf8', str(script), *args],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        encoding='utf-8',
        errors='replace',
    )


def cli_json(book: Path, *args: str, expect_code: int = 0) -> dict:
    res = run_py(CLI, '-C', str(book), *args, '--json')
    if res.returncode != expect_code:
        raise AssertionError(f'exit={res.returncode} (want {expect_code})\nstdout={res.stdout}\nstderr={res.stderr}')
    return json.loads(res.stdout)


class SmokeTest(unittest.TestCase):
    def test_entry_links_purity_and_dag(self):
        """Entry synced, V10.0 metadata, all internal markdown links valid, acyclic stdlib _wb."""
        sync = run_py(SYNC, '--check')
        self.assertEqual(sync.returncode, 0, sync.stdout + sync.stderr)
        self.assertEqual((VERSION, SCHEMA_VERSION), ('10.0.1', '8.0'))
        self.assertEqual(len(TASKS), 13)
        self.assertFalse((ROOT / 'docs').exists())

        skill_md = (ROOT / 'SKILL.md').read_text('utf-8')
        self.assertIn('version: "10.0.1"', skill_md)
        self.assertIn('compatibility:', skill_md)

        # Verify all local relative markdown links resolve to existing files across entire repo
        all_mds = [p for p in ROOT.rglob('*.md') if '.git' not in p.parts]
        for md in all_mds:
            txt = md.read_text('utf-8')
            rel_posix = md.relative_to(ROOT).as_posix()
            for target in re.findall(r'\]\(([^)#]+?)(?:#[^)]+)?\)', txt):
                if target.startswith(('http://', 'https://', 'mailto:', 'file:')):
                    continue
                resolved = (md.parent / target).resolve()
                self.assertTrue(resolved.exists(), f'broken link {target} in {rel_posix}')

        for key in TASKS:
            info = route(key)
            for rel in info['required_docs'] + info['conditional_docs']:
                self.assertTrue((ROOT / rel).is_file(), f'missing {rel}')
            if info['role'] in ('writer', 'planner'):
                self.assertIn(DOCS['surgery'], info['forbidden_docs'])
                self.assertIn('references/examples/', info['forbidden_docs'])
            if info['role'] == 'writer':
                self.assertIn('references/genres/', info['forbidden_docs'])
                self.assertIn('草稿/构盘/', info['forbidden_docs'])
                self.assertNotIn('tests/', info['forbidden_docs'])
                for forb in info['forbidden_docs']:
                    if not forb.startswith('草稿/'):
                        self.assertTrue((ROOT / forb).exists(), f'non-existent forbidden path {forb}')

        wb_dir = ROOT / 'scripts' / '_wb'
        graph: dict[str, set[str]] = {}
        stdlib = set(sys.stdlib_module_names)
        for py in sorted(wb_dir.glob('*.py')):
            deps: set[str] = set()
            tree = ast.parse(py.read_text('utf-8'), filename=str(py))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for a in node.names:
                        self.assertIn(a.name.split('.')[0], stdlib)
                elif isinstance(node, ast.ImportFrom):
                    if node.level > 0 and node.module:
                        deps.add(node.module.split('.')[0])
                    elif node.level == 0 and node.module:
                        self.assertIn(node.module.split('.')[0], stdlib | {'_wb'})
            if py.stem != '__init__':
                graph[py.stem] = deps

        # blueprint & capacity stay decoupled from pack
        self.assertEqual(graph['blueprint'], {'common'})
        self.assertEqual(graph['capacity'], {'common'})

        visiting, visited = set(), set()

        def dfs(m: str) -> None:
            self.assertNotIn(m, visiting, f'cycle at {m}')
            if m in visited:
                return
            visiting.add(m)
            for dep in graph.get(m, ()):
                dfs(dep)
            visiting.remove(m)
            visited.add(m)

        for m in graph:
            dfs(m)

    def test_pack_foreshadow_cast_tables_rhythm_and_budget(self):
        """pack recalls core/minor/archived cast, strips Chinese-adjacent future refs, keeps opening/briefing & max-chars."""
        # Verify split_sections terminates H3 block at subsequent H2 heading
        secs = split_sections('### A\nbodyA\n## NextH2\noutside\n### B\nbodyB\n', level=3)
        self.assertEqual(secs, [('A', 'bodyA'), ('B', 'bodyB')])

        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp)
            init = cli_json(book, 'init')
            self.assertEqual(len(init['created_files']), 6)

            cfg = (book / 'book.yaml').read_text('utf-8').replace('rhythm: fast', 'rhythm: steady').replace(
                'published_chapter: 0', 'published_chapter: 1'
            )
            (book / 'book.yaml').write_text(cfg, 'utf-8')
            (book / '设定/风味契约.md').write_text(
                '## 叙述目光与实物落点\n- 先辨别物件磨损。\n- 于C003揭示的后章暗记。\n\n'
                '## 冷启动质感锚点\n- 开篇日常样段。\n- 于C004得知冷启动秘密。\n', 'utf-8'
            )
            (book / '设定/作品设定.md').write_text(
                '# 作品设定\n\n## 世界刻度\n- 基础货币换算清晰。\n- C008 新规则：\n  - 隐藏终局能力。\n\n## 规则与势力\n\n'
                '### 规则甲：三级细则\n- 代价：消耗体力。\n- 于C003开启的远期形态。\n\n'
                '### A-17（旧型）\n- 使用代价：消耗一次授权。\n',
                'utf-8',
            )
            (book / '设定/人物.md').write_text(
                '## 核心人物\n'
                '### 角色甲（C008 远期身份）\n- 当前目标：核对账目差额。\n'
                '- C004 获知：\n  - 关键知情人仍在世。\n  - 失踪事件另有隐情。\n'
                '- 远期演进与未揭底牌：\n  - 隐藏真实背景。\n\n  - 暗中掌握核心凭据。\n\n'
                '### 角色甲乙（旁支）\n- 当前目标：看守库房。\n\n'
                '### 角色乙（C008 远期身份）\n- 远期演进与未揭底牌：\n  - C008 公开真实立场。\n\n'
                '## 常驻小人物名录\n| 姓名与称呼 | 表面身份与营生 | 在乎什么 | 说话与动作特征 | 未揭底细（装包自动剥离） |\n|---|---|---|---|---|\n'
                '| 小人物甲 | 杂役学徒（C008 暴露暗线身份） | 攒钱添置工具 | 爱踮脚张望 | C005 暗中向敌方传信 |\n\n'
                '## 归档与退场人物\n| 姓名与称呼 | 退场章号与去向 | 留存关系或伏笔 |\n|---|---|---|\n'
                '| 退场角色 | C001 远走他处 | 留下一枚缺角印章 |\n',
                'utf-8',
            )
            (book / '大纲/全书规划.md').write_text(
                '## 第1卷 起点卷（C001-C006）\n\n'
                '### 第1幕 起势（C001-C004）\n- 本卷收官：否\n'
                '- 当前可见压力：成本上涨。\n'
                '- 于C004揭示幕内秘密。\n'
                '- 幕初→幕末状态变更合同（早章装包时自动剥离）：\n'
                '  - 幕末揭露真正的幕后人物。\n\n'
                '  - 主角失去原有身份。\n'
                '### C001\n- 核心主戏：当面核验凭据。\n- 闭合条件与可见结果：当场拿回凭证并推向C002。\n- 出场人物：角色甲、小人物甲、退场角色、角色乙、未建档角色\n- 动用规则与器物：规则甲、A-17、A、不存在规则\n'
                '### C002\n- 本章兑现与揭示上限：只见外围线索，C009 才揭开幕后真实关系。\n- 核心主戏：借规则反压。\n- 本场召唤清单（选填）：\n  - 出场人物：角色甲、退场角色\n  - 动用规则与器物：\n'
                '### C003\n- 核心主戏：收第一笔账。\n- 本场召唤清单（选填）：\n  - 出场人物：\n  - 动用规则与器物：\n'
                '### C004\n- 核心主戏：一幕收官。\n- 出场人物：角色甲\n'
                '### 第2幕 推进（C005-C006）\n'
                '### C005\n- 核心主戏：新阶段开局。\n- 出场人物：角色甲\n', 'utf-8'
            )
            (book / '大纲/幕次总结.md').write_text(
                '# 幕次总结\n\n## 未结伏笔与旧账\n- C001 缺角印章仍在夹层中。\n- C008 新线索：\n  - 内部存在卧底。\n- 于C003管事暗中记下编号。\n\n'
                '## 各幕总结\n### 截至 C001\n首章站稳脚跟。\n- 于C004得知总结秘密。\n\n'
                '### 截至 C004\n第一幕收回欠款，逼出对方改口。\n- 卷末设定已重构：C004\n',
                'utf-8',
            )

            p1 = cli_json(book, 'pack', 'C001')
            layers = {x['id']: x['content'] for x in p1['layers']}
            self.assertIn('### 角色甲\n', layers['L3_SUMMONED'])
            self.assertNotIn('C008 远期身份', layers['L3_SUMMONED'])
            self.assertNotIn('角色甲乙', layers['L3_SUMMONED'])
            self.assertNotIn('关键知情人仍在世', layers['L3_SUMMONED'])
            self.assertNotIn('失踪事件另有隐情', layers['L3_SUMMONED'])
            self.assertNotIn('掌握核心凭据', layers['L3_SUMMONED'])
            self.assertNotIn('隐藏终局能力', layers['L0_BOOK_CONSTANTS'])
            self.assertIn('规则甲：三级细则', layers['L3_SUMMONED'])
            self.assertIn('A-17（旧型）', layers['L3_SUMMONED'])
            self.assertNotIn('远期形态', layers['L3_SUMMONED'])
            self.assertIn('点名但无可见规则：A、不存在规则', layers['L3_SUMMONED'])
            self.assertEqual(p1['meta']['unresolved_rules'], ['A', '不存在规则'])
            self.assertIn('小人物甲', layers['L3_SUMMONED'])
            self.assertIn('杂役学徒', layers['L3_SUMMONED'])
            self.assertNotIn('暴露暗线身份', layers['L3_SUMMONED'])
            self.assertNotIn('向敌方传信', layers['L3_SUMMONED'])
            # 退场角色 exits in C001, 角色乙 card becomes empty after future-stripping and must stay sanitized
            self.assertNotIn('远走他处', layers['L3_SUMMONED'])
            self.assertNotIn('C008 远期身份', json.dumps(p1, ensure_ascii=False))
            self.assertIn('点名但无可见资料：退场角色、未建档角色、角色乙', layers['L3_SUMMONED'])
            self.assertEqual(p1['meta']['unresolved_chars'], ['退场角色', '未建档角色', '角色乙'])
            self.assertNotIn('隐藏真实背景', layers['L3_SUMMONED'])
            self.assertTrue(p1['meta']['act_contract_stripped'])
            self.assertIn('第1幕 起势（C001-C004）', layers['L1_ACT_STATE'])
            self.assertNotIn('幕后人物', layers['L1_ACT_STATE'])
            self.assertNotIn('失去原有身份', layers['L1_ACT_STATE'])
            self.assertNotIn('幕内秘密', layers['L1_ACT_STATE'])
            self.assertNotIn('内部存在卧底', layers['L1_ACT_STATE'])
            self.assertNotIn('后章暗记', layers['L0_BOOK_CONSTANTS'])
            self.assertNotIn('冷启动秘密', layers['L0_BOOK_CONSTANTS'])
            self.assertIn('当场拿回凭证并推向下章', layers['L4_TARGET_OUTLINE'])
            self.assertNotIn('推向C002', layers['L4_TARGET_OUTLINE'])
            self.assertEqual(p1['meta']['routing']['task'], 'opening')
            self.assertIn('<!-- ENGINE_BRIEFING -->', p1['meta']['briefing'])
            self.assertIn('稳推节奏', p1['meta']['briefing'])
            self.assertIn('语感与主体性', p1['meta']['briefing'])
            self.assertIn('账目留在后台', p1['meta']['briefing'])
            self.assertIn('已发范围', p1['meta']['briefing'])
            self.assertIn('目标字数：2200', p1['meta']['briefing'])
            self.assertNotIn('状态账.md', p1['meta']['briefing'])

            # Golden 3 chapters: C002 routes to opening, strips blank-line contract/cast, colon-parent future bullets & L4 C009 spoiler
            p2 = cli_json(book, 'pack', 'C002')
            p2_layers = {x['id']: x['content'] for x in p2['layers']}
            self.assertEqual(p2['meta']['routing']['task'], 'opening')
            self.assertTrue(p2['meta']['act_contract_stripped'])
            self.assertNotIn('幕后人物', p2_layers['L1_ACT_STATE'])
            self.assertNotIn('失去原有身份', p2_layers['L1_ACT_STATE'])
            self.assertNotIn('内部存在卧底', p2_layers['L1_ACT_STATE'])
            self.assertNotIn('总结秘密', p2_layers['L1_ACT_STATE'])
            self.assertIn('首章站稳脚跟', p2_layers['L1_ACT_STATE'])
            self.assertNotIn('掌握核心凭据', p2_layers['L3_SUMMONED'])
            self.assertNotIn('C008 远期身份', p2_layers['L3_SUMMONED'])
            self.assertNotIn('幕后真实关系', p2_layers['L4_TARGET_OUTLINE'])
            self.assertIn('借规则反压', p2_layers['L4_TARGET_OUTLINE'])
            self.assertIn('退场角色', p2_layers['L3_SUMMONED'])
            self.assertIn('缺角印章', p2_layers['L3_SUMMONED'])

            # C003 has an empty nested parent bullet (- 本场召唤清单（选填）： with empty children) -> must be stripped cleanly
            p3 = cli_json(book, 'pack', 'C003')
            p3_layers = {x['id']: x['content'] for x in p3['layers']}
            self.assertNotIn('本场召唤清单', p3_layers['L4_TARGET_OUTLINE'])

            (book / '设定/状态账.md').write_text('# 状态账\n- 余额：十单位。\n', 'utf-8')
            p1_ledger = cli_json(book, 'pack', 'C001')
            self.assertIn('状态账.md', p1_ledger['meta']['briefing'])
            self.assertNotIn('余额：十单位', json.dumps(p1_ledger['layers'], ensure_ascii=False))

            for n, body in [(1, '首章' * 200), (2, '次章' * 200), (3, '第三章秘密' * 100), (4, '第四章开局' * 200)]:
                (book / f'正文/C00{n}.md').write_text(f'# 第{n}章 节{n}\n\n{body}\n', 'utf-8')

            # Historical review of C002: keeps C001 foreshadowing, hides Chinese-adjacent C003 foreshadowing/summary/prose
            rev = cli_json(book, 'pack', 'C002', '--mode', 'review')
            dumped = json.dumps(rev, ensure_ascii=False)
            self.assertIn('缺角印章', dumped)
            self.assertNotIn('暗中记下编号', dumped)
            self.assertNotIn('第三章秘密', dumped)
            self.assertNotIn('后章暗记', dumped)
            self.assertNotIn('总结秘密', dumped)

            # Act 2 C005 carries active foreshadowing + recent act summary; --max-chars degrades gracefully
            p5 = cli_json(book, 'pack', 'C005', '--max-chars', '600', '--out', '草稿/pack_C005.md')
            saved = (book / p5['meta']['out']).read_text('utf-8')
            self.assertIn('第一幕收回欠款', saved)
            self.assertIn('暗中记下编号', saved)

            # Mid-book takeover (< 20k Han imported from C646+) must route as 'write' (not 'opening')
            # and anchor tail must skip trailing decorative separator lines ('--------').
            with tempfile.TemporaryDirectory() as tmp2:
                mid = Path(tmp2)
                cli_json(mid, 'init')
                (mid / '大纲/全书规划.md').write_text(
                    '## 第7卷 暗流（C646-C660）\n### 第1幕 断旧（C646-C655）\n### C650\n- 核心主戏：新章推进。\n',
                    'utf-8',
                )
                for n in range(646, 650):
                    (mid / f'正文/C{n}.md').write_text(
                        f'# 第{n}章 节{n}\n\n开场句。\n\n真正的结尾句{n}。\n\n----------------------------------------\n',
                        'utf-8',
                    )
                pm = cli_json(mid, 'pack', 'C650', '--window', '2')
                self.assertEqual(pm['meta']['routing']['task'], 'write')
                self.assertNotIn('前两万字', pm['meta']['briefing'])
                l2_mid = next(x['content'] for x in pm['layers'] if x['id'] == 'L2_ACT_PROSE')
                self.assertIn('真正的结尾句646。', l2_mid)
                self.assertNotIn('...\n----------------------------------------', l2_mid)

    def test_blueprint_and_capacity_planning_tools(self):
        """blueprint verifies volume/act/chapter coverage, prerequisites, trace/impact & threads; capacity computes budgets."""
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp)
            # Missing outline dir returns clean error code 2
            miss = cli_json(book, 'blueprint', 'C004', expect_code=2)
            self.assertEqual(miss['error']['code'], 'missing_outline_dir')

            # Test -C after subcommand + init --title / --genre + missing -C JSON error
            no_book = run_py(CLI, 'init', '--json')
            self.assertEqual(no_book.returncode, 2)
            self.assertEqual(json.loads(no_book.stdout)['error']['code'], 'invalid_args')

            after_res = run_py(CLI, 'init', '--title', '测试书名', '--genre', '悬疑推理', '-C', str(book), '--json')
            self.assertEqual(after_res.returncode, 0, after_res.stdout + after_res.stderr)
            cfg_init = (book / 'book.yaml').read_text('utf-8')
            self.assertIn('title: 测试书名', cfg_init)
            self.assertIn('genre: 悬疑推理', cfg_init)

            # Real init template WITHOUT changing C001-C080 volume range passes rolling blueprint C001 directly
            real_tpl = (book / '大纲/全书规划.md').read_text('utf-8')
            real_tpl = (
                real_tpl.replace('C001-C008', 'C001-C001')
                .replace('- 核心主戏（约四十到七十字纯因果）：', '- 核心主戏（约四十到七十字纯因果）：初试规矩。')
            )
            (book / '大纲/全书规划.md').write_text(real_tpl, 'utf-8')
            bp_tpl = cli_json(book, 'blueprint', 'C001')
            self.assertEqual((bp_tpl['volumes'], bp_tpl['acts'], bp_tpl['chapters'], bp_tpl['references']), (1, 1, 1, 0))
            self.assertEqual(bp_tpl['rolling_volumes'], [['全书规划.md', 'C001', 'C080']])

            # Rolling Vol 1 (C001-C080) with Act 1 (C001-C002) + Act 2 (C003-C004) + Vol 2 (C081-C160):
            # 1) --start C003 checks Act 2 inside enclosing Vol 1
            # 2) --partial checks C001-C002 prefix ignoring Act 2 / Vol 2 / C003+ and threads extending beyond end
            (book / '大纲/全书规划.md').write_text(
                '## 第1卷 大卷（C001-C080）\n'
                '### 第1幕 起势（C001-C002）\n'
                '### C001\n- 核心主戏：初试规矩。\n'
                '### C002\n- 核心主戏：借势反压。\n- 前置章：C001\n'
                '### 第2幕 进阶（C003-C004）\n'
                '### C003\n- 核心主戏：深入核查。\n- 前置章：C002\n'
                '### C004\n- 核心主戏：当堂摊牌。\n- 前置章：C001、C003\n'
                '## 第2卷 远图（C081-C160）\n',
                'utf-8',
            )
            (book / '草稿/构盘').mkdir(parents=True, exist_ok=True)
            (book / '草稿/构盘/线索.md').write_text(
                '| 线名 | 路径 | 结项 | 结果或留白理由 |\n|---|---|---|---|\n'
                '| 短线 | C001 > C002 | 兑现 | 首幕落地 |\n'
                '| 长线 | C001 > C002 > C004 | 兑现 | 二幕摊牌回收 |\n',
                'utf-8',
            )
            bp_no_partial = cli_json(book, 'blueprint', 'C002', '--threads', expect_code=1)
            self.assertTrue(any('--partial' in e for e in bp_no_partial['errors']))

            bp_partial = cli_json(book, 'blueprint', 'C002', '--partial', '--threads', '--trace', 'C002')
            self.assertTrue(bp_partial['partial'])
            self.assertEqual(bp_partial['threads']['resolved'], ['短线'])
            self.assertEqual(bp_partial['threads']['pending_beyond_end'], ['长线'])
            self.assertEqual(bp_partial['path']['related'], ['C001'])

            bp_act2 = cli_json(book, 'blueprint', 'C004', '--start', 'C003', '--partial')
            self.assertEqual((bp_act2['volumes'], bp_act2['acts'], bp_act2['chapters']), (1, 1, 2))
            self.assertEqual(bp_act2['outside'], ['C001', 'C002'])

            # Extra spaces after '-' on future prereq MUST NOT bypass check
            (book / '大纲/全书规划.md').write_text(
                '## 第1卷 卷一（C001-C002）\n### 第1幕 幕一（C001-C002）\n'
                '### C001\n- 核心主戏：初试规矩。\n'
                '### C002\n- 核心主戏：发现问题。\n-  前置章：C004\n',
                'utf-8',
            )
            bp_future = cli_json(book, 'blueprint', 'C002', expect_code=1)
            self.assertTrue(any('C004' in e for e in bp_future['errors']))

            (book / '大纲/全书规划.md').write_text(
                '# 全书规划\n\n'
                '## 第1卷 卷一（C001-C002）\n\n'
                '### 第1幕 幕一（C001-C002）\n\n'
                '### C001\n- 核心主戏：初试规矩。\n- 前置章：\n\n'
                '### C002\n- 核心主戏：借势反压。\n- 前置章（选填）：C001\n\n'
                '## 第2卷 卷二（C003-C004）\n\n'
                '### 第2幕 幕二（C003-C004）\n\n'
                '### C003\n- 核心主戏：异地核验。\n- 前置章：C002\n\n'
                '### C004\n- 核心主戏：旧约兑现。\n- 前置章：C001、C003\n',
                'utf-8',
            )
            (book / '草稿/构盘').mkdir(parents=True, exist_ok=True)
            (book / '草稿/构盘/线索.md').write_text(
                '<!-- 全知线索表注释 -->\n'
                '| 线名 | 路径 | 结项 | 结果或留白理由 |\n'
                '|---|---|---|---|\n'
                '| 线甲 | C001 > C003 > C004 | 兑现 | 当场核验改写立场 |\n'
                '| 线乙 | C002 > C004 | 留白 | 留给下卷接手 |\n',
                'utf-8',
            )

            bp = cli_json(book, 'blueprint', 'C004', '--trace', 'C004', '--threads')
            self.assertEqual((bp['volumes'], bp['acts'], bp['chapters'], bp['references']), (2, 2, 4, 4))
            self.assertEqual(bp['path']['related'], ['C001', 'C002', 'C003'])
            self.assertIn(['C001', 'C004'], bp['path']['cross_volume'])
            self.assertIn(['C002', 'C003'], bp['path']['cross_volume'])
            self.assertEqual(bp['threads']['count'], 2)
            self.assertEqual(bp['threads']['shared'], {'C004': ['线乙', '线甲']})

            # Multi-volume --start checks Volume 2 WITHOUT --trace and still reports outside / outside_refs
            bp_v2_plain = cli_json(book, 'blueprint', 'C004', '--start', 'C003')
            self.assertEqual((bp_v2_plain['volumes'], bp_v2_plain['acts'], bp_v2_plain['chapters']), (1, 1, 2))
            self.assertEqual(bp_v2_plain['outside'], ['C001', 'C002'])
            self.assertEqual(bp_v2_plain['outside_refs'], [['C003', 'C002'], ['C004', 'C001']])

            bp_v2 = cli_json(book, 'blueprint', 'C004', '--start', 'C003', '--trace', 'C004')
            self.assertEqual(bp_v2['path']['outside'], ['C001', 'C002'])

            imp = cli_json(book, 'blueprint', 'C004', '--impact', 'C001')
            self.assertEqual(imp['path']['related'], ['C002', 'C003', 'C004'])

            # Placeholder reason 待补。 (with punctuation) and 待解 are rejected and NOT counted as resolved
            (book / '草稿/构盘/线索.md').write_text(
                '| 线名 | 路径 | 结项 | 结果或留白理由 |\n|---|---|---|---|\n'
                '| 谜面 | C001 > C002 | 兑现 | 待补。 |\n'
                '| 断链 | C002 > C004 | 兑现 | 实际无直接前置 |\n',
                'utf-8',
            )
            bp_open = cli_json(book, 'blueprint', 'C004', '--trace', 'C004', '--threads', expect_code=1)
            self.assertTrue(any('尚未结清' in e for e in bp_open['errors']))
            self.assertEqual(bp_open['threads']['resolved'], ['断链'])
            self.assertIn('path', bp_open)

            # Truly unreachable thread path is not counted as resolved
            (book / '草稿/构盘/线索.md').write_text(
                '| 线名 | 路径 | 结项 | 结果或留白理由 |\n|---|---|---|---|\n'
                '| 错链 | C003 > C002 | 兑现 | 路径倒置 |\n',
                'utf-8',
            )
            bp_bad_path = cli_json(book, 'blueprint', 'C004', '--threads', expect_code=1)
            self.assertEqual(bp_bad_path['threads']['resolved'], [])

            # Capacity calculation with range chapter_words & full-width target digits
            cfg = (book / 'book.yaml').read_text('utf-8').replace('chapter_words: 2200', 'chapter_words: 2000-2500')
            (book / 'book.yaml').write_text(cfg, 'utf-8')
            (book / '草稿/构盘/容量.md').write_text(
                '<!-- 容量复算说明注释 -->\n'
                '| 卷 | 幕 | 方案 | 主戏 | 删去损失 |\n'
                '|---|---|---|---|---|\n'
                '| 一 | 幕一 | 必演 | 主戏甲 | 缺失前置线索 |\n'
                '| 一 | 幕一 | 展开 | 主戏乙 | 缺少人物关系铺垫 |\n'
                '| 二 | 幕二 | 必演 | 主戏丙 | 缺少终局翻盘条件 |\n',
                'utf-8',
            )
            cap = cli_json(book, 'capacity', '--target', '１００００')
            self.assertEqual(cap['compact'], {'chapters': 2, 'han_min': 4000, 'han_max': 5000})
            self.assertEqual(cap['expanded'], {'chapters': 3, 'han_min': 6000, 'han_max': 7500})
            self.assertEqual(cap['gap_han'], 2500)
            self.assertEqual(cap['minimum_extra_chapters'], 1)

            # Abnormal chapter_words ('²' and huge number) preserve structured JSON error & exit code 2
            for bad_cw in ('²', '9' * 5000):
                (book / 'book.yaml').write_text(f'title: 异常\nchapter_words: {bad_cw}\n', 'utf-8')
                err_cw = cli_json(book, 'capacity', expect_code=2)
                self.assertEqual(err_cw['error']['code'], 'invalid_length')
            (book / 'book.yaml').write_text(cfg, 'utf-8')

            # Placeholder scene or loss ('待补' / '待完善') is rejected by capacity
            (book / '草稿/构盘/容量.md').write_text(
                '| 卷 | 幕 | 方案 | 主戏 | 删去损失 |\n|---|---|---|---|---|\n'
                '| 一 | 幕一 | 必演 | 主戏甲 | 缺失前置线索 |\n| 一 | 幕一 | 展开 | 待补 | 待完善。 |\n',
                'utf-8',
            )
            cap_ph = cli_json(book, 'capacity', expect_code=2)
            self.assertEqual(cap_ph['error']['code'], 'invalid_row')

            # Duplicate scene title fails cleanly with code 2
            (book / '草稿/构盘/容量.md').write_text(
                '| 卷 | 幕 | 方案 | 主戏 | 删去损失 |\n|---|---|---|---|---|\n'
                '| 一 | 幕一 | 必演 | 主戏甲 | 原因一 |\n| 一 | 幕一 | 展开 | 主戏甲 | 原因二 |\n',
                'utf-8',
            )
            cap_dup = cli_json(book, 'capacity', expect_code=2)
            self.assertEqual(cap_dup['error']['code'], 'duplicate_scene')

    def test_check_hygiene_stats_panel_seams_and_titles(self):
        """check covers Track-1/2 hygiene, panel dialogue anti-FP, chapter_words, stockpile stats, seams, and titles."""
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp)
            cli_json(book, 'init')
            cfg = (book / 'book.yaml').read_text('utf-8').replace('published_chapter: 0', 'published_chapter: 1') + '\nignore_names: 陈建国\n'
            (book / 'book.yaml').write_text(cfg, 'utf-8')
            (book / '设定/风味契约.md').write_text('## 破味词禁区\n- 本书专属穿帮词：系统面板\n', 'utf-8')
            (book / '正文/C001.md').write_text(
                '# 第1章 自证违约\n\n陈建国抬头看了一眼，他瞳孔骤缩，倒吸一口凉气，眼前弹出**系统面板**。\n\n命运的齿轮开始转动。\n\n----------------------------------------\n', 'utf-8'
            )
            panel_body = '\n\n'.join(['【提示：检测通过】\n\n他把手收回袖口，仔细翻看纸面折痕。' for _ in range(35)])
            (book / '正文/C002.md').write_text(f'# 第2章 第四层骑缝封条\n\n{panel_body}\n', 'utf-8')
            ref = book / '前卷.txt'
            ref.write_text('第1章 自证违约！\n旧账。\n第2章 四层骑缝\n红蜡。\n', 'utf-8')
            before = ref.read_bytes()

            bad = cli_json(book, 'check', 'C001', '--hygiene', '--strict', '--strict-flavor', expect_code=1)
            self.assertNotIn('ai_collapsed_name', [x['code'] for x in bad['chapters'][0]['hygiene']['hard']])
            self.assertIn('markdown_residue', [x['code'] for x in bad['chapters'][0]['hard']])
            fo_item = next(x for x in bad['chapters'][0]['hygiene']['hard'] if x['code'] == 'first_order_cliche')
            self.assertTrue(fo_item['matches'])
            self.assertEqual(fo_item['matches'][0]['paras'], [1])
            self.assertIn('@P1', fo_item['message'])
            fc_item = next(x for x in bad['chapters'][0]['hygiene']['vitality'] if x['code'] == 'flavor_clash')
            self.assertEqual(fc_item['hard'][0]['paras'], [1])
            self.assertIn('@P1', fc_item['message'])
            self.assertIn('chapter_short', [x['code'] for x in bad['chapters'][0]['hints']])

            # Panel chapter should NOT trigger low_dialogue_share
            ok_panel = cli_json(book, 'check', 'C002', '--hygiene')
            self.assertNotIn('low_dialogue_share', [x['code'] for x in ok_panel['chapters'][0]['hygiene']['vitality']])

            # Seams + titles + stockpile stats + brief mode (C001 has mechanical markdown_residue -> exit 1)
            titled = cli_json(book, 'check', 'C001-C002', '--hygiene', '--seams', '--brief', '--title-ref', str(ref), expect_code=1)
            self.assertEqual(titled['summary']['stockpile_chapters'], 1)
            self.assertIsNotNone(titled['summary']['stockpile_days'])
            self.assertEqual(len(titled['summary']['duplicate_titles']), 1)
            self.assertEqual(len(titled['summary']['similar_titles']), 1)
            self.assertIn('ending_ai_cliche', titled['seams'][0]['hints'])
            self.assertEqual(titled['seams'][0]['tail'], ['命运的齿轮开始转动。'])
            self.assertNotIn('rhythm', titled['chapters'][0]['hygiene'])
            self.assertEqual(ref.read_bytes(), before)

    def test_split_preface_extras_volume_reset_and_bad_bytes(self):
        """split keeps raw TXT untouched, splits preface/extras, handles volume reset & sparse bad UTF-8 bytes."""
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp)
            cli_json(book, 'init')
            raw = book / '生肉.txt'
            content = (
                '这段卷首楔子用于测试三十字以上的序言独立拆分功能，切分后应自动保存为独立的楔子文件。\n\n'
                '第一卷 卷一\n第1章 进门\n柜台后坐着值守。\n第2章 核账\n算盘噼啪响。\n'
                '第二卷 卷二\n第1章 出发\n晨雾渐渐散开。\n\n番外 旧事\n多年以后旧址已改建为新桥。\n'
            )
            # Inject 1 sparse bad byte into UTF-8 to verify graceful recovery
            raw_bytes = content.encode('utf-8') + b'\xff\n'
            raw.write_bytes(raw_bytes)

            sp = cli_json(book, 'split', str(raw))
            self.assertEqual(sp['written'], 3)
            self.assertEqual(sp['encoding'], 'utf-8-sig(recovered)')
            self.assertIn('楔子.md', sp['extra_files_written'])
            self.assertIn('番外01.md', sp['extra_files_written'])
            self.assertEqual(raw.read_bytes(), raw_bytes)

    def test_export_verified_txt(self):
        """export produces clean TXT with Chinese chapter headers and verifies read-back."""
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp)
            cli_json(book, 'init')
            (book / '正文/C001.md').write_text('# 第1章 进门\n\n柜台后坐着值守。\n', 'utf-8')
            (book / '正文/C002.md').write_text('# 第2章 核账\n\n算盘噼啪响。\n', 'utf-8')

            dry = cli_json(book, 'export', 'C001-C002', '--out', '导出/成稿.txt', '--dry-run')
            self.assertFalse(dry['exported'])
            exp = cli_json(book, 'export', 'C001-C002', '--out', '导出/成稿.txt')
            self.assertTrue(exp['exported'] and exp['verified'])
            txt = (book / '导出/成稿.txt').read_text('utf-8')
            self.assertIn('第一章 进门', txt)
            self.assertIn('第二章 核账', txt)

    def test_book_yaml_zero_zombie_keys(self):
        """Every key declared in assets/templates/book.yaml is actually consumed in scripts/_wb/."""
        tpl = (ROOT / 'assets/templates/book.yaml').read_text('utf-8')
        keys = [m.group(1) for m in re.finditer(r'(?m)^#?\s*([a-z_]+)\s*:', tpl)]
        self.assertEqual(len(keys), 10)
        code = '\n'.join(p.read_text('utf-8') for p in (ROOT / 'scripts/_wb').glob('*.py'))
        for key in keys:
            self.assertIn(f"'{key}'", code, f'zombie book.yaml key: {key}')

    def test_examples_zero_fp_and_syntax_ledger_probes(self):
        """5 official examples stay 0-FP while telegraph, report, mech-swap, and in-prose ledger cases are caught."""
        self.assertEqual((len(HYGIENE_CODES), len(VITALITY_CODES)), (8, 12))
        fc = FlavorContract()
        example_cfgs = [
            ('suspense-game.md', {'carrier': 'mobile', 'rhythm': 'fast', 'register': 'plain'}),
            ('wild-comedy.md', {'carrier': 'mobile', 'rhythm': 'fast', 'register': 'plain'}),
            ('epic-spark.md', {'carrier': 'mobile', 'rhythm': 'steady', 'register': 'plain'}),
            ('history-intrigue.md', {'carrier': 'mobile', 'rhythm': 'steady', 'register': 'balanced'}),
            ('cool-mystery.md', {'carrier': 'standard', 'rhythm': 'steady', 'register': 'translated'}),
        ]
        for fn, cfg in example_cfgs:
            txt = (ROOT / 'references/examples' / fn).read_text('utf-8')
            res = inspect_chapter(1, txt, cfg=cfg, fc=fc, want_hygiene=True)
            self.assertEqual(res['hygiene']['hard'], [], f'hard FP in {fn}')
            self.assertEqual(res['hygiene']['vitality'], [], f'vitality FP in {fn}')
            self.assertIn('narr_avg_sent_han', res['hygiene']['rhythm'])
            self.assertIn('narr_avg_clause_han', res['hygiene']['rhythm'])

        # Crisp action with short dialogue lead-ins & normal narrative colons stays 0-FP
        good_crisp = '# 第1章 急转\n\n' + '\n\n'.join([
            '来人急了。',
            '“这批货今晚过不了关，明天早上全得烂在仓里！”',
            '掌事没抬头，拿指甲刮着茶碗沿上的茶叶末子：“急有什么用？老路子走不通了。”',
            '来人把公文包往桌上一摔，心里顿时有了数：今晚若不改走水路，天亮前这批提单全成废纸。',
            '砰！前门门锁被一脚踹飞，木屑砸在茶几上，门口布告板上赫然写着：亥时闭闸，违者扣船。',
            '掌事抓起提单塞进灶膛，坏就坏在这儿：划根火柴丢进去的工夫，黄火苗蹿起来把纸角吞没了。',
            '案头那几摞药材、麻绳、铁钉和账签早已被伙计分门别类码上了高架。',
        ]) * 3
        res_good = inspect_chapter(1, good_crisp, cfg={'carrier': 'mobile', 'rhythm': 'fast', 'register': 'plain'}, fc=fc, want_hygiene=True)
        self.assertEqual([x['code'] for x in res_good['hygiene']['vitality']], [])

        # 1. Pseudo-healthy hybrid telegraph + single-dash chop
        bad_tel = '# 第1章 伪健康电报\n\n' + '\n\n'.join([
            '门开了。冷风灌进来。一盏坏灯。',
            '“人呢？”同伴站在门口问。',
            '他没答。目光扫过柜台——空的。账本不见了。',
            '墙角一口木箱。锁撬开了。盖子半掀。',
            '“不对劲，昨天还锁着。”同伴凑过来。',
            '他弯腰捡起。展开。字迹潦草。三个人——带着家伙。',
        ]) * 4
        r_tel = inspect_chapter(1, bad_tel, cfg={'carrier': 'mobile', 'rhythm': 'fast', 'register': 'plain'}, fc=fc, want_hygiene=True)
        self.assertIn('telegraph_staccato', [x['code'] for x in r_tel['hygiene']['vitality']])

        # 2. Comma telegraph stream
        bad_comma = '# 第1章 逗号碎\n\n' + '\n\n'.join([
            '他起身，出门，下楼，拐弯，进巷，停步，回头，没人。',
            '“谁在那儿？”巷口有人喊了一声。',
            '灯暗，风冷，地湿，门掩，窗闭，屋空。',
        ]) * 6
        r_comma = inspect_chapter(1, bad_comma, cfg={'carrier': 'mobile', 'rhythm': 'fast', 'register': 'plain'}, fc=fc, want_hygiene=True)
        self.assertIn('telegraph_staccato', [x['code'] for x in r_comma['hygiene']['vitality']])

        # 3. Moderate report / list style
        bad_rep = '# 第1章 汇报腔\n\n' + '\n\n'.join([
            '“查清楚了吗？”主管问。',
            '经办摊开卷宗，把线索理了出来，情况如下：',
            '库房堆着细布、粗布、生丝、棉纱、靛蓝五类物料，账实不符。',
            '第一，签单日期比靠岸早了两天。第二，凭证的纸质、墨色、印泥、骑缝章均不合规制。',
            '综上所述，此事绝非普通受潮，而是有人做局吃差价。',
        ]) * 3
        r_rep = inspect_chapter(1, bad_rep, cfg={'carrier': 'mobile', 'rhythm': 'steady', 'register': 'plain'}, fc=fc, want_hygiene=True)
        self.assertIn('report_list_style', [x['code'] for x in r_rep['hygiene']['vitality']])

        # 3b. Structured inline label-colon checklist (multi-sentence AND single-sentence 4-item semicolon list) IS caught
        bad_label_rep = '# 第1章 标签清单\n\n' + '\n\n'.join([
            '“今夜布防如何？”值守问道。',
            '巡夜人员照本宣科报出一串条目，时间：亥时三刻；地点：北角库房；人数：十二名队员。',
            '下一批换防同样照单填写，器物：硬弓六张；口粮：干饼三十斤；口令：南风起。',
        ]) * 3
        r_lrep = inspect_chapter(1, bad_label_rep, cfg={'carrier': 'mobile', 'rhythm': 'steady', 'register': 'plain'}, fc=fc, want_hygiene=True)
        self.assertIn('report_list_style', [x['code'] for x in r_lrep['hygiene']['vitality']])

        bad_single_list = '# 第1章 单句四项清单\n\n' + '\n\n'.join([
            '“汇报情况。”室内传来声音。',
            '时间：亥时；地点：库房；人数：五人；口令：南风。',
        ]) * 2
        r_slist = inspect_chapter(1, bad_single_list, cfg={'carrier': 'mobile', 'rhythm': 'steady', 'register': 'plain'}, fc=fc, want_hygiene=True)
        self.assertIn('report_list_style', [x['code'] for x in r_slist['hygiene']['vitality']])

        # 4. Mechanical swap repeat
        bad_swp = '# 第1章 机械替词\n\n' + '\n\n'.join([
            '门外脚步声响起，屋里一下静了，掌柜脸色一下白了，手指在桌沿顿了顿。',
            '“货呢？”来人问。',
            '屋里一下冷透，他后背一下湿了，眉头一下皱紧，沉默了一瞬才抬头。',
            '那人声音一下沉了，力道一下重了三分，掌柜嘴唇一下发干，顿了顿没敢出声。',
        ]) * 3
        r_swp = inspect_chapter(1, bad_swp, cfg={'carrier': 'mobile', 'rhythm': 'fast', 'register': 'plain'}, fc=fc, want_hygiene=True)
        self.assertIn('mech_swap_repeat', [x['code'] for x in r_swp['hygiene']['vitality']])

        # 5. In-prose bookkeeping / ledger narration (including mixed paragraph with short inline quote)
        bad_led = '# 第1章 记账流水\n\n' + '\n\n'.join([
            '“明天早上八点交货。”手机里同伴发来语音。',
            '他回了个“明白”，转身拿出小本子开始记账：卖废铜入账四百块，扣除材料费八十块和车费二十块，今日净入三百块，加上原来的存款，账面余额还剩一千二百五十块。',
            '他又盘点了一下手里的物资，确认胶带和铜线还够用三天，在心里算了一笔收支明细，这才关灯睡觉。',
        ]) * 2
        r_led = inspect_chapter(1, bad_led, cfg={'carrier': 'mobile', 'rhythm': 'steady', 'register': 'plain'}, fc=fc, want_hygiene=True)
        self.assertIn('ledger_in_prose', [x['code'] for x in r_led['hygiene']['vitality']])


if __name__ == '__main__':
    unittest.main()
