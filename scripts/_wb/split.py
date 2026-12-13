"""Lossless two-pass sequentiality-aware raw TXT chapter splitter."""
from __future__ import annotations

import collections
import json
import os
import re
import shutil
from pathlib import Path
from typing import Any

from .common import (
    CN_NUM_CHARS,
    SCHEMA_VERSION,
    SEPARATOR_LINE_RE,
    WorkbenchError,
    chapter_number,
    cid,
    clean_invisible,
    count_han,
    count_han_and_fanqie,
    load_book_config,
    normalize_digits,
    parse_cn_int,
    plain_title_ok,
    range_list,
    read_with_encoding,
    short_ranges,
)
from .fs import ROOT, assert_writable_chapter_dir, atomic_write_text
from .rules import AUTHOR_NOTE_RE

SPLIT_VOLUME_RE = re.compile(
    rf'^\s*(?:#{{1,3}}\s*)?第\s*([0-9]{{1,4}}|[{CN_NUM_CHARS}]+)\s*卷(?:[\s：:、.\-]+(.*))?$'
)
SPLIT_CHAPTER_RE = re.compile(
    rf'^\s*(#{{1,6}}\s*)?(?:第\s*([0-9]{{1,5}}|[{CN_NUM_CHARS}]+)\s*'
    rf'(?:章(?!程|节|宗|案|法|礼|规)(?:\s*[:：、.\-]\s*|\s*)|[节回](?:\s*[:：、.\-]\s*|\s+|$))'
    rf'|C([0-9]{{1,5}})(?!\d)(?:\s*[:：、.\-]\s*|\s+|$))(.*)$',
    re.I,
)
_SPLIT_EXTRA_RE = re.compile(
    r'^\s*(#{1,6}\s*)?(番外|外传|后记|完本感言|上架感言|单章感言|请假条?|卷末总结|作者的话|作者有话说)'
    r'(?:[\s：:、.\-—0-9一二三四五六七八九十零〇]+.*)?$'
)
_SPLIT_CAND_RE = re.compile(
    r'^[^\S\n]*(?:#{1,6}[^\S\n]*)?(?:第|[Cc][0-9０-９]|[0-9０-９]{1,5}章|番外|外传|后记|完本感言|上架感言|单章感言|请假|卷末总结|作者的话|作者有话说)',
    re.M,
)
_SPLIT_TYPO_NO_ZHANG_RE = re.compile(r'^\s*(#{1,6}\s*)?第\s*([0-9]{1,5})\s+(\S.*)$')
_SPLIT_TYPO_PIAN_RE = re.compile(rf'^\s*(#{{1,6}}\s*)?第\s*([0-9]{{1,5}}|[{CN_NUM_CHARS}]+)\s*篇(?:\s*[:：、.\-]\s*|\s+)(.*)$')
_SPLIT_TYPO_NO_DI_RE = re.compile(r'^\s*(#{1,6}\s*)?([0-9]{1,5})章(?!程|节|宗|案|法|礼|规)(?:\s*[:：、.\-]\s*|\s+)(.*)$')
_SPLIT_BRACKET_OPENERS = '《【（(「『['
_TYPO_NO_ZHANG_PROSE_LEAD = tuple('个次天年月日名位种件步条层重回遍项道把张句声阵股拳刀剑步')
_SPLIT_PLAIN_JIE_RE = re.compile(rf'^第\s*(?:[0-9]{{1,5}}|[{CN_NUM_CHARS}]+)\s*节')
_SPLIT_SHORT_BARE_C_RE = re.compile(r'^C[0-9]{1,2}(?!\d)', re.I)
_UNSEP_PROSE_LEAD = tuple('的了着过是也都就又还里中前后时完写看说到讲')
_UNSEP_PROSE_BODY_RE = re.compile(r'[。！？，,；;他她它我你]')


def _strip_chapter_notes(body: str) -> str:
    lines = body.split('\n')
    while lines:
        tail = lines[-1].strip()
        if not tail:
            lines.pop()
            continue
        if SEPARATOR_LINE_RE.match(tail):
            lines.pop()
            continue
        if AUTHOR_NOTE_RE.match(tail) and len(tail) <= 120:
            lines.pop()
            continue
        break
    cleaned = [ln for ln in lines if not SEPARATOR_LINE_RE.match(ln.strip())]
    return '\n'.join(cleaned).strip('\n')


