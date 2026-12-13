"""Single source of truth (SSOT) for hygiene rules, vitality thresholds, diagnostic codes, and config schema."""
from __future__ import annotations

import re

# Active book.yaml schema keys consumed by the CLI (zero zombie config keys)
BOOK_CONFIG_KEYS = (
    'title',
    'genre',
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

# Track 1: hard hygiene patterns and wordlists (recalibrated against 24 hit novels + S17 4-track stress test)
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
# Canonical readable reference list (kept for backwards compatibility)
FIRST_ORDER_CLICHES = (
    '指节发白', '瞳孔微缩', '喉结滚动', '嘴角勾起一抹', '唇角勾起', '唇角一勾', '空气凝固',
    '倒吸一口凉气', '倒抽一口凉气', '炸了锅', '炸开了锅', '鸦雀无声', '惨白如纸', '呼吸微窒',
)

# High-precision AI-tone phrase patterns (each <= 1.6% coverage on human corpus)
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

# Second-order density wordlist (human-dominant words removed; common transitional words down-weighted)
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

# Canonical diagnostic codes (Code-ID contract verified against references/edit.md)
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
)
ALL_DIAGNOSTIC_CODES = HYGIENE_CODES + VITALITY_CODES

# Recalibrated dual-track thresholds (SSOT referenced by CLI & docs)
HYGIENE_FIRST_ORDER_MIN = 2
HYGIENE_AI_TONE_PER_1K = 1.5
HYGIENE_SECOND_ORDER_PER_1K = 3.0
HYGIENE_SYMMETRIC_MIN = 3
HYGIENE_SYMMETRIC_PER_1K = 1.0
HYGIENE_PAIRED_DASH_MIN = 3
HYGIENE_BRICK_AVG_FAST = 55.0
HYGIENE_BRICK_AVG_WIDE = 60.0
HYGIENE_BRICK_GT100_PCT = 15.0
HYGIENE_BRICK_GE80_PCT = 40.0

VITALITY_AVG_PARA_FAST = 38.0
VITALITY_AVG_PARA_MID = 42.0
VITALITY_AVG_PARA_WIDE = 52.0
VITALITY_WIDE_GE80_AVG_MIN = 42.0
VITALITY_WIDE_GE80_PCT = 14.0
VITALITY_STRUCT_MIN = 25.0
VITALITY_SEMI_MAX_MODERN = 15.0
VITALITY_SEMI_MAX_DEFAULT = 40.0
VITALITY_SEMI_MAX_ARCHAIC = 80.0
VITALITY_DIALOGUE_MIN = 10.0
VITALITY_DASH_PER_1K = 3.5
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

DRIFT_AVG_PARA_MIN_FAST = 30.0
DRIFT_AVG_PARA_MIN_MID = 35.0
DRIFT_AVG_PARA_MIN_WIDE = 40.0
DRIFT_AVG_PARA_DELTA = 5.0
DRIFT_AVG_PARA_REL_RATIO = 0.20
DRIFT_REL_RISE_RATIO = 0.40
DRIFT_REL_FLOOR_FAST = 24.0
DRIFT_REL_FLOOR_MID = 30.0
DRIFT_REL_FLOOR_WIDE = 30.0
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

L0_SAMPLE_AVG_PARA_MAX = 46.0
L0_SAMPLE_STRUCT_MIN = 25.0

CHAPTER_SHORT_HINT_FANQIE = 1000
CHAPTER_WORDS_TOLERANCE = 0.30

_ARCHAIC_GENRE_HINTS = ('修仙', '仙侠', '古言', '古风', '宫斗', '宅斗', '古典', '武侠', '种田', '世情')
_HYBRID_GENRE_HINTS = ('高武', '玄幻', '奇幻', '历史', '架空', '异能', '灵异', '克苏鲁', '无限', '诸天')
_MODERN_GENRE_HINTS = ('都市', '现代', '职场', '校园', '悬疑', '规则', '科幻', '末世')
WIDE_PARA_GENRE_HINTS = ('历史', '古风', '古言', '世情')


def resolve_rhythm_tier(rhythm_mode: str, genre: str = '') -> str:
    """Single source of truth mapping (rhythm, genre) to 'fast' | 'mid' | 'wide' paragraph tiers."""
    rm = (rhythm_mode or '').strip().lower()
    g = (genre or '').strip()
    if rm == 'slow' or any(k in g for k in WIDE_PARA_GENRE_HINTS):
        return 'wide'
    if rm in ('steady', 'layered'):
        return 'mid'
    return 'fast'


def semi_classical_limit(genre: str, register: str = '') -> float:
    """Decoupled register override (plain/balanced/semi) with genre-tiered fallback (hits per 10k han)."""
    reg = (register or '').strip().lower()
    if reg in ('plain', 'modern', 'colloquial', '白话', '现代'):
        return VITALITY_SEMI_MAX_MODERN
    if reg in ('balanced', 'mid', 'hybrid', '克制', '中档'):
        return VITALITY_SEMI_MAX_DEFAULT
    if reg in ('semi', 'archaic', 'classical', '古意', '半文言'):
        return VITALITY_SEMI_MAX_ARCHAIC
    g = (genre or '').strip()
    if any(k in g for k in _ARCHAIC_GENRE_HINTS):
        return VITALITY_SEMI_MAX_ARCHAIC
    if any(k in g for k in _HYBRID_GENRE_HINTS):
        return VITALITY_SEMI_MAX_DEFAULT
    if any(k in g for k in _MODERN_GENRE_HINTS):
        return VITALITY_SEMI_MAX_MODERN
    return VITALITY_SEMI_MAX_DEFAULT
