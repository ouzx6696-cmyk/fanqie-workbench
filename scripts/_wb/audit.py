"""Pure single-chapter deterministic inspection: mechanical checks and dual-track hygiene/vitality audit."""
from __future__ import annotations

import collections
import math
import re
from typing import Any

from .common import (
    BOLD,
    INLINE_MARKDOWN_LEAK_RE,
    INLINE_MD_M_RE,
    RESIDUE,
    SCENE_BREAK_RE,
    SEPARATOR_LINE_RE,
    cid,
    count_han,
    count_han_and_fanqie,
    is_ignored_ai_name,
    split_title_with_num,
)
from .flavor import inspect_flavor_clashes
from .rules import (
    AI_NAME_PATTERN,
    AI_TONE_PATTERNS,
    BARE_CID_LEAK_RE,
    CARRIER_THRESHOLDS,
    DASH_RE,
    EXCL_RE,
    FIRST_ORDER_PATTERNS,
    FLAVOR_IMAGERY_RE,
    FLAVOR_REASON_RE,
    FLAVOR_SLANG_RE,
    FOURTH_WALL_RE,
    HYGIENE_AI_TONE_PER_1K,
    HYGIENE_FIRST_ORDER_MIN,
    HYGIENE_PAIRED_DASH_MIN,
    HYGIENE_SECOND_ORDER_PER_1K,
    HYGIENE_SYMMETRIC_MIN,
    HYGIENE_SYMMETRIC_PER_1K,
    INWORLD_BOOK_TITLE_CHAPTER_RE,
    INWORLD_CODE_LINE_RE,
    INWORLD_DOC_PREFIX_RE,
    INWORLD_DOC_SUFFIX_RE,
    JIANGUO_PLACE_RE,
    LUCHEN_IDIOM_RE,
    MODAL_COLLOQ_RE,
    NON_STORY_TITLE_RE,
    PAIRED_DASH_RE,
    SECOND_ORDER_CLICHES,
    SECOND_ORDER_WEIGHTS,
    SEMI_CLASSICAL_RE,
    STRICT_SINGLE_DIVIDER_RE,
    STRUCT_COLLOQ_RE,
    SYMMETRIC_CLICHE_RE,
    UI_INTERACTION_RE,
    VITALITY_DASH_MIN_COUNT,
    VITALITY_DIALOGUE_MIN,
    VITALITY_EXCL_MIN_COUNT,
    VITALITY_EXCL_PER_1K,
    VITALITY_STRUCT_MIN,
    dash_vitality_limit,
    resolve_carrier_tier,
    semi_classical_limit,
)

_TRAILING_SINGLE_QUOTE_RE = re.compile(r"(?:‘[^’。！？!?…\n]{1,30}’|'[^'。！？!?…\n]{1,30}')$")
_TERMINAL_PARA_CHARS = frozenset('。！？!?…—~～·”」』"’)）】》〉：:.*]') | {"'"}
_DANGLING_END_CHARS = frozenset('，,、；;（([“「『')
_SCENE_BREAK_LEAD = frozenset('*＊-※—=~')
_DECORATIVE_SYMBOL_RE = re.compile(r'[△▲▼▽★☆♥♡♛♕√✔✓✕✗✘◆◇●○◎■□♠♣♦]')
_URL_RE = re.compile(r'https?://\S+', re.I)
_HALFWIDTH_PUNCT_MIX_RE = re.compile(
    r'[\u4e00-\u9fff][,!?;:](?!\d)|[,!?;:][\u4e00-\u9fff]|[\u4e00-\u9fff]\.[\u4e00-\u9fff]|[\u4e00-\u9fff]\.(?=\s*(?:$|[”」』"’）)]|\s+[\u4e00-\u9fff]))'
)
_MID_SENTENCE_SPACE_RE = re.compile(r'[\u4e00-\u9fff][ \u3000]+[\u4e00-\u9fff]')
_SPEC_KV_LINE_RE = re.compile(r'^[\u4e00-\u9fff]{1,8}[：:]\s*\S+')
_BARE_DLG_EXEMPT_CTX_RE = re.compile(r'短信|微信|消息|聊天|弹幕|评论|留言|论坛|信上|纸条|信里|念着|齐声|呼喊|口号|播报|广播|屏幕|光幕')
_SHORT_FRAG_EXEMPT_CTX_RE = re.compile(r'系统|面板|属性|列表|清单|弹幕|口号|碑文|铭文|残页|纸条|短信')
_SPEC_LIST_EXEMPT_CTX_RE = re.compile(r'系统|面板|任务|奖励|技能|属性|状态栏|提示|【')
_SYMMETRIC_VARIANT_RE = re.compile(r'不是[^，。！？；\n]{1,14}，\s*是(?!不是|的|吧|吗|呢|谁|哪|什么|因为|为了|否)')
_SEQ_LEAD_RE = re.compile(r'^(?:接着|然后|后来|随后|紧接着)[，,、\s]?')
_COMMON_SURNAME_CHARS = frozenset(
    '赵钱孙李周吴郑王冯陈褚卫蒋沈韩杨朱秦尤许何吕施张孔曹严华金魏陶姜'
    '戚谢邹喻柏水窦章云苏潘葛奚范彭郎鲁韦昌马苗凤花方俞任袁柳唐罗薛雷'
    '贺倪汤殷毕安常于傅齐康余顾孟黄萧尹姚邵汪毛狄宋熊纪舒屈项祝董梁杜'
    '阮季江童颜郭梅盛林钟徐邱高夏蔡田胡凌霍卢莫房丁邓洪左石崔程裴陆'
    '叶阎白侯孟秦段史黎贺龙万段雷钱汤尹易常武乔赖龚文庞樊兰殷施陶洪翟'
)
_CAST_TYPO_NON_NAMES = frozenset({
    '白天', '黑夜', '今天', '明天', '昨天', '秋天', '冬天', '春天', '夏天', '每天', '整天', '半天', '两天', '三天',
    '林间', '林中', '林子', '林木', '林里', '林外', '林边', '山林', '树林', '竹林', '密林', '森林',
    '风声', '风雨', '风雪', '风沙', '月光', '月色', '阳光', '灯光', '火光', '天色', '天空', '天下', '天地',
    '自己', '他们', '她们', '我们', '你们', '那人', '这人', '众人', '旁人', '外人', '熟人', '路人', '老人', '女人', '男人',
    '东西', '事情', '时候', '地方', '声音', '眼睛', '目光', '脸色', '神色', '身影', '背影', '脚步', '手指', '手掌',
    '起来', '下来', '上去', '进去', '进来', '出去', '出来', '过去', '回来', '转身', '起身', '抬头', '低头', '点头', '摇头',
})
_CAST_TYPO_LEFT_CTX = frozenset('，。！？；：、“”「」『』（）()—… \t\n与和跟对向被把给将让从到是见望看盯找问叫喊骂冲了着后而但却可便就才刚又也再正仍已只连替帮')
_CAST_TYPO_RIGHT_CTX = frozenset('，。！？；：、“”「」『』（）()—… \t\n的便就却又也还都只刚一说问笑看盯望走冲站坐抬低转摇点伸拔握抓推拉抱拍打挥拿摸皱冷沉淡轻怒开喊叫骂哭愣僵顿脸眼手心头身')
_CAST_TYPO_CN_NUMS = frozenset('零〇一二两三四五六七八九十百千万半几')
_CAST_TYPO_MEASURE_UNITS = frozenset('贯文两石斗升斤尺尺寸丈里亩步年岁日月天个位名张页条匹头辆')
_CAST_TYPO_CURRENCY_VERBS = frozenset('罚花付掏凑挣赔抵值赏欠借收交铜碎银纹')
_DIVIDER_KIND_LABELS = {
    'stars': '星号(***)',
    'dashes': '短横线(---)',
    'em_dashes': '破折线(——)',
    'equals': '等号(===)',
    'tildes': '波浪线(~~~)',
    'symbols': '符号(※)',
}
_FIRST_ORDER_RE = re.compile('|'.join(FIRST_ORDER_PATTERNS))
_AI_TONE_RE = re.compile('|'.join(AI_TONE_PATTERNS))
_SECOND_ORDER_RE = re.compile('|'.join(re.escape(x) for x in sorted(SECOND_ORDER_CLICHES, key=len, reverse=True)))
_AI_NAMES_RE = re.compile(AI_NAME_PATTERN)
_QUOTED_DLG_RE = re.compile(r'“[^”\n]*”|「[^」\n]*」|『[^』\n]*』|"[^"\n]*"')
_DLG_OPEN_QUOTES = ('“', '「', '『', '"')
_DLG_CLOSE_QUOTES = ('”', '」', '』', '"')


