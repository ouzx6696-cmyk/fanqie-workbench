"""Deterministic context compiler (pack) and zero-noise knowledge slicer (ref)."""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any

from .common import (
    FIRST_ORDER_CLICHES,
    ROOT,
    SECOND_ORDER_CLICHES,
    SYMMETRIC_CLICHE_RE,
    WorkbenchError,
    chinese,
    cid,
    count_han,
    extract_h2_section,
    in_book,
    load_book_config,
    read,
    resolve_chapters_dir,
    scan_chapters,
    split_markdown_sections,
    split_title,
)

_ACT_HEADING_SPAN_RE = re.compile(r'第\s*[一二三四五六七八九十百0-9]+\s*幕.*?C(\d{1,5})\s*[-–~～]\s*C(\d{1,5})', re.I)
_SPAN_RE = re.compile(r'C(\d{1,5})\s*[-–~～]\s*C(\d{1,5})', re.I)
_LINK_FILE_RE = re.compile(r'\[([^\]]+\.md)\]\(([^)]+\.md)\)')
_IGNORED_OUTLINE_TAGS = ('旧版', '废弃', '备份', 'backup', 'old')
_SAMPLE_FO_RE = re.compile('|'.join(re.escape(x) for x in FIRST_ORDER_CLICHES))
_SAMPLE_SO_RE = re.compile('|'.join(re.escape(x) for x in SECOND_ORDER_CLICHES))
_NEW_FS_RE = re.compile(r'([A-Za-z]+\d+)\s*[（(][^）)]*(?:新埋|新建|首埋|新设)[^）)]*[）)]')


def _clean_manifest_tokens(raw: str) -> list[str]:
    cleaned = re.sub(r'`[^`]*`', lambda m: m.group(0).strip('`'), raw)
    # Strip parenthetical notes BEFORE path cleanup and splitting
    cleaned = re.sub(r'（[^）]*）|\([^)]*\)', '', cleaned)
    cleaned = re.sub(r'(?:设定|记忆)/[^\s｜|，,、）)]+|对应\s*#{1,6}|对应条目', '', cleaned)
    tokens: list[str] = []
    for part in re.split(r'[、,，/／;；]+', cleaned):
        tok = part.strip(' \t*[]【】')
        if tok and tok not in ('无', '暂无', '无新增', '-', '—', '–', 'N/A', 'None'):
            tokens.append(tok)
    return tokens


def _parse_manifest(block: str) -> dict[str, Any]:
    manifest: dict[str, Any] = {'characters': [], 'rules': [], 'foreshadowing': [], 'foreshadowing_new': [], 'state_focus': ''}
    expanded: list[str] = []
    for line in block.split('\n'):
        if '本场召唤清单' in line:
            parts = re.split(r'本场召唤清单[^：:]*[：:]', line, maxsplit=1)
            if len(parts) == 2 and parts[1].strip():
                expanded.extend(re.split(r'[｜|]', parts[1]))
            continue
        expanded.append(line)

    for line in expanded:
        s = line.strip().lstrip('-*• ').strip()
        if not s:
            continue
        m = re.match(
            r'^(?:`|\*\*)?(出场人物|动用规则与器物|动用规则|关联伏笔\s*ID|关联伏笔|状态关注项|状态关注)(?:`|\*\*)?\s*[：:\s]\s*(.+)$',
            s,
            re.I,
        )
        if not m:
            continue
        label = m.group(1).strip()
        val = m.group(2).strip().strip('*').strip()
        if not val:
            continue
        if label.startswith('出场人物'):
            manifest['characters'].extend(_clean_manifest_tokens(val))
        elif label.startswith('动用规则'):
            manifest['rules'].extend(_clean_manifest_tokens(val))
        elif label.startswith('关联伏笔'):
            for nm in _NEW_FS_RE.finditer(val):
                manifest['foreshadowing_new'].append(nm.group(1))
            ids = []
            for tok in _clean_manifest_tokens(val):
                fid = re.match(r'^([A-Za-z]+\d+)', tok)
                ids.append(fid.group(1) if fid else tok)
            manifest['foreshadowing'].extend(ids)
        elif label.startswith('状态关注'):
            manifest['state_focus'] = (manifest['state_focus'] + '；' + val).strip('；')
    return manifest


