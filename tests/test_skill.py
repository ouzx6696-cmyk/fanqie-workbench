#!/usr/bin/env python3
"""Skill topology, Agentskills frontmatter, TOC anchors, example hygiene, anti-fossil, CLI contract, and LF checks."""
from __future__ import annotations

import ast
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import workbench  # noqa: E402

LINK_RE = re.compile(r'\[([^\]]+)\]\(([^)]+)\)')
LINE_ANCHOR_RE = re.compile(r'（L(\d+)[–\-]L(\d+)）')
IGNORED_DIRS = {'.git', '__pycache__'}

EXPECTED_TEMPLATES = {
    'book.yaml',
    'bible.md',
    'cast.md',
    'plan.md',
    'state.md',
}

EXPECTED_WRITER_CORE = {
    'core.md',
    'craft.md',
    'clinic.md',
    'genres.md',
    'techniques.md',
}

EXPECTED_WORKBENCH_DOCS = {
    'playbooks.md',
    'system.md',
    'platform.md',
}

FIRST_ORDER_CLICHES = (
    '指节发白', '瞳孔微缩', '喉结', '嘴角勾起', '唇角一勾', '空气凝固',
    '倒吸', '倒抽一口凉气', '炸了锅', '炸开了锅', '鸦雀无声', '惨白如纸', '呼吸微窒',
)

SECOND_ORDER_CLICHES = (
    '猛地', '猛然', '骤然', '瞬间', '彻底', '冷笑', '冷哼', '挑眉',
    '死死盯', '死死望', '死死钉', '死死瞪', '眼皮一跳', '刷地白', '刷地发白',
    '从牙缝里挤出', '恰在此时', '差点笑出声', '慢条斯理', '差点乐出声', '双腿一软', '双膝一软',
    '手抖得像筛糠', '筛糠',
    '唇角勾起', '嘴角弯起', '唇角弯起', '嘴角弯出', '嘴角扬起', '唇角扬起',
    '心头一震', '心头一颤', '心头一紧', '心头一跳', '心里咯噔', '咯噔一跳', '七上八下', '骨节咔咔',
)

AI_COLLAPSED_NAMES = (
    '陆沉', '林渊', '沈砚', '苏清雪', '顾霆琛', '老周', '老许', '建国', '德海', '阿彪',
)


def _split_frontmatter(text: str) -> tuple[str, str]:
    m = re.match(r'^---\n(.*?)\n---\n(.*)$', text, re.S)
    if not m:
        raise AssertionError('SKILL.md must start with YAML frontmatter delimited by ---')
    return m.group(1), m.group(2)


def _parse_simple_yaml_fm(fm_text: str) -> tuple[dict[str, str], dict[str, str]]:
    top: dict[str, str] = {}
    meta: dict[str, str] = {}
    in_metadata = False
    multiline_key: str | None = None
    multiline_parts: list[str] = []

    def _flush_multiline() -> None:
        nonlocal multiline_key, multiline_parts
        if multiline_key is not None:
            top[multiline_key] = ' '.join(multiline_parts).strip()
            multiline_key = None
            multiline_parts = []

    for raw in fm_text.splitlines():
        if multiline_key is not None:
            if raw.startswith('  '):
                multiline_parts.append(raw.strip())
                continue
            _flush_multiline()
        if not raw.strip() or raw.strip().startswith('#'):
            continue
        if raw.startswith('  ') and in_metadata and ':' in raw:
            k, v = raw.strip().split(':', 1)
            meta[k.strip()] = v.strip().strip('"').strip("'")
            continue
        in_metadata = False
        if ':' in raw:
            k, v = raw.split(':', 1)
            k = k.strip()
            v = v.strip()
            if k == 'metadata' and not v:
                in_metadata = True
            elif v in ('>', '>-', '|', '|-'):
                multiline_key = k
                multiline_parts = []
            else:
                top[k] = v.strip('"').strip("'")
    _flush_multiline()
    return top, meta


