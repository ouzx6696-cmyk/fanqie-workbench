#!/usr/bin/env python3
"""Lean v2.0 verification suite: three-pillar topology, anchors, example hygiene, links, LF, and CLI contract."""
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

FIRST_ORDER_CLICHES = (
    '指节发白', '瞳孔微缩', '喉结', '嘴角勾起', '唇角一勾', '空气凝固',
    '倒吸', '倒抽一口凉气', '炸了锅', '炸开了锅', '鸦雀无声', '惨白如纸', '呼吸微窒',
)
SECOND_ORDER_CLICHES = (
    '猛地', '猛然', '骤然', '瞬间', '彻底', '冷笑', '冷哼', '挑眉',
    '死死盯', '死死望', '死死钉', '死死瞪', '眼皮一跳', '刷地白', '刷地发白',
    '从牙缝里挤出', '恰在此时', '差点笑出声', '慢条斯理', '差点乐出声', '双腿一软', '双膝一软',
    '手抖得像筛糠', '筛糠', '唇角勾起', '嘴角弯起', '唇角弯起', '嘴角弯出', '嘴角扬起', '唇角扬起',
    '心头一震', '心头一颤', '心头一紧', '心头一跳', '心里咯噔', '咯噔一跳', '七上八下', '骨节咔咔',
)
AI_COLLAPSED_NAMES = ('陆沉', '林渊', '沈砚', '苏清雪', '顾霆琛', '老周', '老许', '建国', '德海', '阿彪')


def _parse_frontmatter(text: str) -> tuple[dict[str, str], dict[str, str], str]:
    m = re.match(r'^---\n(.*?)\n---\n(.*)$', text, re.S)
    if not m:
        raise AssertionError('SKILL.md must start with YAML frontmatter delimited by ---')
    top: dict[str, str] = {}
    meta: dict[str, str] = {}
    in_meta, multi_k, multi_v = False, None, []
    for raw in m.group(1).splitlines():
        if multi_k is not None:
            if raw.startswith('  '):
                multi_v.append(raw.strip())
                continue
            top[multi_k] = ' '.join(multi_v).strip()
            multi_k, multi_v = None, []
        if not raw.strip() or raw.strip().startswith('#'):
            continue
        if raw.startswith('  ') and in_meta and ':' in raw:
            k, v = raw.strip().split(':', 1)
            meta[k.strip()] = v.strip().strip('"').strip("'")
            continue
        in_meta = False
        if ':' in raw:
            k, v = (x.strip() for x in raw.split(':', 1))
            if k == 'metadata' and not v:
                in_meta = True
            elif v in ('>', '>-', '|', '|-'):
                multi_k, multi_v = k, []
            else:
                top[k] = v.strip('"').strip("'")
    if multi_k is not None:
        top[multi_k] = ' '.join(multi_v).strip()
    return top, meta, m.group(2)


