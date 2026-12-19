"""Single source of truth (SSOT) for hygiene rules, carrier/register scales, flavor observation, and 16 diagnostic codes."""
from __future__ import annotations

import re

# Active book.yaml schema keys consumed by the CLI (10 orthogonal keys, zero zombie config)
BOOK_CONFIG_KEYS = (
    'title',
    'genre',
    'carrier',
    'rhythm',
    'register',
    'chapter_words',
    'chapters_dir',
    'daily_target',
    'published_chapter',
    'ignore_names',
)

HAN_RUN = re.compile(
    r'[\u3007\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U0002fa1f\U00030000-\U000323af]+'
)
AUTHOR_NOTE_RE = re.compile(
    r'^(?:PS|P\.S\.|ps|作者有话说|作者的话|求(?:月票|推荐票|催更|助力|打赏|好评|书架)|'
    r'(?:第[一二三四五六七八九十0-9]+更|加更|爆更|'
    r'今日(?:第?[一二两三四五六七八九十百0-9]+更|'
    r'(?:已(?:经)?)?更(?:新|完|毕|[一二两三四五六七八九十百千万0-9]+(?:章|更|万|千|字))|'
    r'已(?:经)?(?:更(?=$|[，。！!,.、\s])|发(?:完|[一二两三四五六七八九十百千万0-9]+(?:章|更|万|千|字))))|'
    r'感谢.*?(?:打赏|礼物|助力)))',
    re.I,
)

# Track 1: hard hygiene patterns and wordlists (universal across all genres)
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
FIRST_ORDER_CLICHES = (
    '指节发白', '瞳孔微缩', '喉结滚动', '嘴角勾起一抹', '唇角勾起', '唇角一勾', '空气凝固',
    '倒吸一口凉气', '倒抽一口凉气', '炸了锅', '炸开了锅', '鸦雀无声', '惨白如纸', '呼吸微窒',
)

AI_TONE_PATTERNS = (
    r'仿佛在这一刻',
    r'一股难以',
    r'不容置疑',
    r'却清晰地',
    r'淡淡地说道',
    r'难以言喻',
    r'难以名状',
    r'一字一顿',
    r'久久(?:回不过神|没有)',
    r'细密的冷汗',
    r'冷汗浸透',
    r'镀上了?一层',
    r'四肢百骸',
    r'拉开(?:了)?序幕',
    r'命运的齿轮',
    r'心中涌起',
    r'强压下',
    r'漏了半拍',
    r'不(?:仅仅|只)是[^。！？\n]{1,16}更是',
    r'一抹[^。！？\n]{0,6}弧度',
    r'眼[底里中]翻涌',
)

SECOND_ORDER_CLICHES = (
    '猛地', '骤然', '冷笑', '瞬间', '闪过一丝', '眼中闪过', '深吸一口气', '意味深长', '下一秒', '就在这时', '洒落',
    '挑眉', '眼皮一跳', '从牙缝里挤出', '恰在此时', '慢条斯理', '双腿一软', '双膝一软', '筛糠',
    '心头一震', '心头一颤', '心头一紧', '心头一跳',
)
SECOND_ORDER_WEIGHTS: dict[str, float] = {
    '瞬间': 0.5,
    '就在这时': 0.5,
    '深吸一口气': 0.5,
    '眼中闪过': 0.5,
    '下一秒': 0.5,
}

