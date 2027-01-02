"""Five-layer anti-spoiler context packer (L0-L4) + rhythm-aware ENGINE_BRIEFING."""
from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any

from .common import (
    ACT_RE, SCHEMA_VERSION, VERSION, WorkbenchError, assert_no_symlink, atomic_write, cid, count_han,
    extract_h2, in_book, iter_outline_files, load_book_config, normalize_digits, parse_cn_int,
    prose_paragraphs, read_text, scan_chapters, split_sections, split_title,
)
from .routes import route
from .rules import load_flavor_contract, normalize_register, resolve_carrier_tier

_FUTURE_CAST_LINE_RE = re.compile(r'^[ \t]*[-*][ \t]*(?:远期演进|未揭底牌|后续变化|未来动向|规则未揭底牌|真实例外)')
_ACT_CONTRACT_LINE_RE = re.compile(r'^[ \t]*[-*][ \t]*(?:幕初[→>-]+幕末状态变更合同|幕末变化)')
_SOURCE_CH_RE = re.compile(r'来源[：:]\s*C0*(\d+)', re.I)
_SAMPLE_SLICE_RE = re.compile(r'^切片\s*\d+')
_INLINE_CH_RE = re.compile(r'(?<![A-Za-z0-9])C0*(\d{1,5})(?![A-Za-z0-9]|炸药|收容物|号机)', re.I)
_RESOLVED_FS_RE = re.compile(r'[（(\[【]\s*已收[：:]\s*C0*(\d{1,5})\s*[）)\]】]', re.I)

_RHYTHM_GUIDANCE = {
    'fast': '快爽节奏：直给明面回报、敢写补偿享受与大格局杠杆，守住世界边界而非强挂扫兴副作用。',
    'steady': '稳推节奏：围绕眼前目标扎实落地，兼顾制度质感与情绪松紧振幅，时间倍率服从核心体验。',
    'slow': '慢燃节奏：留足日常松弛、羁绊温度与岁月递进，允许大跨度时间推进兑现厚积薄发。',
    'layered': '叠档节奏：快线当幕结清小账、慢线跨幕铺设暗流，善用信息差与克制留白收束余味。',
}
_L4_HANDOFF_RE = re.compile(r'(推向|转入|衔接|引出|留给|铺向|递给)\s*C0*(\d{1,5})(?![A-Za-z0-9])', re.I)


def _strip_comments(text: str) -> str:
    return re.sub(r'<!--.*?-->', '', text, flags=re.S).strip()


def _strip_labeled_blocks(text: str, start_re: re.Pattern[str]) -> tuple[str, bool]:
    """Strip bullet blocks matching start_re together with all indented children (even across blank lines)."""
    kept: list[str] = []
    skip_indent: int | None = None
    stripped = False
    for ln in text.splitlines():
        if not ln.strip():
            if skip_indent is None:
                kept.append(ln)
            continue
        indent = len(ln) - len(ln.lstrip(' \t'))
        if skip_indent is not None:
            if indent > skip_indent:
                continue
            skip_indent = None
        if start_re.match(ln):
            skip_indent = indent
            stripped = True
            continue
        kept.append(ln)
    return '\n'.join(kept).strip(), stripped


def _strip_empty_bullets(text: str) -> str:
    lines = _strip_comments(text).splitlines()
    while True:
        kept: list[str] = []
        changed = False
        for i, ln in enumerate(lines):
            s = ln.strip()
            if s in ('-', '*'):
                changed = True
                continue
            if (s.startswith('-') or s.startswith('*')) and s.endswith(('：', ':')):
                indent = len(ln) - len(ln.lstrip(' \t'))
                has_child = False
                for nxt in lines[i + 1:]:
                    if not nxt.strip():
                        continue
                    if (len(nxt) - len(nxt.lstrip(' \t'))) > indent:
                        has_child = True
                    break
                if not has_child:
                    changed = True
                    continue
            kept.append(ln)
        lines = kept
        if not changed:
            break
    return '\n'.join(lines).strip()


def _filter_historical_lines(text: str, max_ch: int) -> str:
    kept: list[str] = []
    skip_indent: int | None = None
    for ln in text.splitlines():
        if not ln.strip():
            if skip_indent is None:
                kept.append(ln)
            continue
        indent = len(ln) - len(ln.lstrip(' \t'))
        if skip_indent is not None:
            if indent > skip_indent:
                continue
            skip_indent = None
        nums = [int(m.group(1)) for m in _INLINE_CH_RE.finditer(ln)]
        if nums and any(n > max_ch for n in nums):
            skip_indent = indent
            continue
        kept.append(ln)
    return '\n'.join(kept).strip()


