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


def iter_body_paragraphs(body: str, start_line: int = 1) -> tuple[list[tuple[int, str, str, int, bool, bool, bool]], int]:
    """Unified paragraph classifier shared by voice baseline and hygiene checks (Han>0 denominator)."""
    valid_paras: list[tuple[int, str, str, int, bool, bool, bool]] = []
    punct_only_dlg = 0
    for i, line in enumerate(body.split('\n'), start_line):
        stripped = line.strip()
        if not stripped or (stripped[0] in _SCENE_BREAK_LEAD and SCENE_BREAK_RE.match(stripped)) or SEPARATOR_LINE_RE.match(stripped):
            continue
        p_han = count_han(stripped)
        has_dlg_q = any(q in stripped for q in _DLG_OPEN_QUOTES)
        has_ui_box = '【' in stripped and '】' in stripped and bool(UI_INTERACTION_RE.search(stripped))
        if p_han <= 0:
            if has_dlg_q:
                punct_only_dlg += 1
            continue
        is_bare_dlg = False
        if has_dlg_q and stripped.startswith(_DLG_OPEN_QUOTES) and stripped.endswith(_DLG_CLOSE_QUOTES):
            outside = _QUOTED_DLG_RE.sub('', stripped)
            if count_han(outside) == 0:
                is_bare_dlg = True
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
    for i, line in enumerate(body.split('\n'), offset):
        stripped = line.strip()
        if not stripped:
            continue
        c0 = stripped[0]
        if (c0 in _SCENE_BREAK_LEAD and SCENE_BREAK_RE.match(stripped)) or SEPARATOR_LINE_RE.match(stripped):
            continue
        prose_lines.append((i, line, stripped))

    in_multi_dq = False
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

    rec = {'title': title, 'han': size, 'fanqie': fanqie_size, 'hard': hard, 'hints': hints}
    if collect_seams:
        rec['head2'], rec['tail2'], rec['tail3'] = head2, tail2, tail3
    return rec


def check_chapter(text: str, *, expected_n: int | None = None) -> dict[str, Any]:
    return inspect_chapter(text, expected_n=expected_n)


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