def parse_raw_txt_chapters(
    text: str,
    *,
    include_body: bool = True,
    strip_notes: bool = False,
    collapse_empty_dup_headings: bool = True,
) -> dict[str, Any]:
    """Two-pass sequentiality-aware raw TXT chapter splitter."""
    if '\r' in text:
        text = text.replace('\r\n', '\n').replace('\r', '\n')
    text = clean_invisible(text)
    n_len = len(text)

    raw_cands: list[dict[str, Any]] = []
    cn_votes = c_votes = plain_votes = 0
    md_level_counts: collections.Counter[int] = collections.Counter()

    for m in _SPLIT_CAND_RE.finditer(text):
        s = m.start()
        nl = text.find('\n', s)
        e = n_len if nl == -1 else nl
        body_start = n_len if nl == -1 else nl + 1
        stripped = text[s:e].strip()
        if not stripped:
            continue
        is_md = stripped.startswith('#')
        if not is_md and len(stripped) > 60:
            continue
        norm_stripped = normalize_digits(stripped)

        vm = SPLIT_VOLUME_RE.match(norm_stripped)
        if vm:
            vol_title = (vm.group(2) or '').strip()
            inline_cm = SPLIT_CHAPTER_RE.match(vol_title) if vol_title else None
            if inline_cm:
                in_md_prefix = (inline_cm.group(1) or '').strip()
                in_md_lv = len(in_md_prefix) if in_md_prefix else (len(stripped) - len(stripped.lstrip('#')) if is_md else 0)
                in_num = parse_cn_int(inline_cm.group(2) or inline_cm.group(3))
                in_title = (inline_cm.group(4) or '').strip()
                in_sep = inline_cm.start(4) == 0 or vol_title[inline_cm.start(4) - 1] not in '章节回'
                if in_num is not None and (is_md or not _SPLIT_PLAIN_JIE_RE.match(vol_title)):
                    raw_cands.append({
                        'kind': 'vol_inline', 's': s, 'body_start': body_start, 'stripped': stripped,
                        'vol_label': stripped[:vm.start(2)].lstrip('#').strip().rstrip(' ：:、.-'),
                        'num': in_num, 'title': in_title, 'separated': in_sep,
                        'style': 'cn' if inline_cm.group(2) else 'c',
                        'md_level': in_md_lv, 'is_md': is_md,
                    })
                    if inline_cm.group(2):
                        cn_votes += 1
                    else:
                        c_votes += 1
                    continue
            if is_md or not vol_title or plain_title_ok(vol_title, separated=True):
                raw_cands.append({
                    'kind': 'volume', 's': s, 'body_start': body_start,
                    'stripped': stripped, 'label': stripped.lstrip('#').strip(), 'is_md': is_md,
                })
                continue

        em = _SPLIT_EXTRA_RE.match(norm_stripped)
        if em and len(stripped) <= 40:
            has_quote = any(q in stripped for q in '“”「」『』"')
            if is_md or (not has_quote and not stripped.endswith(('，', '、', ','))):
                ekind = 'extra' if em.group(2) in ('番外', '外传') else 'appendix'
                raw_cands.append({
                    'kind': ekind, 's': s, 'body_start': body_start,
                    'stripped': stripped, 'title': stripped.lstrip('#').strip(), 'is_md': is_md,
                })
                continue

        cm = SPLIT_CHAPTER_RE.match(norm_stripped)
        if cm:
            md_lv = len((cm.group(1) or '').strip())
            is_jie = not is_md and bool(_SPLIT_PLAIN_JIE_RE.match(norm_stripped))
            is_short_c = not is_md and bool(_SPLIT_SHORT_BARE_C_RE.match(norm_stripped))
            style = 'cn' if cm.group(2) else 'c'
            num = parse_cn_int(cm.group(2) or cm.group(3))
            if num is None or is_jie:
                continue
            title = (cm.group(4) or '').strip()
            separated = (
                cm.start(4) == 0
                or norm_stripped[cm.start(4) - 1] not in '章节回'
                or (bool(title) and title[0] in _SPLIT_BRACKET_OPENERS)
            )
            if style == 'cn' and (md_lv > 0 or (separated and plain_title_ok(title, True))):
                cn_votes += 1
            elif style == 'c' and (md_lv > 0 or not is_short_c):
                c_votes += 1
            if md_lv > 0:
                if separated or style == 'c':
                    md_level_counts[md_lv] += 1
            elif separated and (style == 'cn' or not is_short_c):
                plain_votes += 1
            raw_cands.append({
                'kind': 'chapter', 's': s, 'body_start': body_start, 'stripped': stripped,
                'num': num, 'title': title, 'separated': separated, 'style': style,
                'md_level': md_lv, 'is_md': is_md, 'is_short_c': is_short_c, 'typo': '',
            })
            continue

        tm = _SPLIT_TYPO_PIAN_RE.match(norm_stripped)
        typo_kind = 'pian'
        if not tm:
            tm = _SPLIT_TYPO_NO_DI_RE.match(norm_stripped)
            typo_kind = 'no_di'
        if not tm:
            tm = _SPLIT_TYPO_NO_ZHANG_RE.match(norm_stripped)
            typo_kind = 'no_zhang'
        if tm:
            t_num = parse_cn_int(tm.group(2))
            t_title = (tm.group(3) or '').strip()
            t_md_lv = len((tm.group(1) or '').strip())
            if t_num is not None and t_num > 0:
                raw_cands.append({
                    'kind': 'chapter', 's': s, 'body_start': body_start, 'stripped': stripped,
                    'num': t_num, 'title': t_title, 'separated': True, 'style': 'cn',
                    'md_level': t_md_lv, 'is_md': is_md, 'is_short_c': False, 'typo': typo_kind,
                })

    prefer_cn = cn_votes > 0 and (c_votes == 0 or cn_votes >= c_votes * 2)
    dominant_md_level: int | None = None
    if md_level_counts and sum(md_level_counts.values()) >= plain_votes:
        dominant_md_level = md_level_counts.most_common(1)[0][0]

    sep_nums = {
        c['num'] for c in raw_cands
        if c['kind'] in ('chapter', 'vol_inline') and (c['separated'] or c['is_md'])
    }

    volumes: list[dict[str, Any]] = []
    zero_chapters: list[dict[str, Any]] = []
    entries: list[dict[str, Any]] = []
    extras: list[dict[str, Any]] = []
    segments: list[tuple[str, dict[str, Any] | None, int]] = [('preface', None, 0)]
    seg_ends: list[int] = []
    cur_volume, prev_pos, cur_line = '', 0, 1
    last_num: int | None = None
    saw_volume_since_ch = False
    vol_offset = 0
    volume_resets: list[dict[str, Any]] = []

    for c in raw_cands:
        kind = c['kind']
        s = c['s']
        body_start = c['body_start']

        if kind == 'volume':
            cur_line += text.count('\n', prev_pos, s)
            prev_pos = s
            seg_ends.append(s)
            cur_volume = c['label']
            v_rec = {'line': cur_line, 'label': cur_volume, 'preface_han': 0}
            volumes.append(v_rec)
            segments.append(('volume', v_rec, body_start))
            saw_volume_since_ch = True
            continue

        if kind in ('extra', 'appendix'):
            if last_num is None and not c['is_md']:
                continue
            cur_line += text.count('\n', prev_pos, s)
            prev_pos = s
            seg_ends.append(s)
            ex_rec = {'kind': kind, 'line': cur_line, 'title': c['title'], 'volume': cur_volume, 'han': 0}
            extras.append(ex_rec)
            segments.append((kind, ex_rec, body_start))
            continue

        style = c['style']
        md_lv = c['md_level']
        is_md = c['is_md']
        if kind == 'chapter':
            if style == 'c' and not is_md and (prefer_cn or c.get('is_short_c')):
                continue
            if md_lv > 0:
                if dominant_md_level is not None and md_lv != dominant_md_level:
                    continue
                if dominant_md_level is None and md_lv >= 3:
                    continue

        num, title, separated, stripped = c['num'], c['title'], c['separated'], c['stripped']
        eff_num = num
        if num > 0:
            if saw_volume_since_ch and num == 1 and last_num is not None and last_num >= 2:
                vol_offset = last_num
                volume_resets.append({'volume': cur_volume, 'offset': vol_offset})
            eff_num = num + vol_offset

        is_first_ch = last_num is None and eff_num in (0, 1)
        is_seq = last_num is not None and (1 <= eff_num - last_num <= 5)
        is_exact_next = last_num is not None and (eff_num == last_num + 1)

        accepted = False
        typo_kind = c.get('typo', '')
        if typo_kind:
            if is_exact_next and len(stripped) <= 60:
                if typo_kind == 'no_zhang':
                    accepted = (
                        bool(title)
                        and not title.startswith(_TYPO_NO_ZHANG_PROSE_LEAD)
                        and not title.endswith(('。', '，', ','))
                    )
                else:
                    accepted = True
        elif num == 0:
            accepted = is_md or (separated and len(stripped) <= 60)
        elif not separated and not is_md:
            if (
                len(stripped) <= 35
                and (is_first_ch or is_exact_next)
                and (not title or (not title.startswith(_UNSEP_PROSE_LEAD) and not _UNSEP_PROSE_BODY_RE.search(title)))
                and num not in sep_nums
            ):
                accepted = True
        else:
            if is_md:
                accepted = True
            elif is_seq or is_first_ch:
                accepted = len(stripped) <= 60
            elif plain_title_ok(title, True):
                accepted = not (style == 'c' and last_num is not None and eff_num - last_num > 50)

        if not accepted:
            continue

        cur_line += text.count('\n', prev_pos, s)
        prev_pos = s
        seg_ends.append(s)
        if kind == 'vol_inline':
            cur_volume = c['vol_label']
            volumes.append({'line': cur_line, 'label': cur_volume, 'preface_han': 0})

        rec = {'chapter': eff_num, 'raw_chapter': num, 'title': title, 'volume': cur_volume, 'line': cur_line}
        (zero_chapters if eff_num == 0 else entries).append(rec)
        segments.append(('zero' if eff_num == 0 else 'entry', rec, body_start))
        if eff_num > 0:
            last_num = eff_num
            saw_volume_since_ch = False

    seg_ends.append(n_len)
    preface_han = 0
    preface_body = ''
    for (kind, target, b_start), b_end in zip(segments, seg_ends):
        chunk = text[b_start:b_end] if b_end > b_start else ''
        if kind == 'preface':
            preface_body = chunk.strip('\n')
            preface_han = count_han(preface_body)
        elif kind == 'volume' and target is not None:
            v_body = chunk.strip('\n')
            target['preface_han'] = count_han(v_body)
            if include_body:
                target['body'] = v_body
        elif kind in ('extra', 'appendix') and target is not None:
            e_body = chunk.strip('\n')
            target['han'] = count_han(e_body)
            if include_body:
                target['body'] = e_body
        elif target is not None:
            body = chunk.strip('\n')
            if strip_notes and kind == 'entry':
                body = _strip_chapter_notes(body)
            han_cnt, fq_cnt = count_han_and_fanqie(body)
            target['han'] = han_cnt
            target['fanqie'] = fq_cnt
            if include_body:
                target['body'] = body

    collapsed_dup_headings: list[dict[str, Any]] = []
    if collapse_empty_dup_headings and len(entries) >= 2:
        filtered_entries: list[dict[str, Any]] = []
        idx_e = 0
        while idx_e < len(entries):
            cur_e = entries[idx_e]
            if (
                idx_e + 1 < len(entries)
                and cur_e['han'] == 0
                and entries[idx_e + 1]['chapter'] == cur_e['chapter']
                and entries[idx_e + 1]['han'] > 0
            ):
                collapsed_dup_headings.append({'chapter': cur_e['chapter'], 'line': cur_e['line'], 'title': cur_e['title']})
                idx_e += 1
                continue
            filtered_entries.append(cur_e)
            idx_e += 1
        entries = filtered_entries

    seen = collections.Counter(e['chapter'] for e in entries)
    duplicates = sorted(n for n, cnt in seen.items() if cnt > 1)
    duplicate_details = [
        {'chapter': n, 'occurrences': [{'line': e['line'], 'title': e['title']} for e in entries if e['chapter'] == n]}
        for n in duplicates
    ]
    unique = sorted(seen)
    missing = [n for n in range(unique[0], unique[-1] + 1) if n not in seen] if unique else []
    empty_chapters = [e['chapter'] for e in entries if e['han'] == 0]

    return {
        'volumes': volumes, 'volume_resets': volume_resets,
        'preface_han': preface_han, 'preface_body': preface_body if include_body else '',
        'zero_chapters': [
            {'line': z['line'], 'title': z['title'], 'han': z['han'], **({'body': z.get('body', '')} if include_body else {})}
            for z in zero_chapters
        ],
        'extras': [
            {'kind': ex['kind'], 'line': ex['line'], 'title': ex['title'], 'han': ex['han'], **({'body': ex.get('body', '')} if include_body else {})}
            for ex in extras
        ],
        'entries': entries, 'duplicates': duplicates, 'duplicate_details': duplicate_details,
        'collapsed_duplicate_headings': collapsed_dup_headings, 'missing': missing,
        'empty_chapters': empty_chapters, 'garble_count': text.count('\ufffd'),
    }