def _sanitize_card_heading(head: str, max_ch: int) -> str:
    """Strip future chapter annotations from a card heading like '### 角色甲（C008 远期变化）' -> '### 角色甲'."""
    m = re.match(r'^(#+\s+)(.+)$', head.strip())
    if not m:
        return head
    prefix, title = m.group(1), m.group(2)
    nums = [int(x.group(1)) for x in _INLINE_CH_RE.finditer(title)]
    if nums and any(n > max_ch for n in nums):
        base = re.split(r'[（(\s：:—]', title, maxsplit=1)[0].strip()
        return f'{prefix}{base}' if base else head
    return head


def _scrub_l4_next_handoff(text: str, target: int) -> str:
    """Scrub benign handoff chapter tags like '推向C002' in L4 so closing bullets aren't accidentally dropped."""
    def _repl(m: re.Match[str]) -> str:
        return f'{m.group(1)}下章' if int(m.group(2)) == target + 1 else m.group(0)
    return _L4_HANDOFF_RE.sub(_repl, text)


def _filter_section_body(section: str, max_ch: int, *, sanitize_heading: bool = False) -> str:
    """Keep the leading markdown heading intact (optionally sanitizing future annotations) while filtering body."""
    if not section:
        return ''
    head, sep, body = section.partition('\n')
    if sanitize_heading:
        head = _sanitize_card_heading(head, max_ch)
    if not sep:
        return head.strip()
    filtered = _filter_historical_lines(body, max_ch)
    return f'{head}\n{filtered}'.strip() if filtered else head.strip()


_ACT_NUM_RE = re.compile(r'###\s*第\s*([0-9一二三四五六七八九十百千万零〇两]+)\s*幕')


def _resolve_pack_range(book: Path, args) -> tuple[int, int]:
    act_no = getattr(args, 'act', None)
    ch_spec = getattr(args, 'chapter', None)
    if act_no is not None and ch_spec is not None:
        raise WorkbenchError('章区参数与 --act 不能同时指定', code='invalid_args', exit_code=2)
    if act_no is not None:
        for path in iter_outline_files(book):
            assert_no_symlink(book, path.relative_to(book))
            text = _strip_comments(read_text(path))
            for title, _ in split_sections(text, level=3):
                head = f'### {title}'
                m = ACT_RE.match(head)
                if not m:
                    continue
                mn = _ACT_NUM_RE.match(head)
                if mn and parse_cn_int(mn.group(1)) == act_no:
                    return int(m.group(1)), int(m.group(2))
        raise WorkbenchError(f'未在大纲中找到第{act_no}幕', code='act_not_found', exit_code=2)
    if ch_spec is None:
        raise WorkbenchError('请指定目标章区（如 C001-C008）、单章（如 C004）或 --act <幕号>', code='invalid_args', exit_code=2)
    if isinstance(ch_spec, int):
        if ch_spec < 1:
            raise WorkbenchError('章号必须为正整数', code='invalid_args', exit_code=2)
        return ch_spec, ch_spec
    s = normalize_digits(str(ch_spec).strip())
    m = re.fullmatch(r'C?(\d{1,5})(?:\s*[-–~～]\s*C?(\d{1,5}))?', s, re.I)
    if not m:
        raise WorkbenchError('请输入有效的章号或幕/半幕区间（如 C001-C008 或 C004）', code='invalid_args', exit_code=2)
    start_ch = int(m.group(1))
    end_ch = int(m.group(2)) if m.group(2) else start_ch
    if start_ch < 1 or end_ch < start_ch:
        raise WorkbenchError('结束章号不能小于起始章号且均须为正整数', code='invalid_args', exit_code=2)
    return start_ch, end_ch