def _infer_act_info(txt: str, target_n: int) -> tuple[int | None, str]:
    """Resolve (act_start, act_outline_block) deterministically from ### 第X幕 or ## 二 gear table."""
    # Priority 1: explicit ### 第X幕 heading spans
    for title, body in split_markdown_sections(txt, level=3):
        m = _ACT_HEADING_SPAN_RE.search(title)
        if m:
            lo, hi = int(m.group(1)), int(m.group(2))
            if lo <= target_n <= hi:
                return lo, body
    # Priority 2: act gear table rows under ## 二
    sec2 = extract_h2_section(txt, '分幕', '单卷卷纲')
    for ln in sec2.split('\n'):
        if ln.strip().startswith('|') and '幕' in ln:
            m = _SPAN_RE.search(ln)
            if m:
                lo, hi = int(m.group(1)), int(m.group(2))
                if lo <= target_n <= hi and (hi - lo) <= 25:
                    return lo, ''
    # Priority 3: tight span on lines mentioning 幕
    best_width, best_lo = 10**9, None
    for ln in txt.split('\n'):
        if '幕' not in ln:
            continue
        for m in _SPAN_RE.finditer(ln):
            lo, hi = int(m.group(1)), int(m.group(2))
            if lo <= target_n <= hi and (hi - lo) <= 25 and (hi - lo) < best_width:
                best_width, best_lo = hi - lo, lo
    return best_lo, ''


def _chapter_heading_re(n: int) -> re.Pattern[str]:
    return re.compile(
        rf'^(?:C0*{n}(?!\d|\s*[-–~～]\s*C?\d)|第\s*(?:0*{n}|{re.escape(chinese(n))})\s*章(?!\s*[-–~～]))',
        re.I,
    )


def _find_chapter_outline(
    book: Path, target_n: int, outline_arg: str | None
) -> tuple[Path | None, str, int | None, str, str]:
    candidates: list[Path] = []
    if outline_arg:
        p = in_book(book, outline_arg)
        if not p.is_file():
            raise WorkbenchError(f'大纲文件不存在：{outline_arg}')
        candidates = [p]
    else:
        out_dir = book / '大纲'
        if out_dir.is_dir():
            mds = [
                p for p in sorted(out_dir.glob('*.md'))
                if not any(tag in p.stem.lower() for tag in _IGNORED_OUTLINE_TAGS)
            ]
            candidates = [p for p in mds if p.name != '全书规划.md'] + [p for p in mds if p.name == '全书规划.md']

    ch_re = _chapter_heading_re(target_n)
    for p in candidates:
        txt = read(p)
        for h_title, body in split_markdown_sections(txt, level=3):
            if ch_re.match(h_title):
                act_start, act_block = _infer_act_info(txt, target_n)
                return p, body, act_start, act_block, txt
    return None, '', None, '', ''


def _extract_chapter_brief(outline_txt: str, chapter_n: int) -> str:
    if not outline_txt:
        return ''
    ch_re = _chapter_heading_re(chapter_n)
    for h_title, body in split_markdown_sections(outline_txt, level=3):
        if not ch_re.match(h_title):
            continue
        for ln in body.split('\n')[1:]:
            s = ln.strip().lstrip('-*• ').strip()
            if s.startswith(('核心主戏', '主戏', '本章增量')) and ('：' in s or ':' in s):
                val = re.split(r'[：:]', s, maxsplit=1)[1].strip()
                if val:
                    return val[:80]
    return ''


def _match_sections(sections: list[tuple[str, str]], tokens: list[str]) -> tuple[list[str], list[str]]:
    """Three-tier matching: exact base/title -> substring in base -> substring in title."""
    bases = [re.split(r'[（(\s]', title, maxsplit=1)[0] for title, _ in sections]
    matched, missing, seen = [], [], set()
    for tok in tokens:
        hit_idx = None
        for idx, (title, _) in enumerate(sections):
            if tok == bases[idx] or tok == title:
                hit_idx = idx
                break
        if hit_idx is None:
            for idx, base in enumerate(bases):
                if tok in base:
                    hit_idx = idx
                    break
        if hit_idx is None:
            for idx, (title, _) in enumerate(sections):
                if tok in title:
                    hit_idx = idx
                    break
        if hit_idx is None:
            missing.append(tok)
        elif hit_idx not in seen:
            seen.add(hit_idx)
            matched.append(sections[hit_idx][1])
    return matched, missing