def _suffix_for_dup(idx: int) -> str:
    if idx <= 0:
        return ''
    if idx < 26:
        return chr(ord('a') + idx)
    return f'_{idx + 1}'


def cmd_split(book: Path, args) -> int:
    raw_in = Path(args.source).expanduser()
    if raw_in.is_absolute():
        src = raw_in.resolve()
    else:
        cand_book = (book / raw_in).resolve()
        cand_cwd = (Path.cwd() / raw_in).resolve()
        src = cand_book if cand_book.is_file() else cand_cwd
    if not src.is_file():
        raise WorkbenchError(f'原始生肉文件不存在：{args.source}', code='source_not_found', exit_code=2)
    if src.is_relative_to(ROOT):
        raise WorkbenchError('禁止从 Skill 自身目录读取切分源', code='path_in_skill', exit_code=2)

    strip_notes = bool(getattr(args, 'strip_notes', False))
    on_duplicate = getattr(args, 'on_duplicate', 'refuse') or 'refuse'
    preface_mode = getattr(args, 'preface', 'file') or 'file'
    allow_empty = bool(getattr(args, 'allow_empty', False))

    text, encoding = read_with_encoding(src)
    parsed = parse_raw_txt_chapters(
        text,
        include_body=not args.dry_run,
        strip_notes=strip_notes,
        collapse_empty_dup_headings=not getattr(args, 'keep_dup_headings', False),
    )
    entries = parsed['entries']
    if not entries:
        raise WorkbenchError(
            f'未能从 {src.name} 识别到任何标准章节标题（如“第一章 标题”或“C001 标题”）',
            code='no_chapters_found',
            exit_code=1,
        )

    cfg = load_book_config(book, disabled=getattr(args, 'no_config', False))
    out_rel = args.out or str(cfg.get('chapters_dir') or '正文').strip() or '正文'
    out_dir = assert_writable_chapter_dir(book, out_rel, cmd_label='切分')

    renumber_map: list[dict[str, Any]] = []
    if parsed['duplicates'] and on_duplicate == 'sequential':
        start_num = entries[0]['chapter'] if entries[0]['chapter'] >= 1 else 1
        for idx, e in enumerate(entries):
            new_n = start_num + idx
            if new_n != e['chapter']:
                renumber_map.append({'from': e['chapter'], 'to': new_n, 'line': e['line'], 'title': e['title']})
            e['chapter'] = new_n
        parsed['duplicates'] = []
        parsed['missing'] = []

    first_num = min(e['chapter'] for e in entries)
    max_num = max(e['chapter'] for e in entries)
    pad = max(3, len(str(max_num)))
    total_han = sum(e['han'] for e in entries)
    total_fq = sum(e.get('fanqie', 0) for e in entries)

    dup_blocking = bool(parsed['duplicates']) and on_duplicate == 'refuse'
    empty_blocking = bool(parsed['empty_chapters']) and not allow_empty
    gap_blocking = bool(parsed['missing']) and not getattr(args, 'allow_gaps', False)
    has_blocking = dup_blocking or empty_blocking or gap_blocking

    dup_seen: collections.Counter[int] = collections.Counter()
    entry_filenames: list[tuple[dict[str, Any], str]] = []
    for e in entries:
        n = e['chapter']
        occ = dup_seen[n]
        dup_seen[n] += 1
        sfx = _suffix_for_dup(occ) if on_duplicate == 'suffix' else ''
        entry_filenames.append((e, f'C{n:0{pad}d}{sfx}.md'))

    extra_writes: list[tuple[str, str, dict[str, Any]]] = []
    skipped_segments: list[dict[str, Any]] = []

    if preface_mode == 'merge-into-first' and not args.dry_run and entries:
        merged_parts: list[str] = []
        if parsed['preface_han'] and parsed.get('preface_body'):
            merged_parts.append(parsed['preface_body'])
            skipped_segments.append({'kind': 'preface', 'line': 1, 'han': parsed['preface_han'], 'written_to': entry_filenames[0][1]})
        for z in parsed['zero_chapters']:
            if z['han'] and z.get('body'):
                zh = f'【{z["title"]}】\n\n' if z['title'] else ''
                merged_parts.append(zh + z['body'])
                skipped_segments.append({'kind': 'zero_chapter', 'line': z['line'], 'han': z['han'], 'written_to': entry_filenames[0][1]})
        if merged_parts:
            entries[0]['body'] = '\n\n'.join(merged_parts + ([entries[0]['body']] if entries[0].get('body') else []))
    else:
        preface_blocks: list[str] = []
        if parsed['preface_han']:
            target_f = '楔子.md' if preface_mode == 'file' else None
            skipped_segments.append({'kind': 'preface', 'line': 1, 'han': parsed['preface_han'], 'written_to': target_f})
            if preface_mode == 'file' and not args.dry_run and parsed.get('preface_body'):
                preface_blocks.append('# 序言\n\n' + parsed['preface_body'])
        for z in parsed['zero_chapters']:
            target_f = '楔子.md' if preface_mode == 'file' else None
            skipped_segments.append({'kind': 'zero_chapter', 'line': z['line'], 'han': z['han'], 'written_to': target_f})
            if preface_mode == 'file' and not args.dry_run and z.get('body'):
                z_title = f'# 第0章 {z["title"]}'.strip()
                preface_blocks.append(z_title + '\n\n' + z['body'])
        if preface_blocks:
            extra_writes.append(('楔子.md', '\n\n'.join(preface_blocks) + '\n', {'kind': 'preface'}))

    for v_idx, v in enumerate(parsed['volumes'], 1):
        if v['preface_han']:
            vf = f'卷{v_idx:02d}_卷首.md' if preface_mode == 'file' else None
            skipped_segments.append({'kind': 'volume_preface', 'line': v['line'], 'han': v['preface_han'], 'written_to': vf})
            if preface_mode == 'file' and not args.dry_run and v.get('body'):
                extra_writes.append((vf, f'# {v["label"]}\n\n{v["body"]}\n', {'kind': 'volume_preface'}))

    extra_idx = app_idx = 0
    for ex in parsed['extras']:
        if ex['kind'] == 'extra':
            extra_idx += 1
            ef = f'番外{extra_idx:02d}.md'
        else:
            app_idx += 1
            ef = f'附录{app_idx:02d}.md'
        skipped_segments.append({'kind': ex['kind'], 'line': ex['line'], 'han': ex['han'], 'written_to': ef})
        if not args.dry_run:
            body_txt = ex.get('body', '')
            extra_writes.append((ef, f'# {ex["title"]}\n\n' + (body_txt + '\n' if body_txt else ''), {'kind': ex['kind']}))

    written = 0
    extra_written: list[str] = []
    if not args.dry_run:
        all_target_names = [fname for _, fname in entry_filenames] + [fname for fname, _, _ in extra_writes]
        new_num_names = {e['chapter']: fname for e, fname in entry_filenames if not fname.endswith(('b.md', 'c.md'))}
        if any((out_dir / name).resolve() == src for name in all_target_names):
            raise WorkbenchError(
                f'切分目标文件与原始输入文件重合（{src.name}），禁止覆写原件；请更换 --out 目录',
                code='source_collision', exit_code=2,
            )
        out_resolved = out_dir.resolve()
        for name in all_target_names:
            cand = out_dir / name
            if cand.is_symlink():
                raise WorkbenchError(f'禁止写入或覆盖符号链接目标：{name}', code='symlink_blocked', exit_code=2)
            if cand.is_dir():
                raise WorkbenchError(f'目标文件名被同名子目录占用：{name}', code='path_conflict', exit_code=2)
            if not cand.resolve().is_relative_to(out_resolved):
                raise WorkbenchError(f'目标路径越界：{name}', code='path_outside_book', exit_code=2)

    if not args.dry_run and not has_blocking:
        same_name, other_name = [], []
        if out_dir.is_dir():
            for p in sorted(out_dir.iterdir()):
                if (p.is_symlink() or p.is_file()) and p.suffix.lower() in ('.md', '.txt'):
                    if p.name in all_target_names:
                        same_name.append(p.name)
                    else:
                        n_old = chapter_number(p)
                        if n_old in new_num_names:
                            other_name.append(p.name)
        if other_name:
            raise WorkbenchError(
                f'目标目录已有同章号但不同文件名的章节文件（如 {other_name[0]}），写入会造成重复章号',
                code='duplicate_chapter', exit_code=1,
            )
        if same_name:
            in_drafts = out_dir.is_relative_to((book / '草稿').resolve())
            if not args.overwrite:
                hint = '请更换 --out 或显式加 --overwrite' if in_drafts else '为防覆盖已有正文，请更换 --out 至草稿/暂存目录'
                raise WorkbenchError(
                    f'目标目录已存在 {len(same_name)} 个同名章节文件（如 {same_name[0]}），{hint}',
                    code='file_exists', exit_code=2,
                )
            if not in_drafts:
                raise WorkbenchError(
                    f'--overwrite 仅允许覆盖 草稿/ 下的暂存切分目录；禁止覆写已有正文目录 {out_rel}',
                    code='overwrite_blocked', exit_code=2,
                )

        if not out_dir.exists():
            out_dir.parent.mkdir(parents=True, exist_ok=True)
            stage_dir = out_dir.with_name(f'.{out_dir.name}.{os.getpid()}.stage')
            stage_dir.mkdir(parents=False, exist_ok=False)
            try:
                for e, fname in entry_filenames:
                    heading = f'# 第{e["chapter"]}章' + (f' {e["title"]}' if e['title'] else '')
                    body = e['body']
                    payload_txt = heading + '\n\n' + (body + '\n' if body else '')
                    with (stage_dir / fname).open('x', encoding='utf-8', newline='\n') as f:
                        f.write(payload_txt)
                    written += 1
                for fname, payload_txt, _ in extra_writes:
                    with (stage_dir / fname).open('x', encoding='utf-8', newline='\n') as f:
                        f.write(payload_txt)
                    extra_written.append(fname)
                os.replace(stage_dir, out_dir)
            except BaseException:
                shutil.rmtree(stage_dir, ignore_errors=True)
                raise
        else:
            created_new: list[Path] = []
            try:
                for e, fname in entry_filenames:
                    dest_file = out_dir / fname
                    heading = f'# 第{e["chapter"]}章' + (f' {e["title"]}' if e['title'] else '')
                    body = e['body']
                    payload_txt = heading + '\n\n' + (body + '\n' if body else '')
                    if args.overwrite and dest_file.exists():
                        atomic_write_text(dest_file, payload_txt)
                    else:
                        with dest_file.open('x', encoding='utf-8', newline='\n') as f:
                            f.write(payload_txt)
                        created_new.append(dest_file)
                    written += 1
                for fname, payload_txt, _ in extra_writes:
                    dest_file = out_dir / fname
                    if args.overwrite and dest_file.exists():
                        atomic_write_text(dest_file, payload_txt)
                    elif not dest_file.exists():
                        with dest_file.open('x', encoding='utf-8', newline='\n') as f:
                            f.write(payload_txt)
                        created_new.append(dest_file)
                    extra_written.append(fname)
            except BaseException:
                for p_new in created_new:
                    p_new.unlink(missing_ok=True)
                raise

    json_volumes = [{'line': v['line'], 'label': v['label'], 'preface_han': v['preface_han']} for v in parsed['volumes']]
    json_zeros = [{'line': z['line'], 'title': z['title'], 'han': z['han']} for z in parsed['zero_chapters']]
    exit_code = int(has_blocking)

    if getattr(args, 'json', False):
        print(json.dumps({
            'ok': not has_blocking, 'schema_version': SCHEMA_VERSION, 'source': str(src),
            'encoding': encoding, 'dry_run': bool(args.dry_run), 'out_dir': out_dir.relative_to(book).as_posix(),
            'chapter_count': len(entries), 'first_chapter': first_num, 'last_chapter': max_num,
            'total_han': total_han, 'total_fanqie': total_fq,
            'preface_han': parsed['preface_han'],
            'volume_preface_han': sum(v['preface_han'] for v in parsed['volumes']),
            'zero_chapters': json_zeros, 'volumes': json_volumes, 'volume_resets': parsed['volume_resets'],
            'skipped_segments': skipped_segments, 'duplicates': parsed['duplicates'],
            'duplicate_details': parsed['duplicate_details'],
            'collapsed_duplicate_headings': parsed['collapsed_duplicate_headings'],
            'renumber_map': renumber_map, 'missing': parsed['missing'],
            'missing_ranges': range_list(parsed['missing']), 'empty_chapters': parsed['empty_chapters'],
            'garble_count': parsed['garble_count'], 'written': written, 'extra_files_written': extra_written,
        }, ensure_ascii=False, indent=2))
        return exit_code

    vol_prefaces = [v for v in parsed['volumes'] if v['preface_han']]
    tag = '预演' if args.dry_run else ('已拒绝切分' if has_blocking else '已切分')
    print(
        f'{tag} {len(entries)} 章（{cid(first_num)}–{cid(max_num)}）｜编码 {encoding}｜'
        f'总汉字 {total_han:,}（番茄约 {total_fq:,}）｜识别卷标 {len(parsed["volumes"])} 个'
    )
    if parsed['volume_resets']:
        print('  已自动检测卷内重编号并累计偏移：' + '；'.join(f'{r["volume"]}(+{r["offset"]})' for r in parsed['volume_resets']))
    if parsed['preface_han']:
        action = '落盘至 楔子.md' if preface_mode == 'file' else ('并入首章' if preface_mode == 'merge-into-first' else '跳过')
        print(f'  卷首序言/简介（{parsed["preface_han"]} 汉字）：{action}')
    if vol_prefaces:
        print('  卷标后引言：' + '；'.join(f'{v["label"]} {v["preface_han"]} 汉字' for v in vol_prefaces))
    for z in parsed['zero_chapters']:
        action = '落盘至 楔子.md' if preface_mode == 'file' else ('并入首章' if preface_mode == 'merge-into-first' else '跳过')
        print(f'  第0章/楔子（第{z["line"]}行，{z["han"]} 汉字）：{action}')
    if parsed['extras']:
        print(f'  非正文章（番外/感言/附录）：识别 {len(parsed["extras"])} 篇')
    if parsed['missing']:
        print('  缺章提醒：' + short_ranges(parsed['missing']))
    if parsed['empty_chapters']:
        print('  空章提醒：' + short_ranges(parsed['empty_chapters']) + ('（已拦截，如确认保留请加 --allow-empty）' if empty_blocking else ''))
    if parsed['duplicates']:
        if on_duplicate == 'suffix':
            print('  重复章号按后缀拆分：' + short_ranges(parsed['duplicates']) + '（同号第 2 个起记为 b、c…）')
        else:
            print('  重复章号拦截：' + short_ranges(parsed['duplicates']) + '（可用 --on-duplicate sequential|suffix 处理）')
    if renumber_map:
        print(f'  已按出现顺序重编号 {len(renumber_map)} 章')
    if parsed['garble_count']:
        print(f'  乱码残字提醒：检测到 {parsed["garble_count"]} 处 U+FFFD')
    if not args.dry_run and not has_blocking:
        extra_hint = f'（另写出 {len(extra_written)} 个非正文章文件）' if extra_written else ''
        print(f'  已安全写入：{out_dir.relative_to(book).as_posix()}{extra_hint}（原始生肉文件只读零修改）')
    return exit_code
