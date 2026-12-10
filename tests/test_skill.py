#!/usr/bin/env python3
"""Skill architecture contract suite: topology, budgets, Code-ID loop, schema, examples, LF, stdlib."""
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
from _wb import rules as wb_rules  # noqa: E402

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
    def test_frontmatter_topology_and_anti_bloat_budgets(self):
        skill_text = (ROOT / 'SKILL.md').read_text(encoding='utf-8')
        top, meta, body = _parse_frontmatter(skill_text)
        self.assertEqual(top.get('name'), 'fanqie-workbench')
        self.assertEqual(top.get('license'), 'MIT')
        self.assertIn('不用于', top.get('description', ''))
        self.assertEqual(meta.get('version'), workbench.VERSION)
        self.assertLessEqual(len(skill_text.splitlines()), 45)
        self.assertLessEqual(len(skill_text), 1850)
        self.assertIsNone(re.search(r'</?[a-zA-Z_][a-zA-Z0-9_-]*\b[^>]*>', body))
        self.assertNotIn('—', skill_text)
        self.assertNotIn('–', skill_text)

        refs = ROOT / 'references'
        self.assertEqual([p.name for p in refs.iterdir() if p.is_dir()], ['examples'])
        self.assertEqual(
            {p.name for p in refs.glob('*.md')},
            {'craft.md', 'serial.md', 'edit.md'},
        )
        self.assertEqual(
            {p.name for p in (refs / 'examples').glob('*.md')},
            {'suspense-game.md', 'wild-comedy.md', 'epic-spark.md', 'history-intrigue.md'},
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

        # Tight unified v5.0 anti-bloat budgets on all 3 orthogonal manuals
        craft_txt = (refs / 'craft.md').read_text(encoding='utf-8')
        serial_txt = (refs / 'serial.md').read_text(encoding='utf-8')
        edit_txt = (refs / 'edit.md').read_text(encoding='utf-8')
        self.assertLessEqual(len(craft_txt), 1600, f'craft.md len={len(craft_txt)}')
        self.assertLessEqual(len(serial_txt), 3200, f'serial.md len={len(serial_txt)}')
        self.assertLessEqual(len(edit_txt), 1550, f'edit.md len={len(edit_txt)}')

        # Lifecycle handoff contract: chapter landing path, per-act outline step, one-round edit exit
        self.assertIn('正文/Cxxx.md', skill_text)
        self.assertIn('排下一幕幕纲', skill_text)
        self.assertIn('published_chapter', skill_text)
        self.assertIn('创作基因', craft_txt)
        self.assertIn('每章只修一轮', edit_txt)
        self.assertIn('本书基线优先', edit_txt)
        self.assertIn('拆书换血', serial_txt)

        self.assertIn('视角人物离场，镜头必须跟走', craft_txt)
        self.assertIn('精明对手永远维护自身利益', craft_txt)
        self.assertIn('跨章转述已演剧情一律一句带过', craft_txt)
        self.assertIn('拒绝单机独角戏', craft_txt)
        self.assertIn('手机屏轻盈分段', craft_txt)
        self.assertIn('分卷与平台节点解耦', serial_txt)
        self.assertIn('四类幕型交替波形', serial_txt)
        self.assertIn('落盘前必过三核对', serial_txt)
        self.assertIn('半卷压缩', serial_txt)
        self.assertIn('记忆/归档/', serial_txt)
        self.assertIn('情绪商品契约', serial_txt)
        self.assertIn('按机检诊断码定点手术', edit_txt)
        self.assertIn('references/serial.md', (ROOT / 'LICENSE.txt').read_text(encoding='utf-8'))

        openai_yaml = (ROOT / 'agents/openai.yaml').read_text(encoding='utf-8')
        self.assertIn('fanqie-workbench', openai_yaml)
        self.assertIn('short_description:', openai_yaml)

    def test_code_id_loop_and_rules_ssot(self):
        craft_txt = (ROOT / 'references/craft.md').read_text(encoding='utf-8')
        edit_txt = (ROOT / 'references/edit.md').read_text(encoding='utf-8')

        # Code-ID contract: EVERY diagnostic code emitted by rules.py MUST have a surgery entry in edit.md
        for code in wb_rules.ALL_DIAGNOSTIC_CODES:
            self.assertIn(f'`{code}`', edit_txt, f'Diagnostic code missing from edit.md: {code}')

        # Every modal particle documented in craft.md must match MODAL_COLLOQ_RE
        for particle in ('吧', '呢', '啊', '嘛', '呀', '哈', '呗', '咋'):
            self.assertIn(particle, craft_txt)
            self.assertIsNotNone(wb_rules.MODAL_COLLOQ_RE.search(particle), f'Missing modal particle: {particle}')

        # Every semi-classical term documented in craft.md must match SEMI_CLASSICAL_RE
        for term, sample in (
            ('亦', '此人亦是如此'),
            ('乃', '此乃定局'),
            ('遂', '遂令差役封门'),
            ('岂', '岂敢违抗'),
            ('皆', '众人皆知此事'),
            ('颇', '言辞颇为强硬'),
            ('甚', '城中甚为慌乱'),
            ('复又', '复又推门而入'),
            ('旋即', '旋即转身离去'),
            ('登时', '登时面色铁青'),
        ):
            self.assertIn(term, craft_txt)
            self.assertIsNotNone(wb_rules.SEMI_CLASSICAL_RE.search(sample), f'Missing semi-classical match: {term}')

        # Common modern colloquial words must NOT false-positive on SEMI_CLASSICAL_RE
        for modern in ('他甚至没吃早饭', '这事办得挺顺遂', '偷盗未遂被抓了', '乃至整条街都听见了', '大伙皆大欢喜', '这种事比比皆是'):
            self.assertEqual(wb_rules.SEMI_CLASSICAL_RE.findall(modern), [], f'Modern false positive: {modern}')

    def test_template_schema_and_gold_examples(self):
        # Zero-zombie-key contract on assets/templates/book.yaml
        book_yaml = (ROOT / 'assets/templates/book.yaml').read_text(encoding='utf-8')
        yaml_keys: set[str] = set()
        for raw in book_yaml.splitlines():
            s = raw.strip()
            if s.startswith('# '):
                m_opt = re.match(r'^#\s+([a-z_]+)\s*:', s)
                if m_opt:
                    yaml_keys.add(m_opt.group(1))
            elif ':' in s and not s.startswith('#'):
                yaml_keys.add(s.split(':', 1)[0].strip())
        self.assertEqual(yaml_keys, set(wb_rules.BOOK_CONFIG_KEYS), f'book.yaml keys mismatch: {yaml_keys}')

        tpl = ROOT / 'assets/templates'
        out_tpl = (tpl / 'outline.md').read_text('utf-8')
        bible_tpl = (tpl / 'bible.md').read_text('utf-8')
        cast_tpl = (tpl / 'cast.md').read_text('utf-8')
        state_tpl = (tpl / 'state.md').read_text('utf-8')
        self.assertIn('### 第1幕', out_tpl)
        self.assertIn('本场召唤清单', out_tpl)
        self.assertIn('幕型与玩法标签', out_tpl)
        self.assertIn('## 锁定边界', bible_tpl)
        self.assertIn('## 世界刻度', bible_tpl)
        self.assertIn('唯一换算公式', bible_tpl)
        self.assertIn('## 原生样段', bible_tpl)
        self.assertIn('首卷贴身宿敌', cast_tpl)
        self.assertIn('## 本幕热态', state_tpl)
        self.assertIn('## 不可逆总账', state_tpl)
        self.assertIn('## 伏笔台账', state_tpl)

        # Gold examples must pass both zero-defect hygiene AND market vitality golden band
        for p in sorted((ROOT / 'references/examples').glob('*.md')):
            txt = p.read_text(encoding='utf-8')
            det = workbench.check_chapter(txt)
            hyg = workbench.inspect_hygiene(txt)
            rh = hyg['rhythm']
            self.assertEqual((det['hard'], det['hints']), ([], []), f'{p.name}: {det}')
            self.assertEqual(hyg['issues'], [], f'{p.name}: {hyg["issues"]}')
            self.assertGreaterEqual(det['han'], 2000, f'{p.name}: too short')
            self.assertEqual(hyg.get('vitality_hints', []), [], f'{p.name}: {hyg.get("vitality_hints")}')
            self.assertLessEqual(rh['avg_para_han'], 34.0, f'{p.name}: avg_para_han={rh["avg_para_han"]}')
            self.assertEqual(rh['gt100_para_pct'], 0.0, f'{p.name}: gt100_para_pct={rh["gt100_para_pct"]}')
            self.assertGreaterEqual(rh['dialogue_para_pct'], 28.0, f'{p.name}: dlg%={rh["dialogue_para_pct"]}')
            self.assertGreaterEqual(rh['struct_colloq_per_1k'], 45.0, f'{p.name}: 的了着={rh["struct_colloq_per_1k"]}')
            self.assertGreaterEqual(rh['modal_colloq_per_1k'], 2.5, f'{p.name}: 语气={rh["modal_colloq_per_1k"]}')
            self.assertLessEqual(rh['semi_classical_per_10k'], 8.0, f'{p.name}: 半文言={rh["semi_classical_per_10k"]}')

    def test_links_lf_and_zero_fossils(self):
        win_pat = re.compile(r'(?:references|scripts|assets|tests)\\')
        runtime_fossil_pat = re.compile(
            r'fanqie-novel-studio-pro|novel\.py|references/(?:workbench|setting|writer|architecture|craft|project)/'
            r'|references/anchors\.md|ref\s+(?:example|genre|tech|anchor)'
            r'|四齿轮|倒逼锁|跨局铆钉|变量生成矩阵|底盘零件'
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
