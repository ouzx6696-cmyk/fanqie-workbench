"""Lean 6-test contract & smoke suite for 番茄工作台 V8.5."""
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
        """Entry synced, V8.5 metadata, all internal markdown links valid, zero fluff, acyclic stdlib _wb."""
        sync = run_py(SYNC, '--check')
        self.assertEqual(sync.returncode, 0, sync.stdout + sync.stderr)
        self.assertEqual((VERSION, SCHEMA_VERSION), ('8.5.0', '7.0'))
        self.assertEqual(len(TASKS), 10)
        self.assertFalse((ROOT / 'docs').exists())

        skill_md = (ROOT / 'SKILL.md').read_text('utf-8')
        self.assertIn('version: "8.5.0"', skill_md)

        # Zero leftover concrete book / self-invented prose examples
        banned_fluff = re.compile(r'人在美利坚|柳枝|绣坊|绣娘|西瓜|热面|老板娘|老掌柜|渡船人|陈序|票号')
        md_files = [
            ROOT / 'SKILL.md', ROOT / 'README.md', ROOT / 'DESIGN.md',
            *(ROOT / 'references/methods').glob('*.md'),
            *(ROOT / 'references/flows').glob('*.md'),
        ]
        for md in md_files:
            txt = md.read_text('utf-8')
            if md.name not in ('README.md', 'DESIGN.md'):
                self.assertIsNone(banned_fluff.search(txt), f'unexpected example in {md.name}')
            # Verify all local relative markdown links resolve to existing files
            for target in re.findall(r'\]\(([^)#]+?)(?:#[^)]+)?\)', txt):
                if target.startswith(('http://', 'https://', 'mailto:', 'file:')):
                    continue
                resolved = (md.parent / target).resolve()
                self.assertTrue(resolved.exists(), f'broken link {target} in {md.relative_to(ROOT)}')

        for key in TASKS:
            info = route(key)
            for rel in info['required_docs'] + info['conditional_docs']:
                self.assertTrue((ROOT / rel).is_file(), f'missing {rel}')
            if info['role'] in ('writer', 'planner'):
                self.assertIn(DOCS['surgery'], info['forbidden_docs'])
                self.assertIn('references/examples/', info['forbidden_docs'])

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
        """pack recalls core/minor/archived cast, injects active foreshadowing & act summaries, respects history & max-chars."""
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp)
            init = cli_json(book, 'init')
            self.assertEqual(len(init['created_files']), 6)

            cfg = (book / 'book.yaml').read_text('utf-8').replace('rhythm: fast', 'rhythm: steady').replace(
                'published_chapter: 0', 'published_chapter: 1'
            )
            (book / 'book.yaml').write_text(cfg, 'utf-8')
            (book / '设定/风味契约.md').write_text(
                '## 叙述目光与实物落点\n- 先辨铜钱磨损。\n- C003 后章暗记。\n', 'utf-8'
            )
            (book / '设定/人物.md').write_text(
                '## 核心人物\n### 沈渡（船夫）\n- 当前目标：追回三文找零。\n'
                '- 远期演进与未揭底牌：实为前朝司库。\n\n'
                '## 常驻小人物名录\n| 姓名与称呼 | 身份与营生 | 在乎什么 | 说话与动作特征 |\n|---|---|---|---|\n'
                '| 阿福 | 码头茶童 | 攒钱买鞋 | 爱踮脚张望 |\n\n'
                '## 归档与退场人物\n| 姓名与称呼 | 退场章号与去向 | 留存关系或伏笔 |\n|---|---|---|\n'
                '| 账房周老 | C001 远走北岸 | 留下一枚缺角印章 |\n',
                'utf-8',
            )
            (book / '大纲/全书规划.md').write_text(
                '### 第1幕 找零（C001-C003）\n- 本卷收官：是\n'
                '- 幕初→幕末状态变更合同：远期幕末真相。\n'
                '### C001\n- 核心主戏：当面验币。\n- 出场人物：沈渡、阿福、账房周老\n'
                '### C002\n- 核心主戏：借规则反压。\n- 出场人物：沈渡\n'
                '### C003\n- 核心主戏：收第一笔账。\n- 出场人物：沈渡\n'
                '### 第2幕 过江（C004-C006）\n'
                '### C004\n- 核心主戏：新岸开局。\n- 出场人物：沈渡\n'
                '### C005\n- 核心主戏：再起波澜。\n- 出场人物：沈渡\n', 'utf-8'
            )
            (book / '大纲/幕次总结.md').write_text(
                '# 幕次总结\n\n## 未结伏笔与旧账\n- C001 缺角印章仍在船板夹层。\n- C003 码头管事暗中记下船号。\n\n'
                '## 各幕总结\n### 截至 C003\n第一幕讨回三文渡资，逼出管事改口。\n- 卷末设定已重构：C003\n',
                'utf-8',
            )

            p1 = cli_json(book, 'pack', 'C001')
            layers = {x['id']: x['content'] for x in p1['layers']}
            self.assertIn('沈渡', layers['L3_SUMMONED'])
            self.assertIn('阿福', layers['L3_SUMMONED'])
            self.assertIn('账房周老', layers['L3_SUMMONED'])
            self.assertNotIn('前朝司库', layers['L3_SUMMONED'])
            self.assertNotIn('远期幕末真相', layers['L1_ACT_STATE'])
            self.assertIn('稳推节奏', p1['meta']['briefing'])
            self.assertIn('已发范围', p1['meta']['briefing'])
            self.assertIn('目标字数：2200', p1['meta']['briefing'])

            for n, body in [(1, '首章' * 200), (2, '次章' * 200), (3, '第三章秘密' * 100), (4, '第四章开局' * 200)]:
                (book / f'正文/C00{n}.md').write_text(f'# 第{n}章 节{n}\n\n{body}\n', 'utf-8')

            # Historical review of C002: keeps C001 foreshadowing, hides C003 foreshadowing/summary/prose
            rev = cli_json(book, 'pack', 'C002', '--mode', 'review')
            dumped = json.dumps(rev, ensure_ascii=False)
            self.assertIn('缺角印章', dumped)
            self.assertNotIn('暗中记下船号', dumped)
            self.assertNotIn('第三章秘密', dumped)
            self.assertNotIn('后章暗记', dumped)

            # Act 2 C005 carries active foreshadowing + recent act summary; --max-chars degrades gracefully
            p5 = cli_json(book, 'pack', 'C005', '--max-chars', '600', '--out', '草稿/pack_C005.md')
            saved = (book / p5['meta']['out']).read_text('utf-8')
            self.assertIn('第一幕讨回三文渡资', saved)
            self.assertIn('暗中记下船号', saved)

    def test_check_hygiene_stats_panel_seams_and_titles(self):
        """check covers Track-1/2 hygiene, panel dialogue anti-FP, chapter_words, stockpile stats, seams, and titles."""
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp)
            cli_json(book, 'init')
            cfg = (book / 'book.yaml').read_text('utf-8').replace('published_chapter: 0', 'published_chapter: 1')
            (book / 'book.yaml').write_text(cfg, 'utf-8')
            (book / '设定/风味契约.md').write_text('## 破味词禁区\n- 本书专属穿帮词：系统面板\n', 'utf-8')
            (book / '正文/C001.md').write_text(
                '# 第1章 自证违约\n\n他瞳孔骤缩，倒吸一口凉气，眼前弹出系统面板。\n\n命运的齿轮开始转动。\n', 'utf-8'
            )
            panel_body = '\n\n'.join(['【提示：检测通过】\n\n他把手收回袖口，仔细翻看纸面折痕。' for _ in range(35)])
            (book / '正文/C002.md').write_text(f'# 第2章 第四层骑缝封条\n\n{panel_body}\n', 'utf-8')
            ref = book / '前卷.txt'
            ref.write_text('第1章 自证违约！\n旧账。\n第2章 四层骑缝\n红蜡。\n', 'utf-8')
            before = ref.read_bytes()

            bad = cli_json(book, 'check', 'C001', '--hygiene', '--strict', '--strict-flavor', expect_code=1)
            self.assertIn('first_order_cliche', [x['code'] for x in bad['chapters'][0]['hygiene']['hard']])
            self.assertIn('flavor_clash', [x['code'] for x in bad['chapters'][0]['hygiene']['vitality']])
            self.assertIn('chapter_short', [x['code'] for x in bad['chapters'][0]['hints']])

            # Panel chapter should NOT trigger low_dialogue_share
            ok_panel = cli_json(book, 'check', 'C002', '--hygiene')
            self.assertNotIn('low_dialogue_share', [x['code'] for x in ok_panel['chapters'][0]['hygiene']['vitality']])

            # Seams + titles + stockpile stats + brief mode
            titled = cli_json(book, 'check', 'C001-C002', '--hygiene', '--seams', '--brief', '--title-ref', str(ref))
            self.assertEqual(titled['summary']['stockpile_chapters'], 1)
            self.assertIsNotNone(titled['summary']['stockpile_days'])
            self.assertEqual(len(titled['summary']['duplicate_titles']), 1)
            self.assertEqual(len(titled['summary']['similar_titles']), 1)
            self.assertIn('ending_ai_cliche', titled['seams'][0]['hints'])
            self.assertNotIn('rhythm', titled['chapters'][0]['hygiene'])
            self.assertEqual(ref.read_bytes(), before)

    def test_split_preface_extras_volume_reset_and_bad_bytes(self):
        """split keeps raw TXT untouched, splits preface/extras, handles volume reset & sparse bad UTF-8 bytes."""
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp)
            cli_json(book, 'init')
            raw = book / '生肉.txt'
            content = (
                '大江东去，这段卷首楔子交代了旧码头的来历，三十多字足以独立保存成楔子文件，方便后续核对。\n\n'
                '第一卷 起风\n第1章 进门\n柜台后坐着老头。\n第2章 算账\n算盘噼啪响。\n'
                '第二卷 过江\n第1章 登船\n江面起了白雾。\n\n番外 旧事\n多年以后渡口已改建为石桥。\n'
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
            (book / '正文/C001.md').write_text('# 第1章 进门\n\n柜台后坐着老头。\n', 'utf-8')
            (book / '正文/C002.md').write_text('# 第2章 算账\n\n算盘噼啪响。\n', 'utf-8')

            dry = cli_json(book, 'export', 'C001-C002', '--out', '导出/成稿.txt', '--dry-run')
            self.assertFalse(dry['exported'])
            exp = cli_json(book, 'export', 'C001-C002', '--out', '导出/成稿.txt')
            self.assertTrue(exp['exported'] and exp['verified'])
            txt = (book / '导出/成稿.txt').read_text('utf-8')
            self.assertIn('第一章 进门', txt)
            self.assertIn('第二章 算账', txt)

    def test_book_yaml_zero_zombie_keys(self):
        """Every key declared in assets/templates/book.yaml is actually consumed in scripts/_wb/."""
        tpl = (ROOT / 'assets/templates/book.yaml').read_text('utf-8')
        keys = [m.group(1) for m in re.finditer(r'(?m)^#?\s*([a-z_]+)\s*:', tpl)]
        self.assertEqual(len(keys), 10)
        code = '\n'.join(p.read_text('utf-8') for p in (ROOT / 'scripts/_wb').glob('*.py'))
        for key in keys:
            self.assertIn(f"'{key}'", code, f'zombie book.yaml key: {key}')


if __name__ == '__main__':
    unittest.main()
