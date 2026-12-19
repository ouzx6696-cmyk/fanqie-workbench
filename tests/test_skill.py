#!/usr/bin/env python3
"""Skill architecture contract suite: 6-core topology, tightened budgets, 16-code loop, schema, examples, LF, stdlib."""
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
IGNORED_DIRS = {'.git', '__pycache__', '.pytest_cache', 'docs', '导出', '.workbuddy', 'distill_lab'}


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
    def test_frontmatter_topology_and_budgets(self):
        skill_text = (ROOT / 'SKILL.md').read_text(encoding='utf-8')
        top, meta, body = _parse_frontmatter(skill_text)
        self.assertEqual(top.get('name'), 'fanqie-workbench')
        self.assertEqual(top.get('license'), 'MIT')
        self.assertIn('不用于', top.get('description', ''))
        self.assertEqual(meta.get('version'), workbench.VERSION)
        self.assertLessEqual(len(skill_text.splitlines()), 65)
        self.assertLessEqual(len(skill_text), 2800, f'SKILL.md len={len(skill_text)}')
        self.assertIsNone(re.search(r'</?[a-zA-Z_][a-zA-Z0-9_-]*\b[^>]*>', body))
        self.assertNotIn('—', skill_text)
        self.assertNotIn('–', skill_text)

        refs = ROOT / 'references'
        self.assertEqual([p.name for p in refs.iterdir() if p.is_dir()], ['examples'])
        self.assertEqual(
            {p.name for p in refs.glob('*.md')},
            {'base.md', 'opening.md', 'plan.md', 'edit.md', 'production.md', 'dispatch.md'},
        )
        self.assertEqual(
            {p.name for p in (refs / 'examples').glob('*.md')},
            {'suspense-game.md', 'wild-comedy.md', 'epic-spark.md', 'history-intrigue.md', 'cool-mystery.md'},
        )
        self.assertEqual(
            {p.name for p in (ROOT / 'assets/templates').iterdir() if p.is_file()},
            {'book.yaml', 'flavor.md', 'outline.md', 'bible.md', 'cast.md', 'state.md'},
        )

        direct_links = {
            (ROOT / target.split('#', 1)[0]).resolve().relative_to(ROOT).as_posix()
            for _, target in LINK_RE.findall(skill_text)
            if not target.startswith(('http://', 'https://', 'mailto:', '#'))
        }
        for md in sorted(refs.rglob('*.md')):
            self.assertIn(md.relative_to(ROOT).as_posix(), direct_links)

        # V7.0 6-module anti-bloat character budgets
        budgets = {
            'base.md': 3400,
            'opening.md': 4600,
            'plan.md': 7200,
            'edit.md': 4600,
            'production.md': 4000,
            'dispatch.md': 2600,
        }
        texts: dict[str, str] = {}
        for name, limit in budgets.items():
            txt = (refs / name).read_text(encoding='utf-8')
            texts[name] = txt
            self.assertLessEqual(len(txt), limit, f'{name} len={len(txt)} > {limit}')

        # Key V7.0 behavioral, decoupling & safety anchors
        self.assertIn('裁决序', skill_text)
        self.assertIn('不让未选方向挤进写作', skill_text)
        self.assertIn('仅轨 1 卫生码', skill_text)
        self.assertIn('--hygiene', skill_text)
        self.assertIn('check Cxxx', skill_text)
        self.assertIn('published_chapter', skill_text)
        self.assertIn('设定/风味契约.md', skill_text)
        self.assertIn('--strict-flavor', skill_text)

        self.assertIn('先选出本章最贵的一场戏', texts['base.md'])
        self.assertIn('禁反转前抢跑推理复盘', texts['base.md'])
        self.assertIn('允配角粗粝留白', texts['base.md'])
        self.assertIn('载体呼吸与风味解耦', texts['base.md'])
        self.assertIn('极简红线与落稿 5 项人工快核', texts['base.md'])
        self.assertIn('清晰度与主轴在场', texts['base.md'])
        self.assertNotIn('吧/呢/啊/嘛/呀', texts['base.md'])
        self.assertIn('百章纵向复利与清熵法则', texts['plan.md'])
        self.assertIn('写透一幕与撑起一卷', texts['plan.md'])
        self.assertIn('六维风味契约锻造协议', texts['plan.md'])
        self.assertIn('adopt', texts['production.md'])
        self.assertIn('--delta', texts['production.md'])
        self.assertIn('风味契约.md', texts['production.md'])
        self.assertNotIn('老周', texts['base.md'])
        self.assertIn('老许', texts['base.md'])
        neg_re = re.compile(r'禁|严禁|忌|切忌|绝不|不得|不要|不可|不许|不准|防|避开|绕开|删|砍|杜绝|剥离|零容忍|拦截')
        base_sents = [s for s in re.split(r'[。；\n]', texts['base.md']) if len(s.strip()) > 6]
        neg_ratio = sum(1 for s in base_sents if neg_re.search(s)) / max(len(base_sents), 1)
        self.assertLess(neg_ratio, 0.16, f'base.md negative sentence ratio too high: {neg_ratio:.2%}')
        self.assertIn('先找一双本世界的眼睛', texts['opening.md'])
        self.assertIn('最晚一刻', texts['opening.md'])
        self.assertIn('直球脑洞段子开', texts['opening.md'])
        self.assertIn('场景技法速查表', texts['plan.md'])
        self.assertIn('开头救稿', texts['edit.md'])
        self.assertIn('每章只修一轮', texts['edit.md'])
        self.assertIn('禁抽同题材', texts['edit.md'])
        self.assertIn('微创四刀', texts['edit.md'])
        self.assertIn('--strict-single', texts['edit.md'])
        self.assertIn('授权边界铁律', texts['edit.md'])
        self.assertIn('整体反面案例警示', texts['edit.md'])
        self.assertIn('严禁模仿', texts['edit.md'])
        self.assertIn('候选不记账', texts['dispatch.md'])
        for no_ver_rel in ('references/plan.md', 'references/production.md', 'assets/templates/book.yaml'):
            no_ver_txt = (ROOT / no_ver_rel).read_text(encoding='utf-8')
            self.assertIsNone(re.search(r'\b[Vv][67](?:\.\d+)?\b|v6\.x', no_ver_txt), f'Version residue in {no_ver_rel}')
        self.assertIn('references/production.md', (ROOT / 'LICENSE.txt').read_text(encoding='utf-8'))

        openai_yaml = (ROOT / 'agents/openai.yaml').read_text(encoding='utf-8')
        self.assertIn('fanqie-workbench', openai_yaml)
        self.assertNotIn('fanqie-workbench-v6', openai_yaml)
        self.assertIn('short_description:', openai_yaml)

    def test_code_id_loop_and_rules_ssot(self):
        edit_txt = (ROOT / 'references/edit.md').read_text(encoding='utf-8')
        self.assertEqual(len(wb_rules.ALL_DIAGNOSTIC_CODES), 16)
        self.assertIn('flavor_clash', wb_rules.ALL_DIAGNOSTIC_CODES)
        self.assertNotIn('modal_flat', wb_rules.ALL_DIAGNOSTIC_CODES)
        for code in wb_rules.ALL_DIAGNOSTIC_CODES:
            self.assertIn(f'`{code}`', edit_txt, f'Diagnostic code missing from edit.md: {code}')
        self.assertEqual(set(wb_rules.CODE_SURGERY_MAP.keys()), set(wb_rules.ALL_DIAGNOSTIC_CODES))
        self.assertEqual(
            {str(v['path']) for v in wb_rules.DOC_REGISTRY.values()},
            {f'references/{p.name}' for p in (ROOT / 'references').glob('*.md')},
        )
        for k, meta_doc in wb_rules.DOC_REGISTRY.items():
            self.assertLessEqual(
                len((ROOT / str(meta_doc['path'])).read_text(encoding='utf-8')),
                int(meta_doc['budget']),
                f'DOC_REGISTRY budget exceeded for {k}',
            )
        self.assertEqual(
            {str(ex['path']) for ex in wb_rules.EXAMPLE_CATALOG},
            {f'references/examples/{p.name}' for p in (ROOT / 'references/examples').glob('*.md')},
        )

        for particle in ('吧', '呢', '啊', '嘛', '呀', '哈', '呗', '咋'):
            self.assertIsNotNone(wb_rules.MODAL_COLLOQ_RE.search(particle), f'Missing modal particle: {particle}')

        for modern in ('他甚至没吃早饭', '这事办得挺顺遂', '偷盗未遂被抓了', '乃至整条街都听见了', '大伙皆大欢喜', '这种事比比皆是'):
            self.assertEqual(wb_rules.SEMI_CLASSICAL_RE.findall(modern), [], f'Modern false positive: {modern}')

    def test_template_schema_and_gold_examples(self):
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
        flavor_tpl = (tpl / 'flavor.md').read_text('utf-8')
        bible_tpl = (tpl / 'bible.md').read_text('utf-8')
        cast_tpl = (tpl / 'cast.md').read_text('utf-8')
        state_tpl = (tpl / 'state.md').read_text('utf-8')
        self.assertIn('## 叙述目光与实物落点', flavor_tpl)
        self.assertIn('## 本世界活人温度抓手', flavor_tpl)
        self.assertIn('## 破味词禁区', flavor_tpl)
        self.assertIn('语境复核词', flavor_tpl)
        self.assertIn('## 冷启动质感锚点', flavor_tpl)
        self.assertIn('### 第1幕', out_tpl)
        self.assertIn('### C001', out_tpl)
        self.assertIn('本场召唤清单', out_tpl)
        self.assertIn('首章入场', out_tpl)
        self.assertIn('## 创作基因', bible_tpl)
        self.assertIn('核心母题与复利主轴', bible_tpl)
        self.assertIn('世界观画风边界与禁区', bible_tpl)
        self.assertIn('## 锁定边界', bible_tpl)
        self.assertIn('## 世界刻度', bible_tpl)
        self.assertIn('## 原生样段', bible_tpl)
        self.assertIn('## 核心人物', cast_tpl)
        self.assertIn('## 归档与退场人物', cast_tpl)
        self.assertIn('## 本幕热态', state_tpl)
        self.assertIn('## 不可逆总账', state_tpl)
        self.assertIn('## 伏笔台账', state_tpl)
        self.assertIn('情绪与期待交接', state_tpl)

        for p in sorted((ROOT / 'references/examples').glob('*.md')):
            txt = p.read_text(encoding='utf-8')
            det = workbench.check_chapter(txt)
            is_cool_std = p.name == 'cool-mystery.md'
            hyg = (
                workbench.inspect_hygiene(txt, carrier='standard', register='translated', rhythm_mode='steady')
                if is_cool_std
                else workbench.inspect_hygiene(txt)
            )
            rh = hyg['rhythm']
            self.assertEqual((det['hard'], det['hints']), ([], []), f'{p.name}: {det}')
            self.assertEqual(hyg['issues'], [], f'{p.name}: {hyg["issues"]}')
            self.assertGreaterEqual(det['han'], 2000, f'{p.name}: too short')
            self.assertEqual(hyg.get('vitality_hints', []), [], f'{p.name}: {hyg.get("vitality_hints")}')
            if is_cool_std:
                self.assertEqual(rh['carrier_tier'], 'standard')
                self.assertGreaterEqual(rh['avg_para_han'], 36.0, f'{p.name}: avg_para_han={rh["avg_para_han"]}')
                self.assertLessEqual(rh['avg_para_han'], 58.0, f'{p.name}: avg_para_han={rh["avg_para_han"]}')
                self.assertGreaterEqual(rh['reason_per_10k'], 25.0, f'{p.name}: reason={rh["reason_per_10k"]}')
            else:
                self.assertLessEqual(rh['avg_para_han'], 34.0, f'{p.name}: avg_para_han={rh["avg_para_han"]}')
                self.assertEqual(rh['gt100_para_pct'], 0.0, f'{p.name}: gt100_para_pct={rh["gt100_para_pct"]}')
                self.assertGreaterEqual(rh['dialogue_para_pct'], 28.0, f'{p.name}: dlg%={rh["dialogue_para_pct"]}')
            self.assertGreaterEqual(rh['struct_colloq_per_1k'], 45.0, f'{p.name}: 的了着={rh["struct_colloq_per_1k"]}')

    def test_human_corpus_low_false_positive_regression(self):
        # 1) Realistic human action chapter passes
        action_lead = [
            '铁门外头黑压压挤了半条街的人，手里拎着钢筋和水管，脚步声闷得发沉。',
            '陈锋咽了口唾沫，喉结蹭着衣领，把扳手换到了右手里。',
            '“退后两步。”他压着嗓子冲身后喊了一声，“门口留给我。”',
            '陈锋矮身滑过，鞋底在湿水泥地上擦出半道白印，瞬间贴进了对方中门。',
            '他反手一肘顶在壮汉肋下，力道彻底透了进去，震得虎口发麻。',
            '这不是街头斗殴，而是要命的硬仗。他不敢留半点余力。',
            '铁棍当啷滚进水沟，旁边两个混混瞬间扑了上来，左右夹击。',
            '陈锋借着墙根借力蹬起，一脚踹翻左侧那人，彻底封死了门洞。',
        ]
        action_body = [
            '领头那壮汉根本没搭话，抡起铁棍直奔面门砸了下来，雨点顺着钢棱甩开。',
            '巷子尽头有人喊了一声，杂乱的脚步声贴着湿漉漉的墙根往这边涌过来。',
            '“后面那道铁门锁死了没有？”陈锋回头瞥了一眼仓库，掌心全是铁锈味。',
            '“早拿粗铁链缠了两圈，撞不开！”老刘扛着木杠堵在台阶上喘粗气。',
            '雨水打在铁皮棚顶上噼啪作响，街口那盏昏黄路灯晃了两下，照出一地碎砖。',
            '“还有谁想进来的，尽管往上冲。”他抹掉眼角的雨水，呼吸沉稳。',
        ] * 4
        human_action = '# 第12章 堵门\n\n' + '\n\n'.join(action_lead + action_body) + '\n'
        h_act = workbench.inspect_hygiene(human_action, genre='都市')
        self.assertEqual(h_act['issues'], [], f'False positive on human action prose: {h_act["issues"]}')
        self.assertEqual(h_act['vitality_hints'], [], f'False vitality hint on action prose: {h_act["vitality_hints"]}')

        # 2) V6.x calibration: 4,000+ han chapter with 3 natural symmetric turns (< 1.0/1k) MUST NOT false-positive,
        # while a compact 1,500-han chapter with 3 symmetric cliches (>= 1.0/1k) MUST still be caught.
        filler = [
            '江风拍着岸边乱石，几个人围在草坡边争得面红耳赤，谁也不肯先让一步。',
            '“先把眼前这笔账算清楚，别扯那些没影的闲话。”老贺拧着眉把碗往旁边挪了两寸。',
        ] * 60
        long_ch = (
            '# 第1章 长章转折\n\n'
            '“我不是博士，而是还没答辩的博士生。”他答得很平淡。\n\n'
            + '\n\n'.join(filler[:60])
            + '\n\n“现在不是抄什么宋词，而是先找回家的路！”老贺声音发紧。\n\n'
            + '\n\n'.join(filler[60:])
            + '\n\n他高举青瓷瓶，不是扔向河中，而是用力朝脚下礁石砸了下去。\n'
        )
        h_long = workbench.inspect_hygiene(long_ch, genre='历史架空', rhythm_mode='steady')
        self.assertNotIn('symmetric_cliche', {x['code'] for x in h_long['issues']}, f'Long chapter false positive: {h_long["issues"]}')

        short_ch = (
            '# 第2章 短章空转\n\n'
            '他不是怕输，而是不愿低头。\n\n'
            '这门功法不是靠苦练，而是靠悟性。\n\n'
            '眼前不是终点，而是新的起点。\n\n'
            + '\n\n'.join(filler[:20])
            + '\n'
        )
        h_short = workbench.inspect_hygiene(short_ch, genre='都市高武')
        self.assertIn('symmetric_cliche', {x['code'] for x in h_short['issues']})

        # 3) Naive AI slop MUST still be caught
        ai_slop = (
            '# 第1章 觉醒\n\n'
            '空气仿佛在这一刻彻底凝固了。周围众人鸦雀无声，每个人的脸上都惨白如纸。\n\n'
            '他嘴角微微勾起一抹冰冷的弧度，一字一顿地说道，语气中带着不容置疑的威严。\n\n'
            '一股难以言喻的压迫感瞬间席卷四肢百骸，命运的齿轮仿佛在这一刻悄然转动，拉开了序幕。\n\n'
            '对手指节微微发白，细密的冷汗浸透了衣衫，久久回不过神来。\n'
        )
        h_ai = workbench.inspect_hygiene(ai_slop)
        ai_codes = {x['code'] for x in h_ai['issues']}
        self.assertIn('first_order_cliche', ai_codes)
        self.assertIn('ai_tone_density', ai_codes)

        # 4) Name & single-hit calibration: 老周 & 建国路 safe; 建国 & 喉结滚了滚/眼底翻涌 caught accurately
        h_safe_names = workbench.inspect_hygiene('# 第3章 老街\n\n老周把菜筐摆到建国路拐角，喊了一声张大爷。\n', genre='都市')
        self.assertNotIn('ai_collapsed_name', {x['code'] for x in h_safe_names['issues']})

        h_bad_name = workbench.inspect_hygiene('# 第4章 点名\n\n张建国站在柜台里头低头算账。\n', genre='都市')
        self.assertIn('ai_collapsed_name', {x['code'] for x in h_bad_name['issues']})

        h_v62 = workbench.inspect_hygiene(
            '# 第5章 单处\n\n他喉结滚了滚，眼底翻涌着压不住的躁意，转身推开了铁门。\n\n'
            + ('外头集市正热闹，摊贩吆喝声连成一片，老张提着菜篮子慢慢往巷口走。\n\n' * 60),
            genre='都市',
            strict_single=True,
        )
        self.assertEqual(h_v62['issues'], [])  # default Track-1 keeps low-density single hits safe (<1.5/1k)
        ss_matches = {x['match'] for x in h_v62['strict_single_hits']}
        self.assertIn('喉结滚了滚', ss_matches)
        self.assertIn('眼底翻涌', ss_matches)

    def test_links_lf_and_zero_fossils(self):
        win_pat = re.compile(r'(?:references|scripts|assets|tests)\\')
        runtime_fossil_pat = re.compile(
            r'fanqie-novel-studio-pro|novel\.py|references/(?:workbench|setting|writer|architecture|craft|project)/'
            r'|references/(?:types|voice|pace|scene)\.md|references/anchors\.md|ref\s+(?:example|genre|tech|anchor)'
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
        # Verify strict acyclic DAG among scripts/_wb modules
        wb_dir = ROOT / 'scripts/_wb'
        mod_names = {p.stem for p in wb_dir.glob('*.py') if p.stem != '__init__'}
        graph: dict[str, set[str]] = {m: set() for m in mod_names}
        for m in mod_names:
            t = ast.parse((wb_dir / f'{m}.py').read_text('utf-8'), filename=f'{m}.py')
            for node in ast.walk(t):
                if isinstance(node, ast.ImportFrom) and node.level >= 1 and node.module:
                    dep = node.module.split('.')[0]
                    if dep in mod_names:
                        graph[m].add(dep)
        visiting: set[str] = set()
        visited: set[str] = set()

        def _dfs(cur: str) -> None:
            self.assertNotIn(cur, visiting, f'Cycle detected in _wb DAG at {cur}')
            if cur in visited:
                return
            visiting.add(cur)
            for nxt in graph[cur]:
                _dfs(nxt)
            visiting.remove(cur)
            visited.add(cur)

        for mod in sorted(mod_names):
            _dfs(mod)

        res = subprocess.run([sys.executable, '-B', str(script_path), '--help'], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn(f'v{workbench.VERSION}', res.stdout)
        self.assertIn('退出码约定', res.stdout)
        for cmd in ('status', 'init', 'pack', 'stats', 'check', 'adopt', 'export', 'split'):
            self.assertIn(cmd, res.stdout)


if __name__ == '__main__':
    unittest.main()