def _find_outline_range(book: Path, start_ch: int, end_ch: int) -> tuple[str, int, int, list[tuple[int, str]], str]:
    files = iter_outline_files(book)
    if not files:
        return '', 1, end_ch, [], ''
    act_block, act_start, act_end = '', 1, end_ch
    ch_blocks: dict[int, str] = {}
    outline_rels: list[str] = []
    for path in files:
        assert_no_symlink(book, path.relative_to(book))
        text = _strip_comments(read_text(path))
        file_hit = False
        for title, body in split_sections(text, level=3):
            m = re.fullmatch(r'C0*(\d+)(?:(?![0-9A-Za-z]).*)?', title, re.I)
            if m:
                n = int(m.group(1))
                if start_ch <= n <= end_ch and n not in ch_blocks:
                    ch_blocks[n] = f'### {title}\n{body}'.strip()
                    file_hit = True
                continue
            if not act_block:
                full = f'### {title}\n{body}'.strip()
                ma = ACT_RE.match(f'### {title}')
                if ma:
                    s, e = int(ma.group(1)), int(ma.group(2))
                    if s <= start_ch <= e:
                        act_block, act_start, act_end = full, s, e
                        file_hit = True
        if file_hit:
            rel = path.relative_to(book).as_posix()
            if rel not in outline_rels:
                outline_rels.append(rel)
    return act_block, act_start, act_end, sorted(ch_blocks.items()), ', '.join(outline_rels)


def _load_acts_file(book: Path, before_chapter: int, *, limit: int = 2) -> tuple[str, list[tuple[int, str]]]:
    """Return (active_foreshadowing_md, recent_summaries_before_chapter)."""
    path = book / '大纲' / '幕次总结.md'
    if not path.is_file():
        return '', []
    text = read_text(path)
    fs_sec = extract_h2(text, '未结伏笔', '活伏笔')
    fs_raw = _strip_comments(fs_sec.partition('\n')[2]) if fs_sec else ''
    if fs_raw and before_chapter > 0:
        kept_fs: list[str] = []
        for ln in fs_raw.splitlines():
            m_res = _RESOLVED_FS_RE.search(ln)
            if m_res:
                res_ch = int(m_res.group(1))
                if before_chapter >= res_ch:
                    continue
                ln = _RESOLVED_FS_RE.sub('', ln).rstrip()
            kept_fs.append(ln)
        fs_raw = _filter_historical_lines('\n'.join(kept_fs), before_chapter - 1)
    fs_body = _strip_empty_bullets(fs_raw) if fs_raw else ''

    by_ch: dict[int, str] = {}
    if before_chapter > 1:
        for title, body in split_sections(text, level=3):
            m = re.fullmatch(r'截至\s*C0*(\d+)', title.strip(), re.I)
            if not m:
                continue
            ch = int(m.group(1))
            if ch >= before_chapter:
                continue
            cleaned = re.sub(rf'(?mi)^-\s*卷末设定已重构[：:]\s*C0*{ch}[ \t]*$', '', _strip_comments(body)).strip()
            if cleaned:
                cleaned = _filter_historical_lines(cleaned, before_chapter - 1)
            if cleaned:
                by_ch[ch] = cleaned
    return fs_body, sorted(by_ch.items())[-limit:]


def _parse_summons(ch_block: str) -> tuple[list[str], list[str]]:
    chars: list[str] = []
    rules: list[str] = []
    for ln in ch_block.splitlines():
        m = re.match(r'^\s*[-*]\s*([^：:]+)[：:]\s*(.+)$', ln)
        if not m:
            continue
        key, val = m.group(1), m.group(2).strip()
        items = [x.strip() for x in re.split(r'[、,，;；/／]+', val) if x.strip() and x.strip() not in ('无', '暂无')]
        if '出场人物' in key or '点名人物' in key:
            chars.extend(items)
        elif '动用规则' in key or '规则与器物' in key:
            rules.extend(items)
    return list(dict.fromkeys(chars)), list(dict.fromkeys(rules))


def _match_cards(sections: list[tuple[str, str]], wanted: list[str]) -> tuple[list[str], list[str]]:
    matched, missing = [], []
    ordered = sorted(sections, key=lambda t: len(t[0]))
    for name in wanted:
        clean_name = re.split(r'[（(\[【\s：:—]', name, maxsplit=1)[0].strip() or name
        hit = None
        for title, body in ordered:
            if title == name or title == clean_name:
                hit = f'### {title}\n{body}'.strip()
                break
        if not hit:
            for title, body in ordered:
                base = re.split(r'[（(\[【\s：:—]', title, maxsplit=1)[0]
                if base == name or base == clean_name:
                    hit = f'### {title}\n{body}'.strip()
                    break
        if hit:
            if hit not in matched:
                matched.append(hit)
        else:
            missing.append(name)
    return matched, missing


_HIDDEN_COL_KWS = ('未揭', '底细', '底牌', '远期', '剧透', '未来')
_INLINE_PAREN_RE = re.compile(r'[（(][^）)\n]*[）)]')


