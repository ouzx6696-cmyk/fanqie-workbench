"""Single source of truth (SSOT) for hygiene rules, vitality thresholds, diagnostic codes, and config schema."""
from __future__ import annotations

import re

# Active book.yaml schema keys consumed by the CLI (zero zombie config keys)
BOOK_CONFIG_KEYS = (
    'title',
    'genre',
    'rhythm',
    'chapters_dir',
    'daily_target',
    'published_chapter',
    'ignore_names',
)

# Track 1: hard hygiene wordlists and patterns
FIRST_ORDER_CLICHES = (
    '指节发白', '瞳孔微缩', '喉结', '嘴角勾起', '唇角勾起', '唇角一勾', '空气凝固',
    '倒吸', '倒抽一口凉气', '炸了锅', '炸开了锅', '鸦雀无声', '惨白如纸', '呼吸微窒',
)
SECOND_ORDER_CLICHES = (
    '猛地', '猛然', '骤然', '瞬间', '彻底', '冷笑', '冷哼', '挑眉',
    '死死', '眼皮一跳', '刷地白', '刷地发白',
    '从牙缝里挤出', '恰在此时', '差点笑出声', '慢条斯理', '差点乐出声', '双腿一软', '双膝一软',
    '手抖得像筛糠', '筛糠', '嘴角弯起', '唇角弯起', '嘴角弯出', '嘴角扬起', '唇角扬起',
    '心头一震', '心头一颤', '心头一紧', '心头一跳', '心里咯噔', '咯噔一跳', '七上八下', '骨节咔咔',
)
AI_COLLAPSED_NAMES = (
    '陆沉', '林渊', '沈砚', '苏清雪', '顾霆琛', '老周', '老许', '建国', '德海', '阿彪',
    '林小满', '苏小满', '沈小满', '姜小满', '何小满', '冯小满', '陈小满', '周小满',
)
_XIAOMAN_SURNAMES = (
    '赵钱孙李周吴郑王冯陈褚卫蒋沈韩杨朱秦尤许何吕施张孔曹严华金魏陶姜'
    '戚谢邹喻柏水窦章云苏潘葛奚范彭郎鲁韦昌马苗凤花方俞任袁柳唐罗薛雷'
    '贺倪汤殷毕安常于傅齐康余顾孟黄萧尹姚邵汪毛狄宋熊纪舒屈项祝董梁杜'
    '阮季江童颜郭梅盛林钟徐邱高夏蔡田胡凌霍卢莫房丁邓洪左石崔程裴陆'
)
XIAOMAN_NAME_RE = re.compile(rf'[{_XIAOMAN_SURNAMES}]小满')
SYMMETRIC_CLICHE_RE = re.compile(r'不是[^。！？\n]{1,20}而是|与其说[^。！？\n]{1,20}不如说')
FOURTH_WALL_RE = re.compile(
    r'第[一二三四五六七八九十百千万0-9]+(?:章(?!程|节|法|礼|规)|卷(?!宗|帙|轴))'
    r'|上一幕|全书|承接上章|上一章|下一章|过渡水章'
)
PAIRED_DASH_RE = re.compile(r'——[^——\n]{2,40}——')

# Track 2: vitality & anti-drift patterns (anchored on 17-book Tomato market baseline)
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
    'modal_flat',
    'semi_classical_hardening',
    'low_dialogue_share',
)
ALL_DIAGNOSTIC_CODES = HYGIENE_CODES + VITALITY_CODES

# Tolerant dual-track thresholds (avoid false positives across diverse genres)
HYGIENE_SECOND_ORDER_MAX = 3
HYGIENE_PAIRED_DASH_MIN = 3
HYGIENE_BRICK_AVG_FAST = 42.0
HYGIENE_BRICK_AVG_WIDE = 45.0
HYGIENE_BRICK_GT100_PCT = 2.5
HYGIENE_BRICK_GE80_PCT = 25.0

VITALITY_AVG_PARA_FAST = 38.0
VITALITY_AVG_PARA_WIDE = 42.0
VITALITY_STRUCT_MIN = 32.0
VITALITY_MODAL_MIN = 1.0
VITALITY_SEMI_MAX = 25.0
VITALITY_DIALOGUE_MIN = 20.0

DRIFT_AVG_PARA_MIN = 38.0
DRIFT_AVG_PARA_DELTA = 6.0
DRIFT_STRUCT_MAX = 42.0
DRIFT_STRUCT_DELTA = -8.0
DRIFT_MODAL_MAX = 1.2
DRIFT_MODAL_DELTA = -1.0

L0_SAMPLE_AVG_PARA_MAX = 48.0
L0_SAMPLE_STRUCT_MIN = 30.0
