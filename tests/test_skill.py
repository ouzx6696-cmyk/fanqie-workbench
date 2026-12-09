#!/usr/bin/env python3
"""v4.2 Skill contract suite: minimalist 4-doc topology, anti-bloat caps, anchor hygiene, links, LF, zero fossils, stdlib CLI."""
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
IGNORED_DIRS = {'.git', '__pycache__'}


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
    def test_frontmatter_and_minimalist_4doc_topology(self):
        skill_text = (ROOT / 'SKILL.md').read_text(encoding='utf-8')
        top, meta, body = _parse_frontmatter(skill_text)
        self.assertEqual(top.get('name'), 'fanqie-workbench')
        self.assertEqual(top.get('license'), 'MIT')
        self.assertIn('不用于', top.get('description', ''))
        self.assertEqual(meta.get('version'), workbench.VERSION)
        self.assertLessEqual(len(skill_text.splitlines()), 42)
        self.assertLessEqual(len(skill_text), 1800)
        self.assertIsNone(re.search(r'</?[a-zA-Z_][a-zA-Z0-9_-]*\b[^>]*>', body))
        self.assertNotIn('—', skill_text)
        self.assertNotIn('–', skill_text)

        refs = ROOT / 'references'
        self.assertEqual([p.name for p in refs.iterdir() if p.is_dir()], [])
        self.assertEqual(
            {p.name for p in refs.glob('*.md')},
            {'craft.md', 'anchors.md', 'serial.md', 'edit.md'},
        )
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

        # Anti-bloat caps on all 4 runtime docs
        craft_txt = (refs / 'craft.md').read_text(encoding='utf-8')
        anchors_txt = (refs / 'anchors.md').read_text(encoding='utf-8')
        serial_txt = (refs / 'serial.md').read_text(encoding='utf-8')
        edit_txt = (refs / 'edit.md').read_text(encoding='utf-8')
        self.assertLessEqual(len(craft_txt), 1950)
        self.assertLessEqual(len(anchors_txt), 1700)
        self.assertLessEqual(len(serial_txt), 2800)
        self.assertLessEqual(len(edit_txt), 1800)

        self.assertIn('视角人物离场，镜头必须跟走', craft_txt)
        self.assertIn('精明对手永远维护自身利益', craft_txt)
        self.assertIn('跨章转述已演剧情一律一句带过', craft_txt)
        self.assertIn('记忆/归档/', serial_txt)
        self.assertIn('references/serial.md', (ROOT / 'LICENSE.txt').read_text(encoding='utf-8'))

        major_minor = '.'.join(workbench.VERSION.split('.')[:2])
        self.assertIn(f'v{major_minor}', (ROOT / 'agents/openai.yaml').read_text(encoding='utf-8'))

    def test_anchors_hygiene_and_template_contracts(self):
        anchors_txt = (ROOT / 'references/anchors.md').read_text(encoding='utf-8')
        self.assertIsNone(workbench.RESIDUE.search(anchors_txt))
        for c in workbench.FIRST_ORDER_CLICHES + workbench.SECOND_ORDER_CLICHES:
            self.assertNotIn(c, anchors_txt, f'anchors.md: {c}')
        for n in workbench.AI_COLLAPSED_NAMES:
            self.assertNotIn(n, anchors_txt, f'anchors.md: {n}')
        self.assertIsNone(workbench.SYMMETRIC_CLICHE_RE.search(anchors_txt))
        self.assertEqual(len(re.findall(r'^## ', anchors_txt, re.M)), 4)

        tpl = ROOT / 'assets/templates'
        self.assertIn('### 第1幕', (tpl / 'outline.md').read_text('utf-8'))
        self.assertIn('本场召唤清单', (tpl / 'outline.md').read_text('utf-8'))
        self.assertIn('唯一换算公式', (tpl / 'bible.md').read_text('utf-8'))
        self.assertIn('本书原生品味样段', (tpl / 'bible.md').read_text('utf-8'))
        self.assertIn('本幕热态基线', (tpl / 'state.md').read_text('utf-8'))

    def test_links_lf_and_zero_fossils(self):
        win_pat = re.compile(r'(?:references|scripts|assets|tests)\\')
        # Ensure zero broken references to retired v3/v4.1 subdirectories or removed commands in runtime docs/code
        runtime_fossil_pat = re.compile(
            r'fanqie-novel-studio-pro|novel\.py|references/(?:workbench|setting|writer|architecture|craft|project)/'
            r'|ref\s+(?:example|genre|tech|anchor)'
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
            if 'tests' not in p.parts and p.name != 'DESIGN.md' and p.suffix.lower() in {'.md', '.py', '.yaml', '.yml', '.txt'}:
                m_f = runtime_fossil_pat.search(p.read_text('utf-8'))
                self.assertIsNone(m_f, f'Fossil "{m_f.group(0) if m_f else ""}" in {rel}')

    def test_scripts_stdlib_only_and_cli_contract(self):
        local_mods = {'_wb'}
        for py in sorted((ROOT / 'scripts').rglob('*.py')):
            tree = ast.parse(py.read_text('utf-8'), filename=str(py))
            imported: set[str] = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        imported.add(alias.name.split('.')[0])
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    imported.add(node.module.split('.')[0])
            third_party = sorted(m for m in imported if m not in sys.stdlib_module_names and m not in local_mods)
            self.assertEqual(third_party, [], f'Non-stdlib import in {py.name}: {third_party}')

        script_path = ROOT / 'scripts/workbench.py'
        res = subprocess.run([sys.executable, '-B', str(script_path), '--help'], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn(f'v{workbench.VERSION}', res.stdout)
        self.assertIn('退出码约定', res.stdout)
        for cmd in ('init', 'pack', 'stats', 'check', 'export', 'split'):
            self.assertIn(cmd, res.stdout)


if __name__ == '__main__':
    unittest.main()