def calc_para_cv(plens: list[int]) -> float:
    n = len(plens)
    if n < 2:
        return 0.0
    mean = sum(plens) / n
    if mean <= 0:
        return 0.0
    var = sum((x - mean) ** 2 for x in plens) / (n - 1)
    return round(math.sqrt(var) / mean, 2)


def _divider_kind(stripped: str) -> str | None:
    if not stripped:
        return None
    if '*' in stripped or '＊' in stripped:
        return 'stars'
    if '※' in stripped:
        return 'symbols'
    if '—' in stripped:
        return 'em_dashes'
    if '=' in stripped:
        return 'equals'
    if '~' in stripped:
        return 'tildes'
    if '-' in stripped or '_' in stripped:
        return 'dashes'
    return None


def _classify_para(stripped: str) -> tuple[int, bool, bool, bool]:
    """Return (han_count, has_dialogue_quote, has_ui_box, is_bare_dialogue)."""
    p_han = count_han(stripped)
    has_dlg_q = any(q in stripped for q in _DLG_OPEN_QUOTES)
    has_ui_box = '【' in stripped and '】' in stripped and bool(UI_INTERACTION_RE.search(stripped))
    is_bare_dlg = False
    if p_han > 0 and has_dlg_q and stripped.startswith(_DLG_OPEN_QUOTES) and stripped.endswith(_DLG_CLOSE_QUOTES):
        outside = _QUOTED_DLG_RE.sub('', stripped)
        if count_han(outside) == 0:
            is_bare_dlg = True
    return p_han, has_dlg_q, has_ui_box, is_bare_dlg


def iter_body_paragraphs(body: str, start_line: int = 1) -> tuple[list[tuple[int, str, str, int, bool, bool, bool]], int]:
    """Unified paragraph classifier shared by voice baseline and hygiene checks (Han>0 denominator)."""
    valid_paras: list[tuple[int, str, str, int, bool, bool, bool]] = []
    punct_only_dlg = 0
    for i, line in enumerate(body.split('\n'), start_line):
        stripped = line.strip()
        if not stripped or (stripped[0] in _SCENE_BREAK_LEAD and SCENE_BREAK_RE.match(stripped)) or SEPARATOR_LINE_RE.match(stripped):
            continue
        p_han, has_dlg_q, has_ui_box, is_bare_dlg = _classify_para(stripped)
        if p_han <= 0:
            if has_dlg_q:
                punct_only_dlg += 1
            continue
        valid_paras.append((i, line, stripped, p_han, has_dlg_q, has_ui_box, is_bare_dlg))
    return valid_paras, punct_only_dlg


