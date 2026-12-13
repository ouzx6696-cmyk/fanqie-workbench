"""Deterministic context compiler (pack) for fanqie-workbench."""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

from .common import (
    SCENE_BREAK_RE,
    SCHEMA_VERSION,
    SEPARATOR_LINE_RE,
    WorkbenchError,
    chinese,
    cid,
    count_han,
    extract_h2_section,
    in_book,
    is_ignored_ai_name,
    load_book_config,
    normalize_digits,
    parse_ignore_names,
    read,
    resolve_chapters_dir,
    scan_chapters,
    split_markdown_sections,
    split_title,
)
from .inspect import (
    compute_library_health,
    compute_voice_baseline,
    format_library_health,
    format_voice_baseline,
)
from .rules import (
    AI_NAME_PATTERN,
    ARCHIVED_CAST_H2_TITLES,
    FIRST_ORDER_PATTERNS,
    L0_SAMPLE_AVG_PARA_MAX,
    L0_SAMPLE_STRUCT_MIN,
    SECOND_ORDER_CLICHES,
    STRUCT_COLLOQ_RE,
    SYMMETRIC_CLICHE_RE,
    TAKEOVER_PUBLISHED_MIN,
    VOICE_BASELINE_MIN_CHAPTERS,
    VOICE_BASELINE_WINDOW,
)

_ACT_HEADING_SPAN_RE = re.compile(
    r'第\s*[一二三四五六七八九十百0-9]+\s*幕.*?(?:C(\d{1,5})\s*[-–~～]\s*C(\d{1,5})|第\s*(\d{1,5})\s*[-–~～]\s*(\d{1,5})\s*章)',
    re.I,
)
_ANY_ACT_HEADING_RE = re.compile(r'^(#{1,6})\s+(第\s*[一二三四五六七八九十百0-9]+\s*幕.*)$', re.M)
_SPAN_RE = re.compile(r'C(\d{1,5})\s*[-–~～]\s*C(\d{1,5})', re.I)
_IGNORED_OUTLINE_TAGS = ('旧版', '废弃', '备份', 'backup', 'old')
_SAMPLE_FO_RE = re.compile('|'.join(FIRST_ORDER_PATTERNS))
_PACK_AI_NAMES_RE = re.compile(AI_NAME_PATTERN)
_SAMPLE_SO_RE = re.compile('|'.join(re.escape(x) for x in sorted(SECOND_ORDER_CLICHES, key=len, reverse=True)))
_NEW_FS_RE = re.compile(r'([A-Za-z]+\d+)\s*[（(][^）)]*(?:新埋|新建|首埋|新设)[^）)]*[）)]')
_AUTHOR_NOTE_TAIL_RE = re.compile(
    r'^(?:PS|P\.S\.|ps|作者有话说|作者的话|求(?:月票|推荐票|催更|助力|打赏|好评|书架)|'
    r'(?:第[一二三四五六七八九十0-9]+更|加更|爆更|今日(?:第|已)|感谢.*?(?:打赏|礼物|助力)))',
    re.I,
)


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


def _parse_manifest(block: str) -> tuple[dict[str, Any], bool, bool]:
    """Parse chapter manifest block. Returns (manifest, saw_manifest_section, saw_any_label)."""
    manifest: dict[str, Any] = {
        'characters': [], 'rules': [], 'foreshadowing': [], 'foreshadowing_new': [], 'state_focus': ''
    }
    expanded: list[str] = []
    saw_manifest_section = False
    for line in block.split('\n'):
        if '召唤清单' in line:
            saw_manifest_section = True
            parts = re.split(r'召唤清单[^：:]*[：:]', line, maxsplit=1)
            if len(parts) == 2 and parts[1].strip():
                expanded.extend(re.split(r'[｜|]', parts[1]))
            continue
        expanded.append(line)

    saw_any_label = False
    for line in expanded:
        s = line.strip().lstrip('-*• ').strip()
        if not s:
            continue
        m = re.match(
            r'^(?:`|\*\*)?'
            r'(出场人物|出场角色|登场人物|登场角色|本场人物|人物'
            r'|动用规则与器物|动用规则|规则与器物|动用器物|关联规则'
            r'|关联伏笔\s*ID|关联伏笔|伏笔\s*ID|伏笔'
            r'|状态关注项|状态关注|关注状态)'
            r'(?:`|\*\*)?\s*[：:\s]\s*(.+)$',
            s,
            re.I,
        )
        if not m:
            continue
        saw_any_label = True
        label = m.group(1).strip()
        val = m.group(2).strip().strip('*').strip()
        if not val:
            continue
        if label in ('出场人物', '出场角色', '登场人物', '登场角色', '本场人物', '人物'):
            manifest['characters'].extend(_clean_manifest_tokens(val))
        elif label in ('动用规则与器物', '动用规则', '规则与器物', '动用器物', '关联规则'):
            manifest['rules'].extend(_clean_manifest_tokens(val))
        elif label.startswith(('关联伏笔', '伏笔')):
            for nm in _NEW_FS_RE.finditer(val):
                manifest['foreshadowing_new'].append(nm.group(1))
            ids = []
            for tok in _clean_manifest_tokens(val):
                fid = re.match(r'^([A-Za-z]+\d+)', tok)
                ids.append(fid.group(1) if fid else tok)
            manifest['foreshadowing'].extend(ids)
        elif label.startswith(('状态关注', '关注状态')):
            manifest['state_focus'] = (manifest['state_focus'] + '；' + val).strip('；')
    return manifest, saw_manifest_section, saw_any_label