def _strip_future_parens(cell: str, max_ch: int) -> str:
    def _repl(m: re.Match[str]) -> str:
        nums = [int(x.group(1)) for x in _INLINE_CH_RE.finditer(m.group(0))]
        return '' if (nums and any(n > max_ch for n in nums)) else m.group(0)
    return _INLINE_PAREN_RE.sub(_repl, cell).strip()


def _match_table_rows(
    section_md: str, wanted: list[str], *, max_ch: int | None = None,
    allow_exit_range: tuple[int, int] | None = None,
) -> tuple[list[str], list[str]]:
    if not section_md or not wanted:
        return [], list(wanted)
    rows: list[tuple[str, str]] = []
    hidden_cols: set[int] = set()
    for ln in _strip_comments(section_md).splitlines():
        s = ln.strip()
        if not s.startswith('|') or re.match(r'^\|[\s\-:|]+\|$', s):
            continue
        cells = [c.strip() for c in s.strip('|').split('|')]
        if not cells or not cells[0]:
            continue
        if any(h in cells[0] for h in ('姓名', '称呼')):
            hidden_cols = {i for i, h in enumerate(cells) if i > 0 and any(k in h for k in _HIDDEN_COL_KWS)}
            continue
        visible_cells = [c for i, c in enumerate(cells) if i not in hidden_cols]
        if max_ch is not None:
            visible_cells = [_strip_future_parens(c, max_ch) for c in visible_cells]
            joined = ' | '.join(visible_cells)
            nums = [int(m.group(1)) for m in _INLINE_CH_RE.finditer(joined)]
            if nums and any(n > max_ch for n in nums):
                if allow_exit_range is not None:
                    ex_s, ex_e = allow_exit_range
                    if all(n <= ex_e for n in nums) and any(ex_s <= n <= ex_e for n in nums):
                        rendered_row = f'| {visible_cells[0]} | （档案角色，本轮去向已隐） |'
                        rows.append((visible_cells[0], rendered_row))
                continue
        rendered_row = '| ' + ' | '.join(visible_cells) + ' |'
        rows.append((visible_cells[0], rendered_row))
    matched, missing = [], []
    for name in wanted:
        clean_name = re.split(r'[（(\[【\s：:—]', name, maxsplit=1)[0].strip() or name
        hit = next(
            (line for first, line in rows
             if name in re.split(r'[、，,／/（()）\s]+', first) or clean_name in re.split(r'[、，,／/（()）\s]+', first)),
            None,
        )
        if hit:
            if hit not in matched:
                matched.append(hit)
        else:
            missing.append(name)
    return matched, missing


def _render_l2(
    anchor_nums: list[int], full_nums: list[int], prior_cache: dict[int, tuple[str, int]],
    chapters: dict[int, Path], ch_dir: str, *, no_prose: bool,
) -> str:
    if no_prose:
        if not full_nums and not anchor_nums:
            return ''
        return '（已启用 --no-prose，请直接读取以下前文文件）\n' + '\n'.join(
            f'- {ch_dir}/{chapters[n].name}' for n in full_nums
        )
    parts: list[str] = []
    for n in anchor_nums:
        raw, _ = prior_cache[n]
        _, body_only, _ = split_title(raw, expected_n=n)
        paras = prose_paragraphs(body_only or raw)
        head = paras[0] if paras else cid(n)
        tail = paras[-1] if len(paras) > 1 else ''
        parts.append(f'### {cid(n)}（首尾锚点）\n{head}\n...\n{tail}')
    for n in full_nums:
        parts.append(prior_cache[n][0])
    return '\n\n---\n\n'.join(parts)


