"""Deterministic inspection commands: stats, mechanical check, seams, hygiene, and pre-merge."""
from __future__ import annotations

import collections
import json
import re
from pathlib import Path
from typing import Any

from .common import (
    BOLD,
    INLINE_MARKDOWN_LEAK_RE,
    INLINE_MD_M_RE,
    RESIDUE,
    SCENE_BREAK_RE,
    WorkbenchError,
    cid,
    count_han,
    count_han_and_fanqie,
    is_default_chapters_dir,
    load_book_config,
    read,
    resolve_chapters_dir,
    scan_chapters,
    short_ranges,
    span,
    split_title,
)
from .rules import (
    AI_COLLAPSED_NAMES,
    DRIFT_AVG_PARA_DELTA,
    DRIFT_AVG_PARA_MIN,
    DRIFT_MODAL_DELTA,
    DRIFT_MODAL_MAX,
    DRIFT_STRUCT_DELTA,
    DRIFT_STRUCT_MAX,
    FIRST_ORDER_CLICHES,
    FOURTH_WALL_RE,
    HYGIENE_BRICK_AVG_FAST,
    HYGIENE_BRICK_AVG_WIDE,
    HYGIENE_BRICK_GE80_PCT,
    HYGIENE_BRICK_GT100_PCT,
    HYGIENE_PAIRED_DASH_MIN,
    HYGIENE_SECOND_ORDER_MAX,
    MODAL_COLLOQ_RE,
    PAIRED_DASH_RE,
    SECOND_ORDER_CLICHES,
    SEMI_CLASSICAL_RE,
    STRUCT_COLLOQ_RE,
    SYMMETRIC_CLICHE_RE,
    VITALITY_AVG_PARA_FAST,
    VITALITY_AVG_PARA_WIDE,
    VITALITY_DIALOGUE_MIN,
    VITALITY_MODAL_MIN,
    VITALITY_SEMI_MAX,
    VITALITY_STRUCT_MIN,
    XIAOMAN_NAME_RE,
)

_TRAILING_SINGLE_QUOTE_RE = re.compile(r"(?:‘[^’。！？!?…\n]{1,30}’|'[^'。！？!?…\n]{1,30}')$")
_TERMINAL_PARA_CHARS = frozenset('。！？!?…—~～·”」』"’)）】》〉：:.*]') | {"'"}
_DANGLING_END_CHARS = frozenset('，,、；;（([“「『')
_SCENE_BREAK_LEAD = frozenset('*＊-※—….')
_FIRST_ORDER_RE = re.compile('|'.join(re.escape(x) for x in FIRST_ORDER_CLICHES))
_SECOND_ORDER_RE = re.compile('|'.join(re.escape(x) for x in SECOND_ORDER_CLICHES))
_AI_NAMES_RE = re.compile('|'.join([re.escape(x) for x in AI_COLLAPSED_NAMES] + [XIAOMAN_NAME_RE.pattern]))
_QUOTED_DLG_RE = re.compile(r'“[^”\n]*”|「[^」\n]*」|『[^』\n]*』')
_DLG_OPEN_QUOTES = ('“', '「', '『')