def _infer_act_info(txt: str, target_n: int) -> tuple[int | None, int | None, str, str | None]:
    """Resolve (act_start, act_end, act_outline_block, structure_warning) deterministically."""
    norm_txt = normalize_digits(txt)
    # Priority 1: explicit ### 第X幕 heading spans
    for title, body in split_markdown_sections(norm_txt, level=3):
        m = _ACT_HEADING_SPAN_RE.search(title)
        if m:
            lo = int(m.group(1) or m.group(3))
            hi = int(m.group(2) or m.group(4))
            if lo <= target_n <= hi:
                warn = None
                if m.group(3):
                    warn = f'幕标题章区建议统一为（C{lo:03d}-C{hi:03d}）格式（当前为「{title}」）'
                return lo, hi, body, warn

    # Diagnostic check: wrong heading level for act title (e.g. ## 第1幕 or #### 第1幕)
    wrong_lv_warn: str | None = None
    for am in _ANY_ACT_HEADING_RE.finditer(norm_txt):
        hashes, heading_txt = am.group(1), am.group(2)
        if len(hashes) != 3:
            sm = _ACT_HEADING_SPAN_RE.search(heading_txt)
            if sm:
                lo = int(sm.group(1) or sm.group(3))
                hi = int(sm.group(2) or sm.group(4))
                if lo <= target_n <= hi:
                    wrong_lv_warn = f'幕标题「{hashes} {heading_txt}」层级误写，pack 要求必须使用 ###（三级标题）'
                    break

    # Priority 2: act gear table rows under ## 二 / ## 单卷分幕
    sec2 = extract_h2_section(norm_txt, '分幕', '单卷卷纲')
    for ln in sec2.split('\n'):
        if ln.strip().startswith('|') and '幕' in ln:
            m = _SPAN_RE.search(ln)
            if m:
                lo, hi = int(m.group(1)), int(m.group(2))
                if lo <= target_n <= hi and (hi - lo) <= 40:
                    return lo, hi, '', wrong_lv_warn or f'未找到覆盖 {cid(target_n)} 的 ### 第X幕 幕纲合同（已由分幕表兜底起算 {cid(lo)}）'

    # Priority 3: tight span on lines mentioning 幕
    best_width, best_lo, best_hi = 10**9, None, None
    for ln in norm_txt.split('\n'):
        if '幕' not in ln:
            continue
        for m in _SPAN_RE.finditer(ln):
            lo, hi = int(m.group(1)), int(m.group(2))
            if lo <= target_n <= hi and (hi - lo) <= 40 and (hi - lo) < best_width:
                best_width, best_lo, best_hi = hi - lo, lo, hi

    if best_lo is not None:
        return best_lo, best_hi, '', wrong_lv_warn or f'未找到覆盖 {cid(target_n)} 的 ### 第X幕 幕纲合同（请检查幕标题层级与章区范围）'
    if wrong_lv_warn:
        return None, None, '', wrong_lv_warn
    if _ANY_ACT_HEADING_RE.search(norm_txt):
        return None, None, '', f'大纲中的幕标题章区未覆盖 {cid(target_n)}，已回退为向前 6 章'
    return None, None, '', None


def _chapter_heading_re(n: int) -> re.Pattern[str]:
    return re.compile(
        rf'^(?:C0*{n}(?!\d|\s*[-–~～]\s*C?\d)|第\s*(?:0*{n}|{re.escape(chinese(n))})\s*章(?!\s*[-–~～]))',
        re.I,
    )


def _find_wrong_level_chapter_heading(candidates: list[Path], target_n: int) -> str | None:
    ch_re = _chapter_heading_re(target_n)
    for p in candidates:
        txt = normalize_digits(read(p))
        for ln in txt.split('\n'):
            hm = re.match(r'^(#{1,6})\s+(.+)$', ln)
            if hm and len(hm.group(1)) != 3 and ch_re.match(hm.group(2).strip()):
                return f'{cid(target_n)} 章纲标题在 {p.name} 中误写为「{hm.group(1)}」，pack 要求必须使用 ###（三级标题）'
    return None


def _find_chapter_outline(
    book: Path, target_n: int, outline_arg: str | None
) -> tuple[Path | None, str, int | None, int | None, str, str, list[str]]:
    candidates: list[Path] = []
    if outline_arg:
        p = in_book(book, outline_arg)
        if not p.is_file():
            raise WorkbenchError(f'大纲文件不存在：{outline_arg}', code='outline_not_found', exit_code=2)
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
            if ch_re.match(normalize_digits(h_title)):
                act_start, act_end, act_block, act_warn = _infer_act_info(txt, target_n)
                struct_warns = [act_warn] if act_warn else []
                return p, body, act_start, act_end, act_block, txt, struct_warns

    wrong_lv = _find_wrong_level_chapter_heading(candidates, target_n)
    return None, '', None, None, '', '', ([wrong_lv] if wrong_lv else [])


def _extract_chapter_brief(outline_txt: str, chapter_n: int) -> str:
    if not outline_txt:
        return ''
    ch_re = _chapter_heading_re(chapter_n)
    for h_title, body in split_markdown_sections(outline_txt, level=3):
        if not ch_re.match(normalize_digits(h_title)):
            continue
        for ln in body.split('\n')[1:]:
            s = ln.strip().lstrip('-*• ').strip()
            if s.startswith(('核心主戏', '主戏', '本章增量')) and ('：' in s or ':' in s):
                val = re.split(r'[：:]', s, maxsplit=1)[1].strip()
                if val:
                    return val[:80]
    return ''


def _extract_meaningful_head(body_txt: str, max_chars: int = 50) -> str:
    """Extract first meaningful prose line as an opening anchor."""
    for raw_ln in body_txt.split('\n'):
        s = raw_ln.strip()
        if not s or SEPARATOR_LINE_RE.match(s) or SCENE_BREAK_RE.match(s):
            continue
        if count_han(s) >= 4:
            return (s[:max_chars] + '…') if len(s) > max_chars else s
    return ''


def _strip_future_act_lines(
    act_outline: str, target_n: int, act_end: int | None, *, include_act_contract: bool = False
) -> tuple[str, bool]:
    """Strip act-end state change contracts from early/mid act writer packs to prevent future spoilers."""
    if not act_outline or include_act_contract or act_end is None or target_n >= act_end - 1:
        return act_outline, False
    lines = act_outline.split('\n')
    kept: list[str] = []
    skip_indent: int | None = None
    stripped_any = False
    for ln in lines:
        s = ln.strip()
        indent = len(ln) - len(ln.lstrip(' \t'))
        if skip_indent is not None:
            if not s or indent > skip_indent:
                continue
            skip_indent = None
        if s.startswith(('-', '*', '•')) and re.search(
            r'(?:幕初\s*[→\-–>]\s*幕末状态变更合同|幕末预期|仅构盘可见|远期演进)', s
        ):
            skip_indent = indent
            stripped_any = True
            continue
        kept.append(ln)
    if not stripped_any:
        return act_outline, False
    return re.sub(r'\n{3,}', '\n\n', '\n'.join(kept)).strip(), True


def _strip_future_cast_lines(card_text: str) -> str:
    """Strip planner-only future evolution / unrevealed secret blocks from summoned cast cards."""
    if not card_text:
        return ''
    lines = card_text.split('\n')
    kept: list[str] = []
    skip_h4 = False
    skip_indent: int | None = None
    for ln in lines:
        s = ln.strip()
        if s.startswith('#### '):
            if re.search(r'(?:远期|后续演进|未揭底牌|仅构盘可见|后期变化)', s):
                skip_h4 = True
                skip_indent = None
                continue
            skip_h4 = False
        if skip_h4:
            if s.startswith('### ') or s.startswith('## '):
                skip_h4 = False
            else:
                continue
        indent = len(ln) - len(ln.lstrip(' \t'))
        if skip_indent is not None:
            if not s or indent > skip_indent:
                continue
            skip_indent = None
        if s.startswith(('-', '*', '•')) and re.search(
            r'^(?:[-*•]\s*(?:\*\*)?)(?:远期演进|后续演进|未揭底牌|后期变化|仅构盘可见)', s
        ):
            skip_indent = indent
            continue
        kept.append(ln)
    return re.sub(r'\n{3,}', '\n\n', '\n'.join(kept)).strip()


