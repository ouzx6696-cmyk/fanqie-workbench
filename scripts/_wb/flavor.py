"""Single source of truth (SSOT) for per-book Flavor Contract (设定/风味契约.md): parsing, L0 handoff, and clash scan."""
from __future__ import annotations

import dataclasses
import re
from pathlib import Path
from typing import Any

from .common import extract_h2_section, read, split_markdown_sections

FLAVOR_REL_PATH = '设定/风味契约.md'

_PLACEHOLDER_ONLY_RE = re.compile(r'^(?:[-*•]\s*)?[^：:\n]{1,100}[：:]\s*$')
_PARENS_NOTE_RE = re.compile(r'（[^）]*）|\([^)]*\)')
_BANNED_SPLIT_RE = re.compile(r'[、,，;；/／|\s]+')
_ANTI_PATTERN_RE = re.compile(
    r'(?:多用|大量使用|高频使用|尽量用|堆砌)[^。\n]{0,10}(?:四字格|四字成语|四字辞藻|半文言|华丽辞藻|宏大形容词)'
)
_NEG_PREFIX_RE = re.compile(r'(?:禁|严禁|勿|切忌|绝不|不要|不可|忌|避免)[^。\n]{0,12}$')
_EMPTY_TOKENS = frozenset({'无', '暂无', '空', '略', '-', '—', '–', 'N/A', 'None', '待填', '待补'})
_ANCHOR_H2_KEYS = ('冷启动质感锚点', '质感锚点', '冷启动锚点')
_WATCH_KEYWORDS = ('复核', '审词', '观察', '软提示', '慎用')


@dataclasses.dataclass(frozen=True)
class FlavorContract:
    exists: bool
    path: str
    raw_text: str
    core_text: str
    anchors_text: str
    banned_terms: tuple[str, ...]
    exempt_terms: tuple[str, ...]
    watch_terms: tuple[str, ...] = ()


def _parse_term_list(raw_val: str) -> list[str]:
    cleaned = re.sub(r'`([^`\n]+)`', r' \1 ', raw_val)
    cleaned = _PARENS_NOTE_RE.sub(' ', cleaned)
    terms: list[str] = []
    seen: set[str] = set()
    for tok in _BANNED_SPLIT_RE.split(cleaned):
        t = tok.strip(' \t*[]【】"\'“”‘’。.')
        if not t or t in _EMPTY_TOKENS or len(t) > 24:
            continue
        if t not in seen:
            seen.add(t)
            terms.append(t)
    return terms


def _strip_empty_flavor_lines(text: str) -> str:
    if not text:
        return ''
    lines = text.split('\n')
    kept: list[str] = []
    for idx, ln in enumerate(lines):
        s = ln.strip()
        if s.startswith('<!--'):
            continue
        if s.startswith(('-', '*', '•')) and _PLACEHOLDER_ONLY_RE.match(s):
            nxt = next((x for x in lines[idx + 1:] if x.strip()), '')
            indent = len(ln) - len(ln.lstrip(' \t'))
            if not (nxt and len(nxt) - len(nxt.lstrip(' \t')) > indent):
                continue
        kept.append(ln)
    if not any(x.strip() and not x.lstrip().startswith('#') for x in kept):
        return ''
    return re.sub(r'\n{3,}', '\n\n', '\n'.join(kept)).strip()


def _parse_ban_section(section_text: str) -> tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]:
    if not section_text:
        return (), (), ()
    banned: list[str] = []
    watch: list[str] = []
    exempt: list[str] = []
    mode = 'ban'
    for raw_ln in section_text.split('\n')[1:]:
        s = raw_ln.strip()
        if not s or s.startswith('<!--'):
            continue
        if s.startswith('#'):
            if '豁免' in s:
                mode = 'exempt'
            elif any(k in s for k in _WATCH_KEYWORDS):
                mode = 'watch'
            else:
                mode = 'ban'
            continue
        item = s.lstrip('-*• ').strip()
        if not item:
            continue
        if '：' in item or ':' in item:
            label, val = re.split(r'[：:]', item, maxsplit=1)
            label_s = label.strip().strip('*')
            if '豁免' in label_s:
                mode = 'exempt'
                exempt.extend(_parse_term_list(val))
            elif any(k in label_s for k in _WATCH_KEYWORDS):
                mode = 'watch'
                watch.extend(_parse_term_list(val))
            else:
                mode = 'ban'
                banned.extend(_parse_term_list(val))
        else:
            target = exempt if mode == 'exempt' else (watch if mode == 'watch' else banned)
            target.extend(_parse_term_list(item))
    exempt_set = set(exempt)
    dedup_banned = tuple(dict.fromkeys(t for t in banned if t not in exempt_set))
    banned_set = set(dedup_banned)
    dedup_watch = tuple(dict.fromkeys(t for t in watch if t not in exempt_set and t not in banned_set))
    dedup_exempt = tuple(dict.fromkeys(exempt))
    return dedup_banned, dedup_watch, dedup_exempt


def load_flavor_contract(book: Path) -> FlavorContract:
    """Load and parse 设定/风味契约.md if present; returns an empty contract for v6.x repos."""
    fpath = book / '设定' / '风味契约.md'
    if not fpath.is_file():
        return FlavorContract(
            exists=False, path=FLAVOR_REL_PATH, raw_text='',
            core_text='', anchors_text='', banned_terms=(), exempt_terms=(), watch_terms=(),
        )
    raw = read(fpath)
    h2_sections = split_markdown_sections(raw, level=2)
    core_parts: list[str] = []
    anchors_parts: list[str] = []
    for title, body in h2_sections:
        cleaned = _strip_empty_flavor_lines(body)
        if not cleaned:
            continue
        if any(k in title for k in _ANCHOR_H2_KEYS):
            anchors_parts.append(cleaned)
        else:
            core_parts.append(cleaned)

    ban_sec = extract_h2_section(raw, '破味词', '禁区', '黑名单')
    banned, watch, exempt = _parse_ban_section(ban_sec)
    return FlavorContract(
        exists=True,
        path=FLAVOR_REL_PATH,
        raw_text=raw,
        core_text='\n\n'.join(core_parts).strip(),
        anchors_text='\n\n'.join(anchors_parts).strip(),
        banned_terms=banned,
        exempt_terms=exempt,
        watch_terms=watch,
    )