class SkillContractTest(unittest.TestCase):
    def test_frontmatter_and_three_pillar_topology(self):
        skill_text = (ROOT / 'SKILL.md').read_text(encoding='utf-8')
        top, meta, body = _parse_frontmatter(skill_text)
        self.assertEqual(top.get('name'), 'fanqie-workbench')
        self.assertEqual(top.get('license'), 'MIT')
        self.assertIn('不用于', top.get('description', ''))
        self.assertEqual(meta.get('version'), workbench.VERSION)
        self.assertLessEqual(len(skill_text.splitlines()), 50)
        self.assertLessEqual(len(skill_text), 2800)
        self.assertIsNone(re.search(r'</?[a-zA-Z_][a-zA-Z0-9_-]*\b[^>]*>', body))
        self.assertNotIn('—', skill_text)
        self.assertNotIn('–', skill_text)

        refs = ROOT / 'references'
        self.assertEqual({p.name for p in refs.iterdir() if p.is_dir()}, {'setting', 'writer', 'project'})
        self.assertEqual({p.name for p in (refs / 'setting').glob('*.md')}, {'methodology.md', 'lore-and-state.md'})
        self.assertEqual(
            {p.name for p in (refs / 'writer').glob('*.md')},
            {'core.md', 'scene-craft.md', 'genres.md', 'techniques.md', 'clinic.md'},
        )
        self.assertEqual({p.name for p in (refs / 'project').glob('*.md')}, {'workflow.md', 'platform.md'})
        self.assertGreaterEqual(len([p for p in (refs / 'writer/examples').glob('*.md') if p.name != 'guide.md']), 9)
        self.assertEqual(
            {p.name for p in (ROOT / 'assets/templates').iterdir() if p.is_file()},
            {'book.yaml', 'outline.md', 'bible.md', 'cast.md', 'state.md'},
        )

        direct_links = {
            (ROOT / target.split('#', 1)[0]).resolve().relative_to(ROOT).as_posix()
            for _, target in LINK_RE.findall(skill_text)
            if not target.startswith(('http://', 'https://', 'mailto:', '#'))
        }
        for md in sorted(refs.rglob('*.md')):
            self.assertIn(md.relative_to(ROOT).as_posix(), direct_links)

        core_txt = (refs / 'writer/core.md').read_text(encoding='utf-8')
        self.assertLessEqual(len(core_txt), 2700)
        self.assertIn('视角人物离场，镜头必须跟走', core_txt)
        self.assertIn('references/project/platform.md', (ROOT / 'LICENSE.txt').read_text(encoding='utf-8'))

    def test_indexed_docs_genres_and_example_sync(self):
        indexed = (
            'references/setting/methodology.md',
            'references/setting/lore-and-state.md',
            'references/writer/scene-craft.md',
            'references/writer/genres.md',
            'references/writer/techniques.md',
            'references/project/workflow.md',
        )
        for md in sorted((ROOT / 'references').rglob('*.md')):
            rel = md.relative_to(ROOT).as_posix()
            if rel.startswith('references/writer/examples/'):
                continue
            if len(md.read_text(encoding='utf-8').splitlines()) > 80:
                self.assertIn(rel, indexed, f'Long doc (>80L) missing line-index check: {rel}')

        for rel in indexed:
            lines = (ROOT / rel).read_text(encoding='utf-8').splitlines()
            anchors = [(int(a), int(b)) for a, b in LINE_ANCHOR_RE.findall('\n'.join(lines[:8]))]
            h2_lines = [i for i, ln in enumerate(lines, 1) if ln.startswith('## ')]
            self.assertEqual([a for a, _ in anchors], h2_lines, f'{rel} anchor start lines mismatch ## lines')
            for idx in range(len(anchors) - 1):
                self.assertEqual(anchors[idx][1] + 1, anchors[idx + 1][0], f'{rel} non-contiguous anchor #{idx + 1}')
            self.assertEqual(anchors[-1][1], len(lines), f'{rel} final anchor end line mismatch EOF')

        genres = (ROOT / 'references/writer/genres.md').read_text(encoding='utf-8')
        self.assertEqual(len([l for l in genres.splitlines() if l.startswith('| ') and ' · ' in l]), 35)

        tech_tags = re.findall(r'\*\*([^*]+)\*\*\s*`\[见范例\]`', (ROOT / 'references/writer/techniques.md').read_text('utf-8'))
        guide_sec5 = (ROOT / 'references/writer/examples/guide.md').read_text('utf-8').split('## 五、', 1)[1]
        guide_tags = [m for m in re.findall(r'^\|\s*([^|\n]+?)\s*\|\s*[a-z-]+\s*\|', guide_sec5, re.M) if not m.startswith('-')]
        self.assertEqual((set(tech_tags), len(tech_tags)), (set(guide_tags), len(guide_tags)))

        tpl = ROOT / 'assets/templates'
        self.assertIn('本场召唤清单', (tpl / 'outline.md').read_text('utf-8'))
        self.assertIn('唯一换算公式', (tpl / 'bible.md').read_text('utf-8'))
        self.assertIn('原生品味样段', (tpl / 'bible.md').read_text('utf-8'))
        self.assertIn('幕末', (tpl / 'state.md').read_text('utf-8'))

    def test_builtin_examples_hygiene(self):
        for p in sorted((ROOT / 'references/writer/examples').glob('*.md')):
            if p.name == 'guide.md':
                continue
            text = p.read_text(encoding='utf-8')
            self.assertIsNone(workbench.RESIDUE.search(text), p.name)
            for c in FIRST_ORDER_CLICHES + SECOND_ORDER_CLICHES:
                self.assertNotIn(c, text, f'{p.name}: {c}')
            for n in AI_COLLAPSED_NAMES:
                self.assertNotIn(n, text, f'{p.name}: {n}')
            parts = re.split(r'(?=^## 第)', text, flags=re.M)
            for idx, ch in enumerate([x for x in parts if x.startswith('## 第')] or [text], 1):
                det = workbench.check_chapter(ch)
                self.assertEqual((det['hard'], det['hints']), ([], []), f'{p.name} ch{idx}: {det}')

    def test_markdown_links_lf_and_zero_fossils(self):
        win_pat = re.compile(r'(?:references|scripts|assets|tests)\\')
        fossil_pat = re.compile(
            r'fanqie-novel-studio-pro|novel\.py|references/workbench/|(?<![a-z-])craft\.md|(?<![a-z-])plan\.md|audit-refs'
        )
        for p in sorted(ROOT.rglob('*')):
            if not p.is_file() or any(part in IGNORED_DIRS for part in p.parts):
                continue
            rel = p.relative_to(ROOT).as_posix()
            if p.suffix.lower() in {'.md', '.py', '.yaml', '.yml', '.txt', '.svg'} or p.name == '.gitignore':
                raw = p.read_bytes()
                self.assertFalse(b'\r\n' in raw or raw.startswith(b'\xef\xbb\xbf'), f'CRLF or BOM in {rel}')
            if p.suffix.lower() == '.md':
                txt = p.read_text('utf-8')
                self.assertNotIn('\ufffd', txt, rel)
                self.assertIsNone(win_pat.search(txt), rel)
                for _, target in LINK_RE.findall(txt):
                    if target.startswith(('http://', 'https://', 'mailto:', '#')):
                        continue
                    clean = target.split('#', 1)[0]
                    if clean:
                        self.assertTrue((p.parent / clean).resolve().exists(), f'Broken link in {rel}: {target}')
            if 'tests' not in p.parts and p.suffix.lower() in {'.md', '.py', '.yaml', '.yml', '.txt'}:
                m_f = fossil_pat.search(p.read_text('utf-8'))
                self.assertIsNone(m_f, f'Fossil "{m_f.group(0) if m_f else ""}" in {rel}')

    def test_script_stdlib_only_and_cli_contract(self):
        script_path = ROOT / 'scripts/workbench.py'
        tree = ast.parse(script_path.read_text('utf-8'), filename=str(script_path))
        imported = {
            (alias.name.split('.')[0] if isinstance(node, ast.Import) else (node.module or '').split('.')[0])
            for node in ast.walk(tree)
            if isinstance(node, (ast.Import, ast.ImportFrom))
            for alias in (node.names if isinstance(node, ast.Import) else [type('X', (), {'name': node.module or ''})()])
            if alias.name
        }
        self.assertEqual(sorted(m for m in imported if m not in sys.stdlib_module_names), [])

        res = subprocess.run([sys.executable, str(script_path), '--help'], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn(f'v{workbench.VERSION}', res.stdout)
        self.assertIn('退出码约定', res.stdout)
        for cmd in ('stats', 'check', 'export', 'split'):
            self.assertIn(cmd, res.stdout)


if __name__ == '__main__':
    unittest.main()