def _dedup_snapshot_against_hot(hot_state: str, snapshot: str) -> str:
    """Remove bullet lines in snapshot that already appear verbatim in hot_state."""
    if not hot_state or not snapshot:
        return snapshot
    hot_lines = {ln.strip() for ln in hot_state.split('\n') if ln.strip().startswith(('-', '*', '•'))}
    out: list[str] = []
    for ln in snapshot.split('\n'):
        if ln.strip() in hot_lines:
            continue
        out.append(ln)
    if not any(x.strip() and not x.lstrip().startswith('#') for x in out):
        return ''
    return re.sub(r'\n{3,}', '\n\n', '\n'.join(out)).strip()


def _extract_meaningful_tail(body_txt: str, max_chars: int = 80) -> str:
    """Extract last 1-2 meaningful prose lines preserving the true tail hook, skipping separators and author notes."""
    non_empty = [ln.strip() for ln in body_txt.split('\n') if ln.strip()]
    # Truncate any trailing author-note block (single-line or multi-line) near the tail
    tail_scan_start = max(0, len(non_empty) - 12)
    for idx in range(len(non_empty) - 1, tail_scan_start - 1, -1):
        if _AUTHOR_NOTE_TAIL_RE.match(non_empty[idx]):
            non_empty = non_empty[:idx]
            break
    content_lines = [
        s for s in non_empty
        if not (SEPARATOR_LINE_RE.match(s) or SCENE_BREAK_RE.match(s))
        and not (_AUTHOR_NOTE_TAIL_RE.match(s) and len(s) <= 120)
    ]
    if not content_lines:
        return '（无有效末段）'
    good_lines = [s for s in content_lines if count_han(s) >= 4]
    if not good_lines:
        return content_lines[-1][-max_chars:]
    last = good_lines[-1]
    if len(last) >= max_chars:
        return last[-max_chars:]
    if len(good_lines) >= 2 and len(last) < 24:
        budget = max_chars - len(last) - 3
        if budget >= 8:
            prev = good_lines[-2]
            prev_part = prev[-budget:] if len(prev) > budget else prev
            return f'{prev_part} / {last}'
    return last


def _match_sections(sections: list[tuple[str, str]], tokens: list[str]) -> tuple[list[str], list[str]]:
    """Three-tier matching: exact base/title -> substring in base (len>=2) -> substring in title (len>=2)."""
    bases = [re.split(r'[（(\s]', title, maxsplit=1)[0] for title, _ in sections]
    matched, missing, seen = [], [], set()
    for tok in tokens:
        hit_idx = None
        for idx, (title, _) in enumerate(sections):
            if tok == bases[idx] or tok == title:
                hit_idx = idx
                break
        if hit_idx is None and len(tok) >= 2:
            for idx, base in enumerate(bases):
                if tok in base:
                    hit_idx = idx
                    break
        if hit_idx is None and len(tok) >= 2:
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
        # Tier 2: substring in first column (non-ID mode, len >= 2 to prevent single-char false match)
        if not hit_rows and not id_mode and len(tok) >= 2:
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


def _strip_empty_fields(section_text: str) -> str:
    """Drop unfilled template bullets (`- 字段：` with no value and no indented children)."""
    if not section_text:
        return ''
    lines = section_text.split('\n')
    kept: list[str] = []
    for idx, ln in enumerate(lines):
        s = ln.strip()
        if s.startswith(('-', '*', '•')) and re.search(r'[：:]\s*(?:\*\*)?\s*$', s):
            nxt = next((x for x in lines[idx + 1:] if x.strip()), '')
            indent = len(ln) - len(ln.lstrip())
            if not (nxt and len(nxt) - len(nxt.lstrip()) > indent):
                continue
        if s.startswith('<!--'):
            continue
        kept.append(ln)
    if not any(x.strip() and not x.lstrip().startswith('#') for x in kept):
        return ''
    return re.sub(r'\n{3,}', '\n\n', '\n'.join(kept)).strip()


def _extract_locked_boundaries(bible_txt: str) -> str:
    """Support dedicated ## 锁定边界 section or legacy - 锁定边界 bullet under ## 创作基因."""
    direct = extract_h2_section(bible_txt, '锁定边界')
    if direct and '创作基因' not in direct.split('\n', 1)[0]:
        body_lines = [
            ln for ln in direct.split('\n')[1:]
            if ln.strip() and not ln.strip().startswith('<!--')
        ]
        if any(
            not (ln.lstrip().startswith(('-', '*', '•')) and not re.split(r'[：:]', ln, maxsplit=1)[-1].strip())
            for ln in body_lines
        ):
            return direct
    sec1_text = extract_h2_section(bible_txt, '创作基因', '锁定边界')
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
    if len(captured) == 1:
        after = re.split(r'[：:]', captured[0], maxsplit=1)[-1].strip()
        if not after:
            return ''
    return '\n'.join(captured).strip()


def _extract_row_chapter_nums(cell_text: str) -> list[int]:
    norm = normalize_digits(cell_text or '')
    nums = [int(x) for x in _DUE_C_RE.findall(norm)]
    for m in _DUE_ZH_RE.finditer(norm):
        nums.append(int(m[1]))
        if m[2]:
            nums.append(int(m[2]))
    return nums


def _extract_irreversible_log(
    section_text: str,
    *,
    limit: int = 15,
    focus_tokens: list[str] | None = None,
    max_chapter: int | None = None,
) -> str:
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
    if max_chapter is not None:
        filtered: list[str] = []
        for r in data_rows:
            cells = [c.strip() for c in r.strip().strip('|').split('|')]
            src_cell = cells[1] if len(cells) >= 2 else ''
            c_nums = _extract_row_chapter_nums(src_cell)
            if c_nums and min(c_nums) > max_chapter:
                continue
            filtered.append(r)
        data_rows = filtered
    if not data_rows:
        return ''
    recent_rows = data_rows[-limit:]
    older_hits: list[str] = []
    if focus_tokens and len(data_rows) > limit:
        toks = [t for t in dict.fromkeys(focus_tokens) if len(t) >= 2]
        if toks:
            for r in data_rows[:-limit]:
                if any(t in r for t in toks):
                    older_hits.append(r)
                    if len(older_hits) >= 8:
                        break
    return '### 不可逆后果与里程碑（近条与关联旧条）\n' + '\n'.join(header + older_hits + recent_rows)


def _extract_latest_snapshot(section_text: str, *, max_chapter: int | None = None) -> str:
    if not section_text:
        return ''
    snaps = split_markdown_sections(section_text, level=3)
    for title, body in reversed(snaps):
        if max_chapter is not None:
            c_nums = _extract_row_chapter_nums(title)
            if c_nums and max(c_nums) > max_chapter:
                continue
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


def _is_placeholder_sample_line(s: str) -> bool:
    if not s or s.startswith(('<!--', '#', '- ', '* ', '• ')):
        return True
    if s.startswith(('（', '(')) and s.endswith(('）', ')')):
        return True
    if re.fullmatch(r'[-=*_~—–·\s]+', s):
        return True
    core = re.sub(r'[（()）【】\[\]：:\s]', '', s)
    return core in ('待填', '待补', '待定', '暂无', '空', '无', '略')