def _match_table_rows(
    section_text: str,
    tokens: list[str],
    *,
    id_mode: bool = False,
    first_col_only: bool = False,
) -> tuple[list[str], set[str]]:
    if not section_text or not tokens:
        return [], set()
    lines = [ln for ln in section_text.split('\n') if ln.strip().startswith('|')]
    if len(lines) < 3:
        return [], set()
    header, data_rows = lines[:2], lines[2:]
    matched_rows: list[str] = []
    found: set[str] = set()

    for tok in tokens:
        tok_low = tok.lower()
        id_pat = re.compile(rf'(?<![A-Za-z0-9]){re.escape(tok)}(?![A-Za-z0-9])', re.I) if id_mode else None
        hit_rows: list[str] = []
        # Tier 1: exact first column
        for row in data_rows:
            cells = [c.strip() for c in row.strip().strip('|').split('|')]
            first_col = cells[0] if cells else ''
            if first_col.lower() == tok_low or (id_pat is not None and id_pat.search(first_col)):
                hit_rows.append(row)
        # Tier 2: substring in first column (non-ID mode)
        if not hit_rows and not id_mode:
            for row in data_rows:
                cells = [c.strip() for c in row.strip().strip('|').split('|')]
                first_col = cells[0] if cells else ''
                if tok in first_col:
                    hit_rows.append(row)
        # Tier 3: full-row fallback only when neither id_mode nor first_col_only
        if not hit_rows and not id_mode and not first_col_only and len(tok) >= 2:
            for row in data_rows:
                if tok in row:
                    hit_rows.append(row)
        if hit_rows:
            found.add(tok)
            for row in hit_rows:
                if row not in matched_rows:
                    matched_rows.append(row)
    return (header + matched_rows) if matched_rows else [], found


def _extract_h2_preamble(section_text: str) -> str:
    """Return lines in an H2 section strictly before the first ### heading."""
    if not section_text:
        return ''
    out: list[str] = []
    for ln in section_text.split('\n')[1:]:
        if ln.startswith('### '):
            break
        if ln.strip().startswith('<!--'):
            continue
        out.append(ln)
    return '\n'.join(out).strip()


def _extract_locked_boundaries(sec1_text: str) -> str:
    if not sec1_text:
        return ''
    lines = sec1_text.split('\n')
    captured: list[str] = []
    collecting = False
    for ln in lines:
        if '锁定边界' in ln and ln.lstrip().startswith(('-', '*', '•')):
            collecting = True
            captured.append(ln)
            continue
        if collecting:
            if ln.startswith((' ', '\t')) and ln.strip():
                captured.append(ln)
            else:
                break
    if not captured:
        return ''
    # Ignore unfilled template placeholder if nothing after colon and no sub-lines
    if len(captured) == 1:
        after = re.split(r'[：:]', captured[0], maxsplit=1)[-1].strip()
        if not after:
            return ''
    return '\n'.join(captured).strip()


def _extract_recent_table_rows(section_text: str, limit: int = 15) -> str:
    if not section_text:
        return ''
    lines = [ln for ln in section_text.split('\n') if ln.strip().startswith('|')]
    if len(lines) < 3:
        return ''
    header = lines[:2]
    data_rows = [
        r for r in lines[2:]
        if any(c.strip() for c in r.strip().strip('|').split('|'))
    ]
    if not data_rows:
        return ''
    return '### 不可逆后果与里程碑（近条）\n' + '\n'.join(header + data_rows[-limit:])


def _extract_latest_snapshot(section_text: str) -> str:
    if not section_text:
        return ''
    snaps = split_markdown_sections(section_text, level=3)
    for _, body in reversed(snaps):
        for ln in body.split('\n')[1:]:
            s = ln.strip()
            if not s or s.startswith('<!--'):
                continue
            if '：' in s or ':' in s:
                if re.split(r'[：:]', s, maxsplit=1)[1].strip():
                    return body
            else:
                return body
    return ''


def _has_real_native_samples(section_text: str) -> bool:
    if not section_text:
        return False
    for _, body in split_markdown_sections(section_text, level=3):
        lines = [ln.strip() for ln in body.split('\n')[1:] if ln.strip() and not ln.strip().startswith('<!--')]
        if lines:
            return True
    # v4.1: also recognize real prose pasted directly under ## 三、本书原生品味样段 (without ### subheadings)
    prose_lines: list[str] = []
    for raw in section_text.split('\n')[1:]:
        s = raw.strip()
        if not s or s.startswith(('<!--', '#', '- ', '* ', '• ')) or (s.startswith(('（', '(')) and s.endswith(('）', ')'))):
            continue
        prose_lines.append(s)
    return count_han('\n'.join(prose_lines)) >= 30