class WorkbenchSkillDocsTest(unittest.TestCase):
    def test_agentskills_frontmatter_schema(self):
        skill_text = (ROOT / 'SKILL.md').read_text(encoding='utf-8')
        fm_raw, _ = _split_frontmatter(skill_text)
        top, meta = _parse_simple_yaml_fm(fm_raw)

        name = top.get('name', '')
        self.assertEqual(name, ROOT.name)
        self.assertEqual(name, 'fanqie-workbench')
        self.assertLessEqual(len(name), 64)
        self.assertRegex(name, r'^[a-z0-9]+(-[a-z0-9]+)*$')

        desc = top.get('description', '')
        self.assertTrue(desc)
        self.assertLessEqual(len(desc), 1024)
        self.assertIn('不用于', desc, 'description must explicitly state negative scope')
        self.assertIn('即使未明言', desc, 'description should actively trigger on implicit writing requests')
        for first_person in ('我可以', '我能', '帮你'):
            self.assertNotIn(first_person, desc)

        self.assertEqual(top.get('license'), 'MIT')
        license_txt = (ROOT / 'LICENSE.txt').read_text(encoding='utf-8')
        self.assertIn('MIT License', license_txt)
        self.assertIn('references/workbench/platform.md', license_txt)

        compat = top.get('compatibility', '')
        self.assertTrue(compat)
        self.assertLessEqual(len(compat), 500)
        self.assertIn('scripts/workbench.py', compat)

        self.assertEqual(meta.get('version'), workbench.VERSION)
        self.assertTrue(meta.get('author'))

    def test_two_architecture_topology_and_progressive_disclosure(self):
        skill_text = (ROOT / 'SKILL.md').read_text(encoding='utf-8')
        lines = skill_text.splitlines()
        self.assertLessEqual(len(lines), 45, f'SKILL.md exceeded 45 lines: {len(lines)}')
        self.assertLessEqual(len(skill_text), 2600, f'SKILL.md exceeded 2600 chars: {len(skill_text)}')

        for phrase in (
            '双架构', '三级自由度', '架构一：作家内核', '架构二：长篇工作台', '轻任务快车道', '不必读其源码',
        ):
            self.assertIn(phrase, skill_text)

        direct_links: set[str] = set()
        for _, target in LINK_RE.findall(skill_text):
            if target.startswith(('http://', 'https://', 'mailto:', '#')):
                continue
            clean = target.split('#', 1)[0]
            resolved = (ROOT / clean).resolve()
            self.assertTrue(resolved.exists(), f'Broken link in SKILL.md: {target}')
            direct_links.add(resolved.relative_to(ROOT).as_posix())

        refs_root = ROOT / 'references'
        top_dirs = {p.name for p in refs_root.iterdir() if p.is_dir()}
        self.assertEqual(top_dirs, {'writer', 'workbench'}, f'Expected pure 2 architectures, got {top_dirs}')

        writer_top = {p.name for p in (refs_root / 'writer').glob('*.md')}
        self.assertEqual(writer_top, EXPECTED_WRITER_CORE)

        wb_docs = {p.name for p in (refs_root / 'workbench').glob('*.md')}
        self.assertEqual(wb_docs, EXPECTED_WORKBENCH_DOCS)

        examples = sorted(p.name for p in (refs_root / 'writer/examples').glob('*.md') if p.name != 'guide.md')
        self.assertGreaterEqual(len(examples), 9, f'Expected >=9 showcase examples, found {len(examples)}')

        for md in sorted(refs_root.rglob('*.md')):
            rel = md.relative_to(ROOT).as_posix()
            self.assertIn(rel, direct_links, f'Reference doc not directly linked from SKILL.md: {rel}')

        core_txt = (refs_root / 'writer/core.md').read_text(encoding='utf-8')
        self.assertLessEqual(len(core_txt), 2400, f'writer/core.md should stay ultra-lean (<=2400 chars), got {len(core_txt)}')
        self.assertIn('视角人物离场，镜头必须跟走', core_txt)

    def test_indexed_docs_line_anchors_and_ssot_templates(self):
        tpl_dir = ROOT / 'assets' / 'templates'
        self.assertEqual({p.name for p in tpl_dir.iterdir() if p.is_file()}, EXPECTED_TEMPLATES)

        # Every reference doc outside examples/ that exceeds 100 lines MUST have exact top line anchors
        indexed_docs = {
            'references/workbench/system.md',
            'references/workbench/playbooks.md',
            'references/writer/craft.md',
            'references/writer/techniques.md',
            'references/writer/genres.md',
        }
        for md in sorted((ROOT / 'references').rglob('*.md')):
            rel = md.relative_to(ROOT).as_posix()
            if rel.startswith('references/writer/examples/'):
                continue
            if len(md.read_text(encoding='utf-8').splitlines()) > 100:
                self.assertIn(rel, indexed_docs, f'Long reference doc (>100 lines) missing from indexed check: {rel}')

        for rel in sorted(indexed_docs):
            lines = (ROOT / rel).read_text(encoding='utf-8').splitlines()
            head = '\n'.join(lines[:8])
            anchors = [(int(a), int(b)) for a, b in LINE_ANCHOR_RE.findall(head)]
            self.assertGreaterEqual(len(anchors), 4, f'{rel} missing top line-range anchors')
            h2_lines = [i for i, ln in enumerate(lines, 1) if ln.startswith('## ')]
            self.assertEqual(
                [a for a, _ in anchors],
                h2_lines,
                f'{rel} top line anchors do not match actual ## heading lines',
            )
            self.assertEqual(anchors[-1][1], len(lines), f'{rel} final anchor end line should match file length')

        genres = (ROOT / 'references/writer/genres.md').read_text(encoding='utf-8')
        genre_rows = [
            line for line in genres.splitlines()
            if line.startswith('| ') and ' · ' in line and not line.startswith('| 题材')
        ]
        self.assertEqual(len(genre_rows), 35, f'Expected 35 genre rows, found {len(genre_rows)}')

        # SSOT template boundary checks
        plan_tpl = (tpl_dir / 'plan.md').read_text(encoding='utf-8')
        self.assertIn('单幕短篇结构', plan_tpl)
        self.assertNotIn('唯一换算公式', plan_tpl)
        bible_tpl = (tpl_dir / 'bible.md').read_text(encoding='utf-8')
        self.assertIn('唯一换算公式', bible_tpl)
        self.assertIn('本书声音品味锚点', bible_tpl)
        state_tpl = (tpl_dir / 'state.md').read_text(encoding='utf-8')
        self.assertIn('全书唯一章号索引', state_tpl)
        self.assertIn('## 四、阶段快照', state_tpl)

    def test_builtin_examples_pass_qa_zero_cliches_and_zero_name_collapse(self):
        ex_dir = ROOT / 'references/writer/examples'
        steady_set = {'steady-mystery.md', 'weird-rules.md'}
        slow_set = {'slow-burn.md', 'first-person.md'}

        for p in sorted(ex_dir.glob('*.md')):
            if p.name == 'guide.md':
                continue
            text = p.read_text(encoding='utf-8')
            self.assertIsNone(workbench.RESIDUE.search(text), f'Residue found in example {p.name}')

            for cliche in FIRST_ORDER_CLICHES:
                self.assertNotIn(cliche, text, f'1st-order cliche "{cliche}" found in {p.name}')
            for cliche in SECOND_ORDER_CLICHES:
                self.assertNotIn(cliche, text, f'2nd-order cliche "{cliche}" found in {p.name}')
            for bad_name in AI_COLLAPSED_NAMES:
                self.assertNotIn(bad_name, text, f'AI-collapsed name "{bad_name}" found in {p.name}')

            parts = re.split(r'(?=^## 第)', text, flags=re.M)
            chs = [x for x in parts if x.startswith('## 第')] or [text]
            rhythm = 'steady' if p.name in steady_set else ('slow' if p.name in slow_set else 'fast')
            for idx, ch in enumerate(chs, 1):
                det = workbench.inspect_detailed(ch, rhythm=rhythm)
                self.assertEqual(det['hard'], [], f'{p.name} ch{idx} hard issues: {det["hard"]}')
                self.assertEqual(det['hints'], [], f'{p.name} ch{idx} hints: {det["hints"]}')

    def test_cross_platform_markdown_hygiene_and_zero_legacy_fossils(self):
        win_slash_hits = []
        win_pat = re.compile(r'(?:references|scripts|assets|tests)\\')
        for md in sorted(ROOT.rglob('*.md')):
            if any(part in IGNORED_DIRS for part in md.parts):
                continue
            text = md.read_text(encoding='utf-8')
            rel = md.relative_to(ROOT).as_posix()
            if win_pat.search(text):
                win_slash_hits.append(rel)
            for label, target in LINK_RE.findall(text):
                if target.startswith(('http://', 'https://', 'mailto:', '#')):
                    continue
                clean = target.split('#', 1)[0]
                if not clean:
                    continue
                resolved = (md.parent / clean).resolve()
                self.assertTrue(resolved.exists(), f'Broken link: {rel} -> [{label}]({target})')
        self.assertEqual(win_slash_hits, [], f'Found Windows backslashes in paths: {win_slash_hits}')

        skill_text = (ROOT / 'SKILL.md').read_text(encoding='utf-8')
        _, body = _split_frontmatter(skill_text)
        self.assertIsNone(re.search(r'</?[a-zA-Z_][a-zA-Z0-9_-]*\b[^>]*>', body))
        self.assertNotIn('—', skill_text, 'SKILL.md should avoid em-dashes')
        self.assertNotIn('–', skill_text, 'SKILL.md should avoid en-dashes')

        openai_yaml = (ROOT / 'agents' / 'openai.yaml').read_text(encoding='utf-8')
        self.assertIn('./assets/icon.svg', openai_yaml)
        self.assertIn('$fanqie-workbench', openai_yaml)
        self.assertTrue((ROOT / 'assets' / 'icon.svg').is_file())

        # Zero legacy names or changelog scars outside tests/
        forbidden_tokens = (
            'fanqie-novel-studio-pro', 'novel.py', 'references/engineering/', 'craft-deep.md',
            'longform.md', 'story-bible.md', 'memory-state.md', 'story-plan.md',
            '核心升级亮点', '彻底重制', '跳出旧套路', '零一/二阶套词', '消除跨文件多跳瀑布',
        )
        for p in sorted(ROOT.rglob('*')):
            if not p.is_file() or any(part in IGNORED_DIRS | {'tests'} for part in p.parts):
                continue
            if p.suffix.lower() in {'.md', '.py', '.yaml', '.yml', '.txt'}:
                txt = p.read_text(encoding='utf-8')
                rel = p.relative_to(ROOT).as_posix()
                for tok in forbidden_tokens:
                    self.assertNotIn(tok, txt, f'Found legacy/fossil token "{tok}" in {rel}')

    def test_script_stdlib_only_and_cli_contract(self):
        script_path = ROOT / 'scripts' / 'workbench.py'
        tree = ast.parse(script_path.read_text(encoding='utf-8'), filename=str(script_path))
        imported: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imported.add(alias.name.split('.')[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split('.')[0])
        non_stdlib = sorted(m for m in imported if m not in sys.stdlib_module_names)
        self.assertEqual(non_stdlib, [], f'scripts/workbench.py must remain stdlib-only: {non_stdlib}')

        res = subprocess.run(
            [sys.executable, str(script_path), '--help'],
            capture_output=True,
            text=True,
            encoding='utf-8',
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn(f'v{workbench.VERSION}', res.stdout)
        self.assertIn('退出码约定', res.stdout)
        for cmd in ('stats', 'qa', 'trace', 'audit-refs', 'export', 'split'):
            self.assertIn(cmd, res.stdout)

    def test_lf_line_endings_and_zero_replacement_glyph(self):
        crlf_files = []
        bad_glyph = []
        exts = {'.md', '.py', '.yaml', '.yml', '.txt', '.svg'}
        for p in sorted(ROOT.rglob('*')):
            if not p.is_file() or any(part in IGNORED_DIRS for part in p.parts):
                continue
            if p.suffix.lower() in exts or p.name == '.gitignore':
                raw = p.read_bytes()
                if b'\r\n' in raw or raw.startswith(b'\xef\xbb\xbf'):
                    crlf_files.append(str(p.relative_to(ROOT)))
            if p.suffix.lower() == '.md' and '\ufffd' in p.read_text(encoding='utf-8'):
                bad_glyph.append(str(p.relative_to(ROOT)))
        self.assertEqual(crlf_files, [], f'Files with CRLF or UTF-8 BOM: {crlf_files}')
        self.assertEqual(bad_glyph, [], f'Markdown docs contain literal U+FFFD replacement glyph: {bad_glyph}')

    def test_readme_onboarding_and_two_architecture_alignment(self):
        readme = (ROOT / 'README.md').read_text(encoding='utf-8')
        self.assertIn('## 双架构与三级自由度总览', readme)
        self.assertIn('## 核心特性', readme)
        self.assertIn('## 挂载与使用方式', readme)
        self.assertIn('workbench.py', readme)
        self.assertIn('split', readme)


if __name__ == '__main__':
    unittest.main()