def inspect_chapter(text: str, *, collect_seams: bool = False) -> dict[str, Any]:
    """Single-pass deterministic mechanical check (zero literary scoring)."""
    title, body, offset = split_title(text)
    size, fanqie_size = count_han_and_fanqie(body)
    hard: list[dict[str, Any]] = []
    hints: list[dict[str, Any]] = []
    head2: list[str] = []
    tail2: list[str] = []

    if offset > 1:
        for lead_no, lead_line in enumerate(text.split('\n', offset - 1)[:offset - 1], 1):
            if RESIDUE.search(lead_line):
                hard.append({'line': lead_no, 'type': 'residue', 'message': f'第{lead_no}行疑似施工或乱码残留'})
            if ('**' in lead_line or '__' in lead_line) and BOLD.search(lead_line):
                hints.append({'line': lead_no, 'type': 'bold', 'message': f'第{lead_no}行粗体标记待复核'})

    if not body.strip():
        hard.append({'line': offset, 'type': 'empty', 'message': '空稿'})
        rec: dict[str, Any] = {'title': title, 'han': size, 'fanqie': fanqie_size, 'hard': hard, 'hints': hints}
        if collect_seams:
            rec['head2'], rec['tail2'] = head2, tail2
        return rec

    has_res = bool(RESIDUE.search(body))
    has_bold = ('**' in body or '__' in body) and bool(BOLD.search(body))
    has_md = bool(INLINE_MD_M_RE.search(body))
    chk_dq = '“' in body or '”' in body
    chk_cj = any(ch in body for ch in '「」『』')
    chk_bk = '【' in body or '】' in body
    chk_bm = '《' in body or '》' in body
    chk_sq = '"' in body

    for i, line in enumerate(body.split('\n'), offset):
        stripped = line.strip()
        if not stripped:
            continue
        c0 = stripped[0]
        if c0 in _SCENE_BREAK_LEAD and SCENE_BREAK_RE.match(stripped):
            continue
        if collect_seams:
            if len(head2) < 2:
                head2.append(stripped)
            tail2.append(stripped)
            if len(tail2) > 2:
                tail2.pop(0)
        if has_res and RESIDUE.search(line):
            hard.append({'line': i, 'type': 'residue', 'message': f'第{i}行疑似施工或乱码残留'})
        if has_bold and ('**' in line or '__' in line) and BOLD.search(line):
            hints.append({'line': i, 'type': 'bold', 'message': f'第{i}行粗体标记待复核'})
        if has_md and INLINE_MARKDOWN_LEAK_RE.search(line):
            hints.append({'line': i, 'type': 'markdown_leak', 'message': f'第{i}行疑似残留反引号、子标题或Markdown列表符'})

        issue: str | None = None
        if chk_dq and stripped.count('“') != stripped.count('”'):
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
        rec['head2'], rec['tail2'] = head2, tail2
    return rec


def check_chapter(text: str) -> dict[str, Any]:
    return inspect_chapter(text)


def _is_ignored_ai_name(name: str, ignored: set[str]) -> bool:
    return name in ignored or (name.endswith('小满') and '小满' in ignored)