def inspect_chapter(
    text: str,
    *,
    collect_seams: bool = False,
    expected_n: int | None = None,
) -> dict[str, Any]:
    """Single-pass deterministic mechanical check (zero literary scoring)."""
    title, body, offset, heading_n = split_title_with_num(text, expected_n=expected_n)
    size, fanqie_size = count_han_and_fanqie(body)
    hard: list[dict[str, Any]] = []
    hints: list[dict[str, Any]] = []
    head2: list[str] = []
    tail2: list[str] = []
    tail3: list[str] = []

    if offset > 1:
        for lead_no, lead_line in enumerate(text.split('\n', offset - 1)[:offset - 1], 1):
            if RESIDUE.search(lead_line):
                hard.append({'line': lead_no, 'type': 'residue', 'message': f'第{lead_no}行疑似施工或乱码残留'})
            if ('**' in lead_line or '__' in lead_line) and BOLD.search(lead_line):
                hints.append({'line': lead_no, 'type': 'bold', 'message': f'第{lead_no}行粗体标记待复核'})
        if expected_n is not None and heading_n is not None and heading_n != expected_n:
            h_line = max(1, offset - 1)
            hints.append({
                'line': h_line,
                'type': 'heading_number_mismatch',
                'message': f'第{h_line}行章题章号（第{heading_n}章）与文件名（{cid(expected_n)}）不一致',
            })

    if not body.strip():
        hard.append({'line': offset, 'type': 'empty', 'message': '空稿'})
        rec: dict[str, Any] = {'title': title, 'han': size, 'fanqie': fanqie_size, 'hard': hard, 'hints': hints}
        if collect_seams:
            rec['head2'], rec['tail2'], rec['tail3'] = head2, tail2, tail3
        return rec

    has_res = bool(RESIDUE.search(body))
    has_bold = ('**' in body or '__' in body) and bool(BOLD.search(body))
    has_md = bool(INLINE_MD_M_RE.search(body))
    chk_dq = '“' in body or '”' in body
    chk_cj = any(ch in body for ch in '「」『』')
    chk_bk = '【' in body or '】' in body
    chk_bm = '《' in body or '》' in body
    chk_sq = '"' in body

    prose_lines: list[tuple[int, str, str]] = []
    divider_kinds: dict[str, int] = {}
    for i, line in enumerate(body.split('\n'), offset):
        stripped = line.strip()
        if not stripped:
            continue
        c0 = stripped[0]
        if (c0 in _SCENE_BREAK_LEAD and SCENE_BREAK_RE.match(stripped)) or SEPARATOR_LINE_RE.match(stripped):
            dk = _divider_kind(stripped)
            if dk and dk not in divider_kinds:
                divider_kinds[dk] = i
            continue
        prose_lines.append((i, line, stripped))

    if len(divider_kinds) >= 2:
        ordered_kinds = sorted(divider_kinds.items(), key=lambda kv: kv[1])
        kind_desc = '、'.join(_DIVIDER_KIND_LABELS.get(k, k) for k, _ in ordered_kinds)
        second_line = ordered_kinds[1][1]
        hints.append({
            'line': second_line,
            'type': 'mixed_dividers',
            'message': f'第{second_line}行起同章混用多种分隔线样式（{kind_desc}），建议全章统一',
        })

    in_multi_dq = False
    dec_hits: list[tuple[int, str]] = []
    hw_hits: list[tuple[int, str]] = []
    sp_hits: list[int] = []
    sym_var_lines: list[int] = []
    bare_run: list[int] = []
    frag_run: list[int] = []
    spec_run: list[int] = []
    seq_lead_run: list[int] = []
    pronoun_stack_hits: list[tuple[int, str, int]] = []

    def _recent_ctx(idx_cur: int, span: int = 2) -> str:
        return ' '.join(prose_lines[j][2] for j in range(max(0, idx_cur - span), idx_cur))

    def _flush_bare(end_start_idx: int) -> None:
        if len(bare_run) >= 4:
            if not _BARE_DLG_EXEMPT_CTX_RE.search(_recent_ctx(end_start_idx)):
                hints.append({
                    'line': bare_run[0],
                    'type': 'bare_dialogue_stack',
                    'message': f'第{bare_run[0]}行起连续 {len(bare_run)} 段纯裸短对话无动作/神态/场景穿插（短信/弹幕/信件/口号可忽略）',
                })
        bare_run.clear()

    def _flush_frag(end_start_idx: int) -> None:
        if len(frag_run) >= 4:
            if not _SHORT_FRAG_EXEMPT_CTX_RE.search(_recent_ctx(end_start_idx)):
                hints.append({
                    'line': frag_run[0],
                    'type': 'short_frag_run',
                    'message': f'第{frag_run[0]}行起连续 {len(frag_run)} 段不足 7 字的碎片成段（系统面板/口号除外）',
                })
        frag_run.clear()

    def _flush_spec(end_start_idx: int) -> None:
        if len(spec_run) >= 4:
            if not _SPEC_LIST_EXEMPT_CTX_RE.search(_recent_ctx(end_start_idx)):
                hints.append({
                    'line': spec_run[0],
                    'type': 'spec_list_block',
                    'message': f'第{spec_run[0]}行起连续 {len(spec_run)} 行疑似参数/条目清单罗列（建议融入动作、观察或对话，系统面板除外）',
                })
        spec_run.clear()

    def _flush_seq_lead() -> None:
        if len(seq_lead_run) >= 3:
            hints.append({
                'line': seq_lead_run[0],
                'type': 'seq_lead_run',
                'message': f'第{seq_lead_run[0]}行起连续 {len(seq_lead_run)} 段以「接着/然后/后来/随后」起头（流水账信号，建议合并过渡直切动作）',
            })
        seq_lead_run.clear()

    bare_start_idx = 0
    frag_start_idx = 0
    spec_start_idx = 0

    for idx_p, (i, line, stripped) in enumerate(prose_lines):
        c0 = stripped[0]
        if collect_seams:
            if len(head2) < 2:
                head2.append(stripped)
            tail2.append(stripped)
            if len(tail2) > 2:
                tail2.pop(0)
            tail3.append(stripped)
            if len(tail3) > 3:
                tail3.pop(0)
        if has_res and RESIDUE.search(line):
            hard.append({'line': i, 'type': 'residue', 'message': f'第{i}行疑似施工或乱码残留'})
        if has_bold and ('**' in line or '__' in line) and BOLD.search(line):
            hints.append({'line': i, 'type': 'bold', 'message': f'第{i}行粗体标记待复核'})
        if has_md and INLINE_MARKDOWN_LEAK_RE.search(line):
            hints.append({'line': i, 'type': 'markdown_leak', 'message': f'第{i}行疑似残留反引号、斜体星号、子标题或Markdown列表符'})

        # V7.2 non-blocking typography & anti-stiffness checks (UI boxes, URLs, tables exempted)
        no_ui = UI_INTERACTION_RE.sub('', stripped)
        no_url = _URL_RE.sub('', no_ui)
        m_dec = _DECORATIVE_SYMBOL_RE.search(no_ui)
        if m_dec:
            dec_hits.append((i, m_dec.group(0)))
        if c0 not in '#>|' and not stripped.startswith(('- ', '* ', '+ ')):
            m_hw = _HALFWIDTH_PUNCT_MIX_RE.search(no_url)
            if m_hw:
                hw_hits.append((i, m_hw.group(0)))
            if '|' not in stripped and _MID_SENTENCE_SPACE_RE.search(no_url):
                sp_hits.append(i)
        if '不是' in stripped and '，' in stripped:
            cliche_spans = [(cm.start(), cm.end()) for cm in SYMMETRIC_CLICHE_RE.finditer(stripped)]
            for vm in _SYMMETRIC_VARIANT_RE.finditer(stripped):
                if not any(s <= vm.start() and vm.end() <= e for s, e in cliche_spans):
                    sym_var_lines.append(i)

        p_han, has_dlg_q, has_ui_box, is_bare_dlg = _classify_para(stripped)
        if is_bare_dlg and not has_ui_box and 0 < p_han <= 22:
            if not bare_run:
                bare_start_idx = idx_p
            bare_run.append(i)
        else:
            _flush_bare(bare_start_idx)

        if (
            not has_dlg_q
            and not has_ui_box
            and 1 <= p_han <= 6
            and c0 not in '#-*+>'
            and ':' not in stripped
            and '：' not in stripped
        ):
            if not frag_run:
                frag_start_idx = idx_p
            frag_run.append(i)
        else:
            _flush_frag(frag_start_idx)

        if not has_ui_box and not has_dlg_q and _SPEC_KV_LINE_RE.match(stripped):
            if not spec_run:
                spec_start_idx = idx_p
            spec_run.append(i)
        else:
            _flush_spec(spec_start_idx)

        if not has_ui_box and not is_bare_dlg and _SEQ_LEAD_RE.match(stripped):
            seq_lead_run.append(i)
        else:
            _flush_seq_lead()

        if not has_ui_box and not is_bare_dlg and p_han >= 35:
            narr_only = _QUOTED_DLG_RE.sub('', stripped)
            if count_han(narr_only) >= 35:
                for pron in ('他', '她'):
                    pc = narr_only.count(pron)
                    if pc >= 4:
                        pronoun_stack_hits.append((i, pron, pc))
                        break

        issue: str | None = None
        dq_open = stripped.count('“') if chk_dq else 0
        dq_close = stripped.count('”') if chk_dq else 0
        dq_unbalanced = False
        if chk_dq and dq_open != dq_close:
            if dq_open == dq_close + 1:
                found_cont = False
                for la in range(idx_p + 1, min(len(prose_lines), idx_p + 6)):
                    la_s = prose_lines[la][2]
                    la_o, la_c = la_s.count('“'), la_s.count('”')
                    if la_c == la_o + 1:
                        found_cont = True
                        break
                    if la_s.startswith('“') and la_o == la_c:
                        found_cont = True
                        break
                    if la_s.startswith('“') and la_o == la_c + 1:
                        found_cont = True
                        break
                    if la_o > 0 or la_c > 0:
                        break
                if found_cont:
                    in_multi_dq = True
                else:
                    in_multi_dq = False
                    dq_unbalanced = True
            elif in_multi_dq and dq_close == dq_open + 1:
                in_multi_dq = False
            else:
                in_multi_dq = False
                dq_unbalanced = True
        elif chk_dq and (dq_open > 0 or dq_close > 0):
            in_multi_dq = False

        if dq_unbalanced:
            issue = '双引号未闭合待复核'
        elif chk_cj and (stripped.count('「') != stripped.count('」') or stripped.count('『') != stripped.count('』')):
            issue = '直角引号未闭合待复核'
        elif chk_bk and stripped.count('【') != stripped.count('】'):
            issue = '方头括号未闭合待复核'
        elif chk_bm and stripped.count('《') != stripped.count('》'):
            issue = '书名号未闭合待复核'
        elif chk_sq and (stripped.count('"') & 1):
            issue = '直引号未闭合待复核'
        else:
            last = stripped[-1]
            if last in _DANGLING_END_CHARS:
                if not (in_multi_dq and last == '；'):
                    issue = '段末疑似切句断腰未收尾'
            elif (last not in _TERMINAL_PARA_CHARS or last in ("'", '’')) and len(stripped) >= 12:
                if any(c in stripped for c in '，,、；;'):
                    if c0 not in '#-*>':
                        probe = _TRAILING_SINGLE_QUOTE_RE.sub('', stripped).rstrip()
                        if probe and probe[-1] not in _TERMINAL_PARA_CHARS and count_han(stripped) >= 12:
                            issue = '段末疑似切句断腰缺终止标点'
        if issue:
            hints.append({'line': i, 'type': 'punct', 'message': f'第{i}行{issue}'})

    _flush_bare(bare_start_idx)
    _flush_frag(frag_start_idx)
    _flush_spec(spec_start_idx)
    _flush_seq_lead()

    for ln, pron, pc in pronoun_stack_hits[:3]:
        hints.append({
            'line': ln,
            'type': 'pronoun_stack',
            'message': f'第{ln}行叙述段出现 {pc} 个「{pron}」，建议复核动作指代是否清晰（必要时换人名或身份标签）',
        })
    if len(pronoun_stack_hits) > 3:
        hints.append({
            'line': pronoun_stack_hits[3][0],
            'type': 'pronoun_stack',
            'message': f'本章另有 {len(pronoun_stack_hits) - 3} 段存在多「他/她」代词堆叠待复核',
        })

    for ln, sym in dec_hits[:5]:
        hints.append({'line': ln, 'type': 'decorative_symbol', 'message': f'第{ln}行含非常规装饰符号「{sym}」，建议删改或换常规标点'})
    if len(dec_hits) > 5:
        hints.append({'line': dec_hits[5][0], 'type': 'decorative_symbol', 'message': f'本章另有 {len(dec_hits) - 5} 行含非常规装饰符号'})
    for ln, snip in hw_hits[:5]:
        hints.append({'line': ln, 'type': 'halfwidth_punct_mix', 'message': f'第{ln}行疑似混用半角标点「{snip}」，建议统一为中文全角标点'})
    if len(hw_hits) > 5:
        hints.append({'line': hw_hits[5][0], 'type': 'halfwidth_punct_mix', 'message': f'本章另有 {len(hw_hits) - 5} 行疑似混用半角标点'})
    if sp_hits:
        sample_sp = ','.join(str(x) for x in sp_hits[:5])
        extra_sp = f'（共 {len(sp_hits)} 行）' if len(sp_hits) > 5 else ''
        hints.append({'line': sp_hits[0], 'type': 'mid_sentence_space', 'message': f'第{sample_sp}行中文句中疑似夹杂多余空格{extra_sp}'})
    if len(sym_var_lines) >= 3:
        sample_sv = ','.join(str(x) for x in sorted(set(sym_var_lines))[:6])
        hints.append({
            'line': sym_var_lines[0],
            'type': 'symmetric_variant',
            'message': f'「不是…，是…」变体句式出现 {len(sym_var_lines)} 次（行 {sample_sv}），建议复核是否过度工整',
        })

    rec = {'title': title, 'han': size, 'fanqie': fanqie_size, 'hard': hard, 'hints': hints}
    if collect_seams:
        rec['head2'], rec['tail2'], rec['tail3'] = head2, tail2, tail3
    return rec


