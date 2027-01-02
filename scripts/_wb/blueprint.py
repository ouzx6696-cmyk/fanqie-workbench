"""Read-only structural checks for volume/act/chapter coverage, prerequisites, and thread paths."""
from __future__ import annotations

import json
from pathlib import Path
import re

from .common import (
    ACT_RE, SCHEMA_VERSION, VERSION, VOLUME_RE, WorkbenchError, assert_no_symlink, cid, extract_h2,
    in_book, is_placeholder, iter_outline_files, read_text, split_sections,
)

_CHAPTER_RE = re.compile(r'###\s+C0*(\d{1,5})(?:(?![0-9A-Za-z]).*)?', re.I)
_PREREQ_START_RE = re.compile(r'^[-*]\s*前置章')
_PREREQ_FULL_RE = re.compile(r'^[-*]\s*前置章(?:\s*[（(][^）)]*[）)])?\s*[：:]\s*(.*)$')
_INLINE_CH_NUM_RE = re.compile(r'(?<![A-Za-z0-9])C0*(\d{1,5})(?![A-Za-z0-9]|炸药|收容物|号机)', re.I)
_RESOLVED_TAG_RE = re.compile(r'[（(\[【]\s*已收[：:]\s*C0*\d{1,5}\s*[）)\]】]', re.I)
_RANGE_CH_RE = re.compile(r'C0*\d{1,5}\s*[-–~～]\s*C0*\d{1,5}', re.I)
_SAMPLE_SLICE_RE = re.compile(r'^切片\s*\d+')
_FIELDS = ('核心主戏',)


def _static_lint(book: Path, summon_chars: set[str], summon_rules: set[str]) -> list[str]:
    """Read-only static hygiene warnings for setting/cast/summary files (non-blocking)."""
    warnings: list[str] = []
    known_rules: set[str] = set()
    known_chars: set[str] = set()

    def _scan_multi_ch(rel: str, text: str) -> None:
        clean = re.sub(r'<!--.*?-->', lambda m: '\n' * m.group(0).count('\n'), text, flags=re.S)
        for i, ln in enumerate(clean.splitlines(), 1):
            s = ln.strip()
            if not s or s.startswith('#') or s.startswith('|'):
                continue
            scrubbed = _RANGE_CH_RE.sub('', _RESOLVED_TAG_RE.sub('', s))
            nums = {int(m.group(1)) for m in _INLINE_CH_NUM_RE.finditer(scrubbed)}
            if len(nums) >= 2:
                warnings.append(f'{rel}:L{i} 同行含多个章号（建议拆行单标，避免 pack 历史过滤误删早章事实）')

    bible_p = book / '设定' / '作品设定.md'
    if bible_p.is_file():
        bible_txt = read_text(bible_p)
        _scan_multi_ch('设定/作品设定.md', bible_txt)
        in_sample = False
        for i, ln in enumerate(bible_txt.splitlines(), 1):
            s = ln.strip()
            if s.startswith('## '):
                in_sample = '原生样段' in s
                continue
            if s.startswith('### '):
                t = s[4:].strip()
                if in_sample:
                    if not _SAMPLE_SLICE_RE.match(t):
                        warnings.append(f'设定/作品设定.md:L{i} 「## 原生样段」下方混入非样段条目「{t}」（原生样段须置底）')
                else:
                    if '、' in t or ',' in t or '，' in t:
                        warnings.append(f'设定/作品设定.md:L{i} 规则卡标题含分隔符「{t}」（会破坏召唤清单精确召回）')
                    known_rules.add(t)
                    base = re.split(r'[（(\[【\s：:—]', t, maxsplit=1)[0].strip()
                    if base:
                        known_rules.add(base)

    cast_p = book / '设定' / '人物.md'
    if cast_p.is_file():
        cast_txt = read_text(cast_p)
        _scan_multi_ch('设定/人物.md', cast_txt)
        for t, _ in split_sections(cast_txt, level=3):
            if '、' in t or ',' in t or '，' in t:
                warnings.append(f'设定/人物.md 人物卡标题含分隔符「{t}」（会破坏召唤清单精确召回）')
            known_chars.add(t)
            base = re.split(r'[（(\[【\s：:—]', t, maxsplit=1)[0].strip()
            if base:
                known_chars.add(base)
        for sec_kw in ('小人物', '归档'):
            sec = extract_h2(cast_txt, sec_kw)
            for ln in sec.splitlines():
                s = ln.strip()
                if not s.startswith('|') or re.match(r'^\|[\s\-:|]+\|$', s):
                    continue
                cells = [c.strip() for c in s.strip('|').split('|')]
                if not cells or any(h in cells[0] for h in ('姓名', '称呼')):
                    continue
                for tok in re.split(r'[、，,／/（()）\s]+', cells[0]):
                    if tok:
                        known_chars.add(tok)
                if sec_kw == '小人物':
                    for c_idx, cell in enumerate(cells[:4], 1):
                        no_paren = re.sub(r'[（(][^）)]*[）)]', '', cell)
                        if _INLINE_CH_NUM_RE.search(no_paren):
                            warnings.append(f'设定/人物.md 小人物表「{cells[0]}」第{c_idx}列括号外含裸章号（可能触发 pack 整行过滤）')

    acts_p = book / '大纲' / '幕次总结.md'
    if acts_p.is_file():
        _scan_multi_ch('大纲/幕次总结.md', read_text(acts_p))

    if known_chars and summon_chars:
        miss_c = sorted(n for n in summon_chars if n not in known_chars)
        if miss_c:
            warnings.append('章纲出场人物未匹配设定库主名：' + '、'.join(miss_c[:8]) + (f' 等{len(miss_c)}项' if len(miss_c) > 8 else ''))
    if known_rules and summon_rules:
        miss_r = sorted(n for n in summon_rules if n not in known_rules)
        if miss_r:
            warnings.append('章纲动用规则未匹配设定库主名：' + '、'.join(miss_r[:8]) + (f' 等{len(miss_r)}项' if len(miss_r) > 8 else ''))
    return warnings[:30]