def _lint_native_samples(section_text: str) -> list[str]:
    """Check L0 native samples for cliches that would amplify across the whole book."""
    notes: list[str] = []
    if not section_text:
        return notes
    body = '\n'.join(
        ln for ln in section_text.split('\n')
        if not ln.lstrip().startswith('#') and not ln.strip().startswith('<!--') and not ln.lstrip().startswith('- 声线')
    )
    fo = sorted({m.group(0) for m in _SAMPLE_FO_RE.finditer(body)})
    so = sorted({m.group(0) for m in _SAMPLE_SO_RE.finditer(body)})
    sym = [m.group(0) for m in SYMMETRIC_CLICHE_RE.finditer(body)]
    if fo:
        notes.append(f'L0样段含一阶套话（{"、".join(fo)}），易全书放大')
    if sym:
        notes.append(f'L0样段含对称解释句（{sym[0]}），易全书放大')
    if so:
        notes.append(f'L0样段含二阶套词（{"、".join(so)}），易被后续章节高频复读')
    return notes


def _write_pack_out(book: Path, out_arg: str, content: str) -> Path:
    """Safely write compiled pack strictly inside 草稿/ (atomic replace, no symlinks)."""
    raw_out = Path(out_arg).expanduser()
    unresolved = raw_out if raw_out.is_absolute() else (book / raw_out)
    if unresolved.is_symlink():
        raise WorkbenchError(f'禁止通过符号链接写入装包文件：{out_arg}')
    dest = in_book(book, out_arg)
    drafts_root = (book / '草稿').resolve()
    if not dest.is_relative_to(drafts_root) or dest == drafts_root:
        raise WorkbenchError(f'pack --out 仅允许写入作品目录 草稿/ 下的暂存文件：{out_arg}')
    if dest.is_dir():
        raise WorkbenchError(f'目标装包路径被同名目录占用：{out_arg}')
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(f'.{dest.name}.{os.getpid()}.tmp')
    tmp_created = False
    try:
        with tmp.open('x', encoding='utf-8', newline='\n') as f:
            tmp_created = True
            f.write(content)
        os.replace(tmp, dest)
    except BaseException:
        if tmp_created:
            tmp.unlink(missing_ok=True)
        raise
    return dest


