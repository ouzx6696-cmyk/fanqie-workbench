"""Deterministic inspection commands: stats, mechanical check, seams, hygiene, and pre-merge."""
from __future__ import annotations

import collections
import json
import math
import re
from pathlib import Path
from typing import Any

from .common import (
    BOLD,
    INLINE_MARKDOWN_LEAK_RE,
    INLINE_MD_M_RE,
    RESIDUE,
    SCENE_BREAK_RE,
    SCHEMA_VERSION,
    SEPARATOR_LINE_RE,
    WorkbenchError,
    cid,
    count_han,
    count_han_and_fanqie,
    extract_h2_section,
    find_suffix_chapter_files,
    in_book,
    is_default_chapters_dir,
    is_ignored_ai_name,
    load_book_config,
    parse_chapter_words_band,
    parse_ignore_names,
    range_list,
    read,
    resolve_chapters_dir,
    scan_chapters,
    short_ranges,
    span,
    split_markdown_sections,
    split_title,
    split_title_with_num,
)
from .rules import (
    AI_NAME_PATTERN,
    AI_TONE_PATTERNS,
    ALL_DIAGNOSTIC_CODES,
    ARCHIVED_CAST_H2_TITLES,
    BARE_CID_LEAK_RE,
    CHAPTER_SHORT_HINT_FANQIE,
    CROSS_CLICHE_MIN_CHAPTERS,
    CROSS_CLICHE_WINDOW,
    DASH_RE,
    DRIFT_AVG_PARA_DELTA,
    DRIFT_AVG_PARA_MIN_FAST,
    DRIFT_AVG_PARA_MIN_MID,
    DRIFT_AVG_PARA_MIN_WIDE,
    DRIFT_AVG_PARA_REL_RATIO,
    DRIFT_BIMODAL_CV_MIN,
    DRIFT_BIMODAL_GE80_MIN,
    DRIFT_BIMODAL_LE15_MIN,
    DRIFT_BIMODAL_MIN_CHAPTERS,
    DRIFT_COLD_EXCL_MAX,
    DRIFT_COLD_MIN_CHAPTERS,
    DRIFT_COLD_MODAL_DROP_RATIO,
    DRIFT_COLD_MODAL_EXCL_MAX,
    DRIFT_COLD_MODAL_MAX,
    DRIFT_FLAT_AVG_PARA_MIN,
    DRIFT_FLAT_CH_SD_MAX,
    DRIFT_FLAT_CV_MAX,
    DRIFT_FLAT_MIN_CHAPTERS,
    DRIFT_MODAL_DELTA,
    DRIFT_MODAL_MAX,
    DRIFT_REL_FLOOR_FAST,
    DRIFT_REL_FLOOR_MID,
    DRIFT_REL_FLOOR_WIDE,
    DRIFT_REL_RISE_RATIO,
    DRIFT_STRUCT_DELTA,
    DRIFT_STRUCT_MAX,
    EXCL_RE,
    FIRST_ORDER_PATTERNS,
    FOURTH_WALL_RE,
    HYGIENE_AI_TONE_PER_1K,
    HYGIENE_BRICK_AVG_FAST,
    HYGIENE_BRICK_AVG_WIDE,
    HYGIENE_BRICK_GE80_PCT,
    HYGIENE_BRICK_GT100_PCT,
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
    LIBRARY_MAX_ACTIVE_CAST,
    LIBRARY_MAX_ACTIVE_RULES,
    LIBRARY_MAX_HOT_STATE_LINES,
    LIBRARY_MAX_STATE_BYTES,
    LUCHEN_IDIOM_RE,
    MODAL_COLLOQ_RE,
    NON_STORY_TITLE_RE,
    PAIRED_DASH_RE,
    SECOND_ORDER_CLICHES,
    SECOND_ORDER_WEIGHTS,
    SEAM_ENDING_AI_RE,
    SEAM_TEMPLATE_END_RE,
    SEAM_TIME_JUMP_MIN_RUN,
    SEAM_TIME_JUMP_RE,
    SEMI_CLASSICAL_RE,
    STRICT_SINGLE_DIVIDER_RE,
    STRUCT_COLLOQ_RE,
    SYMMETRIC_CLICHE_RE,
    UI_INTERACTION_RE,
    VITALITY_AVG_PARA_FAST,
    VITALITY_AVG_PARA_MID,
    VITALITY_AVG_PARA_WIDE,
    VITALITY_DASH_MIN_COUNT,
    VITALITY_DASH_PER_1K,
    VITALITY_DIALOGUE_MIN,
    VITALITY_EXCL_MIN_COUNT,
    VITALITY_EXCL_PER_1K,
    VITALITY_MODAL_MIN,
    VITALITY_STRUCT_MIN,
    VITALITY_WIDE_GE80_AVG_MIN,
    VITALITY_WIDE_GE80_PCT,
    VOICE_BASELINE_MIN_CHAPTERS,
    VOICE_BASELINE_MIN_HAN,
    VOICE_BASELINE_WINDOW,
    resolve_rhythm_tier,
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


def _calc_para_cv(plens: list[int]) -> float:
    n = len(plens)
    if n < 2:
        return 0.0
    mean = sum(plens) / n
    if mean <= 0:
        return 0.0
    var = sum((x - mean) ** 2 for x in plens) / (n - 1)
    return round(math.sqrt(var) / mean, 2)


def _iter_body_paragraphs(body: str, start_line: int = 1) -> tuple[list[tuple[int, str, str, int, bool, bool, bool]], int]:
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


def compute_voice_baseline(bodies: list[str]) -> dict[str, Any] | None:
    """Compute a deterministic 1-line voice fingerprint from recent chapter bodies."""
    tot_han = p_cnt = ge80_cnt = le15_cnt = dlg_cnt = bare_dlg_cnt = excl_cnt = struct_cnt = 0
    valid_chapters = 0
    all_plens: list[int] = []
    for body in bodies:
        valid_paras, _ = _iter_body_paragraphs(body, start_line=1)
        if not valid_paras:
            continue
        valid_chapters += 1
        ch_han = 0
        for _, _, _, h, has_dlg_q, _, is_bare_dlg in valid_paras:
            ch_han += h
            p_cnt += 1
            all_plens.append(h)
            if h >= 80:
                ge80_cnt += 1
            if h <= 15:
                le15_cnt += 1
            if has_dlg_q:
                dlg_cnt += 1
                if is_bare_dlg:
                    bare_dlg_cnt += 1
        tot_han += ch_han
        excl_cnt += len(EXCL_RE.findall(body))
        struct_cnt += len(STRUCT_COLLOQ_RE.findall(body))
    if valid_chapters < VOICE_BASELINE_MIN_CHAPTERS or p_cnt == 0 or tot_han < VOICE_BASELINE_MIN_HAN:
        return None
    return {
        'window_chapters': valid_chapters,
        'avg_para_han': round(tot_han / p_cnt, 1),
        'para_cv': _calc_para_cv(all_plens),
        'le15_para_pct': round(le15_cnt * 100.0 / p_cnt, 1),
        'ge80_para_pct': round(ge80_cnt * 100.0 / p_cnt, 1),
        'dialogue_para_pct': round(dlg_cnt * 100.0 / p_cnt, 1),
        'bare_dialogue_pct': round(bare_dlg_cnt * 100.0 / dlg_cnt, 1) if dlg_cnt else 0.0,
        'excl_per_1k': round(excl_cnt * 1000.0 / tot_han, 1),
        'struct_colloq_per_1k': round(struct_cnt * 1000.0 / tot_han, 1),
    }


def format_voice_baseline(vb: dict[str, Any]) -> str:
    """Format a voice baseline dict into a concise single-line guide."""
    return (
        f'段均 {vb["avg_para_han"]} 字（弹性 CV {vb["para_cv"]}｜≤15字 {vb["le15_para_pct"]}%｜≥80字 {vb["ge80_para_pct"]}%）｜'
        f'对话 {vb["dialogue_para_pct"]}%（裸对话 {vb["bare_dialogue_pct"]}%）｜'
        f'！/千 {vb["excl_per_1k"]}｜的了着 {vb["struct_colloq_per_1k"]}/千'
    )


def _count_real_table_rows(section_text: str) -> int:
    cnt = 0
    for ln in section_text.splitlines():
        s = ln.strip()
        if not s.startswith('|') or re.match(r'^\|[\s\-:|]+\|$', s):
            continue
        cells = [c.strip() for c in s.strip('|').split('|') if c.strip()]
        if not cells:
            continue
        first = cells[0]
        if first in ('-', '—', '–', '暂无', '无', '空', '待填') or any(h in first for h in ('姓名', '事实', 'ID', '卷次', '幕次')):
            continue
        cnt += 1
    return cnt


def compute_library_health(book: Path) -> dict[str, Any] | None:
    """Measure book-library entropy across 设定/作品设定.md, 设定/人物.md, and 记忆/状态账.md."""
    bible_path = book / '设定' / '作品设定.md'
    cast_path = book / '设定' / '人物.md'
    state_path = book / '记忆' / '状态账.md'
    if not any(p.is_file() for p in (bible_path, cast_path, state_path)):
        return None

    active_rules = 0
    if bible_path.is_file():
        bible_txt = read(bible_path)
        rules_h2 = extract_h2_section(bible_txt, '规则与势力')
        if rules_h2:
            rule_secs = [(t, b) for t, b in split_markdown_sections(rules_h2, level=3) if not t.startswith('切片')]
        else:
            rule_secs = [(t, b) for t, b in split_markdown_sections(bible_txt, level=3) if not t.startswith('切片')]
        active_rules = sum(1 for t, _ in rule_secs if '[规则或势力名称]' not in t)

    active_cast = 0
    archived_cast = 0
    if cast_path.is_file():
        cast_txt = read(cast_path)
        for h2_title, h2_body in split_markdown_sections(cast_txt, level=2):
            is_archived = any(k in h2_title for k in ARCHIVED_CAST_H2_TITLES)
            h3_list = [t for t, _ in split_markdown_sections(h2_body, level=3) if '[姓名]' not in t]
            if is_archived:
                archived_cast += len(h3_list) + _count_real_table_rows(h2_body)
            else:
                active_cast += len(h3_list)
                if '小人物' in h2_title:
                    active_cast += _count_real_table_rows(h2_body)

    state_bytes = 0
    hot_state_lines = 0
    if state_path.is_file():
        state_bytes = state_path.stat().st_size
        state_txt = read(state_path)
        hot_h2 = extract_h2_section(state_txt, '本幕热态', '热态', '本幕起跑')
        if hot_h2:
            hot_state_lines = sum(
                1 for ln in hot_h2.splitlines()[1:]
                if ln.strip() and not ln.strip().startswith('<!--') and not ln.strip().endswith('：')
            )

    flags: list[str] = []
    if active_rules > LIBRARY_MAX_ACTIVE_RULES:
        flags.append('规则膨胀')
    if active_cast > LIBRARY_MAX_ACTIVE_CAST:
        flags.append('活跃人物膨胀')
    if state_bytes > LIBRARY_MAX_STATE_BYTES:
        flags.append('状态账膨胀')
    if hot_state_lines > LIBRARY_MAX_HOT_STATE_LINES:
        flags.append('热态偏长')

    return {
        'active_rules': active_rules,
        'active_cast': active_cast,
        'archived_cast': archived_cast,
        'state_bytes': state_bytes,
        'hot_state_lines': hot_state_lines,
        'thresholds': {
            'max_active_rules': LIBRARY_MAX_ACTIVE_RULES,
            'max_active_cast': LIBRARY_MAX_ACTIVE_CAST,
            'max_state_bytes': LIBRARY_MAX_STATE_BYTES,
            'max_hot_state_lines': LIBRARY_MAX_HOT_STATE_LINES,
        },
        'flags': flags,
        'status': '健康' if not flags else '建议清熵：' + '、'.join(flags),
    }


def format_library_health(health: dict[str, Any]) -> str:
    arch = f'(已归档{health["archived_cast"]})' if health.get('archived_cast') else ''
    kb = round(health['state_bytes'] / 1024.0, 1)
    return (
        f'活跃规则 {health["active_rules"]}/{LIBRARY_MAX_ACTIVE_RULES}｜'
        f'活跃人物 {health["active_cast"]}{arch}/{LIBRARY_MAX_ACTIVE_CAST}｜'
        f'状态账 {kb:.1f}KB(热态{health["hot_state_lines"]}行)｜[{health["status"]}]'
    )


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
                # Look ahead up to 5 paragraphs for standard Chinese multi-paragraph speech continuation/closure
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


def _is_ignored_ai_name(name: str, ignored: set[str]) -> bool:
    return is_ignored_ai_name(name, ignored)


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
    rhythm_mode: str = 'fast',
    genre: str = '',
    register: str = '',
    expected_n: int | None = None,
    strict_single: bool = False,
) -> dict[str, Any]:
    """Recalibrated dual-track deterministic audit emitting canonical diagnostic codes and core vitality metrics."""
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
            if not _is_ignored_ai_name(m.group(0), ignored) and not _is_luchen_idiom_hit(title, m) and not _is_jianguo_place_hit(title, m):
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

    valid_paras, punct_only_dialogue_lines = _iter_body_paragraphs(body, start_line=offset)
    for i, line, stripped, p_han, has_dlg_q, has_ui_box, _ in valid_paras:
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
                if not _is_ignored_ai_name(m.group(0), ignored) and not _is_luchen_idiom_hit(line, m) and not _is_jianguo_place_hit(line, m):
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
    para_cv = _calc_para_cv(para_hans)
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

    # Track 1 (hard hygiene; gates exit code when --strict)
    rhythm_tier = resolve_rhythm_tier(rhythm_mode, genre)
    is_wide = rhythm_tier == 'wide'
    brick_avg_cap = HYGIENE_BRICK_AVG_WIDE if is_wide else HYGIENE_BRICK_AVG_FAST
    brick_triggered = (
        tot_body_han >= 400
        and p_cnt >= 3
        and (avg_p > brick_avg_cap or gt100_pct > HYGIENE_BRICK_GT100_PCT or ultra_long_pct > HYGIENE_BRICK_GE80_PCT)
    )
    if brick_triggered:
        issues.append({
            'line': 0,
            'code': 'para_brick_wall',
            'avg_para_han': avg_p,
            'gt100_para_pct': gt100_pct,
            'ultra_long_para_pct': ultra_long_pct,
            'message': f'极端砖块预警（段均 {avg_p} 字，>100字占 {gt100_pct}%，≥80字占 {ultra_long_pct}%）',
        })
    if paired_dash_cnt >= HYGIENE_PAIRED_DASH_MIN:
        issues.append({
            'line': 0,
            'code': 'dash_dense',
            'paired_dash_count': paired_dash_cnt,
            'message': f'成对夹注破折号偏密（本章 {paired_dash_cnt} 对；正常对话打断与音效不限）',
        })

    # Track 2 (advisory vitality & anti-drift hints; never blocks exit code)
    vitality_hints: list[dict[str, Any]] = []
    semi_cap = semi_classical_limit(genre, register)
    if tot_body_han >= 800:
        avg_para_warn = (
            VITALITY_AVG_PARA_WIDE if rhythm_tier == 'wide'
            else (VITALITY_AVG_PARA_MID if rhythm_tier == 'mid' else VITALITY_AVG_PARA_FAST)
        )
        if p_cnt >= 3 and not brick_triggered:
            if avg_p > avg_para_warn:
                vitality_hints.append({
                    'code': 'para_thick',
                    'value': avg_p,
                    'message': f'段均偏厚（{avg_p} 字，{rhythm_tier} 档告警线 {int(avg_para_warn)}）',
                })
            elif is_wide and avg_p > VITALITY_WIDE_GE80_AVG_MIN and ultra_long_pct > VITALITY_WIDE_GE80_PCT:
                vitality_hints.append({
                    'code': 'para_thick',
                    'value': ultra_long_pct,
                    'message': f'宽档长段偏密（段均 {avg_p} 字且 ≥80字占 {ultra_long_pct}%，告警线 >{int(VITALITY_WIDE_GE80_AVG_MIN)}字且>{int(VITALITY_WIDE_GE80_PCT)}%）',
                })
        if struct_per_1k < VITALITY_STRUCT_MIN:
            vitality_hints.append({
                'code': 'colloq_dehydration',
                'value': struct_per_1k,
                'message': f'口语结构偏干（的/了/着 {struct_per_1k}/千字，告警线 {int(VITALITY_STRUCT_MIN)}）',
            })
        if VITALITY_MODAL_MIN > 0 and modal_per_1k < VITALITY_MODAL_MIN:
            vitality_hints.append({
                'code': 'modal_flat',
                'value': modal_per_1k,
                'message': f'活人口气偏平（语气词 {modal_per_1k}/千字，告警线 {VITALITY_MODAL_MIN}）',
            })
        if semi_per_10k > semi_cap:
            vitality_hints.append({
                'code': 'semi_classical_hardening',
                'value': semi_per_10k,
                'message': f'非对话半文言压词偏高（{semi_per_10k}/万字，当前题材告警线 {int(semi_cap)}）',
            })
        if p_cnt >= 10 and interactive_para_pct < VITALITY_DIALOGUE_MIN:
            vitality_hints.append({
                'code': 'low_dialogue_share',
                'value': interactive_para_pct,
                'message': f'对话/交互段偏少（{interactive_para_pct}%，告警线 {int(VITALITY_DIALOGUE_MIN)}%）',
            })
        if dash_per_1k > VITALITY_DASH_PER_1K and dash_cnt >= VITALITY_DASH_MIN_COUNT:
            vitality_hints.append({
                'code': 'dash_overuse',
                'value': dash_per_1k,
                'count': dash_cnt,
                'message': f'破折号偏密（{dash_per_1k}/千字，共 {dash_cnt} 处；告警线 {VITALITY_DASH_PER_1K}/千）',
            })
        if excl_per_1k > VITALITY_EXCL_PER_1K and excl_cnt >= VITALITY_EXCL_MIN_COUNT:
            vitality_hints.append({
                'code': 'excl_overuse',
                'value': excl_per_1k,
                'count': excl_cnt,
                'message': f'感叹号过密（{excl_per_1k}/千字，共 {excl_cnt} 处；告警线 {int(VITALITY_EXCL_PER_1K)}/千）',
            })

    rhythm = {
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
        'rhythm': rhythm,
        'first_order_matches': fo_unique,
    }
    if strict_single:
        res_hyg['strict_single_hits'] = strict_single_hits
    return res_hyg