AI_COLLAPSED_NAMES = (
    '陆沉', '林渊', '沈砚', '苏清雪', '顾霆琛', '老许', '建国', '德海', '阿彪',
    '林小满', '苏小满', '沈小满', '姜小满', '何小满', '冯小满', '陈小满', '周小满',
)
_XIAOMAN_SURNAMES = (
    '赵钱孙李周吴郑王冯陈褚卫蒋沈韩杨朱秦尤许何吕施张孔曹严华金魏陶姜'
    '戚谢邹喻柏水窦章云苏潘葛奚范彭郎鲁韦昌马苗凤花方俞任袁柳唐罗薛雷'
    '贺倪汤殷毕安常于傅齐康余顾孟黄萧尹姚邵汪毛狄宋熊纪舒屈项祝董梁杜'
    '阮季江童颜郭梅盛林钟徐邱高夏蔡田胡凌霍卢莫房丁邓洪左石崔程裴陆'
)
XIAOMAN_NAME_RE = re.compile(rf'[{_XIAOMAN_SURNAMES}]小满')
LUCHEN_IDIOM_RE = re.compile(r'(?:神州|中原|九州|华夏|江左|赤县|天下|百年)陆沉')
JIANGUO_PLACE_RE = re.compile(
    r'建国(?:路|街|门|大|初|前|后|以来|周年|之初|初期|时期|北路|南路|东路|西路|中路|桥|广场|村|乡|镇|县|区)'
)
AI_NAME_PATTERN = '|'.join(
    [re.escape(x) for x in AI_COLLAPSED_NAMES] + [XIAOMAN_NAME_RE.pattern]
)
SYMMETRIC_CLICHE_RE = re.compile(r'不是[^。！？\n]{1,20}而是|与其说[^。！？\n]{1,20}不如说')
FOURTH_WALL_RE = re.compile(
    r'(?<!宪法)(?<!刑法)(?<!民法)(?<!民法典)(?<!法规)(?<!条例)(?<!通则)'
    r'(?<!》)(?<!书)(?<!志)(?<!传)(?<!经)(?<!集)(?<!史)(?<!典)(?<!录)'
    r'第[一二三四五六七八九十百千万0-9]+(?:章(?!程|节|法|礼|规)|卷(?!宗|帙|轴))'
    r'|上一幕|承接上章|上一章|下一章|过渡水章'
    r'|(?:第\s*|(?:详见|参见|承接|回顾|参考|见)\s*)[Cc]\d{3,5}(?!\d)'
    r'|[（(\[【]\s*[Cc]\d{3,5}(?:\s*[-–~～]\s*[Cc]\d{3,5})?\s*[）)\]】]'
    r'|(?<![A-Za-z0-9])[Cc]\d{3,5}(?!\d)\s*(?:章|的?(?:伏笔|铺垫)|记下|写过|提到|说过|埋下|(?:中|里)[^。！？\n]{0,4}(?:提到|写过|说过|埋下))'
)
BARE_CID_LEAK_RE = re.compile(r'(?<![A-Za-z0-9])[Cc]0\d{2,3}(?!\d)')
INWORLD_CODE_LINE_RE = re.compile(
    r'(?:柜|门|格|号|架|箱|区|栋|楼|座|舱|室|库|层|机|车|牌|卡|型|级|通道|房间|密码|编号|样本|实验|病房|车厢|泊位|站台|货位|病床|牢房)'
)
INWORLD_DOC_PREFIX_RE = re.compile(
    r'(?:《[^》\n]{1,30}》|(?:宪法|刑法|民法典?|法规|条例|细则|通则|法典|规章|章程|守则|公约|律法|典籍|圣典|残卷|古籍|手札|笔记|药典|医书|兵法|秘籍|卷宗|教材|课本|手册|教科书|典藏|史书|注疏|传记))[^\n。！？；]{0,16}$'
)
INWORLD_DOC_SUFFIX_RE = re.compile(
    r'^(?:\s*(?:到|至|-|—|~|～)\s*第[一二三四五六七八九十百千万0-9]+章|第[一二三四五六七八九十百千万0-9]+[条节款项])'
)
INWORLD_BOOK_TITLE_CHAPTER_RE = re.compile(
    r'《[^》\n]{1,24}[·•・\s]+第[一二三四五六七八九十百千万0-9]+[章卷节回]》'
)
UI_INTERACTION_RE = re.compile(r'【[^】\n]{2,}】')
NON_STORY_TITLE_RE = re.compile(r'感言|卷末总结|请假|作者的话|作者有话说|单章通知|后记')
PAIRED_DASH_RE = re.compile(r'——[^——\n“”「」『』"]{2,40}——')
STRICT_SINGLE_DIVIDER_RE = re.compile(r'^\s*\*{3,}\s*$')
DASH_RE = re.compile(r'——')
EXCL_RE = re.compile(r'[!！]')