def cmd_pack(book: Path, args) -> int:
    """Deterministic JIT Context Compiler aligned with KV-cache monotonic prefix order."""
    target_n = args.chapter
    if target_n < 1:
        raise WorkbenchError('目标章号须从 1 开始（如 C001）')
    if args.act_start is not None and args.act_start < 1:
        raise WorkbenchError('本幕起始章号须从 1 开始（如 C001）')

    cfg = load_book_config(book, disabled=getattr(args, 'no_config', False))
    directory = resolve_chapters_dir(args, cfg)
    prose_folder = in_book(book, directory)
    outline_path, chapter_outline, inferred_act_start, act_outline, outline_txt = _find_chapter_outline(
        book, target_n, args.outline
    )
    act_start = args.act_start if args.act_start is not None else (inferred_act_start or max(1, target_n - 6))
    if act_start > target_n:
        act_start = target_n

    manifest = _parse_manifest(chapter_outline) if chapter_outline else {
        'characters': [], 'rules': [], 'foreshadowing': [], 'foreshadowing_new': [], 'state_focus': ''
    }
    warnings: dict[str, list[str]] = {
        'missing_outline': [] if chapter_outline else [f'未在 大纲/ 中找到 {cid(target_n)} 的章纲切片'],
        'missing_characters': [],
        'missing_rules': [],
        'missing_foreshadowing': [],
        'sample_hygiene': [],
    }

    # L0 (locked boundaries + world scale preamble + native samples) & L3 summoned rules
    locked_boundaries = ''
    scale_preamble = ''
    native_samples = ''
    summoned_rules: list[str] = []
    cold_start = True
    bible_path = book / '设定' / '作品设定.md'
    if bible_path.is_file():
        bible_txt = read(bible_path)
        locked_boundaries = _extract_locked_boundaries(extract_h2_section(bible_txt, '创作基因', '锁定边界'))
        raw_samples = extract_h2_section(bible_txt, '原生品味样段')
        if _has_real_native_samples(raw_samples):
            native_samples = raw_samples
            cold_start = False
            warnings['sample_hygiene'] = _lint_native_samples(raw_samples)
        sec2 = extract_h2_section(bible_txt, '世界刻度', '世界基础刻度', '硬规则')
        scale_preamble = _extract_h2_preamble(sec2)
        rule_secs = [(t, b) for t, b in split_markdown_sections(bible_txt, level=3) if not t.startswith('切片')]
        summoned_rules, warnings['missing_rules'] = _match_sections(rule_secs, manifest['rules'])
    elif manifest['rules']:
        warnings['missing_rules'] = list(manifest['rules'])

    # L3 summoned cast from 设定/人物.md
    summoned_chars: list[str] = []
    cast_path = book / '设定' / '人物.md'
    if cast_path.is_file() and manifest['characters']:
        cast_txt = read(cast_path)
        matched_cards, still_missing = _match_sections(split_markdown_sections(cast_txt, level=3), manifest['characters'])
        summoned_chars.extend(matched_cards)
        if still_missing:
            minor_rows, found_minors = _match_table_rows(
                extract_h2_section(cast_txt, '小人物'), still_missing, first_col_only=True
            )
            if minor_rows:
                summoned_chars.append('\n'.join(minor_rows))
            warnings['missing_characters'] = [t for t in still_missing if t not in found_minors]
    elif manifest['characters']:
        warnings['missing_characters'] = list(manifest['characters'])

    # L4 act contract + hot state + recent irreversible log + latest snapshot + summoned foreshadowing
    hot_state = ''
    irreversible_log = ''
    latest_snapshot = ''
    summoned_foreshadow: list[str] = []
    state_path = book / '记忆' / '状态账.md'
    state_initialized = state_path.is_file()
    if state_initialized:
        state_txt = read(state_path)
        hot_state = extract_h2_section(state_txt, '热态', '本幕起跑')
        irreversible_log = _extract_recent_table_rows(extract_h2_section(state_txt, '不可逆后果', '里程碑'), limit=15)
        latest_snapshot = _extract_latest_snapshot(extract_h2_section(state_txt, '阶段快照'))
        if manifest['foreshadowing']:
            fs_rows, found_fs = _match_table_rows(
                extract_h2_section(state_txt, '伏笔'), manifest['foreshadowing'], id_mode=True
            )
            summoned_foreshadow = fs_rows
            new_fs_low = {t.lower() for t in manifest.get('foreshadowing_new', [])}
            warnings['missing_foreshadowing'] = [
                t for t in manifest['foreshadowing'] if t not in found_fs and t.lower() not in new_fs_low
            ]
    elif manifest['foreshadowing'] and not cold_start:
        new_fs_low = {t.lower() for t in manifest.get('foreshadowing_new', [])}
        warnings['missing_foreshadowing'] = [t for t in manifest['foreshadowing'] if t.lower() not in new_fs_low]

    # L1 & L2 written prose in current act (allows empty prose dir during cold start)
    no_prose = bool(getattr(args, 'no_prose', False))
    act_chapters: list[tuple[int, str, int, str, str]] = []  # (n, cid, han, raw_text, rel_path)
    if prose_folder.is_dir():
        ch_map, _, folder_rel = scan_chapters(book, directory, None, start_from_one=False, allow_empty=True)
        min_ch = act_start - 1 if target_n == act_start and act_start > 1 else act_start
        for n in sorted(ch_map):
            if min_ch <= n < target_n:
                p_ch = ch_map[n]
                rel_p = f'{folder_rel}/{p_ch.name}' if folder_rel != '.' else p_ch.name
                raw_t = read(p_ch).strip()
                _, body_t, _ = split_title(raw_t)
                act_chapters.append((n, cid(n), count_han(body_t), raw_t, rel_p))

    total_act_han = sum(x[2] for x in act_chapters)
    degraded = False
    summarized_earlier: list[str] = []
    full_chapters = act_chapters
    if total_act_han > args.max_act_han and len(act_chapters) > 6:
        degraded = True
        earlier_drop = act_chapters[:-6]
        full_chapters = act_chapters[-6:]
        for ch_n, c_id, h_cnt, raw_t, _ in earlier_drop:
            t_title, b_txt, _ = split_title(raw_t)
            brief = _extract_chapter_brief(outline_txt, ch_n)
            if brief:
                summarized_earlier.append(f'- {c_id} {t_title}（{h_cnt} 汉字）｜主戏：{brief}')
            else:
                tail_lines = [ln.strip() for ln in b_txt.split('\n') if ln.strip()]
                last_line = tail_lines[-1][:60] if tail_lines else ''
                summarized_earlier.append(f'- {c_id} {t_title}（{h_cnt} 汉字）｜末句：{last_line}')

    loaded_han = 0 if no_prose else sum(x[2] for x in full_chapters)
    earlier_prose = full_chapters[:-1] if len(full_chapters) >= 2 else []
    prev_prose = full_chapters[-1] if full_chapters else None

    l4_parts = [
        act_outline,
        hot_state,
        irreversible_log,
        latest_snapshot,
        '\n'.join(summoned_foreshadow),
    ]
    if no_prose:
        prose_manifest_lines = [
            f'- {c_id}：{rel_p}（{h_cnt:,} 汉字）' for _, c_id, h_cnt, _, rel_p in full_chapters
        ]
        l1_content = '\n'.join(
            (['### 前段已降级摘要（超单幕阈值）\n' + '\n'.join(summarized_earlier)] if summarized_earlier else [])
            + (['### 待用 read_file 实读的本幕正文清单\n' + '\n'.join(prose_manifest_lines)] if prose_manifest_lines else [])
        )
        l2_content = ''
    else:
        l1_content = '\n\n'.join(
            (['### 前段已降级摘要（超单幕阈值）\n' + '\n'.join(summarized_earlier)] if summarized_earlier else [])
            + [txt for _, _, _, txt, _ in earlier_prose]
        )
        l2_content = prev_prose[3] if prev_prose else ''

    layers = [
        ('L0_STATIC_STYLE_AND_SCALE', '\n\n'.join(x for x in [locked_boundaries, scale_preamble, native_samples] if x)),
        ('L1_ACT_EARLIER_PROSE', l1_content),
        ('L2_PREVIOUS_CHAPTER', l2_content),
        ('L3_SUMMONED_LORE_AND_CAST', '\n\n'.join(summoned_rules + summoned_chars)),
        ('L4_HOT_STATE_AND_FORESHADOWING', '\n\n'.join(x for x in l4_parts if x)),
        ('L5_TARGET_CHAPTER_OUTLINE', chapter_outline),
    ]

    active_warnings = {k: v for k, v in warnings.items() if v}
    prompt_parts: list[str] = []
    layer_ranges: dict[str, str] = {}
    cur_line = 1
    for lid, content in layers:
        if not content:
            continue
        block = f'<!-- {lid} -->\n{content}\n\n'
        n_lines = block.count('\n')
        layer_ranges[lid.split('_')[0]] = f'L{cur_line}-L{cur_line + n_lines - 1}'
        cur_line += n_lines
        prompt_parts.append(block)
    prompt_text = ''.join(prompt_parts)
    out_arg = getattr(args, 'out', None)
    written_out: str | None = None
    if out_arg:
        dest = _write_pack_out(book, out_arg, prompt_text)
        written_out = dest.relative_to(book).as_posix()

    meta = {
        'target': cid(target_n),
        'act_start': cid(act_start),
        'has_act_contract': bool(act_outline),
        'outline_file': outline_path.relative_to(book).as_posix() if outline_path else None,
        'cold_start': cold_start,
        'state_initialized': state_initialized,
        'no_prose': no_prose,
        'out': written_out,
        'layer_ranges': layer_ranges,
        'included_chapters': [c for _, c, _, _, _ in full_chapters],
        'prose_files': [rel_p for _, _, _, _, rel_p in full_chapters],
        'summarized_chapters': [c for _, c, _, _, _ in (act_chapters[:-6] if degraded else [])],
        'loaded_han': loaded_han,
        'total_act_han': total_act_han,
        'degraded': degraded,
        'manifest': manifest,
        'warnings': active_warnings,
    }

    want_json = (args.format == 'json') or bool(getattr(args, 'json', False))
    if want_json:
        payload: dict[str, Any] = {'meta': meta}
        if not written_out:
            payload['layers'] = [{'id': lid, 'content': content} for lid, content in layers]
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        if written_out:
            ranges_txt = ' '.join(f'{k}:{v}' for k, v in layer_ranges.items())
            print(f'已无损写入装包：{written_out}（{len(prompt_text.encode("utf-8")):,} 字节 / {cur_line - 1} 行｜{ranges_txt}）')
        else:
            sys.stdout.write(prompt_text)
        if active_warnings:
            print('装包校验提示：' + json.dumps(active_warnings, ensure_ascii=False), file=sys.stderr)
        if cold_start:
            print('冷启动提示：尚未锁定原生品味样段，可运行 ref anchor <赛道> 选读 1 段 200 字纯场景体感片（写前禁加载长样稿）。', file=sys.stderr)
        if not state_initialized:
            print('冷启动提示：尚未启用 记忆/状态账.md，黄金三章定稿锁样后运行 init --stage serial 建账。', file=sys.stderr)
        if no_prose:
            han_desc = f'纯结构包（待实读 {len(full_chapters)} 章 / 幕内累计 {total_act_han:,} 汉字）'
        elif degraded:
            han_desc = f'装入全文 {len(full_chapters)} 章（{loaded_han:,} 汉字 / 本幕累计 {total_act_han:,} 汉字）'
        else:
            han_desc = f'装入全文 {len(full_chapters)} 章（{loaded_han:,} 汉字）'
        print(
            f'[pack] {cid(target_n)}｜本幕起算 {cid(act_start)}｜{han_desc}'
            + ('｜已触发极长幕降级' if degraded else ''),
            file=sys.stderr,
        )
    return 0