def check_chapter(text: str, *, expected_n: int | None = None) -> dict[str, Any]:
    return inspect_chapter(text, expected_n=expected_n)


def inspect_cast_name_typos(
    text: str,
    cast_names: tuple[str, ...] | list[str],
    *,
    ignore_names: set[str] | None = None,
    expected_n: int | None = None,
) -> list[dict[str, Any]]:
    """Detect likely 1-char spelling drifts against canonical 2-3 Han character names from 设定/人物.md."""
    canonical = [n.strip() for n in cast_names if 2 <= len(n.strip()) <= 3 and re.fullmatch(r'[\u4e00-\u9fff]{2,3}', n.strip())]
    if not canonical:
        return []
    known_set = set(canonical) | {x.strip() for x in (ignore_names or set()) if x.strip()}
    _, body, offset, _ = split_title_with_num(text, expected_n=expected_n)
    if not body.strip():
        return []

    patterns: list[tuple[str, re.Pattern[str]]] = []
    for name in canonical:
        if len(name) == 3:
            a, b, c = name[0], name[1], name[2]
            pat = re.compile(
                rf'(?:{re.escape(a + b)}[\u4e00-\u9fff]|{re.escape(a)}[\u4e00-\u9fff]{re.escape(c)}|[\u4e00-\u9fff]{re.escape(b + c)})'
            )
            patterns.append((name, pat))
        elif len(name) == 2 and name[0] in _COMMON_SURNAME_CHARS:
            a, b = name[0], name[1]
            pat = re.compile(rf'(?:{re.escape(a)}[\u4e00-\u9fff]|[\u4e00-\u9fff]{re.escape(b)})')
            patterns.append((name, pat))

    if not patterns:
        return []

    found: dict[tuple[str, str], list[int]] = {}
    for line_no, line in enumerate(body.split('\n'), offset):
        if not line.strip():
            continue
        clean_ln = UI_INTERACTION_RE.sub('', line)
        ln_len = len(clean_ln)
        for name, pat in patterns:
            for m in pat.finditer(clean_ln):
                cand = m.group(0)
                if cand in known_set or cand in _CAST_TYPO_NON_NAMES:
                    continue
                left_ch = clean_ln[m.start() - 1] if m.start() > 0 else '\n'
                right_ch = clean_ln[m.end()] if m.end() < ln_len else '\n'
                # Skip currency / measure quantities such as "罚钱二十贯" vs "钱二狗"
                if (
                    cand[0] in '钱银铜米粮'
                    and all(ch in _CAST_TYPO_CN_NUMS for ch in cand[1:])
                    and (right_ch in _CAST_TYPO_MEASURE_UNITS or left_ch in _CAST_TYPO_CURRENCY_VERBS)
                ):
                    continue
                if len(name) == 2:
                    if cand[0] not in _COMMON_SURNAME_CHARS:
                        continue
                    if left_ch not in _CAST_TYPO_LEFT_CTX or right_ch not in _CAST_TYPO_RIGHT_CTX:
                        continue
                    if cand[1] in '的了着过在是和与不没也又都就还很太更最只这那他她它我你':
                        continue
                else:
                    if cand[0] != name[0] and cand[0] not in _COMMON_SURNAME_CHARS:
                        continue
                # Avoid partial match inside a longer known character name
                window = clean_ln[max(0, m.start() - 1):min(ln_len, m.end() + 1)]
                if any(kn in window for kn in known_set if len(kn) >= len(cand)):
                    continue
                found.setdefault((cand, name), []).append(line_no)

    hints: list[dict[str, Any]] = []
    for (cand, name), lns in list(found.items())[:5]:
        uniq = sorted(set(lns))
        sample = ','.join(str(x) for x in uniq[:4])
        hints.append({
            'line': uniq[0],
            'type': 'cast_name_typo',
            'match': cand,
            'expected': name,
            'message': f'第{sample}行疑似人名微漂移「{cand}」（与人物卡「{name}」仅差 1 字，如为新角色可入人物卡或 ignore_names）',
        })
    return hints