def _writing_focus(
    start_ch: int, end_ch: int, act_end: int, is_opening: bool, mode: str, rhythm: str,
) -> list[str]:
    if mode == 'review':
        return [
            '- 诊断：整幕通读，先找最早落空的期待、断气处与接缝毛病，交付首要问题、原句证据、必须留住的好戏与正文涌现亮点。',
            '- 实读优先：机检只守硬底线，绝不为迎合指标修平人物野气与好戏。',
        ]
    valve = _RHYTHM_GUIDANCE.get(rhythm, _RHYTHM_GUIDANCE['steady'])
    if end_ch > start_ch:
        span_kind = '整幕连写' if end_ch >= act_end else '半幕连写'
        cnt = end_ch - start_ch + 1
        focus = (
            f'本轮为{span_kind}（{cid(start_ch)}–{cid(end_ch)}，共 {cnt} 章）：'
            '通读 L4 全轮连续章纲，把本轮当成一口气演完的完整大戏，顺次落盘各章正文；'
            '前文铺垫、笑点、气口与情绪张力自然跨章贯通，严禁每章结束机械“总结收口”或下章重新起炉灶。'
        )
        if is_opening:
            focus += '（涵盖黄金开篇，前三章定稿后可顺手摘 2–3 段原生样段稳声线，但不要打断整幕写作呼吸。）'
        return [
            f'- 主笔：{focus}',
            f'- 节奏与格局：{valve}',
            '- 野性与涌现：大纲是指南针不是手铐。守住本幕底线因果与 L0 声线，放手写出人物偏执、活人锐度与失控火花；若正文意外写活了比原章纲更精彩的配角或关系，顺着活气写透并在幕末交由构盘吸收。',
        ]
    target = start_ch
    if target == 1:
        focus = '读正文实战 §一「黄金开篇」首章要求：按 L0 风味契约亮出核心体验与主角锐度，把首章承诺演成可见结果。'
    elif target == 2:
        focus = '读正文实战 §一「黄金开篇」次章要求：承接首章因果与期待，推进第二层玩法或拉开情绪振幅。'
    elif target == 3:
        if rhythm == 'fast':
            focus = '读正文实战 §一「黄金开篇」第三章要求：交出首张标志性底牌、大格局爆发或高记忆点，绝不写成平淡过渡章。'
        else:
            focus = '读正文实战 §一「黄金开篇」第三章要求：兑现本书核心卖点质变、时间跨度、奇观悬念或证据反杀，克制收束余味。'
    elif is_opening:
        focus = '读正文实战 §一「前两万字」：接续上章因果与期待，核本章递增落点与中期大牵引。'
    else:
        focus = '读正文实战 §二–§四（单章精修/试读/补写模式）：接续上章因果与情绪落点，把篇幅留给最贵的一场戏，守住 L0 风味与 L4 揭示上限。'
    return [
        f'- 主笔：{focus}',
        f'- 节奏与格局：{valve}',
        '- 语感与留白：以 L0 风味与原生样段为先，过场轻滑、戏眼重锤；账目留后台，正文只演冲突与结果；章尾留足余味，不写重复翻译式总结。',
    ]