def _has_real_native_samples(section_text: str) -> bool:
    if not section_text:
        return False
    prose_lines: list[str] = []
    for raw in section_text.split('\n')[1:]:
        s = raw.strip()
        if _is_placeholder_sample_line(s):
            continue
        prose_lines.append(s)
    return count_han('\n'.join(prose_lines)) >= 12


def _lint_native_samples(section_text: str, is_takeover: bool = False) -> list[str]:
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
    if so and not is_takeover:
        notes.append(f'L0样段含二阶套词（{"、".join(so)}），易被后续章节高频复读')
    sample_paras = [count_han(ln.strip()) for ln in body.split('\n') if count_han(ln.strip()) >= 8]
    sample_han = sum(sample_paras)
    if sample_han >= 120 and sample_paras:
        avg_p = round(sample_han / len(sample_paras), 1)
        struct_1k = round(len(STRUCT_COLLOQ_RE.findall(body)) * 1000.0 / sample_han, 1)
        if avg_p > L0_SAMPLE_AVG_PARA_MAX:
            notes.append(f'L0样段段均偏厚（{avg_p} 字），易带偏整书段长')
        if struct_1k < L0_SAMPLE_STRUCT_MIN:
            notes.append(f'L0样段口语结构偏干（的/了/着 {struct_1k}/千字），易诱发全书脱水')
    return notes


_DUE_C_RE = re.compile(r'(?<![A-Za-z0-9])C(\d{1,5})(?!\d)', re.I)
_DUE_ZH_RE = re.compile(r'第\s*(\d{1,5})(?:\s*[-–~～]\s*(\d{1,5}))?\s*章')
_UNCOLLECTED_MARKERS = frozenset({'', '-', '—', '–', '无', '暂无', '待收', '未收', '未回收', '待回收', 'N/A', 'None'})


def _scan_foreshadowing_windows(
    state_txt: str, target_n: int, *, historical_rewrite: bool = False
) -> tuple[list[str], list[str]]:
    """Scan ## 伏笔台账 for items entering payoff window or overdue at target_n."""
    fs_sec = extract_h2_section(state_txt, '伏笔')
    if not fs_sec:
        return [], []
    due_now: list[str] = []
    overdue: list[str] = []
    for raw_ln in fs_sec.splitlines():
        s = raw_ln.strip()
        if not s.startswith('|') or re.match(r'^\|[\s\-:|]+\|$', s):
            continue
        cells = [c.strip() for c in s.strip('|').split('|')]
        if len(cells) < 6:
            continue
        fid, due_raw, actual = cells[0], cells[4], cells[5]
        if not fid or fid.upper() == 'ID' or '预计回收' in due_raw:
            continue
        actual_norm = actual.strip()
        is_uncollected = actual_norm in _UNCOLLECTED_MARKERS or actual_norm.startswith(('待', '未'))
        if not is_uncollected and historical_rewrite:
            actual_nums = _extract_row_chapter_nums(actual_norm)
            if actual_nums and max(actual_nums) >= target_n:
                is_uncollected = True
        if not is_uncollected:
            continue
        nums = _extract_row_chapter_nums(due_raw)
        if not nums:
            continue
        due_min, due_max = min(nums), max(nums)
        if 0 < due_max < target_n:
            overdue.append(f'{fid}（预计 {due_raw} 回收，现已至 {cid(target_n)} 仍未核销）')
        elif due_min <= target_n <= due_max:
            due_now.append(f'{fid}（预计 {due_raw} 回收，已进入 {cid(target_n)} 回收窗）')
    return due_now, overdue


def _mask_future_foreshadow_rows(rows: list[str], target_n: int) -> list[str]:
    """Hide future actual payoff notes when repacking a historical chapter."""
    masked: list[str] = []
    for ln in rows:
        if not ln.strip().startswith('|') or re.match(r'^\|[\s\-:|]+\|$', ln.strip()):
            masked.append(ln)
            continue
        cells = [c.strip() for c in ln.strip().strip('|').split('|')]
        if len(cells) >= 6 and cells[0].upper() != 'ID' and '实际回收' not in cells[5]:
            actual_nums = _extract_row_chapter_nums(cells[5])
            if actual_nums and max(actual_nums) >= target_n:
                cells[5] = '（未收·历史回写已遮蔽）'
                masked.append('| ' + ' | '.join(cells) + ' |')
                continue
        masked.append(ln)
    return masked


def _parse_pack_layers(pack_text: str) -> dict[str, str]:
    """Parse a saved pack markdown into {layer_id: content} by <!-- Lx_... --> markers."""
    out: dict[str, str] = {}
    matches = list(re.finditer(r'^<!--\s*(L\d_[A-Z_]+)\s*-->\s*$', pack_text, re.M))
    for i, m in enumerate(matches):
        lid = m.group(1)
        start = m.end() + 1 if m.end() < len(pack_text) and pack_text[m.end():m.end() + 1] == '\n' else m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(pack_text)
        out[lid] = pack_text[start:end].strip()
    return out


def _short_sha(text: str) -> str:
    return hashlib.sha256(text.encode('utf-8')).hexdigest()[:12]


def _split_h2_with_preamble(text: str) -> tuple[str, list[tuple[str, str]]]:
    """Separate any lines before the first ## heading from level-2 sections."""
    lines = text.split('\n')
    pre_lines: list[str] = []
    rest_idx = len(lines)
    for idx, ln in enumerate(lines):
        if ln.startswith('## '):
            rest_idx = idx
            break
        pre_lines.append(ln)
    preamble = '\n'.join(pre_lines).strip()
    rest = '\n'.join(lines[rest_idx:])
    return preamble, split_markdown_sections(rest, level=2)


def _delta_fold_h2(content: str, prev_layer_text: str) -> str:
    """Fold top-level ## sections (and any leading preamble) unchanged since previous pack layer."""
    if not content or not prev_layer_text:
        return content
    content_s = content.strip()
    if content_s == prev_layer_text.strip() or f'sha256:{_short_sha(content)}' in prev_layer_text:
        return f'> 〔整层同前包未变 · sha256:{_short_sha(content)}〕'
    preamble, secs = _split_h2_with_preamble(content)
    prev_preamble, prev_secs = _split_h2_with_preamble(prev_layer_text)
    if not preamble and not secs:
        return content
    prev_map = {t: b for t, b in prev_secs}
    out: list[str] = []
    if preamble:
        pre_tag = f'sha256:{_short_sha(preamble)}'
        if (prev_preamble and prev_preamble == preamble) or (pre_tag in prev_layer_text):
            out.append(f'{preamble.splitlines()[0]}\n> 〔同前包未变 · {pre_tag}〕')
        else:
            out.append(preamble)
    for title, body in secs:
        sec_tag = f'sha256:{_short_sha(body)}'
        if title in prev_map and (prev_map[title] == body or sec_tag in prev_map[title]):
            out.append(f'## {title}\n> 〔同前包未变 · {sec_tag}〕')
        else:
            out.append(body)
    return '\n\n'.join(out)