def inspect_hygiene(
    text: str,
    *,
    ignore_names: set[str] | None = None,
    rhythm_mode: str = 'fast',
    genre: str = '',
) -> dict[str, Any]:
    """Dual-track deterministic audit emitting canonical diagnostic codes and core vitality metrics."""
    title, body, offset = split_title(text)
    ignored = ignore_names or set()
    issues: list[dict[str, Any]] = []
    para_hans: list[int] = []

    if title:
        title_line = max(1, offset - 1)
        for m in _FIRST_ORDER_RE.finditer(title):
            issues.append({'line': title_line, 'code': 'first_order_cliche', 'match': m.group(0), 'message': f'章题命中一阶套话「{m.group(0)}」'})
        for m in _AI_NAMES_RE.finditer(title):
            if not _is_ignored_ai_name(m.group(0), ignored):
                issues.append({'line': title_line, 'code': 'ai_collapsed_name', 'match': m.group(0), 'message': f'章题命中 AI 坍缩名「{m.group(0)}」'})
        for m in FOURTH_WALL_RE.finditer(title):
            issues.append({'line': title_line, 'code': 'fourth_wall', 'match': m.group(0), 'message': f'章题疑似破第四面墙「{m.group(0)}」'})

    has_fo = bool(_FIRST_ORDER_RE.search(body))
    has_so = bool(_SECOND_ORDER_RE.search(body))
    has_sym = bool(SYMMETRIC_CLICHE_RE.search(body))
    has_ai_name = bool(_AI_NAMES_RE.search(body))
    has_fw = bool(FOURTH_WALL_RE.search(body))
    sec2_counts: collections.Counter[str] = collections.Counter()
    dialogue_lines = 0

    for i, line in enumerate(body.split('\n'), offset):
        stripped = line.strip()
        if not stripped or (stripped[0] in _SCENE_BREAK_LEAD and SCENE_BREAK_RE.match(stripped)):
            continue
        p_han = count_han(stripped)
        if p_han:
            para_hans.append(p_han)
        if any(q in stripped for q in _DLG_OPEN_QUOTES):
            dialogue_lines += 1
        if has_fo:
            for m in _FIRST_ORDER_RE.finditer(line):
                issues.append({'line': i, 'code': 'first_order_cliche', 'match': m.group(0), 'message': f'第{i}行命中一阶套话「{m.group(0)}」'})
        if has_so:
            for m in _SECOND_ORDER_RE.finditer(line):
                sec2_counts[m.group(0)] += 1
        if has_sym:
            for m in SYMMETRIC_CLICHE_RE.finditer(line):
                issues.append({'line': i, 'code': 'symmetric_cliche', 'match': m.group(0), 'message': f'第{i}行命中对称解释句「{m.group(0)}」'})
        if has_ai_name:
            for m in _AI_NAMES_RE.finditer(line):
                if not _is_ignored_ai_name(m.group(0), ignored):
                    issues.append({'line': i, 'code': 'ai_collapsed_name', 'match': m.group(0), 'message': f'第{i}行命中 AI 坍缩名「{m.group(0)}」'})
        if has_fw:
            for m in FOURTH_WALL_RE.finditer(line):
                issues.append({'line': i, 'code': 'fourth_wall', 'match': m.group(0), 'message': f'第{i}行正文疑似破第四面墙「{m.group(0)}」'})

    sec2_total = sum(sec2_counts.values())
    repeated_sec2 = [(w, c) for w, c in sec2_counts.most_common() if c >= 2]
    if sec2_total > HYGIENE_SECOND_ORDER_MAX or repeated_sec2:
        top_desc = '、'.join(f'{w}×{c}' for w, c in sec2_counts.most_common(5))
        issues.append({
            'line': 0,
            'code': 'second_order_density',
            'total': sec2_total,
            'counts': dict(sec2_counts.most_common()),
            'message': f'二阶词偏密或复读（本章共 {sec2_total} 次：{top_desc}）',
        })

    p_cnt = len(para_hans)
    tot_body_han = sum(para_hans)
    avg_p = round(tot_body_han / p_cnt, 1) if p_cnt else 0.0
    le40_pct = round(sum(1 for h in para_hans if h <= 40) * 100.0 / p_cnt, 1) if p_cnt else 0.0
    ultra_long_pct = round(sum(1 for h in para_hans if h >= 80) * 100.0 / p_cnt, 1) if p_cnt else 0.0
    gt100_pct = round(sum(1 for h in para_hans if h > 100) * 100.0 / p_cnt, 1) if p_cnt else 0.0
    dialogue_para_pct = round(dialogue_lines * 100.0 / p_cnt, 1) if p_cnt else 0.0
    paired_dash_cnt = len(PAIRED_DASH_RE.findall(body))

    struct_per_1k = round(len(STRUCT_COLLOQ_RE.findall(body)) * 1000.0 / tot_body_han, 1) if tot_body_han else 0.0
    modal_per_1k = round(len(MODAL_COLLOQ_RE.findall(body)) * 1000.0 / tot_body_han, 2) if tot_body_han else 0.0
    narration_only = _QUOTED_DLG_RE.sub('', body)
    semi_per_10k = round(len(SEMI_CLASSICAL_RE.findall(narration_only)) * 10000.0 / tot_body_han, 1) if tot_body_han else 0.0

    # Track 1 (hard hygiene; gates exit code when --strict)
    is_wide = rhythm_mode in ('steady', 'slow') or ('历史' in genre)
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
    if tot_body_han >= 800:
        avg_para_warn = VITALITY_AVG_PARA_WIDE if is_wide else VITALITY_AVG_PARA_FAST
        if p_cnt >= 3 and avg_p > avg_para_warn and not brick_triggered:
            vitality_hints.append({
                'code': 'para_thick',
                'value': avg_p,
                'message': f'段均偏厚（{avg_p} 字，参考上限 {int(avg_para_warn)}）',
            })
        if struct_per_1k < VITALITY_STRUCT_MIN:
            vitality_hints.append({
                'code': 'colloq_dehydration',
                'value': struct_per_1k,
                'message': f'口语结构偏干（的/了/着 {struct_per_1k}/千字，市场带 59–73）',
            })
        if modal_per_1k < VITALITY_MODAL_MIN:
            vitality_hints.append({
                'code': 'modal_flat',
                'value': modal_per_1k,
                'message': f'活人口气偏平（语气词 {modal_per_1k}/千字，市场带 2.8–5.6）',
            })
        if semi_per_10k > VITALITY_SEMI_MAX:
            vitality_hints.append({
                'code': 'semi_classical_hardening',
                'value': semi_per_10k,
                'message': f'非对话半文言压词偏高（{semi_per_10k}/万字）',
            })
        if p_cnt >= 10 and dialogue_para_pct < VITALITY_DIALOGUE_MIN:
            vitality_hints.append({
                'code': 'low_dialogue_share',
                'value': dialogue_para_pct,
                'message': f'对话段偏少（{dialogue_para_pct}%，市场带 30%–50%）',
            })

    rhythm = {
        'para_count': p_cnt,
        'avg_para_han': avg_p,
        'le40_para_pct': le40_pct,
        'ultra_long_para_pct': ultra_long_pct,
        'gt100_para_pct': gt100_pct,
        'dialogue_para_pct': dialogue_para_pct,
        'struct_colloq_per_1k': struct_per_1k,
        'modal_colloq_per_1k': modal_per_1k,
        'semi_classical_per_10k': semi_per_10k,
        'second_order_count': sec2_total,
        'paired_dash_count': paired_dash_cnt,
    }
    return {'issues': issues, 'vitality_hints': vitality_hints, 'rhythm': rhythm}


