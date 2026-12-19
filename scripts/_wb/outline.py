"""Outline parsing, manifest summoning, spoiler isolation, state slicing, and L0 sample hygiene."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .common import (
    SCENE_BREAK_RE,
    SEPARATOR_LINE_RE,
    WorkbenchError,
    chinese,
    cid,
    count_han,
    extract_h2_section,
    in_book,
    normalize_digits,
    parse_cn_int,
    read,
    split_markdown_sections,
)
from .rules import (
    AUTHOR_NOTE_RE,
    CARRIER_THRESHOLDS,
    FIRST_ORDER_PATTERNS,
    L0_SAMPLE_AVG_PARA_MAX,
    L0_SAMPLE_STRUCT_MIN,
    SECOND_ORDER_CLICHES,
    STRUCT_COLLOQ_RE,
    SYMMETRIC_CLICHE_RE,
    resolve_carrier_tier,
)

_ACT_HEADING_SPAN_RE = re.compile(
    r'第\s*[一二三四五六七八九十百0-9]+\s*幕.*?(?:C(\d{1,5})\s*[-–~～]\s*C(\d{1,5})|第\s*(\d{1,5})\s*[-–~～]\s*(\d{1,5})\s*章)',
    re.I,
)
_ANY_ACT_HEADING_RE = re.compile(r'^(#{1,6})\s+(第\s*[一二三四五六七八九十百0-9]+\s*幕.*)$', re.M)
_SPAN_RE = re.compile(r'C(\d{1,5})\s*[-–~～]\s*C(\d{1,5})', re.I)
_IGNORED_OUTLINE_TAGS = ('旧版', '废弃', '备份', 'backup', 'old')
_SAMPLE_FO_RE = re.compile('|'.join(FIRST_ORDER_PATTERNS))
_SAMPLE_SO_RE = re.compile('|'.join(re.escape(x) for x in sorted(SECOND_ORDER_CLICHES, key=len, reverse=True)))
_NEW_FS_RE = re.compile(r'([A-Za-z]+\d+)\s*[（(][^）)]*(?:新埋|新建|首埋|新设)[^）)]*[）)]')
_DUE_C_RE = re.compile(r'(?<![A-Za-z0-9])C(\d{1,5})(?!\d)', re.I)
_DUE_ZH_RE = re.compile(r'第\s*(\d{1,5})(?:\s*[-–~～]\s*(\d{1,5}))?\s*章')
_UNCOLLECTED_MARKERS = frozenset({'', '-', '—', '–', '无', '暂无', '待收', '未收', '未回收', '待回收', 'N/A', 'None'})


def _clean_manifest_tokens(raw: str) -> list[str]:
    cleaned = re.sub(r'`[^`]*`', lambda m: m.group(0).strip('`'), raw)
    cleaned = re.sub(r'（[^）]*）|\([^)]*\)', '', cleaned)
    cleaned = re.sub(r'(?:设定|记忆)/[^\s｜|，,、）)]+|对应\s*#{1,6}|对应条目', '', cleaned)
    tokens: list[str] = []
    for part in re.split(r'[、,，/／;；]+', cleaned):
        tok = part.strip(' \t*[]【】')
        if tok and tok not in ('无', '暂无', '无新增', '-', '—', '–', 'N/A', 'None'):
            tokens.append(tok)
    return tokens


_CAST_PLACEHOLDER_RE = re.compile(r'[\[\]（）()]|姓名|主角|配角|角色名|待填')


def extract_cast_names(cast_txt: str) -> tuple[str, ...]:
    """Extract canonical 2-4 Han character names from 设定/人物.md (core cards + minor table) for typo-drift checks."""
    if not cast_txt:
        return ()
    names: list[str] = []
    seen: set[str] = set()

    def _add(raw_label: str) -> None:
        base = re.split(r'[（(\s/|｜]', raw_label.strip(), maxsplit=1)[0].strip()
        if 2 <= len(base) <= 4 and re.fullmatch(r'[\u4e00-\u9fff]{2,4}', base) and not _CAST_PLACEHOLDER_RE.search(base):
            if base not in seen:
                seen.add(base)
                names.append(base)

    core_sec = extract_h2_section(cast_txt, '核心人物')
    for title, _ in split_markdown_sections(core_sec, level=3):
        _add(title)

    minor_sec = extract_h2_section(cast_txt, '常驻小人物名录', '常驻小人物')
    for raw_ln in minor_sec.splitlines():
        s = raw_ln.strip()
        if not s.startswith('|'):
            continue
        cells = [c.strip() for c in s.strip('|').split('|')]
        if not cells:
            continue
        first = cells[0]
        if not first or set(first) <= set('-: ') or first in ('姓名与称呼', '姓名', '称呼', '角色'):
            continue
        _add(first)

    return tuple(names)


def parse_manifest(block: str) -> tuple[dict[str, Any], bool, bool]:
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
    norm_txt = normalize_digits(txt)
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

    sec2 = extract_h2_section(norm_txt, '分幕', '单卷卷纲')
    for ln in sec2.split('\n'):
        if ln.strip().startswith('|') and '幕' in ln:
            m = _SPAN_RE.search(ln)
            if m:
                lo, hi = int(m.group(1)), int(m.group(2))
                if lo <= target_n <= hi and (hi - lo) <= 40:
                    return lo, hi, '', wrong_lv_warn or f'未找到覆盖 {cid(target_n)} 的 ### 第X幕 幕纲合同（已由分幕表兜底起算 {cid(lo)}）'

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


def find_chapter_outline(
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
    # An act can end even if its last chapter has no individual outline.
    for p in candidates:
        txt = read(p)
        start, end, block, warning = _infer_act_info(txt, target_n)
        if start is not None and block:
            return p, '', start, end, block, txt, [w for w in (wrong_lv, warning) if w]
    return None, '', None, None, '', '', ([wrong_lv] if wrong_lv else [])


def extract_chapter_brief(outline_txt: str, chapter_n: int) -> str:
    if not outline_txt:
        return ''
    ch_re = _chapter_heading_re(chapter_n)
    for h_title, body in split_markdown_sections(outline_txt, level=3):
        if not ch_re.match(normalize_digits(h_title)):
            continue
        lines = body.split('\n')[1:]
        for idx, ln in enumerate(lines):
            s = ln.strip().lstrip('-*• ').strip()
            if s.startswith(('核心主戏', '主戏', '本章增量')) and ('：' in s or ':' in s):
                val = re.split(r'[：:]', s, maxsplit=1)[1].strip()
                if val:
                    return val[:80]
                hdr_indent = len(ln) - len(ln.lstrip())
                parts: list[str] = []
                for sub_ln in lines[idx + 1:]:
                    if not sub_ln.strip():
                        if parts:
                            break
                        continue
                    sub_indent = len(sub_ln) - len(sub_ln.lstrip())
                    if sub_indent <= hdr_indent:
                        break
                    cleaned = re.sub(r'^(?:[-*•]|\d+[.、)）])\s*', '', sub_ln.strip()).strip()
                    if cleaned:
                        parts.append(cleaned)
                if parts:
                    return '；'.join(parts)[:80]
    return ''


def extract_meaningful_head(body_txt: str, max_chars: int = 50) -> str:
    for raw_ln in body_txt.split('\n'):
        s = raw_ln.strip()
        if not s or SEPARATOR_LINE_RE.match(s) or SCENE_BREAK_RE.match(s):
            continue
        if count_han(s) >= 4:
            return (s[:max_chars] + '…') if len(s) > max_chars else s
    return ''


def extract_meaningful_tail(body_txt: str, max_chars: int = 80) -> str:
    non_empty = [ln.strip() for ln in body_txt.split('\n') if ln.strip()]
    tail_scan_start = max(0, len(non_empty) - 12)
    for idx in range(len(non_empty) - 1, tail_scan_start - 1, -1):
        if AUTHOR_NOTE_RE.match(non_empty[idx]):
            non_empty = non_empty[:idx]
            break
    content_lines = [
        s for s in non_empty
        if not (SEPARATOR_LINE_RE.match(s) or SCENE_BREAK_RE.match(s))
        and not (AUTHOR_NOTE_RE.match(s) and len(s) <= 120)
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


def strip_future_act_lines(
    act_outline: str, target_n: int, act_end: int | None, *, include_act_contract: bool = False
) -> tuple[str, bool]:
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


def strip_future_cast_lines(card_text: str) -> str:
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


def dedup_snapshot_against_hot(hot_state: str, snapshot: str) -> str:
    if not hot_state or not snapshot:
        return snapshot
    hot_lines = {ln.strip() for ln in hot_state.split('\n') if ln.strip().startswith(('-', '*', '•'))}
    out = [ln for ln in snapshot.split('\n') if ln.strip() not in hot_lines]
    if not any(x.strip() and not x.lstrip().startswith('#') for x in out):
        return ''
    return re.sub(r'\n{3,}', '\n\n', '\n'.join(out)).strip()


def match_sections(sections: list[tuple[str, str]], tokens: list[str]) -> tuple[list[str], list[str]]:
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


def match_table_rows(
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
        for row in data_rows:
            cells = [c.strip() for c in row.strip().strip('|').split('|')]
            first_col = cells[0] if cells else ''
            if first_col.lower() == tok_low or (id_pat is not None and id_pat.search(first_col)):
                hit_rows.append(row)
        if not hit_rows and not id_mode and len(tok) >= 2:
            for row in data_rows:
                cells = [c.strip() for c in row.strip().strip('|').split('|')]
                first_col = cells[0] if cells else ''
                if tok in first_col:
                    hit_rows.append(row)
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


def extract_h2_preamble(section_text: str) -> str:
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


def strip_empty_fields(section_text: str) -> str:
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


def extract_locked_boundaries(bible_txt: str) -> str:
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
    captured: list[str] = []
    collecting = False
    for ln in sec1_text.split('\n'):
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
    if len(captured) == 1 and not re.split(r'[：:]', captured[0], maxsplit=1)[-1].strip():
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


def extract_irreversible_log(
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
    data_rows = [r for r in lines[2:] if any(c.strip() for c in r.strip().strip('|').split('|'))]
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


def extract_latest_snapshot(section_text: str, *, max_chapter: int | None = None) -> str:
    if not section_text:
        return ''
    for title, body in reversed(split_markdown_sections(section_text, level=3)):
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


def has_real_native_samples(section_text: str) -> bool:
    if not section_text:
        return False
    prose_lines = [raw.strip() for raw in section_text.split('\n')[1:] if not _is_placeholder_sample_line(raw.strip())]
    return count_han('\n'.join(prose_lines)) >= 12


_SAMPLE_SOURCE_RE = re.compile(
    r'来源\s*[：:]\s*(?:C\s*0*(\d+)|第\s*([0-9零〇一二两三四五六七八九十百千万]+)\s*章)',
    re.I,
)


def audit_native_samples(section_text: str, *, max_chapter: int | None = None) -> dict[str, Any]:
    """Report whether real native samples have traceable chapter headings.

    Legacy samples without a source remain usable, but are explicitly marked
    unverified instead of being treated as adopted-text evidence.
    """
    if not section_text:
        return {'locked': False, 'verified': False, 'sections': [], 'unsourced': 0,
                'future': 0, 'source_chapters': []}
    blocks = split_markdown_sections(section_text, level=3)
    if not blocks:
        blocks = [('', section_text)]
    sections: list[dict[str, Any]] = []
    for title, block in blocks:
        body_lines = block.splitlines()
        if title:
            body_lines = body_lines[1:]
        real_lines = [line.strip() for line in body_lines if not _is_placeholder_sample_line(line.strip())]
        han = count_han('\n'.join(real_lines))
        if not han:
            continue
        match = _SAMPLE_SOURCE_RE.search(title)
        source: int | None = None
        if match:
            source = int(match.group(1)) if match.group(1) else parse_cn_int(match.group(2))
        future = bool(source is not None and max_chapter is not None and source > max_chapter)
        sections.append({'label': title or '未命名样段', 'source': source, 'future': future, 'han': han})
    total_han = sum(item['han'] for item in sections)
    locked = total_han >= 12
    unsourced = sum(1 for item in sections if item['source'] is None)
    future_count = sum(1 for item in sections if item['future'])
    source_chapters = sorted({int(item['source']) for item in sections if item['source'] is not None})
    return {
        'locked': locked,
        'verified': bool(locked and sections and unsourced == 0 and future_count == 0),
        'sections': sections,
        'unsourced': unsourced,
        'future': future_count,
        'source_chapters': source_chapters,
    }


def lint_native_samples(
    section_text: str,
    is_takeover: bool = False,
    *,
    carrier: str = '',
    rhythm_mode: str = 'fast',
    genre: str = '',
) -> list[str]:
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
        carrier_tier = resolve_carrier_tier(carrier, rhythm_mode, genre)
        sample_avg_max = (
            L0_SAMPLE_AVG_PARA_MAX
            if carrier_tier == 'mobile'
            else CARRIER_THRESHOLDS[carrier_tier]['thick_avg_steady']
        )
        if avg_p > sample_avg_max:
            notes.append(f'L0样段段均偏厚（{avg_p} 字，{carrier_tier} 载体上限 {int(sample_avg_max)}），易带偏整书段长')
        if struct_1k < L0_SAMPLE_STRUCT_MIN:
            notes.append(f'L0样段口语结构偏干（的/了/着 {struct_1k}/千字），易诱发全书脱水')
    return notes


def scan_foreshadowing_windows(
    state_txt: str, target_n: int, *, historical_rewrite: bool = False
) -> tuple[list[str], list[str]]:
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


def mask_future_foreshadow_rows(rows: list[str], target_n: int) -> list[str]:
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