def _delta_fold_blocks(blocks: list[str], prev_layer_text: str) -> list[str]:
    if not prev_layer_text:
        return blocks
    out: list[str] = []
    for blk in blocks:
        blk_s = blk.strip()
        blk_tag = f'sha256:{_short_sha(blk_s)}' if blk_s else ''
        if blk_s and (blk_s in prev_layer_text or blk_tag in prev_layer_text):
            head_line = blk_s.splitlines()[0]
            out.append(f'{head_line}\n> 〔已实读同前包 · {blk_tag}〕')
        else:
            out.append(blk)
    return out


def _write_pack_out(book: Path, out_arg: str, content: str) -> Path:
    """Safely write compiled pack strictly inside 草稿/ (atomic replace, no symlinks)."""
    raw_out = Path(out_arg).expanduser()
    unresolved = raw_out if raw_out.is_absolute() else (book / raw_out)
    if unresolved.is_symlink():
        raise WorkbenchError(f'禁止通过符号链接写入装包文件：{out_arg}', code='symlink_blocked', exit_code=2)
    dest = in_book(book, out_arg)
    drafts_root = (book / '草稿').resolve()
    if not dest.is_relative_to(drafts_root) or dest == drafts_root:
        raise WorkbenchError(f'pack --out 仅允许写入作品目录 草稿/ 下的暂存文件：{out_arg}', code='invalid_dest', exit_code=2)
    if dest.is_dir():
        raise WorkbenchError(f'目标装包路径被同名目录占用：{out_arg}', code='path_conflict', exit_code=2)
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


def _estimate_tokens(text: str) -> int:
    """Conservative Chinese/mixed token estimate (~0.95 token per char)."""
    return int(round(len(text) * 0.95))


