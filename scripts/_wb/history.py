"""Prepare an as-of view for rewrites. Never modify the source documents."""
from __future__ import annotations

import re
from dataclasses import replace

from .common import cid, extract_h2_section, normalize_digits, parse_cn_int, split_markdown_sections
from .flavor import FlavorContract
from .outline import strip_future_cast_lines

_NUMBER = r'[0-9零〇一二两三四五六七八九十百千万]+'
_CHAPTER = re.compile(
    rf'[CcＣｃ]\s*([0-9]+)(?:\s*[-~～—–至到]\s*[CcＣｃ]?\s*([0-9]+))?'
    rf'|第\s*({_NUMBER})(?:\s*[-~～—–至到]\s*第?\s*({_NUMBER}))?\s*章'
)


def _refs(text: str) -> list[int]:
    return [parse_cn_int(part) or 0 for m in _CHAPTER.finditer(normalize_digits(text))
            for part in m.groups() if part]


def _visible(text: str, target: int, *, dated: bool = False) -> bool:
    refs = _refs(text)
    return (not dated or bool(refs)) and all(0 < n < target for n in refs)


def _lines(text: str, target: int, *, dated: bool = False) -> str:
    """Skip a hidden field together with any continuation nested under it."""
    kept = []
    hidden_indent = None
    for line in text.splitlines():
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip())
        if hidden_indent is not None and indent > hidden_indent:
            continue
        hidden_indent = None
        if not _visible(line, target, dated=dated):
            hidden_indent = indent
            continue
        kept.append(line)
    return '\n'.join(kept)


def visible_flavor(contract: FlavorContract, target: int) -> FlavorContract:
    """Keep the style instructions. A retired cold-start example is not an as-of sample."""
    core = [_lines(body, target) for title, body in split_markdown_sections(contract.core_text, 2)
            if _visible(title, target)]
    return replace(contract, core_text='\n\n'.join(core), anchors_text='')


def samples(section: str, target: int) -> str:
    # A free-standing paragraph has no attributable source. Do not borrow a date
    # from a different sample or from a chapter number mentioned in its prose.
    safe = [body for title, body in split_markdown_sections(section)
            if _visible(title, target, dated=True) and _visible(body, target)]
    return '## 原生样段\n' + '\n\n'.join(safe) if safe else ''


def constants(text: str, target: int) -> str:
    return _lines(strip_future_cast_lines(text), target)


def act(text: str, target: int) -> str:
    """Preserve the act heading and initial situation, omit plans and later outcomes."""
    heading, _, body = text.partition('\n')
    initial = [line for line in body.splitlines()
               if re.match(r'^[-*•]\s*(?:\*\*)?(?:开始(?:时的)?处境|幕初处境|起始处境)', line)
               and _visible(line, target)]
    return '\n'.join([heading, *initial]) if initial else ''


def cards(blocks: list[str], target: int, requested: list[str]) -> list[str]:
    """Expose only requested names and dated evidence, never a present-day title."""
    result = []
    for block in blocks:
        heading, _, body = strip_future_cast_lines(block).partition('\n')
        name = max((token for token in requested if token in heading), key=len, default='')
        if name and _visible(heading, target):
            # A first appearance in a title does not date the character's current state.
            evidence = _lines(body, target, dated='截至' not in heading or not _refs(heading))
            if evidence:
                result.append(f'### {name}\n{evidence}')
    return result


def _rows(section: str, width: int) -> list[list[str]]:
    rows = [line.strip() for line in section.splitlines() if line.strip().startswith('|')]
    result = []
    for row in rows[2:]:
        cells = [c.strip() for c in row.removeprefix('|').removesuffix('|').split('|')]
        if len(cells) == width:
            result.append(cells)
    return result


def _table(header: str, rows: list[list[str]]) -> str:
    if not rows:
        return ''
    return '\n'.join([header, '|' + '---|' * len(rows[0]),
                      *['| ' + ' | '.join(row) + ' |' for row in rows]])


def cast_table(section: str, target: int, *, archived: bool = False) -> str:
    if archived:
        rows = [[name, leave, _lines(tie, target, dated=True)]
                for name, leave, tie in _rows(section, 3)
                if _visible(name, target) and _visible(leave, target, dated=True)]
        return _table('| 姓名与称呼 | 退场章号与去向 | 留存关系或伏笔 |', rows)
    rows = [[name, *[_lines(cell, target, dated=True) for cell in fields]]
            for name, *fields in _rows(section, 4) if _visible(name, target)]
    return _table('| 姓名与称呼 | 身份与营生 | 在乎什么 | 说话与动作特征 |', rows)


def _ledger(section: str, target: int) -> str:
    rows = []
    for fact, source, effect, change in _rows(section, 4):
        if _visible(source, target, dated=True) and _visible(fact, target):
            rows.append([fact, source, _lines(effect, target, dated=True), _lines(change, target, dated=True)])
    return _table('| 事实 | 来源章号 | 持续影响 | 后续变动 |', rows)


def _clues(section: str, target: int) -> str:
    rows = []
    for key, clue, planted, known, due, actual in _rows(section, 6):
        if not _visible(planted, target, dated=True) or not _visible(key + ' ' + clue, target):
            continue
        # Keep the numeric window for overdue checks without its planning notes.
        window = '-'.join(cid(n) for n in _refs(due) if n > 0)
        if not _visible(actual, target, dated=True):
            actual = '未收·历史回写已遮蔽'
        rows.append([key, clue, planted, _lines(known, target, dated=True), window, actual])
    return _table('| ID | 铺垫 | 埋设章 | 谁知道 | 预计回收 | 实际回收 |', rows)


def state(text: str, target: int) -> str:
    """Filter before matching, window checks and recent-row limits so none bypass the cutoff."""
    hot = extract_h2_section(text, '热态', '本幕起跑')
    dates = [ln for ln in hot.splitlines() if '截至' in ln]
    hot_dated = bool(dates) and all(_visible(ln, target, dated=True) for ln in dates)
    hot_body = _lines(hot.partition('\n')[2], target, dated=not hot_dated)
    log = _ledger(extract_h2_section(text, '不可逆总账', '不可逆后果', '里程碑'), target)
    clues = _clues(extract_h2_section(text, '伏笔'), target)
    snapshots = [constants(body, target) for title, body in split_markdown_sections(extract_h2_section(text, '阶段快照'))
                 if _visible(title, target, dated=True)]
    return '\n'.join(['## 本幕热态', hot_body, '## 不可逆总账', log, '## 伏笔台账', clues,
                      '## 阶段快照', *snapshots])