def cmd_stats(book: Path, args) -> int:
    cfg = load_book_config(book, disabled=getattr(args, 'no_config', False))
    directory = resolve_chapters_dir(args, cfg)
    is_default_dir = is_default_chapters_dir(args, cfg, directory)
    ch_map, missing, _ = scan_chapters(book, directory, args.chapters, start_from_one=is_default_dir)

    han_sizes: dict[int, int] = {}
    fq_sizes: dict[int, int] = {}
    for n, p in ch_map.items():
        _, body, _ = split_title(read(p))
        han_sizes[n], fq_sizes[n] = count_han_and_fanqie(body)

    total_han, total_fq = sum(han_sizes.values()), sum(fq_sizes.values())
    avg_han, avg_fq = total_han // max(len(ch_map), 1), total_fq // max(len(ch_map), 1)

    pub, daily = args.published, args.daily
    if is_default_dir and not args.chapters:
        if pub is None and isinstance(cfg.get('published_chapter'), int):
            pub = cfg['published_chapter']
        if daily is None and isinstance(cfg.get('daily_target'), int) and cfg['daily_target'] > 0:
            daily = cfg['daily_target']

    if args.chapters and (args.published is not None or args.daily is not None):
        raise WorkbenchError('存量估算请使用完整目录，不指定范围')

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

    if getattr(args, 'json', False):
        payload: dict[str, Any] = {
            'chapter_count': len(ch_map),
            'total_han': total_han,
            'total_fanqie': total_fq,
            'avg_han': avg_han,
            'avg_fanqie': avg_fq,
            'min_han': min(han_sizes.values()) if han_sizes else 0,
            'max_han': max(han_sizes.values()) if han_sizes else 0,
            'missing': missing,
            'stock': stock_info,
        }
        if getattr(args, 'per_chapter', False):
            payload['per_chapter'] = [
                {'chapter': n, 'cid': cid(n), 'han': han_sizes[n], 'fanqie': fq_sizes[n]} for n in ch_map
            ]
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return int(bool(missing))

    print(f'{len(ch_map)} 章｜正文汉字 {total_han:,}（番茄口径约 {total_fq:,} 字）｜均章 {avg_han:,} 汉字（番茄约 {avg_fq:,}）')
    if missing:
        print('缺章：' + short_ranges(missing))
    if getattr(args, 'per_chapter', False):
        for n in ch_map:
            print(f'  {cid(n)}｜{han_sizes[n]:,} 汉字（番茄约 {fq_sizes[n]:,}）')
    if stock_info:
        pub_val = stock_info['published']
        prefix = '尚未发布（从 C001 起算）' if pub_val == 0 else f'已发布到 {cid(pub_val)} 后'
        print(
            f'{prefix}连续正文 {stock_info["continuous_chapters"]} 章，'
            f'{stock_info["stock_han"]:,} 汉字 / 番茄约 {stock_info["stock_fanqie"]:,} 字（不等于可发布稿）'
        )
        if stock_info['daily']:
            print(f'按日更 {stock_info["daily"]:,} 字估算：纯汉字 {stock_info["days_han"]:.1f} 天 / 番茄口径 {stock_info["days_fanqie"]:.1f} 天')
    return int(bool(missing))


def _parse_ignore_names(cfg: dict[str, Any], args) -> set[str]:
    names: set[str] = set()
    for part in (str(cfg.get('ignore_names') or '').strip(), getattr(args, 'ignore_names', None) or ''):
        for tok in re.split(r'[、,，;\s]+', part):
            if tok.strip():
                names.add(tok.strip())
    return names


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