def cmd_pack(book: Path, args) -> int:
    """Deterministic JIT Context Compiler aligned with KV-cache monotonic prefix order."""
    want_json = bool(getattr(args, 'json', False))
    target_n = args.chapter
    if target_n < 1:
        raise WorkbenchError('目标章号须从 1 开始（如 C001）', code='invalid_args', exit_code=2)
    if args.act_start is not None and args.act_start < 1:
        raise WorkbenchError('本幕起始章号须从 1 开始（如 C001）', code='invalid_args', exit_code=2)

    cfg = load_book_config(book, disabled=getattr(args, 'no_config', False))
    directory = resolve_chapters_dir(args, cfg)
    prose_folder = in_book(book, directory)
    outline_path, chapter_outline, inferred_act_start, inferred_act_end, act_outline, outline_txt, struct_warns = _find_chapter_outline(
        book, target_n, args.outline
    )
    act_start = args.act_start if args.act_start is not None else (inferred_act_start or max(1, target_n - 6))
    if act_start > target_n:
        act_start = target_n
    include_act_contract = bool(getattr(args, 'include_act_contract', False))
    act_outline_filtered, act_contract_stripped = _strip_future_act_lines(
        act_outline, target_n, inferred_act_end, include_act_contract=include_act_contract
    )

    if chapter_outline:
        manifest, saw_manifest_sec, saw_any_label = _parse_manifest(chapter_outline)
    else:
        manifest = {'characters': [], 'rules': [], 'foreshadowing': [], 'foreshadowing_new': [], 'state_focus': ''}
        saw_manifest_sec, saw_any_label = False, False

    outline_warn: list[str] = []
    if not chapter_outline:
        outline_warn.append(f'未在 大纲/ 中找到 {cid(target_n)} 的章纲切片，请先在构盘态排本幕单章轻章纲')
    elif not _extract_chapter_brief(outline_txt, target_n):
        outline_warn.append(f'{cid(target_n)} 章纲切片的「核心主戏」尚未填写')

    manifest_warn: list[str] = []
    if chapter_outline and saw_manifest_sec and not saw_any_label:
        manifest_warn.append(
            f'{cid(target_n)} 章纲包含召唤清单但未解析出有效标签，请检查标签名（出场人物/动用规则与器物/关联伏笔/状态关注）'
        )

    warnings: dict[str, list[str]] = {
        'missing_outline': outline_warn,
        'structure_drift': struct_warns,
        'empty_manifest': manifest_warn,
        'missing_prev_chapter': [],
        'rewrite_spoiler_risk': [],
        'missing_characters': [],
        'missing_rules': [],
        'missing_foreshadowing': [],
        'due_foreshadowing': [],
        'overdue_foreshadowing': [],
        'budget_overflow': [],
        'sample_hygiene': [],
        'ai_collapsed_names': [],
        'library_entropy': [],
    }

    # Pre-scan chapters dir early so historical rewrite state & missing-prev check drive L1/L3/L0 accurately
    ch_map: dict[int, Path] = {}
    folder_rel = directory
    body_cache: dict[int, str] = {}
    han_cache: dict[int, int] = {}
    raw_cache: dict[int, str] = {}
    total_book_chapters = 0
    if prose_folder.is_dir():
        ch_map, _, folder_rel = scan_chapters(
            book, directory, None, start_from_one=False, allow_empty=True, quiet_ignored=want_json
        )
        total_book_chapters = len(ch_map)

    is_historical_rewrite = bool(ch_map) and max(ch_map) > target_n
    if is_historical_rewrite:
        warnings['rewrite_spoiler_risk'] = [
            f'检测到历史回写（装包 {cid(target_n)}，正文已有至 {cid(max(ch_map))}）：已自动屏蔽后续总账/快照/伏笔实收，请人工复核热态与角色卡防剧透'
        ]
    if target_n > 1:
        prev_n = target_n - 1
        if prev_n not in ch_map:
            warnings['missing_prev_chapter'] = [f'缺少紧前章 {cid(prev_n)} 正文（若非明确中段接管起点，请先补齐前章后再续写）']
        else:
            prev_raw = read(ch_map[prev_n]).strip()
            raw_cache[prev_n] = prev_raw
            _, prev_body, _ = split_title(prev_raw, expected_n=prev_n)
            body_cache[prev_n] = prev_body
            prev_han = count_han(prev_body)
            han_cache[prev_n] = prev_han
            if prev_han == 0:
                warnings['missing_prev_chapter'] = [f'紧前章 {cid(prev_n)} 为空稿，尚不具备连续续写前文']

    raw_pub = cfg.get('published_chapter')
    published_ch = raw_pub if isinstance(raw_pub, int) else 0
    is_takeover = published_ch >= TAKEOVER_PUBLISHED_MIN

    # L0_BOOK_CONSTANTS & L3 summoned rules
    creative_genes = ''
    locked_boundaries = ''
    scale_preamble = ''
    native_samples = ''
    summoned_rules: list[str] = []
    cold_start = True
    bible_path = book / '设定' / '作品设定.md'
    if bible_path.is_file():
        bible_txt = read(bible_path)
        creative_genes = _strip_empty_fields(extract_h2_section(bible_txt, '创作基因'))
        locked_boundaries = _strip_empty_fields(_extract_locked_boundaries(bible_txt))
        if locked_boundaries and locked_boundaries in creative_genes:
            locked_boundaries = ''
        raw_samples = extract_h2_section(bible_txt, '原生样段', '原生品味样段')
        if _has_real_native_samples(raw_samples):
            native_samples = raw_samples
            cold_start = False
            warnings['sample_hygiene'] = _lint_native_samples(raw_samples, is_takeover=is_takeover)
        sec2 = extract_h2_section(bible_txt, '世界刻度', '世界基础刻度', '硬规则')
        scale_body = _strip_empty_fields(_extract_h2_preamble(sec2))
        if scale_body:
            sec2_heading = sec2.split('\n', 1)[0].strip()
            scale_preamble = f'{sec2_heading}\n{scale_body}'
        rule_secs = [(t, b) for t, b in split_markdown_sections(bible_txt, level=3) if not t.startswith('切片')]
        summoned_rules, warnings['missing_rules'] = _match_sections(rule_secs, manifest['rules'])
    elif manifest['rules']:
        warnings['missing_rules'] = list(manifest['rules'])

    # L3_SUMMONED cast from 设定/人物.md + early AI collapsed name check
    summoned_chars: list[str] = []
    cast_path = book / '设定' / '人物.md'
    cast_txt = read(cast_path) if cast_path.is_file() else ''
    if cast_txt and manifest['characters']:
        matched_cards, still_missing = _match_sections(split_markdown_sections(cast_txt, level=3), manifest['characters'])
        summoned_chars.extend(_strip_future_cast_lines(card) for card in matched_cards)
        if still_missing:
            minor_rows, found_minors = _match_table_rows(
                extract_h2_section(cast_txt, '小人物'), still_missing, first_col_only=True
            )
            if minor_rows:
                summoned_chars.append('\n'.join(minor_rows))
            still_missing2 = [t for t in still_missing if t not in found_minors]
            if still_missing2:
                arch_sec = extract_h2_section(cast_txt, *ARCHIVED_CAST_H2_TITLES)
                arch_rows, found_arch = _match_table_rows(arch_sec, still_missing2, first_col_only=True)
                if arch_rows:
                    summoned_chars.append('### 召回已归档角色\n' + '\n'.join(arch_rows))
                still_missing2 = [t for t in still_missing2 if t not in found_arch]
            warnings['missing_characters'] = still_missing2
    elif manifest['characters']:
        warnings['missing_characters'] = list(manifest['characters'])

    ignored_names = parse_ignore_names(str(cfg.get('ignore_names') or ''))
    name_candidates: list[str] = list(manifest['characters'])
    if cast_txt:
        for h3_title, _ in split_markdown_sections(cast_txt, level=3):
            name_candidates.append(h3_title)
        minor_sec = extract_h2_section(cast_txt, '小人物')
        for ln in minor_sec.splitlines():
            s = ln.strip()
            if s.startswith('|') and not re.match(r'^\|[\s\-:|]+\|$', s):
                cells = [c.strip() for c in s.strip('|').split('|')]
                if cells and cells[0] and '姓名' not in cells[0]:
                    name_candidates.append(cells[0])
    ai_name_hits: list[str] = []
    for cand in name_candidates:
        for m in _PACK_AI_NAMES_RE.finditer(cand):
            hit = m.group(0)
            if not is_ignored_ai_name(hit, ignored_names):
                if hit not in ai_name_hits:
                    ai_name_hits.append(hit)
    if ai_name_hits:
        warnings['ai_collapsed_names'] = ai_name_hits

    # L1_ACT_STATE & L3 summoned foreshadowing
    hot_state = ''
    irreversible_log = ''
    latest_snapshot = ''
    summoned_foreshadow: list[str] = []
    state_path = book / '记忆' / '状态账.md'
    state_initialized = state_path.is_file()
    if state_initialized:
        state_txt = read(state_path)
        hot_state = _strip_empty_fields(extract_h2_section(state_txt, '热态', '本幕起跑'))
        focus_tokens: list[str] = []
        if manifest.get('state_focus'):
            focus_tokens.extend(re.split(r'[、,，/／;；\s]+', manifest['state_focus']))
        focus_tokens.extend(manifest.get('rules', []))
        focus_tokens.extend(manifest.get('foreshadowing', []))
        focus_tokens.extend(manifest.get('characters', []))
        hist_cap = (target_n - 1) if is_historical_rewrite else None
        irreversible_log = _extract_irreversible_log(
            extract_h2_section(state_txt, '不可逆总账', '不可逆后果', '里程碑'),
            limit=15,
            focus_tokens=focus_tokens,
            max_chapter=hist_cap,
        )
        latest_snapshot = _extract_latest_snapshot(extract_h2_section(state_txt, '阶段快照'), max_chapter=hist_cap)
        if manifest['foreshadowing']:
            fs_rows, found_fs = _match_table_rows(
                extract_h2_section(state_txt, '伏笔'), manifest['foreshadowing'], id_mode=True
            )
            summoned_foreshadow = _mask_future_foreshadow_rows(fs_rows, target_n) if is_historical_rewrite else fs_rows
            new_fs_low = {t.lower() for t in manifest.get('foreshadowing_new', [])}
            warnings['missing_foreshadowing'] = [
                t for t in manifest['foreshadowing'] if t not in found_fs and t.lower() not in new_fs_low
            ]
        due_fs, overdue_fs = _scan_foreshadowing_windows(
            state_txt, target_n, historical_rewrite=is_historical_rewrite
        )
        warnings['due_foreshadowing'] = due_fs
        warnings['overdue_foreshadowing'] = overdue_fs
    elif manifest['foreshadowing'] and not cold_start:
        new_fs_low = {t.lower() for t in manifest.get('foreshadowing_new', [])}
        warnings['missing_foreshadowing'] = [t for t in manifest['foreshadowing'] if t.lower() not in new_fs_low]

    latest_snapshot = _dedup_snapshot_against_hot(hot_state, latest_snapshot)
    l1_state_parts = [_strip_empty_fields(act_outline_filtered), hot_state, irreversible_log, latest_snapshot]
    l1_content = '\n\n'.join(x for x in l1_state_parts if x)
    fs_block = ('### 关联伏笔\n' + '\n'.join(summoned_foreshadow)) if summoned_foreshadow else ''
    l3_summoned_parts = summoned_rules + summoned_chars + ([fs_block] if fs_block else [])
    l3_content = '\n\n'.join(x for x in l3_summoned_parts if x)
    seed_untracked_fs = (
        [t for t in manifest['foreshadowing'] if t.lower() not in {x.lower() for x in manifest.get('foreshadowing_new', [])}]
        if (not state_initialized and cold_start and manifest['foreshadowing'])
        else []
    )

    # L2_ACT_PROSE + automatic 1-line voice baseline (non-empty chapters only, consistent with stats)
    no_prose = bool(getattr(args, 'no_prose', False))
    act_chapters: list[tuple[int, str, int, str, str]] = []  # (n, cid, han, raw_text, rel_path)
    voice_baseline: dict[str, Any] | None = None
    if ch_map:
        min_ch = act_start - 1 if target_n == act_start and act_start > 1 else act_start
        for n in sorted(ch_map):
            if min_ch <= n < target_n:
                p_ch = ch_map[n]
                rel_p = f'{folder_rel}/{p_ch.name}' if folder_rel != '.' else p_ch.name
                raw_t = raw_cache.get(n)
                if raw_t is None:
                    raw_t = read(p_ch).strip()
                    raw_cache[n] = raw_t
                if n in body_cache:
                    body_t = body_cache[n]
                    h_t = han_cache[n]
                else:
                    _, body_t, _ = split_title(raw_t, expected_n=n)
                    body_cache[n] = body_t
                    h_t = count_han(body_t)
                    han_cache[n] = h_t
                act_chapters.append((n, cid(n), h_t, raw_t, rel_p))

        non_empty_prior: list[int] = []
        for n in sorted(ch_map):
            if n >= target_n:
                continue
            if n not in han_cache:
                _, b_t, _ = split_title(read(ch_map[n]), expected_n=n)
                body_cache[n] = b_t
                han_cache[n] = count_han(b_t)
            if han_cache[n] > 0:
                non_empty_prior.append(n)
        if len(non_empty_prior) >= VOICE_BASELINE_MIN_CHAPTERS:
            win_nums = non_empty_prior[-VOICE_BASELINE_WINDOW:]
            voice_baseline = compute_voice_baseline([body_cache[n] for n in win_nums])

    voice_baseline_block = ''
    if voice_baseline:
        voice_baseline_block = (
            f'## 声线基准（近{voice_baseline["window_chapters"]}章实测）\n'
            f'> {format_voice_baseline(voice_baseline)}（近章漂移对照；固定创作基因与原生样段优先）'
        )
    l0_content = '\n\n'.join(
        x for x in [creative_genes, locked_boundaries, scale_preamble, native_samples, voice_baseline_block] if x
    )

    library_health = compute_library_health(book)
    if library_health and library_health['flags']:
        warnings['library_entropy'] = [format_library_health(library_health)]

    want_delta = bool(getattr(args, 'delta', False))
    against_arg = getattr(args, 'against', None)
    delta_against_rel: str | None = None
    prev_layers: dict[str, str] = {}
    delta_mode = False
    delta_fallback = False
    if want_delta:
        against_path: Path | None = None
        if against_arg:
            cand_against = in_book(book, against_arg)
            if cand_against.is_file():
                against_path = cand_against
        elif target_n > 1:
            auto_against = book / '草稿' / f'pack_{cid(target_n - 1)}.md'
            if auto_against.is_file():
                against_path = auto_against
        if against_path is not None and target_n != act_start:
            parsed_prev = _parse_pack_layers(read(against_path))
            if parsed_prev:
                prev_layers = parsed_prev
                delta_mode = True
                delta_against_rel = against_path.relative_to(book).as_posix()
        if not delta_mode:
            delta_fallback = True

    total_act_han = sum(x[2] for x in act_chapters)
    budget_tokens = getattr(args, 'budget_tokens', None)
    raw_prose_window = getattr(args, 'prose_window', 3)
    prose_window = 3 if raw_prose_window is None else int(raw_prose_window)

    def _compile_pack(
        kept_chs: list[tuple[int, str, int, str, str]],
        dropped_chs: list[tuple[int, str, int, str, str]],
        *,
        use_delta: bool = False,
    ) -> tuple[str, list[tuple[str, str]], str, dict[str, str], int, int]:
        eff_l0 = _delta_fold_h2(l0_content, prev_layers.get('L0_BOOK_CONSTANTS', '')) if use_delta else l0_content
        eff_l1 = _delta_fold_h2(l1_content, prev_layers.get('L1_ACT_STATE', '')) if use_delta else l1_content
        if use_delta and l3_summoned_parts:
            eff_l3 = '\n\n'.join(_delta_fold_blocks(l3_summoned_parts, prev_layers.get('L3_SUMMONED', '')))
        else:
            eff_l3 = l3_content

        if no_prose:
            prose_manifest_lines = [
                f'- {c_id}：{rel_p}（{h_cnt:,} 汉字）' for _, c_id, h_cnt, _, rel_p in kept_chs
            ]
            l2_txt = (
                '### 待用 read_file 实读的本幕正文清单\n' + '\n'.join(prose_manifest_lines)
                if prose_manifest_lines else ''
            )
        else:
            summarized_earlier: list[str] = []
            for ch_n, c_id, h_cnt, raw_t, _ in dropped_chs:
                t_title, b_txt, _ = split_title(raw_t, expected_n=ch_n)
                head = _extract_meaningful_head(b_txt)
                tail = _extract_meaningful_tail(b_txt)
                head_part = f'｜首段：{head}' if head and head != tail else ''
                summarized_earlier.append(f'- {c_id} {t_title}（{h_cnt} 汉字）{head_part}｜正文末段（非完整事实摘要）：{tail}')
            prev_l2 = prev_layers.get('L2_ACT_PROSE', '') if use_delta else ''
            kept_blocks: list[str] = []
            for ch_n, c_id, h_cnt, raw_t, _ in kept_chs:
                raw_s = raw_t.strip()
                raw_tag = f'sha256:{_short_sha(raw_s)}' if raw_s else ''
                if use_delta and prev_l2 and ch_n < (target_n - 1) and raw_s and (raw_s in prev_l2 or raw_tag in prev_l2):
                    t_title, b_txt, _ = split_title(raw_t, expected_n=ch_n)
                    tail = _extract_meaningful_tail(b_txt, max_chars=160)
                    kept_blocks.append(f'- {c_id} {t_title}（{h_cnt} 汉字｜已读同稿 {raw_tag}）｜衔接尾锚：{tail}')
                else:
                    kept_blocks.append(raw_t)
            l2_txt = '\n\n'.join(
                (['### 前段已渐进降级摘要（超预算）\n' + '\n'.join(summarized_earlier)] if summarized_earlier else [])
                + kept_blocks
            )
        cur_layers = [
            ('L0_BOOK_CONSTANTS', eff_l0),
            ('L1_ACT_STATE', eff_l1),
            ('L2_ACT_PROSE', l2_txt),
            ('L3_SUMMONED', eff_l3),
            ('L4_TARGET_OUTLINE', chapter_outline),
        ]
        parts: list[str] = []
        ranges: dict[str, str] = {}
        line_cursor = 1
        for lid, content in cur_layers:
            if not content:
                continue
            block = f'<!-- {lid} -->\n{content}\n\n'
            n_lines = block.count('\n')
            ranges[lid.split('_')[0]] = f'L{line_cursor}-L{line_cursor + n_lines - 1}'
            line_cursor += n_lines
            parts.append(block)
        assembled = ''.join(parts)
        return l2_txt, cur_layers, assembled, ranges, line_cursor, _estimate_tokens(assembled)

    degraded = False
    dropped_chapters: list[tuple[int, str, int, str, str]] = []
    full_chapters = list(act_chapters)
    l2_prose_content, layers, prompt_text, layer_ranges, cur_line, est_tokens = _compile_pack(
        full_chapters, dropped_chapters, use_delta=delta_mode
    )

    if not no_prose:
        while len(full_chapters) > 1 and (
            (prose_window > 0 and len(full_chapters) > prose_window)
            or sum(x[2] for x in full_chapters) > args.max_act_han
            or (budget_tokens is not None and est_tokens > budget_tokens)
        ):
            degraded = True
            dropped_chapters.append(full_chapters.pop(0))
            l2_prose_content, layers, prompt_text, layer_ranges, cur_line, est_tokens = _compile_pack(
                full_chapters, dropped_chapters, use_delta=delta_mode
            )

    delta_saved_chars = 0
    if delta_mode:
        _, _, full_prompt_text, _, _, _ = _compile_pack(full_chapters, dropped_chapters, use_delta=False)
        delta_saved_chars = max(0, len(full_prompt_text) - len(prompt_text))

    loaded_han = 0 if no_prose else sum(x[2] for x in full_chapters)
    over_budget = bool(budget_tokens is not None and not no_prose and est_tokens > budget_tokens)
    budget_overflow_tokens = (est_tokens - budget_tokens) if (over_budget and budget_tokens is not None) else 0
    if over_budget and budget_tokens is not None:
        warnings['budget_overflow'] = [
            f'最终装包约 {est_tokens:,} token，超出 --budget-tokens={budget_tokens:,} 上限 {budget_overflow_tokens:,}（已保留保底最近 1 章全文）'
        ]

    active_warnings = {k: v for k, v in warnings.items() if v}

    out_arg = getattr(args, 'out', None)
    written_out: str | None = None
    if out_arg:
        dest = _write_pack_out(book, out_arg, prompt_text)
        written_out = dest.relative_to(book).as_posix()

    takeover_pub_hint = total_book_chapters >= 20 and published_ch == 0

    meta = {
        'title': str(cfg.get('title') or '').strip() or None,
        'target': cid(target_n),
        'act_start': cid(act_start),
        'has_act_contract': bool(act_outline),
        'act_contract_stripped': act_contract_stripped,
        'prose_window': prose_window,
        'outline_file': outline_path.relative_to(book).as_posix() if outline_path else None,
        'cold_start': cold_start,
        'state_initialized': state_initialized,
        'no_prose': no_prose,
        'out': written_out,
        'layer_ranges': layer_ranges,
        'included_chapters': [c for _, c, _, _, _ in full_chapters],
        'prose_files': [rel_p for _, _, _, _, rel_p in full_chapters],
        'summarized_chapters': [c for _, c, _, _, _ in dropped_chapters],
        'loaded_han': loaded_han,
        'total_act_han': total_act_han,
        'est_tokens': est_tokens,
        'budget_tokens': budget_tokens,
        'over_budget': over_budget,
        'budget_overflow_tokens': budget_overflow_tokens,
        'degraded': degraded,
        'delta_mode': delta_mode,
        'delta_fallback': delta_fallback,
        'delta_against': delta_against_rel,
        'delta_saved_chars': delta_saved_chars,
        'historical_rewrite': is_historical_rewrite,
        'voice_baseline': voice_baseline,
        'library_health': library_health,
        'manifest': manifest,
        'warnings': active_warnings,
    }

    if want_json:
        payload: dict[str, Any] = {'ok': True, 'schema_version': SCHEMA_VERSION, 'meta': meta}
        if not written_out:
            payload['layers'] = [{'id': lid, 'content': content} for lid, content in layers]
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        if written_out:
            ranges_txt = ' '.join(f'{k}:{v}' for k, v in layer_ranges.items())
            print(f'已无损写入装包：{written_out}（{len(prompt_text.encode("utf-8")):,} 字节 / {cur_line - 1} 行 / 约 {est_tokens:,} token｜{ranges_txt}）')
        else:
            sys.stdout.write(prompt_text)
        if active_warnings:
            print('装包校验提示：' + json.dumps(active_warnings, ensure_ascii=False), file=sys.stderr)
            if active_warnings.get('ai_collapsed_names'):
                print(
                    '坍缩名提示：设定/人物.md 或召唤清单含高危坍缩名；若为本书刻意保留角色，请写入 book.yaml 的 ignore_names 豁免。',
                    file=sys.stderr,
                )
        if cold_start:
            print('冷启动提示：尚未锁定原生品味样段，请将黄金三章（旧书取截末 1–2 幕）2–4 段洁净正文写入 设定/作品设定.md 锁定 L0。', file=sys.stderr)
        if not state_initialized:
            print('冷启动提示：尚未启用 记忆/状态账.md，锁样后运行 init --stage serial 建账。', file=sys.stderr)
        if seed_untracked_fs:
            print(
                f'冷启动提示：本章召唤清单含未建账伏笔（{"、".join(seed_untracked_fs)}），启用 记忆/状态账.md 后将自动召回。',
                file=sys.stderr,
            )
        if act_contract_stripped:
            print('防剧透隔离：当前为幕前中段，已自动剥离幕末状态变更合同（写幕末 2 章或传 --include-act-contract 时可见）。', file=sys.stderr)
        if takeover_pub_hint:
            print(f'接管提示：正文目录已有 {total_book_chapters} 章但 book.yaml 中 published_chapter 为 0，若为已发旧书请先填实际已发章号以锁定不可逆保护。', file=sys.stderr)
        if est_tokens > 19000 and not no_prose:
            print(f'体积提示：当前装包约 {est_tokens:,} token，若需进一步收紧上下文可加 --budget-tokens 14000 或 --prose-window 2。', file=sys.stderr)
        if no_prose:
            han_desc = f'纯结构包（待实读 {len(full_chapters)} 章 / 幕内累计 {total_act_han:,} 汉字）'
        elif degraded:
            han_desc = f'装入全文 {len(full_chapters)} 章 + 摘要 {len(dropped_chapters)} 章（{loaded_han:,} / {total_act_han:,} 汉字，约 {est_tokens:,} token）'
        else:
            han_desc = f'装入全文 {len(full_chapters)} 章（{loaded_han:,} 汉字，约 {est_tokens:,} token）'
        print(
            f'[pack] {cid(target_n)}｜本幕起算 {cid(act_start)}｜{han_desc}'
            + ('｜已增量折叠' if delta_mode else '')
            + ('｜已渐进降级' if degraded else ''),
            file=sys.stderr,
        )
    return 0