# Track 2: vitality & anti-drift patterns
STRUCT_COLLOQ_RE = re.compile(r'[了的着]')
MODAL_COLLOQ_RE = re.compile(r'[吧呢啊嘛呀呗哦哎嗯嘿哈咋]')
SEMI_CLASSICAL_TERMS = (
    '复又', '登时', '未几', '旋即', '须臾', '俄顷', '陡然', '倏地',
    '竟至', '然则', '盖因', '岂料', '径自', '默然', '颔首', '微哂', '置若罔闻',
    '未置可否', '少顷', '闻言', '微蹙', '敛眉', '沉声道', '淡淡道', '冷然',
)
_SEMI_CLASSICAL_SINGLE_PATTERNS = (
    r'(?<![未顺不])遂',
    r'乃(?!至)',
    r'(?<!不)亦(?!乐)',
    r'颇',
    r'甚(?!至|么)',
    r'岂',
    r'(?<!比比)(?<!俯拾)(?<!草木)(?<!啼笑)皆(?!大欢喜|非)',
)
SEMI_CLASSICAL_RE = re.compile(
    '|'.join(
        [re.escape(x) for x in sorted(SEMI_CLASSICAL_TERMS, key=len, reverse=True)]
        + list(_SEMI_CLASSICAL_SINGLE_PATTERNS)
    )
)

# Pure observational flavor texture probes (never block; surfaced in rhythm/stats for cross-chapter drift visibility)
FLAVOR_REASON_RE = re.compile(
    r'然而|不过|因此|所以|既然|虽然|尽管|如果|换句话说|事实上|实际上|也就是说|意味着|或许|也许|难道|说明|显然|必然|推测|判断|思索|怀疑|意识到|归根结底|至少'
)
FLAVOR_IMAGERY_RE = re.compile(
    r'仿佛|似乎|如同|宛如|像是|好似|犹如|映照|笼罩|弥漫|萦绕|幽暗|苍白|绯红|璀璨|猩红|漆黑|微光|阴影|气息|氛围|寂静|深邃|荒芜|冰冷|炽热|昏黄|雾气|苍茫|霜白|幽光|寒意'
)
FLAVOR_SLANG_RE = re.compile(
    r'咱|咋|啥|玩意儿|好家伙|老老实实|利索|麻溜|嘀咕|憋屈|瞎|甭|倒霉蛋|大老爷们|扯淡|抠门|糊弄|折腾|拾掇|凑合|咋办|吃相|拿捏|卧槽'
)

# Canonical diagnostic codes (16 active codes: 8 Track-1 hygiene + 8 Track-2 vitality/flavor)
HYGIENE_CODES = (
    'first_order_cliche',
    'ai_tone_density',
    'second_order_density',
    'symmetric_cliche',
    'dash_dense',
    'para_brick_wall',
    'ai_collapsed_name',
    'fourth_wall',
)
VITALITY_CODES = (
    'para_thick',
    'colloq_dehydration',
    'semi_classical_hardening',
    'low_dialogue_share',
    'dash_overuse',
    'cliche_cross_repeat',
    'excl_overuse',
    'flavor_clash',
)
ALL_DIAGNOSTIC_CODES = HYGIENE_CODES + VITALITY_CODES

# Track 1 universal hygiene thresholds
HYGIENE_FIRST_ORDER_MIN = 2
HYGIENE_AI_TONE_PER_1K = 1.5
HYGIENE_SECOND_ORDER_PER_1K = 3.0
HYGIENE_SYMMETRIC_MIN = 3
HYGIENE_SYMMETRIC_PER_1K = 1.0
HYGIENE_PAIRED_DASH_MIN = 3