def cmd_stats(book: Path, args) -> int:
    want_json = bool(getattr(args, 'json', False))
    cfg = load_book_config(book, disabled=getattr(args, 'no_config', False))
    directory = resolve_chapters_dir(args, cfg)
    is_default_dir = is_default_chapters_dir(args, cfg, directory)
    ch_map, missing, _ = scan_chapters(
        book, directory, args.chapters, start_from_one=is_default_dir, quiet_ignored=want_json
    )

    han_sizes: dict[int, int] = {}
    fq_sizes: dict[int, int] = {}
    bodies: dict[int, str] = {}
    for n, p in ch_map.items():
        _, body, _ = split_title(read(p), expected_n=n)
        han_sizes[n], fq_sizes[n] = count_han_and_fanqie(body)
        if han_sizes[n] > 0:
            bodies[n] = body

    voice_baseline: dict[str, Any] | None = None
    non_empty_nums = sorted(bodies)
    if len(non_empty_nums) >= VOICE_BASELINE_MIN_CHAPTERS:
        voice_baseline = compute_voice_baseline([bodies[n] for n in non_empty_nums[-VOICE_BASELINE_WINDOW:]])

    empty_chapters = [n for n, h in han_sizes.items() if h == 0]
    short_chapters = [n for n, f in fq_sizes.items() if 0 < f < CHAPTER_SHORT_HINT_FANQIE]
    total_han, total_fq = sum(han_sizes.values()), sum(fq_sizes.values())
    avg_han, avg_fq = total_han // max(len(ch_map), 1), total_fq // max(len(ch_map), 1)

    pub, daily = args.published, args.daily
    if is_default_dir and not args.chapters:
        if pub is None and isinstance(cfg.get('published_chapter'), int):
            pub = cfg['published_chapter']
        if daily is None and isinstance(cfg.get('daily_target'), int) and cfg['daily_target'] > 0:
            daily = cfg['daily_target']

    if args.chapters and (args.published is not None or args.daily is not None):
        raise WorkbenchError('存量估算请使用完整目录，不指定范围', code='invalid_args', exit_code=2)

    stock_info = None
    if not args.chapters and any(v is not None for v in (args.published, args.daily, pub, daily)):
        pub_val = pub or 0
        n_cur, stock_han, stock_fq = pub_val + 1, 0, 0
        while n_cur in han_sizes and han_sizes[n_cur] > 0:
            stock_han += han_sizes[n_cur]
            stock_fq += fq_sizes[n_cur]
            n_cur += 1
        stock_info = {
            'published': pub_val,
            'continuous_chapters': n_cur - pub_val - 1,
            'stock_han': stock_han,
            'stock_fanqie': stock_fq,
            'daily': daily,
            'days_han': round(stock_han / daily, 1) if daily else None,
            'days_fanqie': round(stock_fq / daily, 1) if daily else None,
        }

    raw_cw = cfg.get('chapter_words')
    cw_band = parse_chapter_words_band(raw_cw)
    target_cw_display: Any = raw_cw if (isinstance(raw_cw, int) and raw_cw > 0) else (cw_band[2] if cw_band else None)
    length_outliers: list[dict[str, Any]] = []
    if cw_band is not None:
        cw_lo, cw_hi, _ = cw_band
        for n in ch_map:
            h = han_sizes[n]
            if h > 0 and (h < cw_lo or h > cw_hi):
                length_outliers.append({'chapter': n, 'cid': cid(n), 'han': h, 'status': '偏短' if h < cw_lo else '偏长'})

    # Dual-axis milestone tracking from C001 (continuous adopted non-empty prose, stopping at gap/empty)
    milestones = None
    if is_default_dir and not args.chapters:
        m_cur, m_chs, m_han = 1, 0, 0
        crossed_10k_cid: str | None = None
        crossed_20k_cid: str | None = None
        while m_cur in han_sizes and han_sizes[m_cur] > 0:
            m_chs += 1
            m_han += han_sizes[m_cur]
            if crossed_10k_cid is None and m_han >= 10000:
                crossed_10k_cid = cid(m_cur)
            if crossed_20k_cid is None and m_han >= 20000:
                crossed_20k_cid = cid(m_cur)
            m_cur += 1
        milestones = {
            'continuous_from_c1_chapters': m_chs,
            'continuous_from_c1_han': m_han,
            'crossed_10k_cid': crossed_10k_cid,
            'crossed_20k_cid': crossed_20k_cid,
        }

    suffix_files = find_suffix_chapter_files(in_book(book, directory))
    library_health = compute_library_health(book)
    has_data_issue = bool(missing or empty_chapters)
    if want_json:
        payload: dict[str, Any] = {
            'ok': not has_data_issue,
            'schema_version': SCHEMA_VERSION,
            'chapter_count': len(ch_map),
            'total_han': total_han,
            'total_fanqie': total_fq,
            'avg_han': avg_han,
            'avg_fanqie': avg_fq,
            'min_han': min(han_sizes.values()) if han_sizes else 0,
            'max_han': max(han_sizes.values()) if han_sizes else 0,
            'chapter_words': target_cw_display,
            'length_outliers': length_outliers,
            'missing': missing,
            'missing_ranges': range_list(missing),
            'empty_chapters': empty_chapters,
            'short_chapters': short_chapters,
            'suffix_files': suffix_files,
            'stock': stock_info,
            'milestones': milestones,
            'voice_baseline': voice_baseline,
            'library_health': library_health,
        }
        if getattr(args, 'per_chapter', False):
            payload['per_chapter'] = [
                {'chapter': n, 'cid': cid(n), 'han': han_sizes[n], 'fanqie': fq_sizes[n]} for n in ch_map
            ]
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return int(has_data_issue)

    print(f'{len(ch_map)} 章｜正文汉字 {total_han:,}（番茄口径约 {total_fq:,} 字）｜均章 {avg_han:,} 汉字（番茄约 {avg_fq:,}）')
    if missing:
        print('缺章：' + short_ranges(missing))
    if empty_chapters:
        print('空稿：' + short_ranges(empty_chapters))
    if suffix_files:
        print('后缀副章（默认不随正章导出）：' + '、'.join(suffix_files))
    if short_chapters:
        print(f'偏短提示（<{CHAPTER_SHORT_HINT_FANQIE} 番茄字）：' + short_ranges(short_chapters))
    if length_outliers and cw_band is not None:
        desc = '、'.join(f'{x["cid"]}({x["han"]}字/{x["status"]})' for x in length_outliers[:12])
        print(f'章长偏离提示（目标 {cw_band[2]} 汉字）：{desc}')
    if getattr(args, 'per_chapter', False):
        outlier_map = {x['chapter']: x['status'] for x in length_outliers}
        for n in ch_map:
            tag = f' [{outlier_map[n]}]' if n in outlier_map else ''
            print(f'  {cid(n)}｜{han_sizes[n]:,} 汉字（番茄约 {fq_sizes[n]:,}）{tag}')
    if stock_info:
        pub_val = stock_info['published']
        prefix = '尚未发布（从 C001 起算）' if pub_val == 0 else f'已发布到 {cid(pub_val)} 后'
        print(
            f'{prefix}连续正文 {stock_info["continuous_chapters"]} 章，'
            f'{stock_info["stock_han"]:,} 汉字 / 番茄约 {stock_info["stock_fanqie"]:,} 字（不等于可发布稿）'
        )
        if stock_info['daily']:
            print(f'按日更 {stock_info["daily"]:,} 字估算：纯汉字 {stock_info["days_han"]:.1f} 天 / 番茄口径 {stock_info["days_fanqie"]:.1f} 天')
    if milestones and milestones['continuous_from_c1_chapters'] > 0:
        c10 = milestones['crossed_10k_cid'] or '未满1万'
        c20 = milestones['crossed_20k_cid'] or '未满2万'
        print(
            f'字量推进轴（自 C001 连续非空）：{milestones["continuous_from_c1_chapters"]} 章 / '
            f'{milestones["continuous_from_c1_han"]:,} 汉字｜1万线：{c10}｜2万线：{c20}'
        )
    if voice_baseline:
        print(f'声线基准（近{voice_baseline["window_chapters"]}章实测）：{format_voice_baseline(voice_baseline)}')
    elif non_empty_nums:
        print(f'声线基准：当前已写 {len(non_empty_nums)} 章，满 {VOICE_BASELINE_MIN_CHAPTERS} 章且累计 ≥{VOICE_BASELINE_MIN_HAN} 汉字后自动生成')
    if library_health:
        print(f'书库熵值：{format_library_health(library_health)}')
    return int(has_data_issue)