def cmd_ref(args) -> int:
    """Zero-noise slicer for Skill craft references: anchor / genre / tech / example."""
    kind = args.kind
    query = (args.query or '').strip()
    q_low = query.lower()

    if kind == 'anchor':
        txt = read(ROOT / 'references' / 'craft' / 'anchors.md')
        sections = split_markdown_sections(txt, level=2)
        if args.list or not query:
            titles = [t for t, _ in sections]
            print(json.dumps({'count': len(titles), 'anchors': titles}, ensure_ascii=False, indent=2) if args.json else '\n'.join(titles))
            return 0
        hits = [(t, b) for t, b in sections if q_low in t.lower()]
        if not hits:
            hits = [(t, b) for t, b in sections if q_low in b.lower()]
        if args.json:
            print(json.dumps({'query': query, 'count': len(hits), 'anchors': [{'title': t, 'body': b} for t, b in hits]}, ensure_ascii=False, indent=2))
            return 0
        if not hits:
            raise WorkbenchError(f'未匹配到微型体感片「{query}」，可用 ref anchor --list 查看全部四槽')
        print('\n\n'.join(b for _, b in hits))
        return 0

    if kind == 'genre':
        txt = read(ROOT / 'references' / 'craft' / 'genres.md')
        all_rows = [ln for ln in txt.split('\n') if ln.startswith('| ') and ' · ' in ln]
        if args.list or not query:
            names = [ln.split('|')[1].strip() for ln in all_rows]
            print(json.dumps({'count': len(names), 'genres': names}, ensure_ascii=False, indent=2) if args.json else '\n'.join(names))
            return 0
        # Tier 1: match primary genre-name column; fallback to full row only if empty
        hits = [ln for ln in all_rows if q_low in ln.split('|')[1].lower()]
        if not hits:
            hits = [ln for ln in all_rows if q_low in ln.lower()]
        if args.json:
            print(json.dumps({'query': query, 'count': len(hits), 'rows': hits}, ensure_ascii=False, indent=2))
            return 0
        if not hits:
            raise WorkbenchError(f'未匹配到题材「{query}」，可用 ref genre --list 查看全部 35 类')
        print('| 题材与参考节奏 | 核心读者期待（作品承诺） | 可直接开写的场面 | 核心取舍与防腻雷区 |\n|---|---|---|---|\n' + '\n'.join(hits))
        return 0

    if kind == 'example':
        guide_path = ROOT / 'references' / 'craft' / 'examples' / 'guide.md'
        sec1 = extract_h2_section(read(guide_path), '九篇王牌')
        rows = [ln for ln in sec1.split('\n') if ln.startswith('| [')]
        parsed: list[dict[str, str]] = []
        for row in rows:
            cols = [c.strip() for c in row.strip().strip('|').split('|')]
            lm = _LINK_FILE_RE.search(cols[0]) if cols else None
            if lm and len(cols) >= 3:
                parsed.append({
                    'slug': Path(lm.group(2)).stem,
                    'path': f'references/craft/examples/{lm.group(2)}',
                    'entry': cols[0],
                    'track': cols[1],
                    'craft': cols[2],
                    'raw': row,
                })
        if args.list or not query:
            if args.json:
                print(json.dumps({'count': len(parsed), 'examples': parsed}, ensure_ascii=False, indent=2))
            else:
                for item in parsed:
                    print(f'{item["slug"]}｜{item["track"]}｜{item["path"]}')
            return 0
        # Tier 1: match slug, track, or title entry; fallback to full craft description if empty
        hits = [
            it for it in parsed
            if q_low in it['slug'].lower() or q_low in it['track'].lower() or q_low in it['entry'].lower()
        ]
        if not hits:
            hits = [it for it in parsed if q_low in it['raw'].lower()]
        if args.json:
            print(json.dumps({'query': query, 'count': len(hits), 'examples': hits}, ensure_ascii=False, indent=2))
            return 0
        if not hits:
            raise WorkbenchError(f'未匹配到样稿「{query}」，可用 ref example --list 查看全部样稿')
        print('| 样稿 | 题材与声线 | 值得吸收的核心手艺 |\n|---|---|---|')
        for it in hits:
            print(it['raw'])
        print('\n拆书参考路径（仅作机制学习与事后对照，新书写前冷启动请改用 ref anchor）：' + '、'.join(it['path'] for it in hits))
        return 0

    # kind == 'tech'
    txt = read(ROOT / 'references' / 'craft' / 'techniques.md')
    sections = split_markdown_sections(txt, level=2)
    if args.list or not query:
        titles = [t for t, _ in sections]
        print(json.dumps({'sections': titles}, ensure_ascii=False, indent=2) if args.json else '\n'.join(titles))
        return 0

    matched_symptoms: list[str] = []
    matched_sections: list[str] = []
    matched_rows: list[str] = []
    covered_rows: set[str] = set()
    referenced_names: list[str] = []

    for title, body in sections:
        is_symptom_sec = '按症状' in title
        if q_low in title.lower():
            if is_symptom_sec:
                for ln in body.split('\n'):
                    if ln.startswith('| ') and not ln.startswith('|---') and '当前症状' not in ln:
                        matched_symptoms.append(ln)
            else:
                matched_sections.append(body)
                for ln in body.split('\n'):
                    if ln.startswith('| **'):
                        covered_rows.add(ln)
            continue
        for ln in body.split('\n'):
            if not ln.startswith('| ') or ln.startswith('|---') or '当前症状' in ln or '生效机制' in ln:
                continue
            if q_low in ln.lower():
                if is_symptom_sec:
                    matched_symptoms.append(ln)
                    cols = [c.strip() for c in ln.strip('|').split('|')]
                    if len(cols) >= 3:
                        for tok in re.split(r'[、，,；;]+', re.sub(r'\[[^\]]+\]\([^)]+\)', '', cols[2])):
                            t = tok.strip()
                            if len(t) >= 2:
                                referenced_names.append(t)
                elif ln not in covered_rows:
                    covered_rows.add(ln)
                    matched_rows.append(ln)

    if referenced_names:
        for title, body in sections:
            if '按症状' in title:
                continue
            for ln in body.split('\n'):
                if ln.startswith('| **') and any(rn in ln for rn in referenced_names) and ln not in covered_rows:
                    covered_rows.add(ln)
                    matched_rows.append(ln)

    if args.json:
        print(json.dumps({
            'query': query,
            'symptoms': matched_symptoms,
            'sections': matched_sections,
            'techniques': matched_rows,
        }, ensure_ascii=False, indent=2))
        return 0
    if not matched_symptoms and not matched_sections and not matched_rows:
        raise WorkbenchError(f'未匹配到症状或技法「{query}」，可用 ref tech --list 查看板块')
    blocks: list[str] = []
    if matched_symptoms:
        blocks.append('| 当前症状 | 先判断根因 | 可选机制与去处 |\n|---|---|---|\n' + '\n'.join(matched_symptoms))
    if matched_sections:
        blocks.extend(matched_sections)
    if matched_rows:
        blocks.append('| 技法 | 生效机制 | 适用与失效边界 |\n|---|---|---|\n' + '\n'.join(matched_rows))
    print('\n\n'.join(blocks))
    return 0