# Carrier-decoupled paragraph ceilings (mobile / standard / wide) — eliminates genre false positives on PC/standard classics
CARRIER_THRESHOLDS: dict[str, dict[str, float]] = {
    'mobile': {
        'brick_avg': 62.0,
        'brick_long_han': 120.0,
        'brick_long_pct': 15.0,
        'brick_gt100_pct': 25.0,
        'brick_ge80_pct': 45.0,
        'thick_avg_fast': 40.0,
        'thick_avg_steady': 46.0,
        'drift_para_min': 34.0,
        'drift_rel_floor': 26.0,
    },
    'standard': {
        'brick_avg': 75.0,
        'brick_long_han': 150.0,
        'brick_long_pct': 15.0,
        'brick_gt100_pct': 35.0,
        'brick_ge80_pct': 55.0,
        'thick_avg_fast': 56.0,
        'thick_avg_steady': 62.0,
        'drift_para_min': 48.0,
        'drift_rel_floor': 36.0,
    },
    'wide': {
        'brick_avg': 90.0,
        'brick_long_han': 180.0,
        'brick_long_pct': 15.0,
        'brick_gt100_pct': 45.0,
        'brick_ge80_pct': 65.0,
        'thick_avg_fast': 70.0,
        'thick_avg_steady': 75.0,
        'drift_para_min': 60.0,
        'drift_rel_floor': 44.0,
    },
}

# Register-decoupled Track-2 thresholds
VITALITY_STRUCT_MIN = 25.0
VITALITY_SEMI_MAX_MODERN = 15.0
VITALITY_SEMI_MAX_TRANSLATED = 25.0
VITALITY_SEMI_MAX_DEFAULT = 40.0
VITALITY_SEMI_MAX_ARCHAIC = 80.0
VITALITY_DIALOGUE_MIN = 10.0
VITALITY_DASH_PER_1K = 3.5
VITALITY_DASH_PER_1K_TRANSLATED = 5.5
VITALITY_DASH_MIN_COUNT = 6
VITALITY_EXCL_PER_1K = 25.0
VITALITY_EXCL_MIN_COUNT = 22
CROSS_CLICHE_WINDOW = 10
CROSS_CLICHE_MIN_CHAPTERS = 2

VOICE_BASELINE_MIN_CHAPTERS = 4
VOICE_BASELINE_WINDOW = 10
VOICE_BASELINE_MIN_HAN = 3000
TAKEOVER_PUBLISHED_MIN = 20

SEAM_TIME_JUMP_RE = re.compile(
    r'^(?:次日|第二天|第三天|翌日|转眼(?:间|之间)?|一转眼|几天后|数日后|两日后|三日后|三天后|一周后|半个月后|不知过了多久)'
)
SEAM_TEMPLATE_END_RE = re.compile(r'才刚刚开始|命运的齿轮|山雨欲来|暗流涌动|拭目以待')
SEAM_ENDING_AI_RE = re.compile(
    r'(?:对此)?(?:还|仍|尚)?(?:一无所知|毫不知情|浑然不知|尚不知晓)'
    r'|把(?:两道|他们的|几道)?身影拖得老长'
    r'|灯芯[“"「]?[哔噼啪噗][剥啪]?[”"」]?一声[^。\n]{0,12}(?:暗了下去|灭了)'
    r'|只是[^。\n]{0,18}再也不会[^。\n]{0,20}了[。！]?$'
)
SEAM_TIME_JUMP_MIN_RUN = 3
SEAM_WEATHER_OPENING_RE = re.compile(
    r'^(?:清晨|朝阳|晨光|阳光|微风|晚风|夜色|暮色|细雨|大雨|大雪|寒风|残阳|夕阳|天色)(?:的|渐|微|里|中|洒|照|透|拂|吹|落|沉|笼罩)'
)
SEAM_WEATHER_OPENING_MIN_RUN = 3

DRIFT_AVG_PARA_DELTA = 5.0
DRIFT_AVG_PARA_REL_RATIO = 0.20
DRIFT_REL_RISE_RATIO = 0.40
DRIFT_BIMODAL_MIN_CHAPTERS = 6
DRIFT_BIMODAL_CV_MIN = 0.88
DRIFT_BIMODAL_LE15_MIN = 38.0
DRIFT_BIMODAL_GE80_MIN = 4.0
DRIFT_COLD_MIN_CHAPTERS = 10
DRIFT_COLD_EXCL_MAX = 0.5
DRIFT_COLD_MODAL_DROP_RATIO = 0.50
DRIFT_COLD_MODAL_MAX = 2.6
DRIFT_COLD_MODAL_EXCL_MAX = 3.5
DRIFT_STRUCT_MAX = 38.0
DRIFT_STRUCT_DELTA = -8.0
DRIFT_MODAL_MAX = 1.2
DRIFT_MODAL_DELTA = -1.0
DRIFT_FLAT_MIN_CHAPTERS = 6
DRIFT_FLAT_AVG_PARA_MIN = 26.0
DRIFT_FLAT_CH_SD_MAX = 2.0
DRIFT_FLAT_CV_MAX = 0.50