def _parse_ignore_names(cfg: dict[str, Any], args) -> set[str]:
    return parse_ignore_names(str(cfg.get('ignore_names') or ''), getattr(args, 'ignore_names', None) or '')


def _parse_code_filter(args) -> set[str]:
    raw = getattr(args, 'codes', None) or ''
    tokens = {tok.strip() for tok in re.split(r'[、,，;\s]+', raw) if tok.strip()}
    unknown = sorted(tok for tok in tokens if tok not in ALL_DIAGNOSTIC_CODES)
    if unknown:
        raise WorkbenchError(f'未知诊断码：{"、".join(unknown)}', code='invalid_args', exit_code=2)
    return tokens


def _build_seams(ordered: list[tuple[int, dict[str, Any]]]) -> list[dict[str, Any]]:
    seams: list[dict[str, Any]] = []
    for idx in range(len(ordered) - 1):
        n1, r1 = ordered[idx]
        n2, r2 = ordered[idx + 1]
        if n2 == n1 + 1:
            seams.append({
                'from_cid': cid(n1),
                'to_cid': cid(n2),
                'tail': r1.get('tail2', []),
                'head': r2.get('head2', []),
            })
    return seams


def _han_only(text: str) -> str:
    return ''.join(re.findall(r'[\u4e00-\u9fff]', text))


