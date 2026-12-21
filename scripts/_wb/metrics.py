"""Cross-chapter metrics, voice baseline, library entropy, seam analysis, drift radar, and stats/check commands."""
from __future__ import annotations

import collections
import json
import math
import re
from pathlib import Path
from typing import Any

from .audit import calc_para_cv, inspect_cast_name_typos, inspect_chapter, inspect_hygiene, iter_body_paragraphs
from .common import (
    SCHEMA_VERSION,
    WorkbenchError,
    cid,
    count_han_and_fanqie,
    extract_h2_section,
    find_suffix_chapter_files,
    in_book,
    is_default_chapters_dir,
    load_book_config,
    parse_chapter_words_band,
    parse_cn_int,
    parse_ignore_names,
    range_list,
    read,
    resolve_chapters_dir,
    scan_chapters,
    short_ranges,
    span,
    split_markdown_sections,
    split_title,
)
from .flavor import load_flavor_contract
from .outline import extract_cast_names
from .rules import (
    ALL_DIAGNOSTIC_CODES,
    ARCHIVED_CAST_H2_TITLES,
    CARRIER_THRESHOLDS,
    CHAPTER_SHORT_HINT_FANQIE,
    CROSS_CLICHE_MIN_CHAPTERS,
    CROSS_CLICHE_WINDOW,
    DRIFT_AVG_PARA_DELTA,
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
    DRIFT_REL_RISE_RATIO,
    DRIFT_STRUCT_DELTA,
    DRIFT_STRUCT_MAX,
    EXCL_RE,
    FLAVOR_IMAGERY_RE,
    FLAVOR_REASON_RE,
    FLAVOR_SLANG_RE,
    LIBRARY_MAX_ACTIVE_CAST,
    LIBRARY_MAX_ACTIVE_RULES,
    LIBRARY_MAX_HOT_STATE_LINES,
    LIBRARY_MAX_STATE_BYTES,
    SEAM_ENDING_AI_RE,
    SEAM_TEMPLATE_END_RE,
    SEAM_TIME_JUMP_MIN_RUN,
    SEAM_TIME_JUMP_RE,
    SEAM_WEATHER_OPENING_MIN_RUN,
    SEAM_WEATHER_OPENING_RE,
    STRUCT_COLLOQ_RE,
    VOICE_BASELINE_MIN_CHAPTERS,
    VOICE_BASELINE_MIN_HAN,
    VOICE_BASELINE_WINDOW,
    expects_warm_heat,
    resolve_carrier_tier,
)


def compute_voice_baseline(bodies: list[str]) -> dict[str, Any] | None:
    """Compute a deterministic 1-line voice + flavor fingerprint from recent chapter bodies."""
    tot_han = p_cnt = ge80_cnt = le15_cnt = dlg_cnt = bare_dlg_cnt = excl_cnt = struct_cnt = 0
    reason_cnt = imagery_cnt = slang_cnt = 0
    valid_chapters = 0
    all_plens: list[int] = []
    for body in bodies:
        valid_paras, _ = iter_body_paragraphs(body, start_line=1)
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
        reason_cnt += len(FLAVOR_REASON_RE.findall(body))
        imagery_cnt += len(FLAVOR_IMAGERY_RE.findall(body))
        slang_cnt += len(FLAVOR_SLANG_RE.findall(body))
    if valid_chapters < VOICE_BASELINE_MIN_CHAPTERS or p_cnt == 0 or tot_han < VOICE_BASELINE_MIN_HAN:
        return None
    return {
        'window_chapters': valid_chapters,
        'avg_para_han': round(tot_han / p_cnt, 1),
        'para_cv': calc_para_cv(all_plens),
        'le15_para_pct': round(le15_cnt * 100.0 / p_cnt, 1),
        'ge80_para_pct': round(ge80_cnt * 100.0 / p_cnt, 1),
        'dialogue_para_pct': round(dlg_cnt * 100.0 / p_cnt, 1),
        'bare_dialogue_pct': round(bare_dlg_cnt * 100.0 / dlg_cnt, 1) if dlg_cnt else 0.0,
        'excl_per_1k': round(excl_cnt * 1000.0 / tot_han, 1),
        'struct_colloq_per_1k': round(struct_cnt * 1000.0 / tot_han, 1),
        'reason_per_10k': round(reason_cnt * 10000.0 / tot_han, 1),
        'imagery_per_10k': round(imagery_cnt * 10000.0 / tot_han, 1),
        'slang_per_10k': round(slang_cnt * 10000.0 / tot_han, 1),
    }


