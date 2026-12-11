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
        self.assertLessEqual(len(skill_text.splitlines()), 65)
        self.assertLessEqual(len(skill_text), 3200, f'SKILL.md len={len(skill_text)}')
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

        # Unified v5.5 comfortable breathing budgets on all 3 orthogonal manuals (no telegraphic compression, no bloat)
        craft_txt = (refs / 'craft.md').read_text(encoding='utf-8')
        serial_txt = (refs / 'serial.md').read_text(encoding='utf-8')
        edit_txt = (refs / 'edit.md').read_text(encoding='utf-8')
        self.assertLessEqual(len(craft_txt), 2800, f'craft.md len={len(craft_txt)}')
        self.assertLessEqual(len(serial_txt), 5000, f'serial.md len={len(serial_txt)}')
        self.assertLessEqual(len(edit_txt), 2600, f'edit.md len={len(edit_txt)}')

        # Lifecycle & v5.1 contract anchors
        self.assertIn('正文/Cxxx.md', skill_text)
        self.assertIn('排下一幕幕纲', skill_text)
        self.assertIn('published_chapter', skill_text)
        self.assertIn('跨态回跳', skill_text)
        self.assertIn('仅轨 1 卫生码', skill_text)
        self.assertIn('先分流再规划', skill_text)
        self.assertIn('多阶段请求拆串行步骤', skill_text)
        self.assertIn('实读 `草稿/pack_Cxxx.md`', skill_text)
        self.assertIn('创作基因', craft_txt)
        self.assertIn('爽点四步', craft_txt)
        self.assertIn('章节标题三范式', craft_txt)
        self.assertIn('每章只修一轮', edit_txt)
        self.assertIn('本书基线优先', edit_txt)
        self.assertIn('数据复盘回路', edit_txt)
        self.assertIn('拆书换血', serial_txt)
        self.assertIn('工具锚点契约', serial_txt)
        self.assertIn('半连载签约', serial_txt)
        self.assertIn('女频专项', serial_txt)
        self.assertIn('爽感盈亏底线', craft_txt)
        self.assertIn('首章即爽律', craft_txt)
        self.assertIn('防 LLM 模板坍缩', serial_txt)
        self.assertIn('金手指成长曲线', serial_txt)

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
        self.assertIn('戏剧悖论三问', serial_txt)
        self.assertIn('多方私心矩阵', serial_txt)
        self.assertIn('潜台词不翻译', craft_txt)
        self.assertIn('口体背离反差', craft_txt)
        self.assertIn('微创四刀', edit_txt)
        self.assertIn('按机检诊断码定点手术', edit_txt)
        # v5.5 organic synthesis anchors
        self.assertIn('破电报体松弛流', craft_txt)
        self.assertIn('去名辨声', craft_txt)
        self.assertIn('静音特写帧', craft_txt)
        self.assertIn('笑意托刀法', craft_txt)
        self.assertIn('庄重外壳', craft_txt)
        self.assertIn('卷末掀桌三法', serial_txt)
        self.assertIn('常规连续高压也以 2–3 章为上限', serial_txt)
        self.assertIn('伏笔三拍法', serial_txt)
        self.assertIn('声线基准卡', serial_txt)
        self.assertIn('立项硬核', serial_txt)
        self.assertIn('部分兑现只记部分', serial_txt)
        self.assertIn('幕合同与大纲非事实', serial_txt)
        self.assertIn('隐蔽结构毒点', edit_txt)
        self.assertIn('裁决序', skill_text)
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
        self.assertIn('多方私心矩阵', out_tpl)
        self.assertIn('戏剧悖论三问', bible_tpl)
        self.assertIn('## 锁定边界', bible_tpl)
        self.assertIn('## 世界刻度', bible_tpl)
        self.assertIn('唯一换算公式', bible_tpl)
        self.assertIn('## 原生样段', bible_tpl)
        self.assertIn('首卷贴身宿敌', cast_tpl)
        self.assertIn('声线句式习惯', cast_tpl)
        self.assertIn('## 本幕热态', state_tpl)
        self.assertIn('## 不可逆总账', state_tpl)
        self.assertIn('## 伏笔台账', state_tpl)

        # Gold examples must pass zero-defect hygiene AND healthy rhythm ranges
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

    def test_human_corpus_low_false_positive_regression(self):
        """Reverse regression: natural human prose (action / xianxia) passes; naive AI slop is caught."""
        # 1) Realistic human action chapter: uses 瞬间 twice, 彻底 twice, single 不是…而是, bare 喉结, 0 modal particles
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

        # 2) Realistic xianxia chapter: moderate semi-classical texture (~50/10k) passes under 修仙 genre tier (<= 80)
        xianxia_paras = [
            '山洞里炭火烧得正旺，老黄驴卧在草堆上，嚼着刚摘回来的灵草，吃得满嘴汁水。',
            '周明远坐在青石边清点药囊，见谷外雾气渐散，起身拍了拍道袍上的灰。',
            '“外头那几个散修总算走了。”他拍了拍驴背，“咱俩也该换个山头落脚了。”',
            '老黄驴哼哧两声，摇着尾巴站起来，把装满干粮的麻袋拱到了他脚边。',
            '山中岁月静，转眼又是一年秋。周明远沿着石阶缓缓往山下行去，林间落叶皆被秋风卷起。',
            '路过青石镇口时，茶摊掌柜认出了这人一驴，连忙拎着热壶迎上前打招呼。',
            '“道长今年收成如何？镇上刚到了新茶，尝一碗再走。”',
            '周明远笑着摆摆手，掏出几枚碎银放在桌上，又给老黄驴买了两捆新草料。',
            '山野修行本就如此，不争一时短长，能安稳活过百年，方乃正道。',
            '他牵着黄驴拐进官道，夕阳把一人一驴的影子拉得很长。',
        ] * 4
        human_xianxia = '# 第88章 山中岁月\n\n' + '\n\n'.join(xianxia_paras) + '\n'
        h_xx = workbench.inspect_hygiene(human_xianxia, genre='修仙')
        self.assertEqual(h_xx['issues'], [], f'False positive on xianxia prose: {h_xx["issues"]}')
        self.assertEqual(h_xx['vitality_hints'], [], f'False vitality hint on xianxia prose: {h_xx["vitality_hints"]}')

        # 3) Naive AI-slop chapter MUST be caught on first_order_cliche + ai_tone_density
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

        # 4) v5.2.0 calibrations: genre tiers, classical idioms/citations, UI interaction, wide female-channel
        self.assertEqual(wb_rules.semi_classical_limit('都市日常'), wb_rules.VITALITY_SEMI_MAX_MODERN)
        self.assertEqual(wb_rules.semi_classical_limit('都市高武'), wb_rules.VITALITY_SEMI_MAX_DEFAULT)
        self.assertEqual(wb_rules.semi_classical_limit('都市修仙'), wb_rules.VITALITY_SEMI_MAX_ARCHAIC)
        self.assertEqual(wb_rules.semi_classical_limit('古风世情'), wb_rules.VITALITY_SEMI_MAX_ARCHAIC)

        hist_safe = (
            '# 第12章 考据\n\n'
            '他翻开案头旧抄《晋书》第一卷，指着其中“神州陆沉，百年丘墟”一句叹了口气。\n\n'
            '“此卷所记，与旧闻大相径庭。”\n'
        )
        h_hist = workbench.inspect_hygiene(hist_safe, genre='历史古代')
        self.assertEqual(h_hist['issues'], [], f'Classical citation/idiom false positive: {h_hist["issues"]}')

        real_luchen = '# 第13章 人物\n\n陆沉推门而入，把伞靠在门框边，笑道：“来晚了。”\n'
        h_lc = workbench.inspect_hygiene(real_luchen, genre='都市日常')
        self.assertIn('ai_collapsed_name', {x['code'] for x in h_lc['issues']})

        ui_paras = [
            '【触发隐藏任务：夜半破庙，检查供桌底部暗格。】',
            '【你挪开积灰的香炉，获得旧铜钱一枚，潜能加五十。】',
            '他盯着屏幕乐了，这破游戏总算肯给点实在东西。',
        ] * 12
        ui_ch = '# 第4章 奇遇\n\n' + '\n\n'.join(ui_paras) + '\n'
        h_ui = workbench.inspect_hygiene(ui_ch, genre='玄幻脑洞')
        self.assertNotIn('low_dialogue_share', {x['code'] for x in h_ui['vitality_hints']})
        self.assertGreater(h_ui['rhythm']['ui_para_pct'], 50.0)
        self.assertGreater(h_ui['rhythm']['interactive_para_pct'], 50.0)

        # Female-channel classical drama (古风世情) gets wide paragraph tier (52/60)
        gufeng_para = '春寒料峭，廊下挂着几盏素纱宫灯，她们姐妹沿着青石小径慢慢往暖阁走，脚下步履极稳，只听见风拂过廊檐铜铃发出细碎声响。'
        gufeng_ch = '# 第5章 小楼\n\n' + '\n\n'.join([gufeng_para, '“姐姐慢些走，石阶上还有露水呢。”'] * 12) + '\n'
        h_gf = workbench.inspect_hygiene(gufeng_ch, genre='古风世情')
        self.assertNotIn('para_thick', {x['code'] for x in h_gf['vitality_hints']})
        self.assertNotIn('para_brick_wall', {x['code'] for x in h_gf['issues']})

        # v5.3.0: dash_overuse catches LLM em-dash spam while human prose passes
        dash_spam = '# 第6章 破折号\n\n' + '\n\n'.join([
            '他猛抬头看向大门——那扇锈迹斑斑的铁门后面——站着三个黑衣人——手里拎着家伙——气压极低。',
            '“你们找谁——”他刚开口就被打断——对方冷冷递来一张字条。',
        ] * 14) + '\n'
        h_dash = workbench.inspect_hygiene(dash_spam, genre='都市高武')
        self.assertIn('dash_overuse', {x['code'] for x in h_dash['vitality_hints']})
        self.assertGreater(h_dash['rhythm']['dash_per_1k'], wb_rules.VITALITY_DASH_PER_1K)

        # v5.3.1: decorative divider lines (e.g. ————————————————) must NOT trigger dash_overuse
        divider_prose = (
            '# 第6章 分隔线\n\n'
            + '\n\n'.join([
                '他端起茶碗喝了一口，听见门外传来一阵脚步声，顺手把账本扣在桌面上。',
                '“客官，这碗面您还合胃口吧？”',
            ] * 18)
            + '\n\n————————————————\n\n'
            + '————————————————\n'
        )
        h_div = workbench.inspect_hygiene(divider_prose, genre='历史古代', rhythm_mode='steady')
        self.assertNotIn('dash_overuse', {x['code'] for x in h_div['vitality_hints']})
        self.assertEqual(h_div['rhythm']['dash_per_1k'], 0.0)

        # v5.3.0: single-chapter first_order_cliche records match for cross-chapter repeat check
        fo_once = '# 第7章 试炼\n\n众人脸色惨白如纸，低头不敢吭声。\n\n“别怕，有我在。”\n'
        h_fo1 = workbench.inspect_hygiene(fo_once, genre='都市高武')
        self.assertEqual(h_fo1['issues'], [])
        self.assertIn('惨白如纸', h_fo1['first_order_matches'])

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