def _is_seam_echo(tail_line: str, head_line: str) -> bool:
    """Detect mechanical sentence echo across chapter seam (contiguous >=10 Han or bigram Jaccard >=0.45)."""
    a = _han_only(tail_line)
    b = _han_only(head_line)
    if len(a) < 8 or len(b) < 8:
        return False
    # Check contiguous >=10 Han substring
    if len(a) >= 10 and len(b) >= 10:
        shorter, longer = (a, b) if len(a) <= len(b) else (b, a)
        for i in range(len(shorter) - 9):
            if shorter[i:i + 10] in longer:
                return True
    bg_a = {a[i:i + 2] for i in range(len(a) - 1)}
    bg_b = {b[i:i + 2] for i in range(len(b) - 1)}
    union = bg_a | bg_b
    return bool(union) and (len(bg_a & bg_b) / len(union)) >= 0.45


def _detect_seam_hints(ordered: list[tuple[int, dict[str, Any]]]) -> list[dict[str, Any]]:
    """Detect ultra-low-noise structural homogeneity and cross-chapter echoes."""
    hints: list[dict[str, Any]] = []
    tj_run: list[int] = []
    prev_n: int | None = None

    def _flush_tj() -> None:
        if len(tj_run) >= SEAM_TIME_JUMP_MIN_RUN:
            cids = [cid(x) for x in tj_run]
            hints.append({
                'kind': 'consecutive_time_jump',
                'chapters': cids,
                'message': f'连章时间跳转开篇（{"、".join(cids)} 连续 {len(cids)} 章以时间跳跃起首）',
            })
        tj_run.clear()

    for idx_o, (n, rec) in enumerate(ordered):
        head2 = rec.get('head2') or []
        tail2 = rec.get('tail2') or []
        is_tj = bool(head2 and SEAM_TIME_JUMP_RE.match(head2[0].strip()))
        if is_tj:
            if prev_n is not None and n == prev_n + 1:
                tj_run.append(n)
            else:
                _flush_tj()
                tj_run.append(n)
        else:
            _flush_tj()
        prev_n = n

        if tail2:
            m_end = SEAM_TEMPLATE_END_RE.search(tail2[-1])
            if m_end:
                hints.append({
                    'kind': 'template_ending',
                    'chapter': cid(n),
                    'match': m_end.group(0),
                    'message': f'{cid(n)} 章尾出现模板预告套句（「{m_end.group(0)}」）',
                })
            else:
                tail3 = rec.get('tail3') or tail2
                m_ai_end = SEAM_ENDING_AI_RE.search('\n'.join(tail3))
                if m_ai_end:
                    hints.append({
                        'kind': 'ending_ai_cliche',
                        'chapter': cid(n),
                        'match': m_ai_end.group(0),
                        'message': f'{cid(n)} 章尾3段疑似命中 AI 模板收尾（「{m_ai_end.group(0)}」）',
                    })
        if idx_o + 1 < len(ordered):
            nxt_n, nxt_rec = ordered[idx_o + 1]
            nxt_head2 = nxt_rec.get('head2') or []
            if nxt_n == n + 1 and tail2 and nxt_head2 and _is_seam_echo(tail2[-1], nxt_head2[0]):
                hints.append({
                    'kind': 'seam_echo',
                    'from_cid': cid(n),
                    'to_cid': cid(nxt_n),
                    'message': f'[{cid(n)} -> {cid(nxt_n)}] 跨章首尾句高度复读，建议删去复述直接切入新动作',
                })
    _flush_tj()
    return hints