LIBRARY_MAX_ACTIVE_RULES = 25
LIBRARY_MAX_ACTIVE_CAST = 35
LIBRARY_MAX_STATE_BYTES = 18432
LIBRARY_MAX_HOT_STATE_LINES = 60
ARCHIVED_CAST_H2_TITLES = ('归档与退场人物', '退场人物', '已退场人物')

L0_SAMPLE_AVG_PARA_MAX = 56.0
L0_SAMPLE_STRUCT_MIN = 25.0

CHAPTER_SHORT_HINT_FANQIE = 1000
CHAPTER_WORDS_TOLERANCE = 0.30

_ARCHAIC_GENRE_HINTS = ('修仙', '仙侠', '古言', '古风', '宫斗', '宅斗', '古典', '武侠', '种田', '世情')
_TRANSLATED_GENRE_HINTS = ('西幻', '奇幻', '蒸汽', '克苏鲁', '硬科幻', '科幻')
_HYBRID_GENRE_HINTS = ('高武', '玄幻', '历史', '架空', '异能', '灵异', '无限', '诸天')
_MODERN_GENRE_HINTS = ('都市', '现代', '职场', '校园', '悬疑', '规则', '末世')


def resolve_carrier_tier(carrier: str = '', rhythm_mode: str = '', genre: str = '') -> str:
    """Resolve platform/format paragraph carrier: 'mobile' | 'standard' | 'wide'."""
    c = (carrier or '').strip().lower()
    if c in ('mobile', 'phone', 'fanqie', '手机', '移动端', '番茄'):
        return 'mobile'
    if c in ('standard', 'web', 'qidian', 'normal', '常规', '标准', '起点'):
        return 'standard'
    if c in ('wide', 'literary', 'print', 'book', '宽', '宽段', '出版'):
        return 'wide'
    # Legacy v6.x fallback when carrier is omitted in book.yaml
    rm = (rhythm_mode or '').strip().lower()
    if rm == 'slow':
        return 'standard'
    return 'mobile'


def normalize_register(register: str = '', genre: str = '') -> str:
    """Normalize register into 4 orthogonal canonical modes: plain | translated | balanced | archaic."""
    reg = (register or '').strip().lower()
    if reg in ('plain', 'modern', 'colloquial', '白话', '现代'):
        return 'plain'
    if reg in ('translated', 'west', 'cool', 'scifi', '译制', '西幻', '冷峻'):
        return 'translated'
    if reg in ('balanced', 'mid', 'hybrid', '克制', '中档'):
        return 'balanced'
    if reg in ('archaic', 'semi', 'classical', '古意', '半文言'):
        return 'archaic'
    g = (genre or '').strip()
    if any(k in g for k in _ARCHAIC_GENRE_HINTS):
        return 'archaic'
    if any(k in g for k in _TRANSLATED_GENRE_HINTS):
        return 'translated'
    if any(k in g for k in _HYBRID_GENRE_HINTS):
        return 'balanced'
    if any(k in g for k in _MODERN_GENRE_HINTS):
        return 'plain'
    return 'balanced'


def semi_classical_limit(genre: str, register: str = '') -> float:
    """Decoupled 4-tier register semi-classical ceiling (hits per 10k han)."""
    norm = normalize_register(register, genre)
    return {
        'plain': VITALITY_SEMI_MAX_MODERN,
        'translated': VITALITY_SEMI_MAX_TRANSLATED,
        'balanced': VITALITY_SEMI_MAX_DEFAULT,
        'archaic': VITALITY_SEMI_MAX_ARCHAIC,
    }[norm]


def dash_vitality_limit(genre: str, register: str = '') -> float:
    """Relax dash advisory ceiling for translated/sci-fi reasoning prose."""
    return VITALITY_DASH_PER_1K_TRANSLATED if normalize_register(register, genre) == 'translated' else VITALITY_DASH_PER_1K