def render_flavor_for_pack(contract: FlavorContract, *, cold_start: bool) -> str:
    """Compile flavor contract for L0; auto-retire cold-start anchors once L0 native samples lock."""
    if not contract.exists:
        return ''
    parts: list[str] = []
    if contract.core_text:
        parts.append(contract.core_text)
    if cold_start and contract.anchors_text:
        parts.append(contract.anchors_text)
    if not parts:
        return ''
    body = '\n\n'.join(parts)
    handoff_note = (
        '（冷启动期：保留质感锚点；黄金三章锁入原生样段后自动交棒折叠）'
        if (cold_start and contract.anchors_text)
        else '（已锁原生样段：冷启动锚点已自动交棒折叠）'
        if (not cold_start and contract.anchors_text)
        else ''
    )
    header = f'## 本书风味契约{handoff_note}'
    # Demote inner ## to ### so pack --delta folds the whole contract cleanly as one H2 block
    demoted = re.sub(r'^## ', '### ', body, flags=re.M)
    return f'{header}\n{demoted}'


def lint_flavor_contract(contract: FlavorContract) -> list[str]:
    """Check flavor contract for empty placeholders or known AI-cliche anti-pattern prompts."""
    notes: list[str] = []
    if not contract.exists:
        return notes
    if not contract.core_text:
        notes.append('设定/风味契约.md 尚为空骨架，建议在构盘态填实叙述目光、本世界活人温度与破味词禁区')
        return notes
    if not contract.banned_terms and not contract.watch_terms:
        notes.append('设定/风味契约.md 未填写「破味词禁区」，check/adopt 将跳过本书专属破味词扫描')
    for m_anti in _ANTI_PATTERN_RE.finditer(contract.core_text):
        line_start = contract.core_text.rfind('\n', 0, m_anti.start()) + 1
        prefix = contract.core_text[line_start:m_anti.start()]
        if not _NEG_PREFIX_RE.search(prefix):
            notes.append(f'风味契约含易诱发八股腔的正向修辞指令（「{m_anti.group(0)}」），建议改为具体实物与认知目光锚点')
            break
    return notes


def inspect_flavor_clashes(
    text: str,
    banned_terms: tuple[str, ...] | list[str],
    *,
    watch_terms: tuple[str, ...] | list[str] = (),
    exempt_terms: tuple[str, ...] | list[str] = (),
    start_line: int = 1,
) -> list[dict[str, Any]]:
    """Scan prose lines for hard flavor-breaking terms and advisory watch terms, respecting exempt substrings."""
    cleaned_terms = [t for t in dict.fromkeys(banned_terms) if t]
    banned_set = set(cleaned_terms)
    cleaned_watch = [t for t in dict.fromkeys(watch_terms) if t and t not in banned_set]
    if (not cleaned_terms and not cleaned_watch) or not text:
        return []
    # Longer terms first so specific multi-char bans match cleanly
    ordered = sorted(cleaned_terms, key=len, reverse=True)
    pat = re.compile('|'.join(re.escape(t) for t in ordered)) if ordered else None
    w_ordered = sorted(cleaned_watch, key=len, reverse=True)
    w_pat = re.compile('|'.join(re.escape(t) for t in w_ordered)) if w_ordered else None
    ex_ordered = sorted([e for e in dict.fromkeys(exempt_terms) if e], key=len, reverse=True)
    ex_pat = re.compile('|'.join(re.escape(e) for e in ex_ordered)) if ex_ordered else None

    hits: list[dict[str, Any]] = []
    for line_no, line in enumerate(text.split('\n'), start_line):
        if not line.strip():
            continue
        exempt_spans = [(em.start(), em.end()) for em in ex_pat.finditer(line)] if ex_pat else []
        line_hits: list[tuple[int, int, dict[str, Any]]] = []
        hard_spans: list[tuple[int, int]] = []
        if pat:
            for m in pat.finditer(line):
                if any(s <= m.start() and m.end() <= e for s, e in exempt_spans):
                    continue
                tok = m.group(0)
                hard_spans.append((m.start(), m.end()))
                line_hits.append((
                    m.start(),
                    0,
                    {
                        'line': line_no,
                        'code': 'flavor_clash',
                        'severity': 'hard',
                        'match': tok,
                        'message': f'第{line_no}行命中本书破味词「{tok}」',
                    },
                ))
        if w_pat:
            for m in w_pat.finditer(line):
                if any(s <= m.start() and m.end() <= e for s, e in exempt_spans):
                    continue
                if any(not (m.end() <= hs or m.start() >= he) for hs, he in hard_spans):
                    continue
                tok = m.group(0)
                line_hits.append((
                    m.start(),
                    1,
                    {
                        'line': line_no,
                        'code': 'flavor_clash',
                        'severity': 'watch',
                        'match': tok,
                        'message': f'第{line_no}行命中语境复核词「{tok}」（审词不禁用，请核对语境）',
                    },
                ))
        line_hits.sort(key=lambda x: (x[0], x[1]))
        hits.extend(item for _, _, item in line_hits)
    return hits