def _weighted_rhythm_avg(sub_rows: list[dict[str, Any]], key: str, digits: int = 1) -> float:
    tot_w = sum(max(r['han'], 1) for r in sub_rows)
    if not tot_w:
        return 0.0
    val = sum(r['hygiene']['rhythm'][key] * max(r['han'], 1) for r in sub_rows) / tot_w
    return round(val, digits)


def cmd_check(book: Path, args) -> int:
    want_json = bool(getattr(args, 'json', False))
    cfg = load_book_config(book, disabled=getattr(args, 'no_config', False))
    merge_dirs = getattr(args, 'merge_dirs', None) or []
    if merge_dirs and getattr(args, 'dir', None):
        raise WorkbenchError('--merge-dirs 不能与 --dir 同时使用', code='invalid_args', exit_code=2)
    duplicates: list[int] = []
    dup_files: dict[int, list[str]] = {}
    entries: dict[int, tuple[Path, str]] = {}

    if merge_dirs:
        all_found: dict[int, tuple[Path, str]] = {}
        seen_dirs: set[Path] = set()
        for d in merge_dirs:
            resolved_d = in_book(book, d)
            if resolved_d in seen_dirs:
                continue  # L11: deduplicate repeated --merge-dirs arguments
            seen_dirs.add(resolved_d)
            sub_map, _, f_rel = scan_chapters(book, d, None, start_from_one=False, quiet_ignored=want_json)
            for n, p in sub_map.items():
                rel_p = f'{f_rel}/{p.name}' if f_rel != '.' else p.name
                if n in all_found:
                    prev_p, prev_rel = all_found[n]
                    prev_str = f'{prev_rel}/{prev_p.name}' if prev_rel != '.' else prev_p.name
                    dup_files.setdefault(n, [prev_str]).append(rel_p)
                else:
                    all_found[n] = (p, f_rel)
        if not all_found:
            raise WorkbenchError('待合库目录中未找到任何可识别章节', code='no_chapters', exit_code=1)
        lo, hi = span(args.chapters) if args.chapters else (min(all_found), max(all_found))
        entries = {n: all_found[n] for n in sorted(all_found) if lo <= n <= hi}
        dup_files = {n: paths for n, paths in sorted(dup_files.items()) if lo <= n <= hi}
        duplicates = list(dup_files)
        missing = [n for n in range(lo, hi + 1) if n not in all_found]
    else:
        directory = resolve_chapters_dir(args, cfg)
        sub_map, missing, f_rel = scan_chapters(
            book,
            directory,
            args.chapters,
            start_from_one=is_default_chapters_dir(args, cfg, directory),
            quiet_ignored=want_json,
        )
        entries = {n: (p, f_rel) for n, p in sub_map.items()}

    want_hygiene = bool(getattr(args, 'hygiene', False))
    want_seams = bool(getattr(args, 'seams', False))
    want_strict = bool(getattr(args, 'strict', False))
    want_strict_single = bool(getattr(args, 'strict_single', False))
    if want_strict_single and not want_hygiene:
        raise WorkbenchError('--strict-single 必须配合 --hygiene 使用', code='invalid_args', exit_code=2)
    summary_only = bool(getattr(args, 'summary_only', False))
    code_filter = _parse_code_filter(args)
    limit = getattr(args, 'limit', None)
    ignore_names = _parse_ignore_names(cfg, args) if want_hygiene else set()

    hard_found = bool(missing or duplicates)
    rows: list[dict[str, Any]] = []
    seam_records: list[tuple[int, dict[str, Any]]] = []
    tot_han = tot_fq = hygiene_flagged = vitality_flagged = strict_single_total = 0
    code_counts: collections.Counter[str] = collections.Counter()

    cw_band = parse_chapter_words_band(cfg.get('chapter_words'))

    for n, (p, f_rel) in entries.items():
        raw_text = read(p)  # single disk read per chapter
        rec = inspect_chapter(raw_text, collect_seams=want_seams, expected_n=n)
        if cw_band is not None and rec['han'] >= 400:
            cw_lo, cw_hi, cw_desc = cw_band
            if rec['han'] < cw_lo or rec['han'] > cw_hi:
                side = '偏短' if rec['han'] < cw_lo else '偏长'
                rec['hints'].append({
                    'line': 1,
                    'type': 'chapter_words',
                    'message': f'本章正文 {rec["han"]} 汉字（{side}），偏离 book.yaml 目标 chapter_words={cw_desc}',
                })
        tot_han += rec['han']
        tot_fq += rec['fanqie']
        hard_found |= bool(rec['hard'])
        rel_key = f'{f_rel}/{p.name}' if f_rel != '.' else p.name
        row: dict[str, Any] = {
            'chapter': n,
            'cid': cid(n),
            'file': rel_key,
            'title': rec['title'],
            'han': rec['han'],
            'fanqie': rec['fanqie'],
            'hard': rec['hard'],
            'hints': rec['hints'],
        }
        if want_hygiene:
            hyg_raw = inspect_hygiene(
                raw_text,
                ignore_names=ignore_names,
                rhythm_mode=str(cfg.get('rhythm') or 'fast'),
                genre=str(cfg.get('genre') or ''),
                register=str(cfg.get('register') or ''),
                expected_n=n,
                strict_single=want_strict_single,
            )
            for iss in hyg_raw['issues']:
                code_counts[iss['code']] += 1
            for vh in hyg_raw.get('vitality_hints', []):
                code_counts[vh['code']] += 1
            if hyg_raw['issues']:
                hygiene_flagged += 1
            if hyg_raw.get('vitality_hints'):
                vitality_flagged += 1
            if want_strict_single:
                strict_single_total += len(hyg_raw.get('strict_single_hits', []))
            hyg = hyg_raw
            if code_filter:
                hyg = {
                    'issues': [x for x in hyg_raw['issues'] if x['code'] in code_filter],
                    'vitality_hints': [x for x in hyg_raw.get('vitality_hints', []) if x['code'] in code_filter],
                    'rhythm': hyg_raw['rhythm'],
                    'first_order_matches': hyg_raw.get('first_order_matches', []),
                }
                if want_strict_single:
                    hyg['strict_single_hits'] = hyg_raw.get('strict_single_hits', [])
            row['hygiene'] = hyg
        rows.append(row)
        if want_seams:
            seam_records.append((n, rec))

    if want_strict and want_hygiene and hygiene_flagged > 0:
        hard_found = True

    def _row_flagged(r: dict[str, Any]) -> bool:
        if r['hard'] or r['hints']:
            return True
        if want_hygiene:
            hyg = r['hygiene']
            return bool(hyg['issues'] or hyg.get('vitality_hints') or hyg.get('strict_single_hits'))
        return False

    cnt = max(len(rows), 1)
    flagged = sum(1 for r in rows if _row_flagged(r))
    short_chapters = [r['cid'] for r in rows if 0 < r['fanqie'] < CHAPTER_SHORT_HINT_FANQIE]
    seams_data = _build_seams(seam_records) if want_seams else None
    seam_hints = _detect_seam_hints(seam_records) if want_seams else None

    cross_cliches: list[dict[str, Any]] = []
    if want_hygiene and len(rows) >= CROSS_CLICHE_MIN_CHAPTERS:
        term_hits: dict[str, list[tuple[int, str]]] = collections.defaultdict(list)
        for r in rows:
            for term in r['hygiene'].get('first_order_matches', []):
                term_hits[term].append((r['chapter'], r['cid']))
        for term, locs in sorted(term_hits.items()):
            if len(locs) < CROSS_CLICHE_MIN_CHAPTERS:
                continue
            cluster: list[str] = []
            for idx in range(len(locs)):
                c_num, c_id = locs[idx]
                prev_close = idx > 0 and (c_num - locs[idx - 1][0]) <= CROSS_CLICHE_WINDOW
                next_close = idx + 1 < len(locs) and (locs[idx + 1][0] - c_num) <= CROSS_CLICHE_WINDOW
                if prev_close or next_close:
                    cluster.append(c_id)
            if len(cluster) >= CROSS_CLICHE_MIN_CHAPTERS:
                item = {
                    'code': 'cliche_cross_repeat',
                    'term': term,
                    'chapters': cluster,
                    'message': f'一阶套话「{term}」跨章复读（{"、".join(cluster)}）',
                }
                code_counts['cliche_cross_repeat'] += 1
                if not code_filter or 'cliche_cross_repeat' in code_filter:
                    cross_cliches.append(item)

    drift_trend: dict[str, Any] | None = None
    if want_hygiene and len(rows) >= 3:
        win = 3 if len(rows) >= 6 else (2 if len(rows) >= 4 else 1)
        head_rows = rows[:win]
        tail_rows = rows[-win:]
        h_avg_p = _weighted_rhythm_avg(head_rows, 'avg_para_han', 1)
        t_avg_p = _weighted_rhythm_avg(tail_rows, 'avg_para_han', 1)
        h_struct = _weighted_rhythm_avg(head_rows, 'struct_colloq_per_1k', 1)
        t_struct = _weighted_rhythm_avg(tail_rows, 'struct_colloq_per_1k', 1)
        h_modal = _weighted_rhythm_avg(head_rows, 'modal_colloq_per_1k', 2)
        t_modal = _weighted_rhythm_avg(tail_rows, 'modal_colloq_per_1k', 2)
        max_win_avg_p = h_avg_p
        max_win_range = f'{head_rows[0]["cid"]}-{head_rows[-1]["cid"]}' if len(head_rows) > 1 else head_rows[0]['cid']
        for wi in range(len(rows) - win + 1):
            w_sub = rows[wi:wi + win]
            w_avg = _weighted_rhythm_avg(w_sub, 'avg_para_han', 1)
            if w_avg > max_win_avg_p:
                max_win_avg_p = w_avg
                max_win_range = f'{w_sub[0]["cid"]}-{w_sub[-1]["cid"]}' if len(w_sub) > 1 else w_sub[0]['cid']
        ch_avgps = [r['hygiene']['rhythm']['avg_para_han'] for r in rows]
        ch_mean = sum(ch_avgps) / len(ch_avgps)
        ch_para_sd = round(
            math.sqrt(sum((x - ch_mean) ** 2 for x in ch_avgps) / (len(ch_avgps) - 1)), 2
        ) if len(ch_avgps) >= 2 else 0.0
        avg_para_cv = _weighted_rhythm_avg(rows, 'para_cv', 2)
        avg_le15_pct = _weighted_rhythm_avg(rows, 'le15_para_pct', 1)
        avg_ge80_pct = _weighted_rhythm_avg(rows, 'ultra_long_para_pct', 2)
        avg_excl_per_1k = _weighted_rhythm_avg(rows, 'excl_per_1k', 2)

        avg_para_delta = round(t_avg_p - h_avg_p, 1)
        struct_delta = round(t_struct - h_struct, 1)
        modal_delta = round(t_modal - h_modal, 2)
        drift_tier = resolve_rhythm_tier(str(cfg.get('rhythm') or 'fast'), str(cfg.get('genre') or ''))
        drift_para_min = {
            'fast': DRIFT_AVG_PARA_MIN_FAST,
            'mid': DRIFT_AVG_PARA_MIN_MID,
            'wide': DRIFT_AVG_PARA_MIN_WIDE,
        }[drift_tier]
        drift_rel_floor = {
            'fast': DRIFT_REL_FLOOR_FAST,
            'mid': DRIFT_REL_FLOOR_MID,
            'wide': DRIFT_REL_FLOOR_WIDE,
        }[drift_tier]
        drift_flags: list[str] = []
        rel_para_rise = ((t_avg_p - h_avg_p) / h_avg_p) if h_avg_p > 0 else 0.0
        if (
            (t_avg_p >= drift_para_min and (avg_para_delta >= DRIFT_AVG_PARA_DELTA or rel_para_rise >= DRIFT_AVG_PARA_REL_RATIO))
            or (t_avg_p >= drift_rel_floor and rel_para_rise >= DRIFT_REL_RISE_RATIO)
        ):
            drift_flags.append('段长膨胀')
        if t_struct < DRIFT_STRUCT_MAX and struct_delta <= DRIFT_STRUCT_DELTA:
            drift_flags.append('口语脱水')
        if len(rows) >= 4 and t_modal < DRIFT_MODAL_MAX and modal_delta <= DRIFT_MODAL_DELTA:
            drift_flags.append('语气发干')
        if (
            len(rows) >= DRIFT_FLAT_MIN_CHAPTERS
            and t_avg_p >= DRIFT_FLAT_AVG_PARA_MIN
            and ch_para_sd < DRIFT_FLAT_CH_SD_MAX
            and avg_para_cv < DRIFT_FLAT_CV_MAX
        ):
            drift_flags.append('节奏板结')
        if (
            len(rows) >= DRIFT_BIMODAL_MIN_CHAPTERS
            and avg_para_cv >= DRIFT_BIMODAL_CV_MIN
            and avg_le15_pct >= DRIFT_BIMODAL_LE15_MIN
            and avg_ge80_pct >= DRIFT_BIMODAL_GE80_MIN
        ):
            drift_flags.append('两极段长畸变')
        modal_drop_ratio = ((h_modal - t_modal) / h_modal) if h_modal > 0 else 0.0
        if len(rows) >= DRIFT_COLD_MIN_CHAPTERS and (
            avg_excl_per_1k < DRIFT_COLD_EXCL_MAX
            or (
                modal_drop_ratio >= DRIFT_COLD_MODAL_DROP_RATIO
                and t_modal < DRIFT_COLD_MODAL_MAX
                and avg_excl_per_1k < DRIFT_COLD_MODAL_EXCL_MAX
            )
        ):
            drift_flags.append('情绪发冷')
        drift_trend = {
            'from_cid': rows[0]['cid'],
            'to_cid': rows[-1]['cid'],
            'window_size': win,
            'rhythm_tier': drift_tier,
            'avg_para_han': [h_avg_p, t_avg_p],
            'max_window_avg_para': max_win_avg_p,
            'max_window_range': max_win_range,
            'ch_para_sd': ch_para_sd,
            'avg_para_cv': avg_para_cv,
            'avg_le15_pct': avg_le15_pct,
            'avg_ge80_pct': avg_ge80_pct,
            'avg_excl_per_1k': avg_excl_per_1k,
            'struct_colloq_per_1k': [h_struct, t_struct],
            'modal_colloq_per_1k': [h_modal, t_modal],
            'status': '稳定' if not drift_flags else '漂移预警：' + '、'.join(drift_flags),
            'flags': drift_flags,
        }

    library_health = compute_library_health(book)

    selected_rows = [] if summary_only else [r for r in rows if (not args.brief or _row_flagged(r))]
    if limit is not None:
        selected_rows = selected_rows[:limit]

    if want_json:
        summary: dict[str, Any] = {
            'chapter_count': len(rows),
            'total_han': tot_han,
            'total_fanqie': tot_fq,
            'avg_han': tot_han // cnt,
            'avg_fanqie': tot_fq // cnt,
            'flagged_chapters': flagged,
            'missing': missing,
            'missing_ranges': range_list(missing),
            'duplicates': sorted(set(duplicates)),
            'duplicate_files': {cid(n): paths for n, paths in dup_files.items()},
            'short_chapters': short_chapters,
            'hard_found': hard_found,
        }
        if library_health is not None:
            summary['library_health'] = library_health
        if want_hygiene:
            summary['hygiene_flagged'] = hygiene_flagged
            summary['vitality_flagged'] = vitality_flagged
            if want_strict_single:
                summary['strict_single_total'] = strict_single_total
            summary['code_counts'] = dict(code_counts.most_common())
            if drift_trend is not None:
                summary['drift_trend'] = drift_trend
            if cross_cliches:
                summary['cross_chapter_cliches'] = cross_cliches
        payload: dict[str, Any] = {
            'ok': not hard_found,
            'schema_version': SCHEMA_VERSION,
            'summary': summary,
            'chapters': selected_rows,
        }
        if seams_data is not None:
            if summary_only:
                payload['seam_count'] = len(seams_data)
            else:
                payload['seams'] = seams_data
            payload['seam_hints'] = seam_hints or []
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return int(hard_found)

    print(f'机械校验汇总：{len(rows)} 章｜正文汉字 {tot_han:,}（番茄约 {tot_fq:,}）｜均章 {tot_han // cnt:,}｜有提示 {flagged} 章')
    if args.brief and not summary_only and rows and len(selected_rows) < len(rows):
        if want_hygiene:
            compact = '｜'.join(f'{r["cid"]} {r["han"]}字(段均{r["hygiene"]["rhythm"]["avg_para_han"]})' for r in rows)
        else:
            compact = '｜'.join(f'{r["cid"]} {r["han"]}字' for r in rows)
        print(f'各章速览：{compact}')
    if duplicates:
        detail = '；'.join(f'{cid(n)}（{"、".join(dup_files[n])}）' for n in duplicates)
        print('跨目录重复章号冲突：' + detail)
    if missing:
        print('缺章：' + short_ranges(missing))
    if want_hygiene and code_counts and summary_only:
        print('诊断码汇总：' + '、'.join(f'{k}×{v}' for k, v in code_counts.most_common()))
    for r in selected_rows:
        rhythm_tail = ''
        if want_hygiene:
            rh = r['hygiene']['rhythm']
            rhythm_tail = (
                f'｜段均 {rh["avg_para_han"]}（CV {rh["para_cv"]}，≤40占{rh["le40_para_pct"]}%，对话{rh["dialogue_para_pct"]}%，'
                f'的了着{rh["struct_colloq_per_1k"]}，二阶{rh["second_order_per_1k"]}/千，腔调{rh["ai_tone_per_1k"]}/千）'
            )
        print(f'{r["cid"]}｜{r["han"]} 汉字（番茄约 {r["fanqie"]}）{rhythm_tail}')
        for issue in r['hard'] + r['hints']:
            print(f'  - {issue["message"]}')
        if want_hygiene:
            for issue in r['hygiene']['issues']:
                print(f'  - [卫生/{issue["code"]}] {issue["message"]}')
            for vh in r['hygiene'].get('vitality_hints', []):
                print(f'  - [生命力/{vh["code"]}] {vh["message"]}')
            for sh in r['hygiene'].get('strict_single_hits', []):
                print(f'  - [终审单处/{sh["kind"]}] {sh["message"]}')
    if cross_cliches:
        desc = '；'.join(f'{c["term"]}（{"、".join(c["chapters"])}）' for c in cross_cliches)
        print(f'跨章套话复读预警：[生命力/cliche_cross_repeat] {desc}')
    if drift_trend is not None:
        win = drift_trend['window_size']
        print(
            f'首尾对照与窗口波动（前半{win}章→后半{win}章｜{drift_trend["from_cid"]}..{drift_trend["to_cid"]}）：'
            f'段均 {drift_trend["avg_para_han"][0]}→{drift_trend["avg_para_han"][1]}'
            f'（峰值窗 {drift_trend["max_window_avg_para"]}@{drift_trend["max_window_range"]}｜弹性 CV {drift_trend["avg_para_cv"]}/章波 {drift_trend["ch_para_sd"]}）｜'
            f'的了着 {drift_trend["struct_colloq_per_1k"][0]}→{drift_trend["struct_colloq_per_1k"][1]}｜'
            f'语气 {drift_trend["modal_colloq_per_1k"][0]}→{drift_trend["modal_colloq_per_1k"][1]}｜[{drift_trend["status"]}]'
        )
    if library_health and library_health['flags']:
        print(f'书库熵值预警：{format_library_health(library_health)}')
    if seams_data is not None:
        if summary_only:
            print(f'接缝扫描汇总（共 {len(seams_data)} 处相邻接缝，已折叠原文）')
        else:
            print(f'去章题直连接缝预览（共 {len(seams_data)} 处相邻接缝）：')
            for sm in seams_data:
                print(f'  [{sm["from_cid"]} -> {sm["to_cid"]}]')
                for ln in sm['tail']:
                    print(f'    尾｜{ln}')
                for ln in sm['head']:
                    print(f'    首｜{ln}')
        if seam_hints:
            print(f'接缝起收同质提示（共 {len(seam_hints)} 处）：')
            for sh in seam_hints:
                print(f'  - {sh["message"]}')
    print('以上仅为确定性机械检查；文气、去AI腔与连续性请由 Agent 实读核验。')
    return int(hard_found)