def expects_warm_heat(rhythm_mode: str = 'fast', genre: str = '', register: str = '') -> bool:
    """Whether low exclamation/modal rates signal 'emotional coldness' drift (only on warm fast-paced tracks)."""
    rm = (rhythm_mode or 'fast').strip().lower()
    norm_reg = normalize_register(register, genre)
    return rm == 'fast' and norm_reg not in ('translated', 'archaic')


# Lightweight static registries & pure deterministic routing helpers (zero I/O, Level-0 DAG)
DOC_REGISTRY: dict[str, dict[str, object]] = {
    'base': {'path': 'references/base.md', 'role': 'writer', 'budget': 3400},
    'opening': {'path': 'references/opening.md', 'role': 'writer', 'budget': 4600},
    'plan': {'path': 'references/plan.md', 'role': 'planner', 'budget': 7200},
    'edit': {'path': 'references/edit.md', 'role': 'editor', 'budget': 4600},
    'production': {'path': 'references/production.md', 'role': 'ops', 'budget': 4000},
    'dispatch': {'path': 'references/dispatch.md', 'role': 'ops', 'budget': 2600},
}

EXAMPLE_CATALOG: tuple[dict[str, object], ...] = (
    {
        'name': 'suspense-game.md',
        'path': 'references/examples/suspense-game.md',
        'label': '证据反转',
        'carrier': 'mobile',
        'genres': ('悬疑', '规则', '无限', '惊悚', '推理', '副本'),
    },
    {
        'name': 'wild-comedy.md',
        'path': 'references/examples/wild-comedy.md',
        'label': '职业错位',
        'carrier': 'mobile',
        'genres': ('都市', '脑洞', '喜剧', '系统', '轻喜', '迪化', '职场'),
    },
    {
        'name': 'epic-spark.md',
        'path': 'references/examples/epic-spark.md',
        'label': '旧物载情',
        'carrier': 'mobile',
        'genres': ('玄幻', '高武', '末世', '修仙', '仙侠', '灾变', '热血'),
    },
    {
        'name': 'history-intrigue.md',
        'path': 'references/examples/history-intrigue.md',
        'label': '利益转向',
        'carrier': 'mobile',
        'genres': ('历史', '权谋', '架空', '古言', '宅斗', '宫斗', '种田', '世情'),
    },
    {
        'name': 'cool-mystery.md',
        'path': 'references/examples/cool-mystery.md',
        'label': '冷峻推演',
        'carrier': 'standard',
        'genres': ('西幻', '奇幻', '蒸汽', '克苏鲁', '科幻', '硬科幻', '神秘'),
    },
)

CODE_SURGERY_MAP: dict[str, str] = {
    'first_order_cliche': '删一阶套话，改用本世界具体实物与感官细节演出压迫（防修成干瘪梗概）',
    'ai_tone_density': '清理翻译腔/播报腔套词，以当下动作、物候与真实体温接手',
    'second_order_density': '压低「猛地/骤然/冷笑/瞬间」，改为连贯物理动作递进',
    'symmetric_cliche': '删高频「不是…而是 / 与其说…不如说」空转句，直出具体选择或代价',
    'dash_dense': '将成对夹注「——」改为逗号、句号或具体动作停顿',
    'para_brick_wall': '按动作、视线、推演转折或对话拆段，对齐 book.yaml carrier 载体舒适带',
    'ai_collapsed_name': '更换 AI 坍缩名，保留既有角色可写入 book.yaml 的 ignore_names',
    'fourth_wall': '删正文内工程章号 Cxxx、元叙事词与作者备注残留',
    'para_thick': '幕末复盘拆厚段，拉回本书 carrier 与 L0 原生样段呼吸',
    'colloq_dehydration': '还原自然语序与口语结构连接，按风味契约补活人呼吸',
    'semi_classical_hardening': '压低非对话半文言密度至当前 register 语域线以下',
    'low_dialogue_share': '核查是否漏双引号，避免连续数十行无外部响应的死寂独白',
    'dash_overuse': '压低单章破折号总密度，常规停顿改回逗号或句号',
    'cliche_cross_repeat': '跨章套话复读换用新感官意象，避免多章重复同一生理套句',
    'excl_overuse': '收紧感叹号密度，只留给真正的情绪引爆点',
    'flavor_clash': '硬破味/穿帮词逐行换成本世界语域词；语境复核词按情境自检，合理引述入 ## 豁免词',
}