def walk(edges: dict[int, set[int]], root: int) -> set[int]:
    reached = {root}
    pending = [root]
    while pending:
        node = pending.pop()
        for other in edges.get(node, ()):
            if other not in reached:
                reached.add(other)
                pending.append(other)
    return reached - {root}


def check_threads(
    book: Path, chapters: dict[int, str], parents: dict[int, set[int]], errors: list[str], *,
    partial: bool = False, end: int | None = None,
) -> dict:
    """Validate explicit thread rows in the optional private planning sheet."""
    relative = '草稿/构盘/线索.md'
    assert_no_symlink(book, relative)
    source = in_book(book, relative)
    if not source.is_file():
        raise WorkbenchError(f'未找到 {relative}', code='missing_threads', exit_code=2)
    clean_source = re.sub(r'<!--.*?-->', lambda m: '\n' * m.group(0).count('\n'), read_text(source), flags=re.S)
    rows = [
        (i, text.strip())
        for i, text in enumerate(clean_source.splitlines(), 1)
        if text.strip() and not text.lstrip().startswith('#')
    ]
    header = ['线名', '路径', '结项', '结果或留白理由']
    names: set[str] = set()
    nodes: dict[int, set[str]] = {}
    resolved: list[str] = []
    open_ends: list[str] = []
    pending_beyond_end: list[str] = []
    for index, (line, text) in enumerate(rows):
        where = f'线索表第{line}行'
        cells = [item.strip() for item in text[1:-1].split('|')]
        if not text.startswith('|') or not text.endswith('|') or len(cells) != 4 or not all(cells):
            errors.append(f'{where} 须有四个非空单元')
            continue
        if index == 0:
            if cells != header:
                errors.append(f'{where} 表头应为 {"、".join(header)}')
            continue
        if index == 1:
            if not all(re.fullmatch(r':?-{3,}:?', c) for c in cells):
                errors.append(f'{where} 表头缺分隔线')
            continue
        name, path, state, reason = cells
        if name in names:
            errors.append(f'{where} 重复线名 {name}')
            continue
        names.add(name)
        row_ok = True
        if state not in ('兑现', '留白') or is_placeholder(reason):
            errors.append(f'{where} {name} 尚未结清或缺少有效理由')
            row_ok = False
        ids = [c.strip() for c in path.split('>')]
        if len(ids) < 2 or not all(re.fullmatch(r'C[0-9]{1,5}', c, re.I) for c in ids):
            errors.append(f'{where} {name} 路径至少须写两章，用 > 分隔')
            continue
        chain = [int(c[1:]) for c in ids]
        extends_future = bool(partial and end is not None and any(n > end for n in chain))
        for a, b in zip(chain, chain[1:]):
            if a >= b:
                errors.append(f'{where} {name} 路径未严格递增 {cid(a)} → {cid(b)}')
                row_ok = False
        check_chain = [n for n in chain if not (partial and end is not None and n > end)]
        for n in check_chain:
            if n not in chapters:
                hint = '（滚动核对未完长线可加 --partial）' if (not partial and end is not None and n > end) else ''
                errors.append(f'{where} {name} 章纲不存在或超出区间 {cid(n)}{hint}')
                row_ok = False
            else:
                nodes.setdefault(n, set()).add(name)
        for a, b in zip(check_chain, check_chain[1:]):
            if a < b and a in chapters and b in chapters and a not in walk(parents, b):
                errors.append(f'{where} {name} 缺少前置路径 {cid(a)} → {cid(b)}')
                row_ok = False
        if row_ok:
            if extends_future:
                pending_beyond_end.append(name)
            else:
                (resolved if state == '兑现' else open_ends).append(name)
    if not names:
        errors.append('线索表没有有效数据行')
    result = {
        'count': len(names),
        'resolved': resolved,
        'open_ends': open_ends,
        'shared': {cid(n): sorted(v) for n, v in sorted(nodes.items()) if len(v) > 1},
    }
    if pending_beyond_end:
        result['pending_beyond_end'] = pending_beyond_end
    return result


