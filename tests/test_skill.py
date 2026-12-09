#!/usr/bin/env python3
"""v4.1 Skill contract suite: topology, SSOT, anchor/example hygiene, links, LF, zero fossils, and stdlib-only CLI."""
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
    def test_frontmatter_router_and_three_pillar_topology(self):
        skill_text = (ROOT / 'SKILL.md').read_text(encoding='utf-8')
        top, meta, body = _parse_frontmatter(skill_text)
        self.assertEqual(top.get('name'), 'fanqie-workbench')
        self.assertEqual(top.get('license'), 'MIT')
        self.assertIn('不用于', top.get('description', ''))
        self.assertEqual(meta.get('version'), workbench.VERSION)
        self.assertLessEqual(len(skill_text.splitlines()), 55)
        self.assertLessEqual(len(skill_text), 3000)
        self.assertIsNone(re.search(r'</?[a-zA-Z_][a-zA-Z0-9_-]*\b[^>]*>', body))
        self.assertNotIn('—', skill_text)
        self.assertNotIn('–', skill_text)
        self.assertIn('意图路由协议', body)
        self.assertIn('四条全局硬底线', body)
        self.assertIn('拆书提炼与跨题材换血', body)
        self.assertIn('init --stage serial', body)
        self.assertIn('记忆/归档/', (ROOT / 'references/architecture/memory.md').read_text(encoding='utf-8'))

        refs = ROOT / 'references'
        self.assertEqual({p.name for p in refs.iterdir() if p.is_dir()}, {'architecture', 'craft', 'project'})
        self.assertEqual({p.name for p in (refs / 'architecture').glob('*.md')}, {'blueprint.md', 'memory.md'})
        self.assertEqual(
            {p.name for p in (refs / 'craft').glob('*.md')},
            {'voice.md', 'anchors.md', 'scenes.md', 'genres.md', 'techniques.md', 'clinic.md'},
        )
        self.assertEqual({p.name for p in (refs / 'project').glob('*.md')}, {'playbook.md', 'platform.md'})
        self.assertGreaterEqual(len([p for p in (refs / 'craft/examples').glob('*.md') if p.name != 'guide.md']), 9)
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

        voice_txt = (refs / 'craft/voice.md').read_text(encoding='utf-8')
        self.assertLessEqual(len(voice_txt), 2000)
        self.assertIn('视角人物离场，镜头必须跟走', voice_txt)
        self.assertIn('反派自利铁律', voice_txt)
        self.assertIn('跨章转述已演剧情一律一句带过', voice_txt)

        anchors_txt = (refs / 'craft/anchors.md').read_text(encoding='utf-8')
        self.assertLessEqual(len(anchors_txt), 1500)
        for c in workbench.FIRST_ORDER_CLICHES + workbench.SECOND_ORDER_CLICHES:
            self.assertNotIn(c, anchors_txt, f'anchors.md: {c}')
        for n in workbench.AI_COLLAPSED_NAMES:
            self.assertNotIn(n, anchors_txt, f'anchors.md: {n}')
        self.assertIsNone(workbench.SYMMETRIC_CLICHE_RE.search(anchors_txt), 'anchors.md: symmetric cliche')
        self.assertIn('references/project/platform.md', (ROOT / 'LICENSE.txt').read_text(encoding='utf-8'))
        major_minor = '.'.join(workbench.VERSION.split('.')[:2])
        self.assertIn(f'v{major_minor}', (ROOT / 'agents/openai.yaml').read_text(encoding='utf-8'))

    def test_genres_example_sync_and_template_contracts(self):
        genres = (ROOT / 'references/craft/genres.md').read_text(encoding='utf-8')
        self.assertEqual(len([l for l in genres.splitlines() if l.startswith('| ') and ' · ' in l]), 35)

        tech_tags = re.findall(r'\*\*([^*]+)\*\*\s*`\[见范例\]`', (ROOT / 'references/craft/techniques.md').read_text('utf-8'))
        guide_sec = (ROOT / 'references/craft/examples/guide.md').read_text('utf-8').split('## 四、', 1)[1]
        guide_tags = [m for m in re.findall(r'^\|\s*([^|\n]+?)\s*\|\s*[a-z-]+\s*\|', guide_sec, re.M) if not m.startswith('-')]
        self.assertEqual((set(tech_tags), len(tech_tags)), (set(guide_tags), len(guide_tags)))

        tpl = ROOT / 'assets/templates'
        outline_txt = (tpl / 'outline.md').read_text('utf-8')
        bible_txt = (tpl / 'bible.md').read_text('utf-8')
        state_txt = (tpl / 'state.md').read_text('utf-8')
        self.assertIn('### 第1幕', outline_txt)
        self.assertIn('本场召唤清单', outline_txt)
        self.assertIn('唯一换算公式', bible_txt)
        self.assertIn('本书原生品味样段', bible_txt)
        self.assertIn('本幕热态基线', state_txt)

    def test_builtin_examples_hygiene(self):
        for p in sorted((ROOT / 'references/craft/examples').glob('*.md')):
            if p.name == 'guide.md':
                continue
            text = p.read_text(encoding='utf-8')
            self.assertIsNone(workbench.RESIDUE.search(text), p.name)
            for c in workbench.FIRST_ORDER_CLICHES + workbench.SECOND_ORDER_CLICHES:
                self.assertNotIn(c, text, f'{p.name}: {c}')
            for n in workbench.AI_COLLAPSED_NAMES:
                self.assertNotIn(n, text, f'{p.name}: {n}')
            body_no_headings = '\n'.join(ln for ln in text.splitlines() if not ln.lstrip().startswith('#'))
            self.assertIsNone(workbench.SYMMETRIC_CLICHE_RE.search(body_no_headings), f'{p.name}: symmetric cliche')
            self.assertIsNone(workbench.FOURTH_WALL_RE.search(body_no_headings), f'{p.name}: fourth wall')
            parts = re.split(r'(?=^## 第)', text, flags=re.M)
            for idx, ch in enumerate([x for x in parts if x.startswith('## 第')] or [text], 1):
                det = workbench.check_chapter(ch)
                self.assertEqual((det['hard'], det['hints']), ([], []), f'{p.name} ch{idx}: {det}')

    def test_links_lf_and_zero_fossils(self):
        win_pat = re.compile(r'(?:references|scripts|assets|tests)\\')
        fossil_pat = re.compile(
            r'fanqie-novel-studio-pro|novel\.py|references/workbench/|references/setting/|references/writer/'
            r'|(?<![a-z-])craft\.md|(?<![a-z-])plan\.md|(?<![a-z-])core\.md|workflow\.md|lore-and-state\.md|methodology\.md|scene-craft\.md'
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
        for cmd in ('init', 'pack', 'ref', 'stats', 'check', 'export', 'split'):
            self.assertIn(cmd, res.stdout)


if __name__ == '__main__':
    unittest.main()