def resolve_writing_routing(stage: str, *, substage: str = '') -> dict[str, object]:
    """Return deterministic role, required docs, and physical isolation boundaries for a stage."""
    st = (stage or 'serial').strip().lower()
    sub = (substage or '').strip().lower()
    if st == 'seed':
        return {
            'role': 'planner',
            'required_docs': [DOC_REGISTRY['plan']['path'], DOC_REGISTRY['production']['path']],
            'forbidden_docs': [DOC_REGISTRY['edit']['path'], 'references/examples/'],
        }
    if st == 'debut' and sub == 'lock_pending':
        return {
            'role': 'ops',
            'required_docs': [DOC_REGISTRY['production']['path'], DOC_REGISTRY['opening']['path']],
            'forbidden_docs': [],
        }
    if st == 'debut':
        return {
            'role': 'writer',
            'required_docs': [DOC_REGISTRY['base']['path'], DOC_REGISTRY['opening']['path']],
            'forbidden_docs': [DOC_REGISTRY['edit']['path'], 'references/examples/'],
        }
    if st == 'act_end':
        return {
            'role': 'ops',
            'required_docs': [DOC_REGISTRY['production']['path']],
            'forbidden_docs': [],
        }
    return {
        'role': 'writer',
        'required_docs': [DOC_REGISTRY['base']['path']],
        'forbidden_docs': [DOC_REGISTRY['edit']['path'], 'references/examples/'],
    }


def select_cross_genre_example(genre: str = '', carrier: str = 'mobile') -> dict[str, object]:
    """Select one cross-genre editing example matching carrier when available, excluding same-genre tracks."""
    g = (genre or '').strip()
    target_carrier = resolve_carrier_tier(carrier, genre=g)
    candidates = [
        ex for ex in EXAMPLE_CATALOG
        if not (g and any(tag in g for tag in ex['genres']))  # type: ignore[operator]
    ]
    if not candidates:
        candidates = list(EXAMPLE_CATALOG)
    preferred = [ex for ex in candidates if ex['carrier'] == target_carrier]
    if not preferred and target_carrier == 'wide':
        preferred = [ex for ex in candidates if ex['carrier'] == 'standard']
    chosen = (preferred or candidates)[0]
    return {
        'name': chosen['name'],
        'path': chosen['path'],
        'label': chosen['label'],
        'carrier': chosen['carrier'],
    }


def build_revision_guide(
    blockers: list[dict[str, object]],
    *,
    genre: str = '',
    carrier: str = 'mobile',
) -> dict[str, object]:
    """Build a deterministic Track-1 revision guide with code surgeries and a cross-genre example."""
    fallback_actions = {
        'heading_mismatch': '修正首行章题格式为「# 第N章 章题」',
        'empty': '补全本章有效正文内容后再采用',
        'italics': '清除正文内 Markdown 粗斜体/反引号等排版残留',
        'residue': '清理施工残留、乱码或超长纯分隔线',
        'meta_leak': '删除大纲、写法说明或工程元数据泄漏行',
    }
    surgeries: list[dict[str, str]] = []
    seen: set[str] = set()
    for blk in blockers:
        code = str(blk.get('code') or '').strip()
        if not code or code in seen:
            continue
        seen.add(code)
        action = CODE_SURGERY_MAP.get(code) or fallback_actions.get(code) or str(blk.get('message') or '按行号定位修正硬伤')
        surgeries.append({'code': code, 'action': action})
    return {
        'role': 'editor',
        'required_docs': [str(DOC_REGISTRY['edit']['path']), '设定/风味契约.md'],
        'recommended_example': select_cross_genre_example(genre, carrier),
        'surgeries': surgeries,
        'rule': '每章仅定点修一轮后复跑 adopt；下章写前重读 L0 风味契约与原生样段重置声线',
    }