def _is_luchen_idiom_hit(text: str, m: re.Match[str]) -> bool:
    if m.group(0) != '陆沉':
        return False
    return any(im.start() <= m.start() and m.end() <= im.end() for im in LUCHEN_IDIOM_RE.finditer(text))


def _is_jianguo_place_hit(text: str, m: re.Match[str]) -> bool:
    if m.group(0) != '建国':
        return False
    return any(jm.start() <= m.start() and m.end() <= jm.end() for jm in JIANGUO_PLACE_RE.finditer(text))


def _is_inworld_doc_chapter(line: str, m: re.Match[str]) -> bool:
    """Exempt in-universe laws, regulations, or books citing '第X章/卷'."""
    tok = m.group(0).strip()
    if not tok.startswith('第'):
        return False
    if any(bm.start() <= m.start() and m.end() <= bm.end() for bm in INWORLD_BOOK_TITLE_CHAPTER_RE.finditer(line)):
        return True
    prefix = line[:m.start()]
    suffix = line[m.end():]
    return bool(INWORLD_DOC_PREFIX_RE.search(prefix) or INWORLD_DOC_SUFFIX_RE.match(suffix))


def inspect_hygiene(
    text: str,
    *,
    ignore_names: set[str] | None = None,
    carrier: str = '',
    rhythm_mode: str = 'fast',
    genre: str = '',
    register: str = '',
    expected_n: int | None = None,
    strict_single: bool = False,
    banned_terms: tuple[str, ...] | list[str] = (),
    watch_terms: tuple[str, ...] | list[str] = (),
    exempt_terms: tuple[str, ...] | list[str] = (),
) -> dict[str, Any]:
    """Dual-track deterministic audit emitting canonical 16 diagnostic codes, flavor clashes, and observational texture."""
    title, body, offset, _ = split_title_with_num(text, expected_n=expected_n)
    ignored = ignore_names or set()
    is_non_story = bool(title and NON_STORY_TITLE_RE.search(title))
    issues: list[dict[str, Any]] = []
    fo_hits: list[dict[str, Any]] = []
    ai_tone_hits: list[dict[str, Any]] = []
    sym_hits: list[dict[str, Any]] = []
    strict_single_hits: list[dict[str, Any]] = []
    para_hans: list[int] = []

    if title:
        title_line = max(1, offset - 1)
        for m in _FIRST_ORDER_RE.finditer(title):
            fo_hits.append({'line': title_line, 'code': 'first_order_cliche', 'match': m.group(0), 'message': f'章题命中一阶套话「{m.group(0)}」'})
            if strict_single:
                strict_single_hits.append({'line': title_line, 'kind': 'first_order_cliche', 'match': m.group(0), 'message': f'第{title_line}行章题单处命中「{m.group(0)}」'})
        for m in _AI_NAMES_RE.finditer(title):
            if not is_ignored_ai_name(m.group(0), ignored) and not _is_luchen_idiom_hit(title, m) and not _is_jianguo_place_hit(title, m):
                issues.append({'line': title_line, 'code': 'ai_collapsed_name', 'match': m.group(0), 'message': f'章题命中 AI 坍缩名「{m.group(0)}」'})
        if not is_non_story:
            for m in FOURTH_WALL_RE.finditer(title):
                issues.append({'line': title_line, 'code': 'fourth_wall', 'match': m.group(0), 'message': f'章题疑似破第四面墙「{m.group(0)}」'})

    has_fo = bool(_FIRST_ORDER_RE.search(body))
    has_tone = bool(_AI_TONE_RE.search(body))
    has_so = bool(_SECOND_ORDER_RE.search(body))
    has_sym = bool(SYMMETRIC_CLICHE_RE.search(body))
    has_ai_name = bool(_AI_NAMES_RE.search(body))
    has_fw = (not is_non_story) and bool(FOURTH_WALL_RE.search(body))
    has_bare_cid = (not is_non_story) and bool(BARE_CID_LEAK_RE.search(body))

    sec2_counts: collections.Counter[str] = collections.Counter()
    sec2_lines: list[int] = []
    dialogue_lines = 0
    ui_lines = 0
    interactive_lines = 0

    if strict_single:
        for i, line in enumerate(body.split('\n'), offset):
            if STRICT_SINGLE_DIVIDER_RE.match(line):
                strict_single_hits.append({'line': i, 'kind': 'scene_divider_stars', 'match': line.strip(), 'message': f'第{i}行存在「{line.strip()}」分隔符'})

    valid_paras, punct_only_dialogue_lines = iter_body_paragraphs(body, start_line=offset)
    for i, line, _, p_han, has_dlg_q, has_ui_box, _ in valid_paras:
        para_hans.append(p_han)
        if has_dlg_q:
            dialogue_lines += 1
        if has_ui_box:
            ui_lines += 1
        if has_dlg_q or has_ui_box:
            interactive_lines += 1
        if has_fo:
            for m in _FIRST_ORDER_RE.finditer(line):
                fo_hits.append({'line': i, 'code': 'first_order_cliche', 'match': m.group(0), 'message': f'第{i}行命中一阶套话「{m.group(0)}」'})
                if strict_single:
                    strict_single_hits.append({'line': i, 'kind': 'first_order_cliche', 'match': m.group(0), 'message': f'第{i}行单处命中一阶套话「{m.group(0)}」'})
        if has_tone:
            for m in _AI_TONE_RE.finditer(line):
                ai_tone_hits.append({'line': i, 'match': m.group(0)})
                if strict_single:
                    strict_single_hits.append({'line': i, 'kind': 'ai_tone', 'match': m.group(0), 'message': f'第{i}行单处命中 AI 腔「{m.group(0)}」'})
        if has_so:
            for m in _SECOND_ORDER_RE.finditer(line):
                sec2_counts[m.group(0)] += 1
                sec2_lines.append(i)
        if has_sym:
            for m in SYMMETRIC_CLICHE_RE.finditer(line):
                sym_hits.append({'line': i, 'code': 'symmetric_cliche', 'match': m.group(0), 'message': f'第{i}行命中对称解释句「{m.group(0)}」'})
        if has_ai_name:
            for m in _AI_NAMES_RE.finditer(line):
                if not is_ignored_ai_name(m.group(0), ignored) and not _is_luchen_idiom_hit(line, m) and not _is_jianguo_place_hit(line, m):
                    issues.append({'line': i, 'code': 'ai_collapsed_name', 'match': m.group(0), 'message': f'第{i}行命中 AI 坍缩名「{m.group(0)}」'})
        fw_spans: list[tuple[int, int]] = []
        if has_fw:
            for m in FOURTH_WALL_RE.finditer(line):
                if _is_inworld_doc_chapter(line, m):
                    continue
                fw_spans.append((m.start(), m.end()))
                issues.append({'line': i, 'code': 'fourth_wall', 'match': m.group(0).strip(), 'message': f'第{i}行正文疑似破第四面墙「{m.group(0).strip()}」'})
        if has_bare_cid and not INWORLD_CODE_LINE_RE.search(line):
            for m in BARE_CID_LEAK_RE.finditer(line):
                if any(s <= m.start() and m.end() <= e for s, e in fw_spans):
                    continue
                issues.append({'line': i, 'code': 'fourth_wall', 'match': m.group(0).strip(), 'message': f'第{i}行正文疑似残留工程章号「{m.group(0).strip()}」'})

    p_cnt = len(para_hans)
    tot_body_han = sum(para_hans)

    if len(fo_hits) >= HYGIENE_FIRST_ORDER_MIN:
        issues.extend(fo_hits)
    if len(sym_hits) >= HYGIENE_SYMMETRIC_MIN:
        sym_per_1k = (len(sym_hits) * 1000.0 / tot_body_han) if tot_body_han else float(len(sym_hits))
        if sym_per_1k >= HYGIENE_SYMMETRIC_PER_1K:
            issues.extend(sym_hits)

    sec2_total = sum(sec2_counts.values())
    sec2_weighted = sum(SECOND_ORDER_WEIGHTS.get(w, 1.0) * c for w, c in sec2_counts.items())
    sec2_per_1k = round(sec2_weighted * 1000.0 / tot_body_han, 2) if tot_body_han else 0.0
    tone_total = len(fo_hits) + len(ai_tone_hits)
    ai_tone_per_1k = round(tone_total * 1000.0 / tot_body_han, 2) if tot_body_han else 0.0

    if tot_body_han > 0 and sec2_per_1k >= HYGIENE_SECOND_ORDER_PER_1K and sec2_weighted >= 2.0:
        top_desc = '、'.join(f'{w}×{c}' for w, c in sec2_counts.most_common(5))
        uniq_lines = sorted(set(sec2_lines))
        issues.append({
            'line': uniq_lines[0] if uniq_lines else 0,
            'lines': uniq_lines[:20],
            'code': 'second_order_density',
            'total': sec2_total,
            'weighted': round(sec2_weighted, 2),
            'per_1k': sec2_per_1k,
            'counts': dict(sec2_counts.most_common()),
            'message': f'二阶词密度偏高（{sec2_per_1k}/千字，共 {sec2_total} 次：{top_desc}；行 {",".join(str(x) for x in uniq_lines[:6])}）',
        })

    if tot_body_han > 0 and ai_tone_per_1k >= HYGIENE_AI_TONE_PER_1K and tone_total >= 2:
        combined_hits = fo_hits + ai_tone_hits
        hit_lines = sorted({h['line'] for h in combined_hits})
        sample_matches = list(dict.fromkeys(h['match'] for h in combined_hits))[:6]
        issues.append({
            'line': hit_lines[0] if hit_lines else 0,
            'lines': hit_lines[:20],
            'code': 'ai_tone_density',
            'total': tone_total,
            'per_1k': ai_tone_per_1k,
            'matches': sample_matches,
            'message': f'AI 腔调词偏密（{ai_tone_per_1k}/千字，共 {tone_total} 处：{"、".join(sample_matches)}）',
        })

    avg_p = round(tot_body_han / p_cnt, 1) if p_cnt else 0.0
    para_cv = calc_para_cv(para_hans)
    le15_pct = round(sum(1 for h in para_hans if h <= 15) * 100.0 / p_cnt, 1) if p_cnt else 0.0
    le40_pct = round(sum(1 for h in para_hans if h <= 40) * 100.0 / p_cnt, 1) if p_cnt else 0.0
    ultra_long_pct = round(sum(1 for h in para_hans if h >= 80) * 100.0 / p_cnt, 1) if p_cnt else 0.0
    gt100_pct = round(sum(1 for h in para_hans if h > 100) * 100.0 / p_cnt, 1) if p_cnt else 0.0
    dialogue_para_pct = round(dialogue_lines * 100.0 / p_cnt, 1) if p_cnt else 0.0
    ui_para_pct = round(ui_lines * 100.0 / p_cnt, 1) if p_cnt else 0.0
    interactive_para_pct = round(interactive_lines * 100.0 / p_cnt, 1) if p_cnt else 0.0
    prose_no_dividers = '\n'.join(
        ln for ln in body.splitlines()
        if not SCENE_BREAK_RE.match(ln) and not SEPARATOR_LINE_RE.match(ln)
    )
    paired_dash_cnt = len(PAIRED_DASH_RE.findall(prose_no_dividers))
    dash_cnt = len(DASH_RE.findall(prose_no_dividers))
    dash_per_1k = round(dash_cnt * 1000.0 / tot_body_han, 2) if tot_body_han else 0.0
    excl_cnt = len(EXCL_RE.findall(prose_no_dividers))
    excl_per_1k = round(excl_cnt * 1000.0 / tot_body_han, 2) if tot_body_han else 0.0

    struct_per_1k = round(len(STRUCT_COLLOQ_RE.findall(body)) * 1000.0 / tot_body_han, 1) if tot_body_han else 0.0
    modal_per_1k = round(len(MODAL_COLLOQ_RE.findall(body)) * 1000.0 / tot_body_han, 2) if tot_body_han else 0.0
    narration_only = _QUOTED_DLG_RE.sub('', body)
    semi_per_10k = round(len(SEMI_CLASSICAL_RE.findall(narration_only)) * 10000.0 / tot_body_han, 1) if tot_body_han else 0.0
    reason_per_10k = round(len(FLAVOR_REASON_RE.findall(body)) * 10000.0 / tot_body_han, 1) if tot_body_han else 0.0
    imagery_per_10k = round(len(FLAVOR_IMAGERY_RE.findall(body)) * 10000.0 / tot_body_han, 1) if tot_body_han else 0.0
    slang_per_10k = round(len(FLAVOR_SLANG_RE.findall(body)) * 10000.0 / tot_body_han, 1) if tot_body_han else 0.0

    # Track 1 (hard hygiene; gates exit code when --strict) — carrier-decoupled paragraph ceilings
    carrier_tier = resolve_carrier_tier(carrier, rhythm_mode, genre)
    ct = CARRIER_THRESHOLDS[carrier_tier]
    brick_long_han = int(ct['brick_long_han'])
    brick_long_pct = round(sum(1 for h in para_hans if h > brick_long_han) * 100.0 / p_cnt, 1) if p_cnt else 0.0
    brick_triggered = (
        tot_body_han >= 400
        and p_cnt >= 3
        and (
            avg_p > ct['brick_avg']
            or brick_long_pct > ct['brick_long_pct']
            or gt100_pct > ct['brick_gt100_pct']
            or ultra_long_pct > ct['brick_ge80_pct']
        )
    )
    if brick_triggered:
        issues.append({
            'line': 0,
            'code': 'para_brick_wall',
            'carrier_tier': carrier_tier,
            'avg_para_han': avg_p,
            'gt100_para_pct': gt100_pct,
            'ultra_long_para_pct': ultra_long_pct,
            'message': f'极端砖块预警（{carrier_tier} 档｜段均 {avg_p} 字，>{brick_long_han}字占 {brick_long_pct}%，>100字占 {gt100_pct}%，≥80字占 {ultra_long_pct}%）',
        })
    if paired_dash_cnt >= HYGIENE_PAIRED_DASH_MIN:
        issues.append({
            'line': 0,
            'code': 'dash_dense',
            'paired_dash_count': paired_dash_cnt,
            'message': f'成对夹注破折号偏密（本章 {paired_dash_cnt} 对；正常对话打断与音效不限）',
        })

    # Track 2 (advisory vitality & per-book flavor hints; never blocks default --strict)
    vitality_hints: list[dict[str, Any]] = []
    flavor_clashes: list[dict[str, Any]] = []
    if banned_terms or watch_terms:
        if title:
            title_clashes = inspect_flavor_clashes(
                title, banned_terms, watch_terms=watch_terms, exempt_terms=exempt_terms, start_line=max(1, offset - 1),
            )
            for tc in title_clashes:
                if tc.get('severity') == 'watch':
                    tc['message'] = f'章题命中语境复核词「{tc["match"]}」（审词不禁用，请核对语境）'
                else:
                    tc['message'] = f'章题命中本书破味词「{tc["match"]}」'
            flavor_clashes.extend(title_clashes)
        flavor_clashes.extend(
            inspect_flavor_clashes(body, banned_terms, watch_terms=watch_terms, exempt_terms=exempt_terms, start_line=offset),
        )
        vitality_hints.extend(flavor_clashes)

    semi_cap = semi_classical_limit(genre, register)
    dash_cap = dash_vitality_limit(genre, register)
    if tot_body_han >= 800:
        rm_low = (rhythm_mode or 'fast').strip().lower()
        avg_para_warn = ct['thick_avg_fast'] if rm_low == 'fast' else ct['thick_avg_steady']
        if p_cnt >= 3 and not brick_triggered and avg_p > avg_para_warn:
            vitality_hints.append({
                'code': 'para_thick',
                'value': avg_p,
                'message': f'段均偏厚（{avg_p} 字，{carrier_tier} 载体告警线 {int(avg_para_warn)}）',
            })
        if struct_per_1k < VITALITY_STRUCT_MIN:
            vitality_hints.append({
                'code': 'colloq_dehydration',
                'value': struct_per_1k,
                'message': f'口语结构偏干（的/了/着 {struct_per_1k}/千字，告警线 {int(VITALITY_STRUCT_MIN)}）',
            })
        if semi_per_10k > semi_cap:
            vitality_hints.append({
                'code': 'semi_classical_hardening',
                'value': semi_per_10k,
                'message': f'非对话半文言压词偏高（{semi_per_10k}/万字，当前语域告警线 {int(semi_cap)}）',
            })
        if p_cnt >= 10 and interactive_para_pct < VITALITY_DIALOGUE_MIN:
            vitality_hints.append({
                'code': 'low_dialogue_share',
                'value': interactive_para_pct,
                'message': f'对话/交互段偏少（{interactive_para_pct}%，告警线 {int(VITALITY_DIALOGUE_MIN)}%）',
            })
        if dash_per_1k > dash_cap and dash_cnt >= VITALITY_DASH_MIN_COUNT:
            vitality_hints.append({
                'code': 'dash_overuse',
                'value': dash_per_1k,
                'count': dash_cnt,
                'message': f'破折号偏密（{dash_per_1k}/千字，共 {dash_cnt} 处；告警线 {dash_cap}/千）',
            })
        if excl_per_1k > VITALITY_EXCL_PER_1K and excl_cnt >= VITALITY_EXCL_MIN_COUNT:
            vitality_hints.append({
                'code': 'excl_overuse',
                'value': excl_per_1k,
                'count': excl_cnt,
                'message': f'感叹号过密（{excl_per_1k}/千字，共 {excl_cnt} 处；告警线 {int(VITALITY_EXCL_PER_1K)}/千）',
            })

    rhythm = {
        'carrier_tier': carrier_tier,
        'para_count': p_cnt,
        'avg_para_han': avg_p,
        'para_cv': para_cv,
        'le15_para_pct': le15_pct,
        'le40_para_pct': le40_pct,
        'ultra_long_para_pct': ultra_long_pct,
        'gt100_para_pct': gt100_pct,
        'dialogue_para_pct': dialogue_para_pct,
        'ui_para_pct': ui_para_pct,
        'interactive_para_pct': interactive_para_pct,
        'punct_only_dialogue_lines': punct_only_dialogue_lines,
        'struct_colloq_per_1k': struct_per_1k,
        'modal_colloq_per_1k': modal_per_1k,
        'semi_classical_per_10k': semi_per_10k,
        'reason_per_10k': reason_per_10k,
        'imagery_per_10k': imagery_per_10k,
        'slang_per_10k': slang_per_10k,
        'second_order_count': sec2_total,
        'second_order_per_1k': sec2_per_1k,
        'ai_tone_per_1k': ai_tone_per_1k,
        'paired_dash_count': paired_dash_cnt,
        'dash_per_1k': dash_per_1k,
        'excl_count': excl_cnt,
        'excl_per_1k': excl_per_1k,
    }
    fo_unique = sorted({h['match'] for h in fo_hits})
    res_hyg: dict[str, Any] = {
        'issues': issues,
        'vitality_hints': vitality_hints,
        'flavor_clashes': flavor_clashes,
        'rhythm': rhythm,
        'first_order_matches': fo_unique,
    }
    if strict_single:
        res_hyg['strict_single_hits'] = strict_single_hits
    return res_hyg