def format_voice_baseline(vb: dict[str, Any]) -> str:
    return (
        f'段均 {vb["avg_para_han"]} 字（弹性 CV {vb["para_cv"]}｜≤15字 {vb["le15_para_pct"]}%｜≥80字 {vb["ge80_para_pct"]}%）｜'
        f'对话 {vb["dialogue_para_pct"]}%（裸对话 {vb["bare_dialogue_pct"]}%）｜'
        f'！/千 {vb["excl_per_1k"]}｜的了着 {vb["struct_colloq_per_1k"]}/千｜'
        f'风味观测(推演{vb.get("reason_per_10k", 0)}/意象{vb.get("imagery_per_10k", 0)}/市井{vb.get("slang_per_10k", 0)}/万)'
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
        src_txt = rules_h2 if rules_h2 else bible_txt
        rule_secs = [(t, b) for t, b in split_markdown_sections(src_txt, level=3) if not t.startswith('切片')]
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


def _weighted_rhythm_avg(sub_rows: list[dict[str, Any]], key: str, digits: int = 1) -> float:
    tot_w = sum(max(r['han'], 1) for r in sub_rows)
    if not tot_w:
        return 0.0
    val = sum(r['hygiene']['rhythm'][key] * max(r['han'], 1) for r in sub_rows) / tot_w
    return round(val, digits)


def compute_drift_trend(
    rows: list[dict[str, Any]],
    *,
    carrier: str = '',
    rhythm_mode: str = 'fast',
    genre: str = '',
    register: str = '',
) -> dict[str, Any] | None:
    """Compute cross-chapter long-horizon drift radar (carrier-aware bloat & color-temperature-aware heat)."""
    if len(rows) < 3:
        return None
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
    carrier_tier = resolve_carrier_tier(carrier, rhythm_mode, genre)
    ct = CARRIER_THRESHOLDS[carrier_tier]
    drift_para_min = ct['drift_para_min']
    drift_rel_floor = ct['drift_rel_floor']
    warm_track = expects_warm_heat(rhythm_mode, genre, register)

    drift_flags: list[str] = []
    rel_para_rise = ((t_avg_p - h_avg_p) / h_avg_p) if h_avg_p > 0 else 0.0
    if (
        (t_avg_p >= drift_para_min and (avg_para_delta >= DRIFT_AVG_PARA_DELTA or rel_para_rise >= DRIFT_AVG_PARA_REL_RATIO))
        or (t_avg_p >= drift_rel_floor and rel_para_rise >= DRIFT_REL_RISE_RATIO)
    ):
        drift_flags.append('段长膨胀')
    if t_struct < DRIFT_STRUCT_MAX and struct_delta <= DRIFT_STRUCT_DELTA:
        drift_flags.append('口语脱水')
    if warm_track and len(rows) >= 4 and t_modal < DRIFT_MODAL_MAX and modal_delta <= DRIFT_MODAL_DELTA:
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
    if warm_track and len(rows) >= DRIFT_COLD_MIN_CHAPTERS and (
        avg_excl_per_1k < DRIFT_COLD_EXCL_MAX
        or (
            modal_drop_ratio >= DRIFT_COLD_MODAL_DROP_RATIO
            and t_modal < DRIFT_COLD_MODAL_MAX
            and avg_excl_per_1k < DRIFT_COLD_MODAL_EXCL_MAX
        )
    ):
        drift_flags.append('情绪发冷')

    return {
        'from_cid': rows[0]['cid'],
        'to_cid': rows[-1]['cid'],
        'window_size': win,
        'carrier_tier': carrier_tier,
        'warm_track': warm_track,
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
    a = _han_only(tail_line)
    b = _han_only(head_line)
    if len(a) < 8 or len(b) < 8:
        return False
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
    hints: list[dict[str, Any]] = []
    tj_run: list[int] = []
    wx_run: list[int] = []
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

    def _flush_wx() -> None:
        if len(wx_run) >= SEAM_WEATHER_OPENING_MIN_RUN:
            cids = [cid(x) for x in wx_run]
            hints.append({
                'kind': 'consecutive_weather_opening',
                'chapters': cids,
                'message': f'连章天气/环境模板开篇（{"、".join(cids)} 连续 {len(cids)} 章以天色/气候起首，建议直切现场动作）',
            })
        wx_run.clear()

    for idx_o, (n, rec) in enumerate(ordered):
        head2 = rec.get('head2') or []
        tail2 = rec.get('tail2') or []
        first_head = head2[0].strip() if head2 else ''
        is_tj = bool(first_head and SEAM_TIME_JUMP_RE.match(first_head))
        if is_tj:
            if prev_n is not None and n == prev_n + 1:
                tj_run.append(n)
            else:
                _flush_tj()
                tj_run.append(n)
        else:
            _flush_tj()

        is_wx = bool(first_head and SEAM_WEATHER_OPENING_RE.match(first_head))
        if is_wx:
            if prev_n is not None and n == prev_n + 1:
                wx_run.append(n)
            else:
                _flush_wx()
                wx_run.append(n)
        else:
            _flush_wx()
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
    _flush_wx()
    return hints



_TITLE_NORM_RE = re.compile(r'[\s，。、：:；;！？!?\-—·《》“”\"\'（）()【】\[\]]+')
_TITLE_FILE_NUM_RE = re.compile(r'^(?:\d+\s+)?第\s*(\d+|[一二三四五六七八九十百千万零〇两]+)\s*章[\s：:．.、_-]*(.+)$')
_TITLE_CID_FILE_RE = re.compile(r'^C(\d+)$', re.I)
_TITLE_HEADING_RE = re.compile(r'^(?:#+\s*)?第\s*(\d+|[一二三四五六七八九十百千万零〇两]+)\s*章[\s：:．.、_-]+(.+)$')
_TITLE_NON_CH_RE = re.compile(r'(?:大纲|细纲|设定|人物|日志|说明|目录|状态|规划|风味|readme|notes?)', re.I)


def _norm_title(title: str) -> str:
    return _TITLE_NORM_RE.sub('', (title or '').strip())


def _read_title_fast(path: Path, expected_n: int | None = None) -> str:
    try:
        with path.open('rb') as fb:
            raw = fb.read(2048)
        if raw.startswith(b'\xef\xbb\xbf'):
            raw = raw[3:]
        head = raw.decode('utf-8', errors='ignore').replace('\r\n', '\n').replace('\r', '\n')
        head = '\n'.join(head.splitlines()[:16])
    except OSError:
        head = ''
    title, _, _ = split_title(head, expected_n=expected_n)
    if title:
        return title.strip()
    m_fn = _TITLE_FILE_NUM_RE.match(path.stem.strip())
    if m_fn:
        return m_fn.group(2).strip()
    return ''


def _scan_title_ref_entries(book: Path, ref_raw: str) -> list[dict[str, Any]]:
    raw_path = Path(ref_raw).expanduser()
    if raw_path.is_absolute():
        target = raw_path.resolve()
    else:
        cand_book = (book / raw_path).resolve()
        cand_cwd = raw_path.resolve()
        target = cand_book if cand_book.exists() else cand_cwd
    if not target.exists():
        raise WorkbenchError(f'章题参照路径不存在：{ref_raw}', code='title_ref_not_found', exit_code=2)

    out: list[dict[str, Any]] = []
    if target.is_dir():
        dir_label = target.name
        files = sorted(p for p in target.iterdir() if p.is_file() and p.suffix.lower() in ('.md', '.txt'))
        for p in files:
            stem = p.stem.strip()
            m_c = _TITLE_CID_FILE_RE.match(stem)
            m_f = _TITLE_FILE_NUM_RE.match(stem) if not m_c else None
            if m_c:
                n = int(m_c.group(1))
            elif m_f:
                parsed = parse_cn_int(m_f.group(1))
                if parsed is None or parsed <= 0:
                    continue
                n = parsed
            else:
                if _TITLE_NON_CH_RE.search(stem):
                    continue
                continue
            t = _read_title_fast(p, expected_n=n)
            nm = _norm_title(t)
            if not nm:
                continue
            out.append({
                'chapter': n,
                'cid': cid(n),
                'title': t,
                'norm': nm,
                'source': f'{dir_label}/{cid(n)}',
                'key': (str(p.resolve()), n),
            })
        out.sort(key=lambda x: x['chapter'])
        return out

    # Single merged volume TXT/MD file
    file_label = target.stem
    try:
        text = target.read_text('utf-8-sig', errors='ignore')
    except OSError as exc:
        raise WorkbenchError(f'读取章题参照文件失败：{ref_raw}（{exc}）', code='title_ref_read_error', exit_code=2) from exc
    resolved = str(target.resolve())
    for raw_ln in text.splitlines():
        s = raw_ln.strip()
        if not s or len(s) > 80:
            continue
        m_h = _TITLE_HEADING_RE.match(s)
        if not m_h:
            continue
        n = parse_cn_int(m_h.group(1))
        if n is None or n <= 0:
            continue
        t = m_h.group(2).strip().strip('#').strip()
        nm = _norm_title(t)
        if not nm:
            continue
        out.append({
            'chapter': n,
            'cid': cid(n),
            'title': t,
            'norm': nm,
            'source': f'{file_label}/{cid(n)}',
            'key': (resolved, n),
        })
    return out


def _audit_chapter_titles(
    target_entries: list[dict[str, Any]],
    extra_entries: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[int, list[dict[str, Any]]]]:
    seen_keys: set[tuple[str, int]] = set()
    pool: list[dict[str, Any]] = []
    for item in target_entries:
        seen_keys.add(item['key'])
        pool.append({**item, 'in_target': True})
    for item in extra_entries:
        if item['key'] in seen_keys:
            continue
        seen_keys.add(item['key'])
        pool.append({**item, 'in_target': False})

    groups: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for item in pool:
        if item['norm']:
            groups[item['norm']].append(item)

    dup_groups: list[dict[str, Any]] = []
    per_ch_hints: dict[int, list[dict[str, Any]]] = collections.defaultdict(list)
    for nm, items in groups.items():
        if len(items) < 2 or not any(x['in_target'] for x in items):
            continue
        items_sorted = sorted(items, key=lambda x: (x['chapter'], x['source']))
        sources = {x['source'].split('/')[0] if '/' in x['source'] else '__local__' for x in items_sorted}
        dup_groups.append({
            'title': items_sorted[0]['title'],
            'norm_title': nm,
            'cross_source': len(sources) > 1 or any(not x['in_target'] for x in items_sorted),
            'chapters': [
                {
                    'cid': x['cid'],
                    'chapter': x['chapter'],
                    'title': x['title'],
                    'source': x['source'],
                    'in_target': x['in_target'],
                }
                for x in items_sorted
            ],
        })
        for x in items_sorted:
            if not x['in_target']:
                continue
            others = [y['source'] for y in items_sorted if y['key'] != x['key']]
            per_ch_hints[x['chapter']].append({
                'line': 1,
                'type': 'title_duplicate',
                'title': x['title'],
                'conflicts': others,
                'message': f'章题「{x["title"]}」与 {"、".join(others)} 重复（跨卷/全书撞名）',
            })
    dup_groups.sort(key=lambda g: g['chapters'][0]['chapter'])

    similar_pairs: list[dict[str, Any]] = []
    seen_pairs: set[tuple[tuple[str, int], tuple[str, int]]] = set()
    han_entries = [(x, _han_only(x['norm'])) for x in pool if len(_han_only(x['norm'])) >= 3]
    for i in range(len(han_entries)):
        a, ha = han_entries[i]
        sa = set(ha)
        for j in range(i + 1, len(han_entries)):
            b, hb = han_entries[j]
            if a['norm'] == b['norm']:
                continue
            if not (a['in_target'] or b['in_target']):
                continue
            pk = (a['key'], b['key']) if a['key'] <= b['key'] else (b['key'], a['key'])
            if pk in seen_pairs:
                continue
            sb = set(hb)
            ov = len(sa & sb)
            jac = ov / len(sa | sb) if (sa | sb) else 0.0
            contained = ha in hb or hb in ha
            if contained or (ov >= 3 and jac >= 0.65):
                seen_pairs.add(pk)
                similar_pairs.append({
                    'chapters': [
                        {'cid': a['cid'], 'title': a['title'], 'source': a['source']},
                        {'cid': b['cid'], 'title': b['title'], 'source': b['source']},
                    ],
                    'overlap': ov,
                    'jaccard': round(jac, 2),
                    'contained': contained,
                    'message': f'{a["source"]}「{a["title"]}」与 {b["source"]}「{b["title"]}」高度撞词',
                })
    similar_pairs.sort(key=lambda x: (-int(x['contained']), -x['jaccard'], x['chapters'][0]['cid']))
    return dup_groups, similar_pairs[:50], dict(per_ch_hints)


def _parse_code_filter(args) -> set[str]:
    raw = getattr(args, 'codes', None) or ''
    tokens = {tok.strip() for tok in re.split(r'[、,，;\s]+', raw) if tok.strip()}
    unknown = sorted(tok for tok in tokens if tok not in ALL_DIAGNOSTIC_CODES)
    if unknown:
        raise WorkbenchError(f'未知诊断码：{"、".join(unknown)}', code='invalid_args', exit_code=2)
    return tokens


def cmd_stats(book: Path, args) -> int:
    want_json = bool(getattr(args, 'json', False))
    cfg = load_book_config(book, disabled=getattr(args, 'no_config', False))
    directory = resolve_chapters_dir(args, cfg)
    is_default_dir = is_default_chapters_dir(args, cfg, directory, book=book)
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
                continue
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
            start_from_one=is_default_chapters_dir(args, cfg, directory, book=book),
            quiet_ignored=want_json,
        )
        entries = {n: (p, f_rel) for n, p in sub_map.items()}

    want_hygiene = bool(getattr(args, 'hygiene', False))
    want_seams = bool(getattr(args, 'seams', False))
    want_strict = bool(getattr(args, 'strict', False))
    want_strict_flavor = bool(getattr(args, 'strict_flavor', False))
    want_strict_single = bool(getattr(args, 'strict_single', False))
    title_refs = getattr(args, 'title_ref', None) or []
    want_titles = bool(getattr(args, 'titles', False)) or bool(title_refs)
    if want_strict_single and not want_hygiene:
        raise WorkbenchError('--strict-single 必须配合 --hygiene 使用', code='invalid_args', exit_code=2)
    if want_strict_flavor and not want_hygiene:
        raise WorkbenchError('--strict-flavor 必须配合 --hygiene 使用', code='invalid_args', exit_code=2)
    summary_only = bool(getattr(args, 'summary_only', False))
    code_filter = _parse_code_filter(args)
    limit = getattr(args, 'limit', None)
    ignore_names = parse_ignore_names(str(cfg.get('ignore_names') or ''), getattr(args, 'ignore_names', None) or '')
    flavor_contract = load_flavor_contract(book) if want_hygiene else None
    cast_path = book / '设定' / '人物.md'
    cast_names = extract_cast_names(read(cast_path)) if cast_path.is_file() else ()

    hard_found = bool(missing or duplicates)
    rows: list[dict[str, Any]] = []
    seam_records: list[tuple[int, dict[str, Any]]] = []
    tot_han = tot_fq = hygiene_flagged = vitality_flagged = flavor_flagged = flavor_hard_flagged = strict_single_total = 0
    code_counts: collections.Counter[str] = collections.Counter()
    cw_band = parse_chapter_words_band(cfg.get('chapter_words'))

    for n, (p, f_rel) in entries.items():
        raw_text = read(p)
        rec = inspect_chapter(raw_text, collect_seams=want_seams, expected_n=n)
        if cast_names:
            rec['hints'].extend(inspect_cast_name_typos(raw_text, cast_names, ignore_names=ignore_names, expected_n=n))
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
            'chapter': n, 'cid': cid(n), 'file': rel_key, 'title': rec['title'],
            'han': rec['han'], 'fanqie': rec['fanqie'], 'hard': rec['hard'], 'hints': rec['hints'],
        }
        if want_hygiene:
            hyg_raw = inspect_hygiene(
                raw_text,
                ignore_names=ignore_names,
                carrier=str(cfg.get('carrier') or ''),
                rhythm_mode=str(cfg.get('rhythm') or 'fast'),
                genre=str(cfg.get('genre') or ''),
                register=str(cfg.get('register') or ''),
                expected_n=n,
                strict_single=want_strict_single,
                banned_terms=flavor_contract.banned_terms if flavor_contract else (),
                watch_terms=flavor_contract.watch_terms if flavor_contract else (),
                exempt_terms=flavor_contract.exempt_terms if flavor_contract else (),
            )
            for iss in hyg_raw['issues']:
                code_counts[iss['code']] += 1
            for vh in hyg_raw.get('vitality_hints', []):
                code_counts[vh['code']] += 1
            if hyg_raw['issues']:
                hygiene_flagged += 1
            if hyg_raw.get('vitality_hints'):
                vitality_flagged += 1
            if hyg_raw.get('flavor_clashes'):
                flavor_flagged += 1
                if any(fc.get('severity', 'hard') != 'watch' for fc in hyg_raw['flavor_clashes']):
                    flavor_hard_flagged += 1
            if want_strict_single:
                strict_single_total += len(hyg_raw.get('strict_single_hits', []))
            hyg = hyg_raw
            if code_filter:
                hyg = {
                    'issues': [x for x in hyg_raw['issues'] if x['code'] in code_filter],
                    'vitality_hints': [x for x in hyg_raw.get('vitality_hints', []) if x['code'] in code_filter],
                    'flavor_clashes': [x for x in hyg_raw.get('flavor_clashes', []) if x['code'] in code_filter],
                    'rhythm': hyg_raw['rhythm'],
                    'first_order_matches': hyg_raw.get('first_order_matches', []),
                }
                if want_strict_single:
                    hyg['strict_single_hits'] = hyg_raw.get('strict_single_hits', [])
            row['hygiene'] = hyg
        rows.append(row)
        if want_seams:
            seam_records.append((n, rec))

    target_title_entries: list[dict[str, Any]] = []
    extra_title_entries: list[dict[str, Any]] = []
    for r in rows:
        n_r = r['chapter']
        p_r = entries[n_r][0]
        t_r = (r.get('title') or '').strip()
        if not t_r:
            t_r = _read_title_fast(p_r, expected_n=n_r)
        nm_r = _norm_title(t_r)
        if nm_r:
            target_title_entries.append({
                'chapter': n_r,
                'cid': r['cid'],
                'title': t_r,
                'norm': nm_r,
                'source': r['cid'],
                'key': (str(p_r.resolve()), n_r),
            })
    if not merge_dirs and args.chapters:
        all_dir_map, _, _ = scan_chapters(book, directory, None, start_from_one=False, quiet_ignored=True)
        for n_x, p_x in all_dir_map.items():
            if n_x in entries:
                continue
            t_x = _read_title_fast(p_x, expected_n=n_x)
            nm_x = _norm_title(t_x)
            if nm_x:
                extra_title_entries.append({
                    'chapter': n_x,
                    'cid': cid(n_x),
                    'title': t_x,
                    'norm': nm_x,
                    'source': cid(n_x),
                    'key': (str(p_x.resolve()), n_x),
                })
    for ref_arg in title_refs:
        extra_title_entries.extend(_scan_title_ref_entries(book, ref_arg))
    duplicate_titles, similar_titles, title_dup_hints = _audit_chapter_titles(target_title_entries, extra_title_entries)
    if want_titles:
        for r in rows:
            t_hints = title_dup_hints.get(r['chapter'])
            if t_hints:
                r['hints'].extend(t_hints)

    if want_strict and want_hygiene and hygiene_flagged > 0:
        hard_found = True
    if want_strict_flavor and want_hygiene and flavor_hard_flagged > 0:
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

    drift_trend = (
        compute_drift_trend(
            rows,
            carrier=str(cfg.get('carrier') or ''),
            rhythm_mode=str(cfg.get('rhythm') or 'fast'),
            genre=str(cfg.get('genre') or ''),
            register=str(cfg.get('register') or ''),
        )
        if want_hygiene else None
    )
    library_health = compute_library_health(book)

    selected_rows = [] if summary_only else [r for r in rows if (not args.brief or _row_flagged(r))]
    if limit is not None:
        selected_rows = selected_rows[:limit]

    if want_json:
        summary: dict[str, Any] = {
            'chapter_count': len(rows), 'total_han': tot_han, 'total_fanqie': tot_fq,
            'avg_han': tot_han // cnt, 'avg_fanqie': tot_fq // cnt, 'flagged_chapters': flagged,
            'missing': missing, 'missing_ranges': range_list(missing),
            'duplicates': sorted(set(duplicates)),
            'duplicate_files': {cid(n): paths for n, paths in dup_files.items()},
            'short_chapters': short_chapters, 'hard_found': hard_found,
        }
        if library_health is not None:
            summary['library_health'] = library_health
        if want_titles or duplicate_titles:
            summary['duplicate_titles'] = duplicate_titles
        if want_titles:
            summary['similar_titles'] = similar_titles
        if want_hygiene:
            summary['hygiene_flagged'] = hygiene_flagged
            summary['vitality_flagged'] = vitality_flagged
            summary['flavor_flagged'] = flavor_flagged
            summary['flavor_hard_flagged'] = flavor_hard_flagged
            if want_strict_single:
                summary['strict_single_total'] = strict_single_total
            summary['code_counts'] = dict(code_counts.most_common())
            if drift_trend is not None:
                summary['drift_trend'] = drift_trend
            if cross_cliches:
                summary['cross_chapter_cliches'] = cross_cliches
        payload: dict[str, Any] = {
            'ok': not hard_found, 'schema_version': SCHEMA_VERSION,
            'summary': summary, 'chapters': selected_rows,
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
                lbl = '风味' if vh['code'] == 'flavor_clash' else '生命力'
                print(f'  - [{lbl}/{vh["code"]}] {vh["message"]}')
            for sh in r['hygiene'].get('strict_single_hits', []):
                print(f'  - [终审单处/{sh["kind"]}] {sh["message"]}')
    if duplicate_titles:
        print(f'跨卷/全书重名章题（共 {len(duplicate_titles)} 组）：')
        for dg in duplicate_titles:
            locs = '、'.join(c['source'] for c in dg['chapters'])
            print(f'  - 「{dg["title"]}」：{locs}')
    if want_titles and similar_titles:
        print(f'高度相似章题提示（共 {len(similar_titles)} 组）：')
        for sg in similar_titles[:20]:
            print(f'  - {sg["message"]}')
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