def cmd_check(book: Path, args) -> int:
    cfg = load_book_config(book, disabled=getattr(args, 'no_config', False))
    merge_dirs = getattr(args, 'merge_dirs', None) or []
    if merge_dirs and getattr(args, 'dir', None):
        raise WorkbenchError('--merge-dirs 不能与 --dir 同时使用')
    duplicates: list[int] = []
    dup_files: dict[int, list[str]] = {}
    entries: dict[int, tuple[Path, str]] = {}

    if merge_dirs:
        all_found: dict[int, tuple[Path, str]] = {}
        for d in merge_dirs:
            sub_map, _, f_rel = scan_chapters(book, d, None, start_from_one=False)
            for n, p in sub_map.items():
                rel_p = f'{f_rel}/{p.name}' if f_rel != '.' else p.name
                if n in all_found:
                    prev_p, prev_rel = all_found[n]
                    prev_str = f'{prev_rel}/{prev_p.name}' if prev_rel != '.' else prev_p.name
                    dup_files.setdefault(n, [prev_str]).append(rel_p)
                else:
                    all_found[n] = (p, f_rel)
        if not all_found:
            raise WorkbenchError('待合库目录中未找到任何可识别章节')
        lo, hi = span(args.chapters) if args.chapters else (min(all_found), max(all_found))
        entries = {n: all_found[n] for n in sorted(all_found) if lo <= n <= hi}
        dup_files = {n: paths for n, paths in sorted(dup_files.items()) if lo <= n <= hi}
        duplicates = list(dup_files)
        missing = [n for n in range(lo, hi + 1) if n not in all_found]
    else:
        directory = resolve_chapters_dir(args, cfg)
        sub_map, missing, f_rel = scan_chapters(
            book, directory, args.chapters, start_from_one=is_default_chapters_dir(args, cfg, directory)
        )
        entries = {n: (p, f_rel) for n, p in sub_map.items()}

    want_hygiene = bool(getattr(args, 'hygiene', False))
    want_seams = bool(getattr(args, 'seams', False))
    want_strict = bool(getattr(args, 'strict', False))
    ignore_names = _parse_ignore_names(cfg, args) if want_hygiene else set()

    hard_found = bool(missing or duplicates)
    rows: list[dict[str, Any]] = []
    seam_records: list[tuple[int, dict[str, Any]]] = []
    tot_han = tot_fq = hygiene_flagged = vitality_flagged = 0

    for n, (p, f_rel) in entries.items():
        raw_text = read(p)  # single disk read per chapter
        rec = inspect_chapter(raw_text, collect_seams=want_seams)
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
            hyg = inspect_hygiene(
                raw_text,
                ignore_names=ignore_names,
                rhythm_mode=str(cfg.get('rhythm') or 'fast'),
                genre=str(cfg.get('genre') or ''),
            )
            row['hygiene'] = hyg
            if hyg['issues']:
                hygiene_flagged += 1
            if hyg.get('vitality_hints'):
                vitality_flagged += 1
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
            return bool(hyg['issues'] or hyg.get('vitality_hints'))
        return False

    cnt = max(len(rows), 1)
    flagged = sum(1 for r in rows if _row_flagged(r))
    seams_data = _build_seams(seam_records) if want_seams else None

    drift_trend: dict[str, Any] | None = None
    if want_hygiene and len(rows) >= 3:
        win = 3 if len(rows) >= 6 else (2 if len(rows) >= 4 else 1)
        head_rh = [r['hygiene']['rhythm'] for r in rows[:win]]
        tail_rh = [r['hygiene']['rhythm'] for r in rows[-win:]]
        h_avg_p = round(sum(x['avg_para_han'] for x in head_rh) / win, 1)
        t_avg_p = round(sum(x['avg_para_han'] for x in tail_rh) / win, 1)
        h_struct = round(sum(x['struct_colloq_per_1k'] for x in head_rh) / win, 1)
        t_struct = round(sum(x['struct_colloq_per_1k'] for x in tail_rh) / win, 1)
        h_modal = round(sum(x['modal_colloq_per_1k'] for x in head_rh) / win, 2)
        t_modal = round(sum(x['modal_colloq_per_1k'] for x in tail_rh) / win, 2)
        avg_para_delta = round(t_avg_p - h_avg_p, 1)
        struct_delta = round(t_struct - h_struct, 1)
        modal_delta = round(t_modal - h_modal, 2)
        drift_flags: list[str] = []
        if t_avg_p > DRIFT_AVG_PARA_MIN and avg_para_delta >= DRIFT_AVG_PARA_DELTA:
            drift_flags.append('段长膨胀')
        if t_struct < DRIFT_STRUCT_MAX and struct_delta <= DRIFT_STRUCT_DELTA:
            drift_flags.append('口语脱水')
        if t_modal < DRIFT_MODAL_MAX and modal_delta <= DRIFT_MODAL_DELTA:
            drift_flags.append('语气发干')
        drift_trend = {
            'from_cid': rows[0]['cid'],
            'to_cid': rows[-1]['cid'],
            'window_size': win,
            'avg_para_han': [h_avg_p, t_avg_p],
            'struct_colloq_per_1k': [h_struct, t_struct],
            'modal_colloq_per_1k': [h_modal, t_modal],
            'status': '稳定' if not drift_flags else '漂移预警：' + '、'.join(drift_flags),
            'flags': drift_flags,
        }

    if getattr(args, 'json', False):
        summary: dict[str, Any] = {
            'chapter_count': len(rows),
            'total_han': tot_han,
            'total_fanqie': tot_fq,
            'avg_han': tot_han // cnt,
            'avg_fanqie': tot_fq // cnt,
            'flagged_chapters': flagged,
            'missing': missing,
            'hard_found': hard_found,
        }
        if merge_dirs:
            summary['duplicates'] = sorted(set(duplicates))
            summary['duplicate_files'] = {cid(n): paths for n, paths in dup_files.items()}
        if want_hygiene:
            summary['hygiene_flagged'] = hygiene_flagged
            summary['vitality_flagged'] = vitality_flagged
            if drift_trend is not None:
                summary['drift_trend'] = drift_trend
        payload: dict[str, Any] = {
            'summary': summary,
            'chapters': [r for r in rows if (not args.brief or _row_flagged(r))],
        }
        if seams_data is not None:
            payload['seams'] = seams_data
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return int(hard_found)

    print(f'机械校验汇总：{len(rows)} 章｜正文汉字 {tot_han:,}（番茄约 {tot_fq:,}）｜均章 {tot_han // cnt:,}｜有提示 {flagged} 章')
    if duplicates:
        detail = '；'.join(f'{cid(n)}（{"、".join(dup_files[n])}）' for n in duplicates)
        print('跨目录重复章号冲突：' + detail)
    if missing:
        print('缺章：' + short_ranges(missing))
    for r in rows:
        if args.brief and not _row_flagged(r):
            continue
        rhythm_tail = ''
        if want_hygiene:
            rh = r['hygiene']['rhythm']
            rhythm_tail = (
                f'｜段均 {rh["avg_para_han"]}（≤40占{rh["le40_para_pct"]}%，对话{rh["dialogue_para_pct"]}%，'
                f'的了着{rh["struct_colloq_per_1k"]}，语气{rh["modal_colloq_per_1k"]}，二阶{rh["second_order_count"]}次）'
            )
        print(f'{r["cid"]}｜{r["han"]} 汉字（番茄约 {r["fanqie"]}）{rhythm_tail}')
        for issue in r['hard'] + r['hints']:
            print(f'  - {issue["message"]}')
        if want_hygiene:
            for issue in r['hygiene']['issues']:
                print(f'  - [卫生/{issue["code"]}] {issue["message"]}')
            for vh in r['hygiene'].get('vitality_hints', []):
                print(f'  - [生命力/{vh["code"]}] {vh["message"]}')
    if drift_trend is not None:
        print(
            f'跨章漂移趋势（{drift_trend["from_cid"]}→{drift_trend["to_cid"]}）：'
            f'段均 {drift_trend["avg_para_han"][0]}→{drift_trend["avg_para_han"][1]}｜'
            f'的了着 {drift_trend["struct_colloq_per_1k"][0]}→{drift_trend["struct_colloq_per_1k"][1]}｜'
            f'语气 {drift_trend["modal_colloq_per_1k"][0]}→{drift_trend["modal_colloq_per_1k"][1]}｜[{drift_trend["status"]}]'
        )
    if seams_data is not None:
        print(f'去章题直连接缝预览（共 {len(seams_data)} 处相邻接缝）：')
        for sm in seams_data:
            print(f'  [{sm["from_cid"]} -> {sm["to_cid"]}]')
            for ln in sm['tail']:
                print(f'    尾｜{ln}')
            for ln in sm['head']:
                print(f'    首｜{ln}')
    print('以上仅为确定性机械检查；文气、去AI腔与连续性请由 Agent 实读核验。')
    return int(hard_found)