def inspect(
    book: Path, start: int, end: int, *,
    trace: int | None = None, impact: int | None = None, threads: bool = False, partial: bool = False,
) -> dict:
    if start > end:
        raise WorkbenchError('起章不能晚于终章', code='invalid_range', exit_code=2)
    for n in (trace, impact):
        if n is not None and not start <= n <= end:
            raise WorkbenchError('追踪起点必须在声明章区内', code='invalid_range', exit_code=2)
    assert_no_symlink(book, '大纲')
    outline_dir = in_book(book, '大纲')
    if not outline_dir.is_dir():
        raise WorkbenchError('未找到大纲目录：大纲', code='missing_outline_dir', exit_code=2)

    errors: list[str] = []
    volumes: list[tuple[int, int, str]] = []
    acts: list[tuple[int, int, str]] = []
    refs: list[tuple[int, int]] = []
    chapters: dict[int, str] = {}
    all_chapters: dict[int, str] = {}
    summon_chars: set[str] = set()
    summon_rules: set[str] = set()
    for path in iter_outline_files(book):
        assert_no_symlink(book, path.relative_to(book))
        source = re.sub(r'<!--.*?-->', '', read_text(path), flags=re.S)
        blocks = re.split(r'(?m)(?=^#{1,3} )', source)
        for block in blocks:
            title, _, body = block.partition('\n')
            title = title.strip()
            if title.startswith('### 第') and '幕' in title and not ACT_RE.fullmatch(title):
                errors.append(f'{path.name} 幕标题格式错误：{title}')
            for pattern, dest in ((VOLUME_RE, volumes), (ACT_RE, acts)):
                m = pattern.fullmatch(title)
                if m:
                    if dest is acts and '幕' not in title:
                        errors.append(f'{path.name} 三级范围标题缺少幕标记')
                        continue
                    a, b = map(int, m.groups())
                    # Skip historical volumes/acts that ended completely before --start
                    if b < start:
                        continue
                    # In --partial rolling mode, also skip future volumes/acts starting after end
                    if partial and a > end:
                        continue
                    dest.append((a, b, path.name))
            m = _CHAPTER_RE.fullmatch(title)
            if not m:
                continue
            n = int(m.group(1))
            if n in all_chapters:
                errors.append(f'{cid(n)} 重复章纲：{all_chapters[n]} 和 {path.name}')
            all_chapters[n] = path.name
            if n < start:
                continue
            if partial and n > end:
                continue
            chapters[n] = path.name
            if n > end:
                errors.append(f'{cid(n)} 超出声明范围')
            for label in _FIELDS:
                m_f = re.search(rf'(?m)^[-*] *{label}[^：:\n]*[：:][ \t]*(.*)$', body)
                if not m_f or is_placeholder(m_f.group(1)):
                    errors.append(f'{cid(n)} 缺少{label}')
            for line in body.splitlines():
                stripped = line.strip()
                m_sum = re.match(r'^[-*]\s*(出场人物|点名人物|动用规则与器物|动用规则)[：:]\s*(.+)$', stripped)
                if m_sum:
                    s_key, s_val = m_sum.group(1), m_sum.group(2).strip()
                    s_items = [
                        re.split(r'[（(\[【\s：:—]', x.strip(), maxsplit=1)[0].strip()
                        for x in re.split(r'[、,，;；/／]+', s_val)
                        if x.strip() and x.strip() not in ('无', '暂无')
                    ]
                    if '人物' in s_key:
                        summon_chars.update(x for x in s_items if x)
                    else:
                        summon_rules.update(x for x in s_items if x)
                if not _PREREQ_START_RE.match(stripped):
                    continue
                deps = _PREREQ_FULL_RE.fullmatch(stripped)
                if not deps:
                    errors.append(f'{cid(n)} 前置章格式错误')
                    continue
                val = deps.group(1).strip()
                if not val or val in ('无', '暂无'):
                    continue
                for item in re.split(r'[ ,，、]+', val):
                    if not item:
                        continue
                    if not re.fullmatch(r'C\d{1,5}', item, re.I):
                        errors.append(f'{cid(n)} 前置章格式错误：{item}')
                    else:
                        refs.append((n, int(item[1:])))

    owners: dict[str, dict[int, tuple[int, int, str]]] = {}
    rolling_volumes: list[list[str]] = []
    rolling_acts: list[list[str]] = []
    for label, ranges in (('卷', volumes), ('幕', acts)):
        expected = start
        owner = owners[label] = {}
        for a, b, name in sorted(ranges):
            if label == '卷':
                # Allow enclosing/rolling volume spanning before start or beyond end (common in multi-act serial plans)
                if b < a or a > expected or b < expected:
                    hint = '（滚动核查后续卷可加 --partial）' if a > end and not partial else ''
                    errors.append(f'{name} {label}区间 {cid(a)}–{cid(b)} 异常，应从 {cid(expected)} 开始且不越界{hint}')
                    continue
                if a < start and expected == start:
                    eff_a = start
                elif a == expected:
                    eff_a = a
                else:
                    errors.append(f'{name} {label}区间 {cid(a)}–{cid(b)} 与前卷重叠，应从 {cid(expected)} 开始')
                    continue
                eff_b = min(b, end)
                if b > end:
                    rolling_volumes.append([name, cid(a), cid(b)])
            else:
                if partial:
                    if b < a or a > expected or b < expected:
                        errors.append(f'{name} {label}区间 {cid(a)}–{cid(b)} 异常，应从 {cid(expected)} 开始且不越界')
                        continue
                    if a < start and expected == start:
                        eff_a = start
                    elif a == expected:
                        eff_a = a
                    else:
                        errors.append(f'{name} {label}区间 {cid(a)}–{cid(b)} 与前幕重叠，应从 {cid(expected)} 开始')
                        continue
                    eff_b = min(b, end)
                    if b > end:
                        rolling_acts.append([name, cid(a), cid(b)])
                else:
                    if a != expected or not start <= a <= b <= end:
                        errors.append(f'{name} {label}区间 {cid(a)}–{cid(b)} 异常，应从 {cid(expected)} 开始且不越界')
                        continue
                    eff_a, eff_b = a, b
            expected = eff_b + 1
            for i in range(eff_a, eff_b + 1):
                owner[i] = (a, b, name)
            if label == '幕' and owners['卷'].get(eff_a) != owners['卷'].get(eff_b):
                errors.append(f'{name} {cid(a)} 起的幕跨卷')
        if expected <= end:
            errors.append(f'{label}未覆盖 {cid(expected)}–{cid(end)}')
    missing = [cid(i) for i in range(start, end + 1) if i not in chapters]
    if missing:
        errors.append('缺章纲：' + '、'.join(missing[:12]) + f'（共{len(missing)}章）')
    for n, name in chapters.items():
        if n in owners['幕'] and owners['幕'][n][2] != name:
            errors.append(f'{cid(n)} 与所属幕不在同一文件')
    for n, dep in refs:
        if not 0 < dep < n or (dep >= start and dep not in chapters):
            errors.append(f'{cid(n)} 前置章 {cid(dep)} 缺失或尚未发生')

    extra: dict = {}
    if partial:
        extra['partial'] = True
    if rolling_volumes:
        extra['rolling_volumes'] = rolling_volumes
    if rolling_acts:
        extra['rolling_acts'] = rolling_acts
    outside_refs = [[cid(n), cid(dep)] for n, dep in sorted(set(refs)) if 0 < dep < start]
    if outside_refs:
        extra['outside'] = [cid(dep) for dep in sorted({dep for _, dep in refs if 0 < dep < start})]
        extra['outside_refs'] = outside_refs
    root = trace if trace is not None else impact
    base_ok = not errors
    if base_ok and (threads or root is not None):
        parents: dict[int, set[int]] = {}
        children: dict[int, set[int]] = {}
        for n, dep in refs:
            parents.setdefault(n, set()).add(dep)
            children.setdefault(dep, set()).add(n)
        if threads:
            extra['threads'] = check_threads(book, chapters, parents, errors, partial=partial, end=end)
        if root is not None:
            edges = parents if trace is not None else children
            reached = walk(edges, root)
            links = [
                (dep, n)
                for n in reached | {root}
                for dep in parents.get(n, ())
                if dep in reached or dep == root
            ]
            extra['path'] = {
                'mode': 'trace' if trace is not None else 'impact',
                'origin': cid(root),
                'direct': [cid(i) for i in sorted(edges.get(root, ()))],
                'related': [cid(i) for i in sorted(reached)],
                'outside': [cid(i) for i in sorted(reached) if i < start],
                'cross_volume': [
                    [cid(a), cid(b)]
                    for a, b in sorted(links)
                    if a >= start and owners['卷'][a] != owners['卷'][b]
                ],
            }

    lint_warnings = _static_lint(book, summon_chars, summon_rules)

    return {
        **extra,
        'ok': not errors,
        'version': VERSION,
        'schema_version': SCHEMA_VERSION,
        'volumes': len(volumes),
        'acts': len(acts),
        'chapters': len(chapters),
        'references': len(refs),
        'errors': errors,
        'warnings': lint_warnings,
        'scope': '仅核对显式结构与静态格式，因果与知情边界须另行通读',
    }