def cmd_pack(book: Path, args) -> int:
    cfg = load_book_config(book)
    start_ch, end_ch = _resolve_pack_range(book, args)
    is_range = end_ch > start_ch
    target_label = f'{cid(start_ch)}-{cid(end_ch)}' if is_range else cid(start_ch)
    mode = getattr(args, 'mode', 'write')
    raw_win = getattr(args, 'window', None)
    prose_window = max(1, int(raw_win)) if raw_win is not None else (2 if is_range else 3)
    max_chars = getattr(args, 'max_chars', None)
    no_prose = bool(getattr(args, 'no_prose', False))
    ch_dir = str(cfg.get('chapters_dir') or '正文').strip()
    published = cfg.get('published_chapter', 0)
    published_ch = published if isinstance(published, int) and published > 0 else 0
    chapters, _ = scan_chapters(book, ch_dir)
    latest = max(chapters, default=0)
    historical = start_ch <= latest
    hist_cap = start_ch - 1

    before_han = 0
    prior_cache: dict[int, tuple[str, int]] = {}
    for n, p in sorted(chapters.items()):
        if n >= start_ch:
            continue
        raw = read_text(p).strip()
        _, body, _ = split_title(raw, expected_n=n)
        h = count_han(body)
        before_han += h
        prior_cache[n] = (raw, h)

    # L0: Flavor contract + book constants + visible native samples
    fc = load_flavor_contract(book)
    l0_parts: list[str] = []
    if fc.core_text:
        core = _strip_empty_bullets(_filter_historical_lines(_strip_comments(fc.core_text), hist_cap))
        if core:
            if fc.banned_terms:
                core += '\n- 破味禁词：' + '、'.join(fc.banned_terms[:20])
            l0_parts.append('# 风味契约\n' + core)
    bible_path = book / '设定' / '作品设定.md'
    bible_txt = read_text(bible_path) if bible_path.is_file() else ''
    samples_visible: list[str] = []
    if bible_txt:
        for kw in ('创作基因', '锁定边界', '世界刻度'):
            raw_sec = _strip_comments(extract_h2(bible_txt, kw))
            if raw_sec:
                sec = _strip_empty_bullets(_filter_section_body(raw_sec, hist_cap))
                if sec.partition('\n')[2].strip():
                    l0_parts.append(sec)
        sample_h2 = extract_h2(bible_txt, '原生样段')
        for title, body in split_sections(sample_h2, level=3):
            if not _SAMPLE_SLICE_RE.match(title):
                continue
            clean_b = _strip_comments(body)
            if not clean_b:
                continue
            m_src = _SOURCE_CH_RE.search(title)
            if (historical and not m_src) or (m_src and int(m_src.group(1)) > hist_cap):
                continue
            samples_visible.append(f'### {title}\n{clean_b}')
    samples_total = len(samples_visible)
    if samples_total > 5:
        samples_visible = samples_visible[:2] + samples_visible[-3:]
    if samples_visible:
        l0_parts.append('## 原生样段\n' + '\n\n'.join(samples_visible))
    elif fc.cold_start_text:
        cs = _filter_section_body(fc.cold_start_text, hist_cap)
        if cs.partition('\n')[2].strip():
            l0_parts.append(cs)
    l0_content = '\n\n'.join(p for p in l0_parts if p)

    # L1: Visible act outline + active foreshadowing + recent 2 act summaries (< start_ch)
    act_block, act_start, act_end, ch_blocks, outline_rel = _find_outline_range(book, start_ch, end_ch)
    act_raw = _strip_comments(act_block)
    stripped_contract = False
    if act_raw:
        should_strip = (end_ch < act_end) if is_range else ((act_end - start_ch) >= 2)
        if should_strip:
            act_raw, stripped_contract = _strip_labeled_blocks(act_raw, _ACT_CONTRACT_LINE_RE)
    act_visible = _strip_empty_bullets(_filter_section_body(act_raw, end_ch if is_range else hist_cap)) if act_raw else ''
    active_fs, summaries = _load_acts_file(book, start_ch, limit=2)
    fs_txt = ('### 未结伏笔与旧账\n' + active_fs) if active_fs else ''
    summary_txt = ''
    if summaries:
        summary_txt = '### 近幕总结\n' + '\n\n'.join(f'#### 截至 {cid(c)}\n{b}' for c, b in summaries)
    l1_content = '\n\n'.join(x for x in (act_visible, fs_txt, summary_txt) if x)

    # L4: Sequential chapter outlines for [start_ch..end_ch]
    l4_parts: list[str] = []
    for n, blk in ch_blocks:
        scrubbed = _scrub_l4_next_handoff(_strip_comments(blk), n)
        filtered = _filter_section_body(scrubbed, end_ch)
        cleaned = _strip_empty_bullets(filtered)
        if cleaned:
            l4_parts.append(cleaned)
    l4_content = '\n\n'.join(l4_parts)

    # L3: Deduplicated union of all characters & rules summoned across L4
    wanted_chars, wanted_rules = _parse_summons(l4_content)
    l3_parts: list[str] = []
    unresolved_rules: list[str] = []
    unresolved_chars: list[str] = []
    bloat_warnings: list[str] = []
    if wanted_rules:
        if bible_txt:
            rule_secs = [(t, b) for t, b in split_sections(bible_txt, level=3) if not _SAMPLE_SLICE_RE.match(t)]
            cards, unresolved_rules = _match_cards(rule_secs, wanted_rules)
            for card in cards:
                vis_r, _ = _strip_labeled_blocks(_strip_comments(card), _FUTURE_CAST_LINE_RE)
                c = _strip_empty_bullets(_filter_section_body(vis_r, hist_cap, sanitize_heading=True))
                if not c.partition('\n')[2].strip():
                    c = _strip_empty_bullets(_filter_section_body(vis_r, end_ch, sanitize_heading=True))
                if c.partition('\n')[2].strip():
                    if len(c) > 4000:
                        bloat_warnings.append(f"规则卡偏长（{len(c)}字）：{c.partition(chr(10))[0].lstrip('#').strip()}")
                    l3_parts.append(c)
                else:
                    unresolved_rules.append(c.partition('\n')[0].lstrip('#').strip())
        else:
            unresolved_rules = list(wanted_rules)
        if unresolved_rules:
            l3_parts.append('点名但无可见规则：' + '、'.join(dict.fromkeys(unresolved_rules)))
    cast_path = book / '设定' / '人物.md'
    if wanted_chars:
        if cast_path.is_file():
            cast_txt = read_text(cast_path)
            cards, rem = _match_cards(split_sections(cast_txt, level=3), wanted_chars)
            for card in cards:
                vis, _ = _strip_labeled_blocks(_strip_comments(card), _FUTURE_CAST_LINE_RE)
                vis_clean = _strip_empty_bullets(_filter_section_body(vis, hist_cap, sanitize_heading=True))
                if not vis_clean.partition('\n')[2].strip() and is_range:
                    vis_clean = _strip_empty_bullets(_filter_section_body(vis, end_ch, sanitize_heading=True))
                if vis_clean.partition('\n')[2].strip():
                    if len(vis_clean) > 4000:
                        bloat_warnings.append(f"人物卡偏长（{len(vis_clean)}字）：{vis_clean.partition(chr(10))[0].lstrip('#').strip()}")
                    l3_parts.append(vis_clean)
                else:
                    rem.append(vis_clean.partition('\n')[0].lstrip('#').strip())
            if rem:
                minor_rows, rem = _match_table_rows(
                    extract_h2(cast_txt, '小人物'), rem, max_ch=hist_cap
                )
                if minor_rows:
                    l3_parts.append('### 召回小人物\n' + '\n'.join(minor_rows))
            if rem:
                arch_rows, unresolved_chars = _match_table_rows(
                    extract_h2(cast_txt, '归档', '退场'), rem, max_ch=hist_cap, allow_exit_range=(start_ch, end_ch)
                )
                if arch_rows:
                    l3_parts.append('### 召回退场人物\n' + '\n'.join(arch_rows))
        else:
            unresolved_chars = list(wanted_chars)
        if unresolved_chars:
            l3_parts.append('点名但无可见资料：' + '、'.join(dict.fromkeys(unresolved_chars)))
    l3_content = '\n\n'.join(p for p in l3_parts if p)

    # Briefing
    opening = (
        start_ch <= 3
        or (start_ch <= 15 and (not prior_cache or min(prior_cache) == 1) and before_han < 20000)
    )
    task_key = 'review' if mode == 'review' else ('opening' if opening else 'write')
    routing = route(task_key)
    rhythm = str(cfg.get('rhythm') or 'steady').strip().lower()
    carrier = resolve_carrier_tier(str(cfg.get('carrier') or ''), rhythm_mode=rhythm, genre=str(cfg.get('genre') or ''))
    register = normalize_register(str(cfg.get('register') or ''), str(cfg.get('genre') or ''))
    ch_words = cfg.get('chapter_words')
    word_part = f'｜目标字数：{ch_words}' if ch_words else ''
    span_tag = f'（{"整幕" if end_ch >= act_end else "半幕"}共 {end_ch - start_ch + 1} 章）' if is_range else '（单章）'
    briefing_lines = [
        '<!-- ENGINE_BRIEFING -->',
        f'- 目标：{target_label}{span_tag}｜模式：{mode}｜节奏：{rhythm}｜载体：{carrier}｜语域：{register}{word_part}',
        f"- 角色：{routing['role']}｜必读：{', '.join(routing['required_docs'])}｜禁读：{', '.join(routing['forbidden_docs']) or '无'}",
    ]
    if published_ch and start_ch <= published_ch:
        briefing_lines.append(f'- 已发范围：起始 {cid(start_ch)} ≤ 已发章 {cid(published_ch)}，保持章号与既有内容完整。')
    if historical:
        briefing_lines.append(f'- 历史视角：上下文已按截至 {cid(hist_cap)} 过滤，另核无日期暗示。')
    if not l4_content:
        briefing_lines.append(f'- 提示：未找到 {target_label} 轻纲，可先补章纲或明示临时假设试写。')
    elif is_range and len(ch_blocks) < (end_ch - start_ch + 1):
        missing_chs = [cid(n) for n in range(start_ch, end_ch + 1) if n not in {x[0] for x in ch_blocks}]
        briefing_lines.append(f'- 提示：本轮缺少章纲：{"、".join(missing_chs)}，动笔前先补齐。')
    if start_ch > 3 and not samples_visible and mode == 'write':
        briefing_lines.append('- 声线提示：三章已过，可从定稿正文挑 2–3 段原生样段写入 设定/作品设定.md 稳住声线。')
    if (book / '设定' / '状态账.md').is_file():
        briefing_lines.append('- 后台账本：检测到 设定/状态账.md，核对精确硬账可按需查阅，正文只演冲突与结果。')
    briefing_lines.extend(_writing_focus(start_ch, end_ch, act_end, opening, mode, rhythm))
    briefing = '\n'.join(briefing_lines) + '\n'

    # L2 with optional --max-chars graceful degradation (keep at least 1 latest chapter full)
    if is_range:
        min_ch = max(1, start_ch - prose_window)
    else:
        min_ch = max(1, act_start - 1) if start_ch == act_start and act_start > 1 else act_start
    prior_nums = [n for n in sorted(prior_cache) if min_ch <= n < start_ch]
    full_nums = prior_nums[-prose_window:]
    anchor_nums = prior_nums[:-prose_window]
    degraded = False

    def assemble(anc: list[int], ful: list[int]) -> tuple[list[tuple[str, str]], str]:
        l2 = _render_l2(anc, ful, prior_cache, chapters, ch_dir, no_prose=no_prose)
        ly = [
            ('L0_BOOK_CONSTANTS', l0_content),
            ('L1_ACT_STATE', l1_content),
            ('L2_ACT_PROSE', l2),
            ('L3_SUMMONED', l3_content),
            ('L4_TARGET_OUTLINE', l4_content),
        ]
        txt = '\n\n'.join(f'===== {lid} =====\n{c}' for lid, c in ly if c) + '\n\n' + briefing
        return ly, txt

    layers, rendered = assemble(anchor_nums, full_nums)
    if max_chars and not no_prose:
        while len(rendered) > max_chars and len(full_nums) > 1:
            anchor_nums.append(full_nums.pop(0))
            degraded = True
            layers, rendered = assemble(anchor_nums, full_nums)

    est_tokens = max(1, int(len(rendered) * 0.72))
    written_out = None
    out_arg = getattr(args, 'out', None)
    if out_arg:
        dest = in_book(book, out_arg)
        rel_out = dest.relative_to(book.resolve()).as_posix()
        if not rel_out.startswith('草稿/'):
            raise WorkbenchError('装包文件只能写到 草稿/ 目录下', code='invalid_out_path', exit_code=2)
        assert_no_symlink(book, rel_out)
        atomic_write(dest, rendered)
        written_out = rel_out

    layer_chars = {lid: len(c) for lid, c in layers}
    total_layer_chars = sum(layer_chars.values()) or 1
    layer_ratios = {lid: round(100.0 * cnt / total_layer_chars, 1) for lid, cnt in layer_chars.items()}
    if layer_chars.get('L3_SUMMONED', 0) > layer_chars.get('L2_ACT_PROSE', 0) > 0:
        bloat_warnings.append(
            f"L3 召回设定（{layer_chars['L3_SUMMONED']}字/{layer_ratios['L3_SUMMONED']}%）"
            f"已反超 L2 正文滑窗（{layer_chars['L2_ACT_PROSE']}字/{layer_ratios['L2_ACT_PROSE']}%），建议执行阶段检查点或卷末主卡瘦身"
        )

    meta: dict[str, Any] = {
        'title': cfg.get('title') or None,
        'target': target_label,
        'target_start': cid(start_ch),
        'target_end': cid(end_ch),
        'chapter_count': end_ch - start_ch + 1,
        'is_act_pack': is_range,
        'mode': mode,
        'rhythm': rhythm,
        'historical': historical,
        'before_target_han': before_han,
        'included_chapters': [cid(n) for n in full_nums],
        'anchored_chapters': [cid(n) for n in anchor_nums],
        'degraded': degraded,
        'act_contract_stripped': stripped_contract,
        'samples_total': samples_total,
        'samples_included': len(samples_visible),
        'unresolved_chars': list(dict.fromkeys(unresolved_chars)),
        'unresolved_rules': list(dict.fromkeys(unresolved_rules)),
        'outline_file': outline_rel or None,
        'layer_chars': layer_chars,
        'layer_ratios': layer_ratios,
        'bloat_warnings': bloat_warnings,
        'est_tokens': est_tokens,
        'out': written_out,
        'routing': routing,
        'briefing': briefing,
    }
    if getattr(args, 'json', False):
        payload: dict[str, Any] = {'ok': True, 'version': VERSION, 'schema_version': SCHEMA_VERSION, 'meta': meta}
        if not written_out:
            payload['layers'] = [{'id': lid, 'content': c} for lid, c in layers]
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    elif written_out:
        print(f'已生成 {target_label} 上下文包：{written_out}（约 {est_tokens:,} tokens）')
    else:
        print(rendered)
    return 0
