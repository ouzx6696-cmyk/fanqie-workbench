"""Hygiene rules, carrier/register scales, 20 diagnostic codes, and flavor contract matching."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import re

HAN_RUN = re.compile(r'[\u3007\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]+')
AUTHOR_NOTE_RE = re.compile(
    r'^(?:PS|P\.S\.|作者有话说|作者的话|求(?:月票|推荐票|催更|助力|打赏|好评|书架)|'
    r'(?:第[一二三四五六七八九十0-9]+更|加更|爆更)|感谢.*?(?:打赏|礼物|助力))',
    re.I,
)
RESIDUE_PATTERNS = (
    (re.compile(r'[\ufffd]'), '存在乱码残字 U+FFFD'),
    (re.compile(r'\[(?:待补|TODO|FIXME|占位|此处省略)[^\]]*\]', re.I), '存在未清理施工占位标记'),
    (re.compile(r'<!--.*?-->', re.S), '正文残留 HTML/工程注释'),
)

# Track 1: 8 hard hygiene rules
FIRST_ORDER_PATTERNS = (
    r'指节(?:微微|都|已经)?(?:发白|泛白)',
    r'瞳孔(?:微缩|骤缩|微微(?:一缩|收缩))',
    r'喉结(?:上下)?(?:滚了滚|滚动|微动|轻动|艰难地?滑动)',
    r'(?:嘴角|唇角)(?:微微)?[勾挑扬]起一抹',
    r'唇角(?:微微)?勾起',
    r'唇角一勾',
    r'(?:眼[里底中]?|眸[中底里]?)闪过一抹',
    r'空气(?:仿佛|似乎|好像)?(?:在这一刻)?(?:都)?凝固',
    r'倒(?:吸|抽)一口(?:凉气|冷气)',
    r'炸开?了锅',
    r'鸦雀无声',
    r'惨白如纸',
    r'呼吸微窒',
)
FIRST_ORDER_RE = re.compile('|'.join(FIRST_ORDER_PATTERNS))

AI_TONE_PATTERNS = (
    r'仿佛在这一刻', r'一股难以', r'不容置疑', r'却清晰地', r'淡淡地说道',
    r'难以言喻', r'难以名状', r'一字一顿', r'久久(?:回不过神|没有)',
    r'细密的冷汗', r'冷汗浸透', r'镀上了?一层', r'四肢百骸',
    r'拉开(?:了)?序幕', r'命运的齿轮', r'心中涌起', r'强压下', r'漏了半拍',
    r'不(?:仅仅|只)是[^。！？\n]{1,16}更是', r'一抹[^。！？\n]{0,6}弧度', r'眼[底里中]翻涌',
)
AI_TONE_RE = re.compile('|'.join(AI_TONE_PATTERNS))

SECOND_ORDER_CLICHES = (
    '猛地', '骤然', '冷笑', '瞬间', '闪过一丝', '眼中闪过', '深吸一口气', '意味深长', '下一秒', '就在这时', '洒落',
    '挑眉', '眼皮一跳', '从牙缝里挤出', '恰在此时', '慢条斯理', '双腿一软', '双膝一软', '筛糠',
    '心头一震', '心头一颤', '心头一紧', '心头一跳',
)
SECOND_ORDER_WEIGHTS = {'瞬间': 0.5, '就在这时': 0.5, '深吸一口气': 0.5, '眼中闪过': 0.5, '下一秒': 0.5}
SECOND_ORDER_RE = re.compile('|'.join(re.escape(w) for w in sorted(SECOND_ORDER_CLICHES, key=len, reverse=True)))

AI_COLLAPSED_NAMES = (
    '陆沉', '林渊', '沈砚', '苏清雪', '顾霆琛', '老许', '建国', '德海', '阿彪',
    '林小满', '苏小满', '沈小满', '姜小满', '何小满', '冯小满', '陈小满', '周小满',
)
_XIAOMAN_RE = re.compile(r'[赵钱孙李周吴郑王冯陈褚卫蒋沈韩杨朱秦尤许何吕施张孔曹严华金魏陶姜戚谢邹喻柏水窦章云苏潘葛奚范彭郎鲁韦昌马苗凤花方俞任袁柳唐罗薛雷贺倪汤殷毕安常于傅齐康余顾孟黄萧尹姚邵汪毛狄宋熊纪舒屈项祝董梁杜阮季江童颜郭梅盛林钟徐邱高夏蔡田胡凌霍卢莫房丁邓洪左石崔程裴陆]小满')
AI_NAME_RE = re.compile('|'.join([re.escape(x) for x in AI_COLLAPSED_NAMES] + [_XIAOMAN_RE.pattern]))
LUCHEN_IDIOM_RE = re.compile(r'(?:神州|中原|九州|华夏|江左|赤县|天下|百年)陆沉')
JIANGUO_PLACE_RE = re.compile(
    r'(?:封邦|开国|立朝|夏禹|大禹|教会|王朝|立业|兴邦|称帝|独立|正式|重新|准备|想要|打算|意图|妄图|得以|难以|无法)建国'
    r'|建国(?:路|街|门|大|初|前|后|以后|以来|周年|之初|初期|时期|北路|南路|东路|西路|中路|桥|广场|村|乡|镇|县|区|都|也|了|者|史|策|论|之|难|易)'
    r'|(?:苍|衰|年|长)老许(?:多|久)|功德海'
)

SYMMETRIC_CLICHE_RE = re.compile(r'不是[^。！？\n]{1,20}而是|与其说[^。！？\n]{1,20}不如说')
PAIRED_DASH_RE = re.compile(r'——[^——\n“”「」『』"]{2,40}——')
DASH_RE = re.compile(r'——')
EXCL_RE = re.compile(r'[!！]')
FOURTH_WALL_RE = re.compile(
    r'(?<!宪法)(?<!刑法)(?<!民法)(?<!民法典)(?<!法规)(?<!条例)(?<!通则)'
    r'(?<!》)(?<!书)(?<!志)(?<!传)(?<!经)(?<!集)(?<!史)(?<!典)(?<!录)(?<!【)'
    r'第[一二三四五六七八九十百千万0-9]+(?:章(?!程|节|法|礼|规|主线|剧情|副本|任务|关卡|试炼|活动|开启|解锁|完结)|卷(?!宗|帙|轴))'
    r'|上一幕|承接上章|上一章|下一章|过渡水章'
    r'|(?:第\s*|(?:详见|参见|承接|回顾|参考|见)\s*)[Cc]\d{3,5}(?!\d)'
    r'|[（(\[【]\s*[Cc]\d{3,5}(?:\s*[-–~～]\s*[Cc]\d{3,5})?\s*[）)\]】]'
)

# Track 2: vitality rules
STRUCT_COLLOQ_RE = re.compile(r'[了的着]')
SEMI_CLASSICAL_TERMS = (
    '复又', '登时', '未几', '旋即', '须臾', '俄顷', '陡然', '倏地', '竟至', '然则', '盖因', '岂料', '径自',
    '默然', '颔首', '微哂', '置若罔闻', '未置可否', '少顷', '闻言', '微蹙', '敛眉', '沉声道', '淡淡道', '冷然',
)
SEMI_CLASSICAL_RE = re.compile(
    '|'.join([re.escape(x) for x in sorted(SEMI_CLASSICAL_TERMS, key=len, reverse=True)] + [
        r'(?<![未顺不])遂', r'乃(?!至)', r'(?<!不)亦(?!乐)', r'颇', r'甚(?!至|么)', r'岂',
        r'(?<!比比)(?<!俯拾)(?<!草木)(?<!啼笑)皆(?!大欢喜|非)',
    ])
)

HYGIENE_CODES = (
    'first_order_cliche', 'ai_tone_density', 'second_order_density', 'symmetric_cliche',
    'dash_dense', 'para_brick_wall', 'ai_collapsed_name', 'fourth_wall',
)
VITALITY_CODES = (
    'para_thick', 'colloq_dehydration', 'semi_classical_hardening', 'low_dialogue_share',
    'dash_overuse', 'cliche_cross_repeat', 'excl_overuse', 'flavor_clash',
    'telegraph_staccato', 'report_list_style', 'mech_swap_repeat', 'ledger_in_prose',
)

# Track 2 structural probes: telegraph staccato, report/list style, mechanical swaps, in-prose bookkeeping
ONOMATOPOEIA_RE = re.compile(
    r'^(?:[咔喀啪砰哐咣轰嗡咚当叮哧滋哒嗒咯吱刷唰哗呼咻嗖蹭嘭嚓]+(?:的一声)?[、，。！？\s]*)+$'
)
COUNT_BEAT_RE = re.compile(r'^(?:一秒|两秒|三秒|第一秒|第二秒|第三秒|一下|两下|三下)$')
REPORT_SEQ_RE = re.compile(
    r'(?:^|[。！？；\n])\s*(?:第[一二三四五六七八九十][，,、：:]|其[一二三四五][，,、：:]|'
    r'(?:一是|二是|三是)[，,、：:]?|(?:首先|其次|再次)[，,、：:])'
)
REPORT_SUM_RE = re.compile(
    r'综上所述|总而言之|简而言之|换言之|情况如下|疑点如下|结果如下|原因如下|如下所列'
)
REPORT_LABEL_COLON_RE = re.compile(
    r'(?:^|[；;，,。])\s*[\u4e00-\u9fff]{1,5}[：:][^。！？；;：:\n]{1,24}(?=[；;]\s*[\u4e00-\u9fff]{1,5}[：:])'
)
MECH_SWAP_GROUPS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ('一下X了', re.compile(r'一下[子]?[\u4e00-\u9fff]{1,3}(?:了|透|住|紧|沉|白|黑|静|冷|僵|暗|亮|湿|干|重)')),
    ('顿了顿/沉默一瞬', re.compile(r'顿了顿|沉默了(?:一瞬|片刻|半晌|两秒|一秒)|僵了(?:一瞬|片刻|半拍)|停了(?:一瞬|片刻|半拍)')),
    ('微微/轻轻一X', re.compile(r'(?:微微|轻轻|略微)一[\u4e00-\u9fff]')),
    ('机械小动作口癖', re.compile(r'没吭声|没说话|摇了摇头|点了点头|皱了皱眉|叹了口气|眯了眯眼')),
)
INLINE_QUOTE_RE = re.compile(r'“[^”\n]*”|「[^」\n]*」|『[^』\n]*』|"[^"\n]*"|【[^】\n]*】')
LEDGER_ACTION_RE = re.compile(
    r'(?:拿出|掏出|摸出|翻开|翻出)[^。！？\n]{0,8}(?:小本[子]?|账本|笔记本)[^。！？\n]{0,12}(?:记|算|核|写)'
    r'|(?:开始|认真|仔细|逐笔|一一)(?:记账|核账|算账|对账|记下|入账)'
    r'|(?:在心里|心里|暗暗|默默)(?:算了|记了|核了|盘算了)(?:一笔|一下|一遍)?(?:账|明细|收支)'
    r'|(?:盘点|清点|核对|算了算)(?:了一[下遍]|了)?(?:手里|手头|兜里|目前|现有|全部)?(?:的)?(?:现金|库存|物资|余额|账目|收支|明细|存货|余钱|存款)'
    r'|(?:记下|记了|记进|记在|添了)[^。！？\n]{0,6}(?:一笔|账本|小本|明细)'
)
LEDGER_ACCOUNTING_RE = re.compile(
    r'收支明细|账面余额|账目明细|库存清单|现金结余|今日净[入赚余]|净入[一二三四五六七八九十百千万0-9]|净赚[一二三四五六七八九十百千万0-9]'
    r'|扣除[^。！？\n]{2,30}(?:还剩|剩下|结余|净剩|净入|净赚|余下)'
    r'|加上[^。！？\n]{2,24}(?:结余|余额|共计|合计|一共还剩|总共还剩)'
    r'|收入[^。！？\n]{1,20}支出|入账[^。！？\n]{1,20}(?:扣除|支出|花掉)'
)

CARRIER_THRESHOLDS = {
    'mobile': {'brick_avg': 62.0, 'brick_long_han': 120.0, 'brick_long_pct': 15.0, 'brick_gt100_pct': 25.0, 'brick_ge80_pct': 45.0, 'thick_fast': 40.0, 'thick_steady': 46.0},
    'standard': {'brick_avg': 75.0, 'brick_long_han': 150.0, 'brick_long_pct': 15.0, 'brick_gt100_pct': 35.0, 'brick_ge80_pct': 55.0, 'thick_fast': 56.0, 'thick_steady': 62.0},
    'wide': {'brick_avg': 90.0, 'brick_long_han': 180.0, 'brick_long_pct': 15.0, 'brick_gt100_pct': 45.0, 'brick_ge80_pct': 65.0, 'thick_fast': 70.0, 'thick_steady': 75.0},
}


def resolve_carrier_tier(carrier: str = '', *, rhythm_mode: str = 'fast', genre: str = '') -> str:
    c = (carrier or '').strip().lower()
    if c in ('mobile', 'phone', 'fanqie', '番茄', '手机', '移动端'):
        return 'mobile'
    if c in ('standard', 'pc', 'qidian', '起点', '标准'):
        return 'standard'
    if c in ('wide', 'literary', 'web', '宽屏', '长段'):
        return 'wide'
    return 'mobile'


def normalize_register(register: str = '', genre: str = '') -> str:
    r = (register or '').strip().lower()
    if r in ('plain', 'modern', '白话', '现代'):
        return 'plain'
    if r in ('translated', 'western', '译制', '西幻'):
        return 'translated'
    if r in ('balanced', '克制', '均衡'):
        return 'balanced'
    if r in ('archaic', 'classical', '古意', '古风'):
        return 'archaic'
    g = (genre or '').strip()
    if any(k in g for k in ('西幻', '奇幻', '克苏鲁', '蒸汽', '科幻')):
        return 'translated'
    if any(k in g for k in ('仙侠', '古言', '历史', '权谋', '武侠', '玄幻')):
        return 'balanced'
    return 'plain'


def semi_classical_ceiling(register: str) -> float:
    return {'plain': 15.0, 'translated': 25.0, 'balanced': 40.0, 'archaic': 80.0}.get(register, 40.0)


@dataclass
class FlavorContract:
    exists: bool = False
    raw_text: str = ''
    core_text: str = ''
    cold_start_text: str = ''
    banned_terms: list[str] = field(default_factory=list)
    watch_terms: list[str] = field(default_factory=list)
    exempt_terms: list[str] = field(default_factory=list)


def _split_terms(val: str) -> list[str]:
    cleaned = re.sub(r'[（(][^）)]*[）)]', '', val)
    items = [t.strip().strip('`"\'“”‘’') for t in re.split(r'[、,，;；/／|]+', cleaned)]
    return [t for t in items if len(t) >= 2 and t not in ('无', '暂无', '待填', '示例')]


def load_flavor_contract(book: Path) -> FlavorContract:
    path = book / '设定' / '风味契约.md'
    if not path.is_file():
        return FlavorContract(exists=False)
    text = path.read_text('utf-8-sig', errors='replace').replace('\r\n', '\n')
    fc = FlavorContract(exists=True, raw_text=text)
    core_parts: list[str] = []
    for block in re.split(r'(?m)(?=^## )', text):
        head = block.partition('\n')[0].strip()
        body = re.sub(r'<!--.*?-->', '', block.partition('\n')[2], flags=re.S).strip()
        if not head.startswith('## '):
            continue
        if '冷启动' in head:
            fc.cold_start_text = block.strip() if body else ''
            continue
        if '破味词' in head:
            for ln in body.splitlines():
                m = re.match(r'^\s*[-*]\s*([^：:]+)[：:]\s*(.+)$', ln)
                if not m:
                    continue
                key, val = m.group(1), m.group(2).strip()
                if any(k in key for k in ('豁免', '例外')):
                    fc.exempt_terms.extend(_split_terms(val))
                elif any(k in key for k in ('复核', '观察')):
                    fc.watch_terms.extend(_split_terms(val))
                elif any(k in key for k in ('破味', '穿帮', '禁')):
                    fc.banned_terms.extend(_split_terms(val))
            continue
        if body and any(not ln.strip().endswith(('：', ':')) for ln in body.splitlines() if ln.strip()):
            core_parts.append(block.strip())
    fc.core_text = '\n\n'.join(core_parts)
    fc.banned_terms = list(dict.fromkeys(fc.banned_terms))
    fc.watch_terms = list(dict.fromkeys(fc.watch_terms))
    fc.exempt_terms = list(dict.fromkeys(fc.exempt_terms))
    return fc


def inspect_flavor_clashes(body: str, fc: FlavorContract) -> tuple[list[dict], list[dict]]:
    if not fc.exists or (not fc.banned_terms and not fc.watch_terms):
        return [], []
    paras = [p.strip() for p in body.splitlines() if p.strip()]
    masked_paras = []
    for p in paras:
        mp = p
        for ex in sorted(fc.exempt_terms, key=len, reverse=True):
            mp = mp.replace(ex, '□' * len(ex))
        masked_paras.append(mp)
    masked = '\n'.join(masked_paras)

    def _term_paras(term: str) -> list[int]:
        return [i for i, mp in enumerate(masked_paras, 1) if term in mp][:5]

    hard_hits, watch_hits = [], []
    for term in fc.banned_terms:
        cnt = masked.count(term)
        if cnt:
            hard_hits.append({'term': term, 'count': cnt, 'paras': _term_paras(term), 'severity': 'hard'})
    for term in fc.watch_terms:
        cnt = masked.count(term)
        if cnt:
            watch_hits.append({'term': term, 'count': cnt, 'paras': _term_paras(term), 'severity': 'watch'})
    return hard_hits, watch_hits