def cmd_blueprint(book: Path, args) -> int:
    report = inspect(
        book, args.start, args.end,
        trace=args.trace, impact=args.impact, threads=args.threads, partial=bool(getattr(args, 'partial', False)),
    )
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print('{volumes}卷 / {acts}幕 / {chapters}章 / {references}处前置引用'.format(**report))
        print('\n'.join(report['errors']) or '结构检查通过')
        if 'rolling_volumes' in report:
            rv = '、'.join(f'{name}({a}–{b})' for name, a, b in report['rolling_volumes'])
            print(f'滚动大卷截断核对：{rv}')
        if 'rolling_acts' in report:
            ra = '、'.join(f'{name}({a}–{b})' for name, a, b in report['rolling_acts'])
            print(f'滚动分幕截断核对：{ra}')
        if 'outside_refs' in report:
            pairs = '、'.join(f'{n}→{dep}' for n, dep in report['outside_refs'])
            print(f'区间外未核实引用：{pairs}')
        if 'threads' in report:
            info = report['threads']
            extra_p = f"，延伸至后续章 {len(info['pending_beyond_end'])} 条" if info.get('pending_beyond_end') else ''
            print(f"线索 {info['count']} 条，已标兑现 {len(info['resolved'])} 条，有意留白 {len(info['open_ends'])} 条{extra_p}")
            for key, names in info['shared'].items():
                print(f"{key} 共用节点：{'、'.join(names)}")
        if 'path' in report:
            path = report['path']
            print(f"{path['origin']} {'反查前置' if path['mode'] == 'trace' else '后续影响'}")
            print('直接关联：' + ('、'.join(path['direct']) or '无标注'))
            print('全部关联：' + ('、'.join(path['related']) or '无标注'))
            if path['outside']:
                print('区间外未核实：' + '、'.join(path['outside']))
            for a, b in path['cross_volume']:
                print(f'跨卷：{a} → {b}')
        if report.get('warnings'):
            print('静态格式提醒：\n' + '\n'.join(f'  - {w}' for w in report['warnings']))
        print(report['scope'])
    return int(not report['ok'])
