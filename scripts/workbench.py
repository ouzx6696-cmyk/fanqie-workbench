#!/usr/bin/env python3
"""Optional, read-only-on-prose CLI helpers for Chinese web fiction (Python 3.10+, stdlib only)."""
from __future__ import annotations

import argparse
import collections
import json
import re
import sys
from pathlib import Path
from typing import Any

VERSION = '2.0.0'
ROOT = Path(__file__).resolve().parents[1]

HAN = re.compile(r'[\u3400-\u4dbf\u4e00-\u9fff\U00020000-\U0002fa1f]')
FANQIE_CHAR = re.compile(
    r'[\u3400-\u4dbf\u4e00-\u9fff\U00020000-\U0002fa1f'
    r'\u3001-\u303f\uff01-\uff5e0-9A-Za-z—…·“”‘’「」『』《》〈〉【】（）().,!?;:\-\'"]'
)
CN_NUM_CHARS = r'零〇一二两三四五六七八九十百千万'
CHAPTER = re.compile(
    rf'^(?:'
    rf'(?:(?:第\s*[{CN_NUM_CHARS}0-9]+\s*卷|卷\s*[{CN_NUM_CHARS}0-9]+|v(?:ol)?\.?\s*\d+)[\s_\-—:：]+)?'
    rf'(?:C?(\d{{1,5}})(?:[\s_：:、.\-].*)?|第\s*(\d{{1,5}}|[{CN_NUM_CHARS}]+)\s*(?:[章节].*|回(?:[\s_：:、.\-].*)?))'
    rf'|[\[\【]C?(\d{{1,5}})[\]\】](?:.*)?)$',
    re.I,
)
TITLE = re.compile(
    rf'^\s*(?:#{{1,6}}\s*(?:C\d{{1,5}}(?!\d)\s*[:：、.\-]?\s*|第\s*[{CN_NUM_CHARS}0-9]+\s*(?:章(?:\s*[:：、.\-]\s*|\s+|(?![程节宗案法礼规的了着过]))|节(?:\s*[:：、.\-]\s*|\s+|$)|回(?:\s*[:：、.\-]\s*|\s+|$)))(.*)|'
    rf'(?:C\d{{1,5}}(?!\d)(?:\s*[:：、.\-]\s*|\s+|$)|第\s*[{CN_NUM_CHARS}0-9]+\s*(?:章(?!程|节|宗|案|法|礼|规)(?:\s*[:：、.\-]\s*|\s*)|回(?:\s*[:：、.\-]\s*|\s+|$)))(.*))$',
    re.I,
)
BARE_H1_TITLE = re.compile(r'^\s*#\s+(.+?)\s*$')
SPLIT_VOLUME_RE = re.compile(rf'^\s*(?:#{{1,3}}\s*)?第\s*(\d{{1,4}}|[{CN_NUM_CHARS}]+)\s*卷(?:[\s：:、.\-]+(.*))?$')
SPLIT_CHAPTER_RE = re.compile(
    rf'^\s*(?:#{{1,6}}\s*)?(?:第\s*(\d{{1,5}}|[{CN_NUM_CHARS}]+)\s*(?:章(?!程|节|宗|案|法|礼|规)(?:\s*[:：、.\-]\s*|\s*)|[节回](?:\s*[:：、.\-]\s*|\s+|$))|C(\d{{1,5}})(?!\d)(?:\s*[:：、.\-]\s*|\s+|$))(.*)$',
    re.I,
)
CHAPTER_SPAN_RE = re.compile(r'^\s*C?(\d{1,5})(?:\s*[-–~～]\s*C?(\d{1,5}))?\s*$', re.I)
SCENE_BREAK_RE = re.compile(r'^\s*(?:(?:[*＊]\s*){3,}|(?:-\s*){3,}|(?:※\s*){3,}|—{4,}|…{2,}|\.{3,})\s*$')
RESIDUE = re.compile(
    r'<!--|^\s*(?:```|~~~)|(?-i:(?<![A-Za-z0-9_])(?:TODO|TBD|FIXME)(?![A-Za-z0-9_]))'
    r'|【\s*(?:待补|待写|待续|待修改|施工|占位)[^】]*】|\[\s*(?:待补|待写|占位)[^\]]*\]'
    r'|\ufffd|<\s*i\s+class\s*=|<\s*/\s*i\s*>',
    re.I | re.M,
)
INLINE_MARKDOWN_LEAK_RE = re.compile(r'`[^`\n]+`|^\s*#{1,6}\s+\S|^\s*[-*+]\s+\S')
BOLD = re.compile(r'\*\*[^*\n]+\*\*|__[^_\n]+__')
_TITLE_SENTENCE_PUNCT = re.compile(r'[。；…;]')
_TITLE_PROSE_LEAD = tuple('的了着过是也都就又还')
_TRAILING_SINGLE_QUOTE_SPAN_RE = re.compile(r"(?:‘[^’。！？!?…\n]{1,30}’|'[^'。！？!?…\n]{1,30}')$")
_TERMINAL_PARA_CHARS = set('。！？!?…—~～·”」』"’)）】》〉：:.*]') | {"'"}
_DANGLING_END_CHARS = set('，,、；;（([“「『')
PROTECTED_BOOK_DIRS = ('正文', '草稿', '设定', '记忆', '大纲', '参考')
_CN_DIGITS = {'零': 0, '〇': 0, '一': 1, '二': 2, '两': 2, '三': 3, '四': 4, '五': 5, '六': 6, '七': 7, '八': 8, '九': 9}
_CN_UNITS = {'十': 10, '百': 100, '千': 1000, '万': 10000}


class WorkbenchError(Exception):
    pass


def parse_cn_int(token: str) -> int | None:
    token = token.strip()
    if not token:
        return None
    if token.isdigit():
        return int(token)
    if all(ch in _CN_DIGITS for ch in token):
        val = 0
        for ch in token:
            val = val * 10 + _CN_DIGITS[ch]
        return val
    total, section, num = 0, 0, 0
    for ch in token:
        if ch in _CN_DIGITS:
            num = _CN_DIGITS[ch]
        elif ch in _CN_UNITS:
            unit = _CN_UNITS[ch]
            if unit == 10000:
                if section == 0 and num == 0:
                    return None
                section = (section + num) * unit
                total += section
                section, num = 0, 0
            else:
                if num == 0:
                    if unit == 10:
                        num = 1
                    else:
                        return None
                section += num * unit
                num = 0
        else:
            return None
    return total + section + num


def chinese(n: int) -> str:
    if n > 9999:
        return str(n)
    digits, result, zero = '零一二三四五六七八九', '', False
    for base, unit in [(1000, '千'), (100, '百'), (10, '十'), (1, '')]:
        d, n = divmod(n, base)
        if d:
            if zero:
                result += '零'
            result += ('' if base == 10 and d == 1 and not result else digits[d]) + unit
            zero = False
        elif result and n:
            zero = True
    return result or '零'


def read_with_encoding(path: Path) -> tuple[str, str]:
    raw = path.read_bytes()
    for encoding in ('utf-8-sig', 'gb18030'):
        try:
            return raw.decode(encoding).replace('\r\n', '\n').replace('\r', '\n'), encoding
        except UnicodeDecodeError:
            pass
    raise WorkbenchError(f'无法解码文件：{path}（支持 UTF-8 与 GB18030）')


def read(path: Path) -> str:
    text, _ = read_with_encoding(path)
    return text


def in_book(book: Path, relative: str | Path) -> Path:
    path = (book / relative).resolve()
    if not path.is_relative_to(book) or path.is_relative_to(ROOT):
        raise WorkbenchError(f'路径不在作品目录内：{relative}')
    return path


def resolve_export_dest(book: Path, out_arg: str | Path, allow_outside: bool = False) -> Path:
    raw_p = Path(out_arg).expanduser()
    dest = raw_p.resolve() if raw_p.is_absolute() else (book / raw_p).resolve()
    if dest.is_relative_to(ROOT):
        raise WorkbenchError(f'禁止写入 Skill 自身目录：{out_arg}')
    if not allow_outside and not dest.is_relative_to(book):
        raise WorkbenchError(f'路径不在作品目录内：{out_arg}（如需导出至外部交付目录请加 --allow-outside）')
    return dest


def _parse_yaml_scalar(val: str) -> str:
    if val and val[0] in ('"', "'") and len(val) >= 2:
        if val[0] == '"':
            chars_out: list[str] = []
            escaped = False
            for ch in val[1:]:
                if escaped:
                    chars_out.append(ch)
                    escaped = False
                elif ch == '\\':
                    escaped = True
                elif ch == '"':
                    break
                else:
                    chars_out.append(ch)
            return ''.join(chars_out)
        end = val.find("'", 1)
        return val[1:end] if end != -1 else val[1:]
    cm = re.search(r'[ \t]#', val)
    if cm:
        return val[:cm.start()].strip()
    return '' if val.startswith('#') else val


def load_book_config(book: Path) -> dict[str, Any]:
    cfg_path = book / 'book.yaml'
    if not cfg_path.is_file():
        return {}
    cfg: dict[str, Any] = {}
    for raw_line in read(cfg_path).split('\n'):
        if raw_line[:1] in (' ', '\t'):
            continue
        line = raw_line.strip()
        if not line or line.startswith('#') or ':' not in line:
            continue
        key, raw_val = line.split(':', 1)
        key = key.strip()
        if not key:
            continue
        val = _parse_yaml_scalar(raw_val.strip())
        cfg[key] = int(val) if val.isdigit() else val
        if key == 'published_chapter' and isinstance(cfg[key], str):
            pm = re.fullmatch(r'C?(\d{1,5})', val, re.I)
            if pm:
                cfg[key] = int(pm[1])
    return cfg


def _load_book_cfg(book: Path, args) -> dict[str, Any]:
    return {} if getattr(args, 'no_config', False) else load_book_config(book)


def _resolve_dir(args, cfg: dict[str, Any]) -> str:
    if getattr(args, 'dir', None):
        return args.dir.strip()
    cfg_dir = str(cfg.get('chapters_dir') or '').strip()
    return cfg_dir or '正文'


def _is_default_chapters_dir(args, cfg: dict[str, Any], directory: str) -> bool:
    if not getattr(args, 'dir', None):
        return True
    default_ch_dir = str(cfg.get('chapters_dir') or '').strip() or '正文'
    return Path(directory) == Path(default_ch_dir)


def chapter_number(path: Path) -> int | None:
    match = CHAPTER.fullmatch(path.stem)
    if not match:
        return None
    return parse_cn_int(match[1] or match[2] or match[3])


def cid(n: int) -> str:
    return f'C{n:03d}'


def span(value: str) -> tuple[int, int]:
    m = CHAPTER_SPAN_RE.fullmatch(value)
    if not m:
        raise WorkbenchError(f'无效章号：{value}（例如 C001-C010）')
    a, b = int(m[1]), int(m[2] or m[1])
    if not 1 <= a <= b:
        raise WorkbenchError('章号从1开始，范围须按升序填写')
    return a, b


def short_ranges(nums) -> str:
    runs = []
    for n in sorted(set(nums)):
        if runs and runs[-1][1] + 1 == n:
            runs[-1][1] = n
        else:
            runs.append([n, n])
    return '、'.join(cid(a) if a == b else f'{cid(a)}-{cid(b)}' for a, b in runs)


def chapters(
    book: Path, directory: str, selected: str | None, *, start_from_one: bool = True
) -> tuple[dict[int, Path], list[int]]:
    folder = in_book(book, directory)
    if not folder.is_dir():
        raise WorkbenchError(f'稿件目录不存在：{directory}')
    found, ignored = {}, []
    for p in sorted(folder.iterdir()):
        if p.suffix.lower() not in ('.md', '.txt') or not p.is_file():
            continue
        n = chapter_number(p)
        if n is None:
            ignored.append(p.name)
            continue
        if n == 0:
            raise WorkbenchError(
                f'章号 0 不纳入章节序列：{p.name}（楔子/序章请改用不含章号的文件名如 楔子.md，或并入 C001）'
            )
        if n in found:
            raise WorkbenchError(f'重复章号：{p.name} 与 {found[n].name} 均为 {cid(n)}')
        found[n] = in_book(book, p)
    if ignored:
        print('未识别章号（未纳入）：' + '、'.join(ignored), file=sys.stderr)
    if not found and not selected:
        raise WorkbenchError(f'{directory} 没有可识别的章节文件')
    lo, hi = span(selected) if selected else ((1 if start_from_one else min(found)), max(found))
    return (
        {n: found[n] for n in sorted(found) if lo <= n <= hi},
        [n for n in range(lo, hi + 1) if n not in found],
    )


def plain_title_ok(title: str, separated: bool) -> bool:
    t = title.strip()
    if len(t) > 30 or _TITLE_SENTENCE_PUNCT.search(t) or t.endswith(('，', '、', ',')):
        return False
    if not separated and (re.search(r'[！？!?，、,]', t) or t.startswith(_TITLE_PROSE_LEAD)):
        return False
    return True


def split_title(text: str) -> tuple[str, str, int]:
    lines = text.split('\n')
    for i, line in enumerate(lines):
        stripped = line.strip()
        if not stripped:
            continue
        m = TITLE.match(line)
        if m:
            if stripped.startswith('#'):
                return (m.group(1) or '').strip(), '\n'.join(lines[i + 1:]), i + 2
            title_txt = (m.group(2) or '').strip()
            separated = m.start(2) == 0 or line[m.start(2) - 1] not in '章回'
            if len(stripped) <= 45 and plain_title_ok(title_txt, separated):
                return title_txt, '\n'.join(lines[i + 1:]), i + 2
        bm = BARE_H1_TITLE.match(line)
        if bm:
            title_txt = bm.group(1).strip()
            if title_txt and len(title_txt) <= 45 and '。' not in title_txt and '……' not in title_txt:
                return title_txt, '\n'.join(lines[i + 1:]), i + 2
        break
    return '', text, 1


def count_han(text: str) -> int:
    return len(HAN.findall(text))


def count_fanqie(text: str) -> int:
    return len(FANQIE_CHAR.findall(text))


def _check_para_mechanical_punct(stripped: str, para_han: int) -> str | None:
    if stripped.count('“') != stripped.count('”'):
        return '双引号未闭合待复核'
    if stripped.count('「') != stripped.count('」') or stripped.count('『') != stripped.count('』'):
        return '直角引号未闭合待复核'
    if stripped.count('【') != stripped.count('】'):
        return '方头括号未闭合待复核'
    if stripped.count('《') != stripped.count('》'):
        return '书名号未闭合待复核'
    if (stripped.count('"') % 2) != 0:
        return '直引号未闭合待复核'
    if stripped[-1] in _DANGLING_END_CHARS:
        return '段末疑似切句断腰未收尾'
    if para_han >= 12 and any(c in stripped for c in '，,、；;'):
        wrapped = (stripped[0] in '【（(《〈' and stripped[-1] in '】）)》〉') or stripped.startswith(('#', '-', '*', '>'))
        if not wrapped:
            probe = _TRAILING_SINGLE_QUOTE_SPAN_RE.sub('', stripped).rstrip()
            if probe and probe[-1] not in _TERMINAL_PARA_CHARS:
                return '段末疑似切句断腰缺终止标点'
    return None


def _inspect_chapter(text: str) -> tuple[dict[str, Any], str]:
    """Run pure deterministic mechanical checks on a chapter and also return stripped body."""
    lines = text.split('\n')
    title, body, offset = split_title(text)
    size, fanqie_size = count_han(body), count_fanqie(body)
    hard: list[dict[str, Any]] = []
    hints: list[dict[str, Any]] = []

    for lead_no in range(1, offset):
        lead_line = lines[lead_no - 1]
        if RESIDUE.search(lead_line):
            hard.append({'line': lead_no, 'type': 'residue', 'message': f'第{lead_no}行疑似施工或乱码残留'})
        if BOLD.search(lead_line):
            hints.append({'line': lead_no, 'type': 'bold', 'message': f'第{lead_no}行粗体标记待复核'})

    if not body.strip():
        hard.append({'line': offset, 'type': 'empty', 'message': '空稿'})

    for i, line in enumerate(body.split('\n'), offset):
        stripped = line.strip()
        if not stripped or SCENE_BREAK_RE.match(stripped):
            continue
        if RESIDUE.search(line):
            hard.append({'line': i, 'type': 'residue', 'message': f'第{i}行疑似施工或乱码残留'})
        if BOLD.search(line):
            hints.append({'line': i, 'type': 'bold', 'message': f'第{i}行粗体标记待复核'})
        if INLINE_MARKDOWN_LEAK_RE.search(line):
            hints.append({'line': i, 'type': 'markdown_leak', 'message': f'第{i}行疑似残留行内反引号、子标题或Markdown列表符'})
        mech_issue = _check_para_mechanical_punct(stripped, count_han(stripped))
        if mech_issue:
            hints.append({'line': i, 'type': 'punct', 'message': f'第{i}行{mech_issue}'})

    return {'title': title, 'han': size, 'fanqie': fanqie_size, 'hard': hard, 'hints': hints}, body


def check_chapter(text: str) -> dict[str, Any]:
    """Run pure deterministic mechanical checks on a chapter (no literary/AI-cliche heuristics)."""
    result, _ = _inspect_chapter(text)
    return result


def stats(book: Path, args) -> int:
    cfg = _load_book_cfg(book, args)
    directory = _resolve_dir(args, cfg)
    is_default_dir = _is_default_chapters_dir(args, cfg, directory)
    files, missing = chapters(book, directory, args.chapters, start_from_one=is_default_dir)
    han_sizes: dict[int, int] = {}
    fq_sizes: dict[int, int] = {}
    for n, p in files.items():
        _, body, _ = split_title(read(p))
        han_sizes[n] = count_han(body)
        fq_sizes[n] = count_fanqie(body)

    total_han, total_fq = sum(han_sizes.values()), sum(fq_sizes.values())
    avg_han, avg_fq = total_han // max(len(files), 1), total_fq // max(len(files), 1)

    pub, daily = args.published, args.daily
    if is_default_dir and not args.chapters:
        if pub is None and isinstance(cfg.get('published_chapter'), int):
            pub = cfg['published_chapter']
        if daily is None and isinstance(cfg.get('daily_target'), int) and cfg['daily_target'] > 0:
            daily = cfg['daily_target']

    if args.chapters and (args.published is not None or args.daily is not None):
        raise WorkbenchError('存量估算请使用完整目录，不指定范围')
    stock_info = None
    if not args.chapters and (args.published is not None or args.daily is not None or pub is not None or daily is not None):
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
            'chapter_count': len(files),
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
                {'chapter': n, 'cid': cid(n), 'han': han_sizes[n], 'fanqie': fq_sizes[n]} for n in files
            ]
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return int(bool(missing))

    print(f'{len(files)} 章｜正文汉字 {total_han:,}（番茄口径约 {total_fq:,} 字）｜均章 {avg_han:,} 汉字（番茄约 {avg_fq:,}）')
    if missing:
        print('缺章：' + short_ranges(missing))
    if getattr(args, 'per_chapter', False):
        for n in files:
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


def _extract_seams(
    files: dict[int, Path], paras_each: int = 2, texts: dict[int, str] | None = None
) -> list[dict[str, Any]]:
    ordered = sorted(files.items())
    if len(ordered) < 2:
        return []
    cached: dict[int, list[str]] = {}
    for n, p in ordered:
        raw_t = texts[n] if texts is not None and n in texts else read(p)
        _, body, _ = split_title(raw_t)
        cached[n] = [ln.strip() for ln in body.split('\n') if ln.strip() and not SCENE_BREAK_RE.match(ln.strip())]
    seams: list[dict[str, Any]] = []
    for idx in range(len(ordered) - 1):
        n1, _ = ordered[idx]
        n2, _ = ordered[idx + 1]
        if n2 != n1 + 1:
            continue
        seams.append({
            'from_cid': cid(n1),
            'to_cid': cid(n2),
            'tail': cached[n1][-paras_each:] if cached[n1] else [],
            'head': cached[n2][:paras_each] if cached[n2] else [],
        })
    return seams


def check(book: Path, args) -> int:
    cfg = _load_book_cfg(book, args)
    directory = _resolve_dir(args, cfg)
    files, missing = chapters(
        book, directory, args.chapters, start_from_one=_is_default_chapters_dir(args, cfg, directory)
    )
    hard_found = bool(missing)
    rows = []
    cached_texts: dict[int, str] = {}
    tot_han = tot_fq = 0
    for n, p in files.items():
        raw_t = read(p)
        cached_texts[n] = raw_t
        d = check_chapter(raw_t)
        tot_han += d['han']
        tot_fq += d['fanqie']
        hard_found |= bool(d['hard'])
        rows.append({'chapter': n, 'cid': cid(n), 'file': p.relative_to(book).as_posix(), **d})

    cnt = max(len(rows), 1)
    flagged = sum(1 for r in rows if r['hard'] or r['hints'])
    seams_data = _extract_seams(files, texts=cached_texts) if getattr(args, 'seams', False) else None

    if getattr(args, 'json', False):
        payload: dict[str, Any] = {
            'summary': {
                'chapter_count': len(rows),
                'total_han': tot_han,
                'total_fanqie': tot_fq,
                'avg_han': tot_han // cnt,
                'avg_fanqie': tot_fq // cnt,
                'flagged_chapters': flagged,
                'missing': missing,
                'hard_found': hard_found,
            },
            'chapters': [r for r in rows if (not args.brief or r['hard'] or r['hints'])],
        }
        if seams_data is not None:
            payload['seams'] = seams_data
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return int(hard_found)

    print(f'机械校验汇总：{len(rows)} 章｜正文汉字 {tot_han:,}（番茄约 {tot_fq:,}）｜均章 {tot_han // cnt:,}｜有提示 {flagged} 章')
    if missing:
        print('缺章：' + short_ranges(missing))
    for r in rows:
        if args.brief and not (r['hard'] or r['hints']):
            continue
        print(f'{r["cid"]}｜{r["han"]} 汉字（番茄约 {r["fanqie"]}）')
        for issue in r['hard'] + r['hints']:
            print(f'  - {issue["message"]}')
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


def export(book: Path, args) -> int:
    cfg = _load_book_cfg(book, args)
    directory = _resolve_dir(args, cfg)
    files, missing = chapters(
        book, directory, args.chapters, start_from_one=_is_default_chapters_dir(args, cfg, directory)
    )
    if not files:
        raise WorkbenchError('指定范围内无实际章节')
    bad, hints, parts = [], [], []
    for n, p in files.items():
        text = read(p)
        det, body = _inspect_chapter(text)
        if det['hard']:
            bad.append(n)
        if det['hints']:
            hints.append(n)
        number = str(n) if args.number_format == 'arabic' else chinese(n)
        heading = f'第{number}章' + (f' {det["title"]}' if det['title'] else '')
        parts.append(heading + '\n\n' + body.strip('\n'))
    if missing:
        print('缺章：' + short_ranges(missing), file=sys.stderr)
    if bad:
        print('空稿或疑似施工残留：' + short_ranges(bad), file=sys.stderr)
    if hints:
        print('格式复核提示：' + short_ranges(hints), file=sys.stderr)
    if args.preview:
        print('\n\n'.join(parts))
        print(f'预览 {len(parts)} 章（仅输出到标准输出，未写入任何文件）', file=sys.stderr)
        return int(bool(missing or bad))
    if missing or bad:
        print('未导出；核对稿件，或使用 --preview 预览。', file=sys.stderr)
        return 1
    dest = resolve_export_dest(book, args.out, allow_outside=getattr(args, 'allow_outside', False))
    src_dir = in_book(book, directory)
    if dest.suffix.lower() != '.txt' or dest.is_relative_to(src_dir):
        raise WorkbenchError('输出须为独立 TXT 文件，不能放在输入稿件目录内')
    if dest.is_relative_to(book) and any(dest.is_relative_to((book / name).resolve()) for name in PROTECTED_BOOK_DIRS):
        raise WorkbenchError('请将输出放在独立导出目录')
    overwrite = getattr(args, 'overwrite', False)
    if overwrite and dest.exists() and not dest.is_relative_to((book / '导出').resolve()):
        raise WorkbenchError(f'--overwrite 仅允许覆盖作品目录 导出/ 下的旧导出文件；{dest} 已存在且不在 导出/ 内')
    dest.parent.mkdir(parents=True, exist_ok=True)
    mode = 'w' if overwrite else 'x'
    created = False
    try:
        with dest.open(mode, encoding='utf-8', newline='\n') as f:
            created = (mode == 'x')
            f.write('\n\n'.join(parts) + '\n')
    except FileExistsError:
        hint = '可加 --overwrite 覆盖或更换文件名' if dest.is_relative_to((book / '导出').resolve()) else '请更换 --out 文件名或先移走已有文件'
        raise WorkbenchError(f'目标文件已存在：{dest}（{hint}）')
    except BaseException:
        if created:
            dest.unlink(missing_ok=True)
        raise
    print(f'已导出 {len(parts)} 章：{dest}')
    return 0


def parse_raw_txt_chapters(text: str) -> dict[str, Any]:
    volumes: list[dict[str, Any]] = []
    preface_lines: list[str] = []
    zero_chapters: list[dict[str, Any]] = []
    entries: list[dict[str, Any]] = []
    sink: list[str] = preface_lines
    cur_volume = ''

    for line_no, raw_line in enumerate(text.replace('\r\n', '\n').replace('\r', '\n').split('\n'), 1):
        stripped = raw_line.strip()
        is_md_heading = stripped.startswith('#')
        if stripped and (is_md_heading or (len(stripped) <= 50 and '。' not in stripped and '……' not in stripped)):
            vm = SPLIT_VOLUME_RE.match(stripped)
            if vm:
                vol_title = (vm.group(2) or '').strip()
                inline_cm = SPLIT_CHAPTER_RE.match(vol_title) if vol_title else None
                inline_is_ch = bool(
                    inline_cm
                    and (is_md_heading or not re.match(rf'^第\s*(?:\d{{1,5}}|[{CN_NUM_CHARS}]+)\s*节', vol_title))
                )
                if inline_is_ch:
                    inline_title = (inline_cm.group(3) or '').strip()
                    inline_sep = inline_cm.start(3) == 0 or vol_title[inline_cm.start(3) - 1] not in '章节回'
                    inline_num = parse_cn_int(inline_cm.group(1) or inline_cm.group(2))
                    if inline_num is not None and (is_md_heading or plain_title_ok(inline_title, inline_sep)):
                        cur_volume = stripped[:vm.start(2)].lstrip('#').strip().rstrip(' ：:、.-')
                        volumes.append({'line': line_no, 'label': cur_volume, 'lines': []})
                        rec = {'chapter': inline_num, 'title': inline_title, 'volume': cur_volume, 'line': line_no, 'lines': []}
                        (zero_chapters if inline_num == 0 else entries).append(rec)
                        sink = rec['lines']
                        continue
                if is_md_heading or not vol_title or plain_title_ok(vol_title, separated=True):
                    cur_volume = stripped.lstrip('#').strip()
                    volumes.append({'line': line_no, 'label': cur_volume, 'lines': []})
                    sink = volumes[-1]['lines']
                    continue
            cm = SPLIT_CHAPTER_RE.match(stripped)
            if cm and (is_md_heading or not re.match(rf'^第\s*(?:\d{{1,5}}|[{CN_NUM_CHARS}]+)\s*节', stripped)):
                title = (cm.group(3) or '').strip()
                separated = cm.start(3) == 0 or stripped[cm.start(3) - 1] not in '章节回'
                num = parse_cn_int(cm.group(1) or cm.group(2))
                if num is not None and (is_md_heading or plain_title_ok(title, separated)):
                    rec = {'chapter': num, 'title': title, 'volume': cur_volume, 'line': line_no, 'lines': []}
                    (zero_chapters if num == 0 else entries).append(rec)
                    sink = rec['lines']
                    continue
        if sink is not preface_lines or stripped:
            sink.append(raw_line)

    seen_counts = collections.Counter(e['chapter'] for e in entries)
    duplicates = sorted(n for n, c in seen_counts.items() if c > 1)
    unique_nums = sorted(seen_counts)
    missing = [n for n in range(unique_nums[0], unique_nums[-1] + 1) if n not in seen_counts] if unique_nums else []
    for e in entries + zero_chapters:
        body = '\n'.join(e['lines']).strip('\n')
        e['body'], e['han'] = body, count_han(body)
        del e['lines']
    for v in volumes:
        v['preface_han'] = count_han('\n'.join(v.pop('lines')))

    return {
        'volumes': volumes,
        'preface_han': count_han('\n'.join(preface_lines)),
        'zero_chapters': [{'line': z['line'], 'title': z['title'], 'han': z['han']} for z in zero_chapters],
        'entries': entries,
        'duplicates': duplicates,
        'missing': missing,
        'garble_count': text.count('\ufffd'),
    }


def split_raw_txt(book: Path, args) -> int:
    raw_in = Path(args.source).expanduser()
    src = raw_in.resolve() if raw_in.is_absolute() else (book / raw_in).resolve()
    if not src.is_file():
        raise WorkbenchError(f'原始生肉文件不存在：{args.source}')
    if src.is_relative_to(ROOT):
        raise WorkbenchError('禁止从 Skill 自身目录读取切分源')
    text, encoding = read_with_encoding(src)
    parsed = parse_raw_txt_chapters(text)
    entries = parsed['entries']
    if not entries:
        raise WorkbenchError(f'未能从 {src.name} 识别到任何标准章节标题（如“第一章 标题”或“C001 标题”）')

    cfg = _load_book_cfg(book, args)
    out_rel = args.out or str(cfg.get('chapters_dir') or '正文').strip() or '正文'
    out_dir = in_book(book, out_rel)
    if out_dir.resolve() == book.resolve():
        raise WorkbenchError('切分输出请指向书内独立章节子目录（如 正文）')
    if any(out_dir.is_relative_to((book / name).resolve()) for name in ('设定', '记忆', '大纲', '参考', '导出')):
        raise WorkbenchError(f'切分目标不能指向非正文目录：{out_rel}')
    if out_dir.exists() and not out_dir.is_dir():
        raise WorkbenchError(f'切分目标不是目录：{out_rel}')

    first_num, max_num = min(e['chapter'] for e in entries), max(e['chapter'] for e in entries)
    pad = max(3, len(str(max_num)))
    total_han = sum(e['han'] for e in entries)
    has_blocking = bool(parsed['duplicates'])

    written = 0
    if not args.dry_run and not has_blocking:
        new_names = {e['chapter']: f'C{e["chapter"]:0{pad}d}.md' for e in entries}
        if any((out_dir / name).resolve() == src for name in new_names.values()):
            raise WorkbenchError(f'切分目标文件与原始输入文件重合（{src.name}），禁止覆写原件；请更换 --out 目录')
        same_name, other_name = [], []
        if out_dir.is_dir():
            for p in sorted(out_dir.iterdir()):
                n_old = chapter_number(p) if p.is_file() and p.suffix.lower() in ('.md', '.txt') else None
                if n_old in new_names:
                    (same_name if p.name == new_names[n_old] else other_name).append(p.name)
        if other_name:
            raise WorkbenchError(f'目标目录已有同章号但不同文件名的章节文件（如 {other_name[0]}），写入会造成重复章号')
        if same_name:
            in_drafts = out_dir.is_relative_to((book / '草稿').resolve())
            if not args.overwrite:
                hint = '请更换 --out 或显式加 --overwrite' if in_drafts else '为防覆盖已有正文，请更换 --out 至草稿/暂存目录'
                raise WorkbenchError(f'目标目录已存在 {len(same_name)} 个同名章节文件（如 {same_name[0]}），{hint}')
            if not in_drafts:
                raise WorkbenchError(f'--overwrite 仅允许覆盖 草稿/ 下的暂存切分目录；禁止覆写已有正文目录 {out_rel}')
        out_dir.mkdir(parents=True, exist_ok=True)
        for e in entries:
            dest_file = out_dir / new_names[e['chapter']]
            heading = f'# 第{e["chapter"]}章' + (f' {e["title"]}' if e['title'] else '')
            dest_file.write_text(heading + '\n\n' + (e['body'] + '\n' if e['body'] else ''), encoding='utf-8', newline='\n')
            written += 1

    if getattr(args, 'json', False):
        print(json.dumps({
            'source': str(src), 'encoding': encoding, 'dry_run': bool(args.dry_run),
            'out_dir': out_dir.relative_to(book).as_posix(), 'chapter_count': len(entries),
            'first_chapter': first_num, 'last_chapter': max_num, 'total_han': total_han,
            'preface_han': parsed['preface_han'],
            'volume_preface_han': sum(v['preface_han'] for v in parsed['volumes']),
            'zero_chapters': parsed['zero_chapters'], 'volumes': parsed['volumes'],
            'duplicates': parsed['duplicates'], 'missing': parsed['missing'],
            'garble_count': parsed['garble_count'], 'written': written,
        }, ensure_ascii=False, indent=2))
        return int(has_blocking or bool(parsed['missing']))

    vol_prefaces = [v for v in parsed['volumes'] if v['preface_han']]
    tag = '预演' if args.dry_run else ('已拒绝切分' if has_blocking else '已切分')
    print(f'{tag} {len(entries)} 章（{cid(first_num)}–{cid(max_num)}）｜编码 {encoding}｜总汉字 {total_han:,}｜识别卷标 {len(parsed["volumes"])} 个')
    if parsed['preface_han']:
        print(f'  卷首序言/简介跳过：{parsed["preface_han"]} 汉字')
    if vol_prefaces:
        print('  卷标后引言跳过（未并入任何章）：' + '；'.join(f'{v["label"]} {v["preface_han"]} 汉字' for v in vol_prefaces))
    for z in parsed['zero_chapters']:
        print(f'  第0章/楔子跳过（第{z["line"]}行，{z["han"]} 汉字；章号从1起，请手动另存为 楔子.md 或并入 C001）')
    if parsed['missing']:
        print('  缺章提醒：' + short_ranges(parsed['missing']))
    if parsed['duplicates']:
        print('  重复章号拦截：' + short_ranges(parsed['duplicates']))
    if parsed['garble_count']:
        print(f'  乱码残字提醒：检测到 {parsed["garble_count"]} 处 U+FFFD')
    if not args.dry_run and not has_blocking:
        print(f'  已安全写入：{out_dir.relative_to(book).as_posix()}（原始生肉文件只读零修改）')
    return int(has_blocking or bool(parsed['missing']))


def _ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconf = getattr(stream, 'reconfigure', None)
        if callable(reconf) and 'utf' not in (getattr(stream, 'encoding', None) or '').lower():
            try:
                reconf(encoding='utf-8', errors='replace')
            except Exception:
                pass


def chapter_index(value: str) -> int:
    m = re.fullmatch(r'C?(\d{1,5})', value.strip(), re.I)
    if not m:
        raise argparse.ArgumentTypeError('请输入非负章号（如 0 或 C010）')
    return int(m[1])


def positive_int(value: str) -> int:
    if not re.fullmatch(r'\d{1,9}', value.strip()) or int(value.strip()) <= 0:
        raise argparse.ArgumentTypeError('请输入大于0的纯数字整数')
    return int(value.strip())


def main(argv=None):
    _ensure_utf8_stdio()
    epilog_text = (
        '退出码约定：\n'
        '  0  成功（check 仍可能输出排版复核提示）\n'
        '  1  缺章、空稿、施工乱码残留、切分缺号预警（照常切出）或重号拦截（零写入）\n'
        '  2  参数或路径非法、文件错误或目标已存在\n\n'
        '契约：对正文与原始生肉只读（绝不修改已有正文与原件）；stats / check / split 支持 --json。'
    )
    p = argparse.ArgumentParser(
        description=f'番茄工作台 · 对正文与原件只读的极简辅助工具（v{VERSION}）',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=epilog_text,
    )
    p.add_argument('-C', default='.', metavar='作品目录')
    sub = p.add_subparsers(dest='command', required=True)

    for name, func, help_text in [
        ('stats', stats, '章数、缺章检测、双口径计字与存稿天数推演'),
        ('check', check, '纯机械硬伤快检（空稿/残留/未闭合引号括号）与 --seams 接缝预览'),
        ('export', export, '无损合并纯净 TXT 成稿'),
    ]:
        s = sub.add_parser(name, help=help_text)
        s.set_defaults(func=func)
        s.add_argument('chapters', nargs='?', help='C001 或 C001-C010；默认全范围')
        s.add_argument('--dir', '--chapters-dir', dest='dir', default=None, help='书内稿件目录（默认读取 book.yaml 或 正文）')
        s.add_argument('--no-config', action='store_true', help='忽略 book.yaml 默认配置')
        if name == 'stats':
            s.add_argument('--published', type=chapter_index, help='已发布至章号（0 表示尚未发布）')
            s.add_argument('--daily', type=positive_int, help='日更字数（正整数）')
            s.add_argument('--per-chapter', action='store_true', help='逐章列出汉字数与番茄口径字数')
            s.add_argument('--json', action='store_true', help='输出结构化 JSON')
        if name == 'check':
            s.add_argument('--brief', action='store_true', help='仅显示存在机械提示的章节')
            s.add_argument('--seams', action='store_true', help='抽取相邻章节去章题直连首尾2段')
            s.add_argument('--json', action='store_true', help='输出结构化 JSON')
        if name == 'export':
            s.add_argument('--out', default='导出/成稿.txt')
            s.add_argument('--preview', action='store_true', help='仅打印到标准输出，不写文件')
            s.add_argument('--overwrite', action='store_true', help='仅允许覆盖 导出/ 目录下的同名旧导出文件')
            s.add_argument('--allow-outside', action='store_true', help='允许导出至作品目录之外的独立路径')
            s.add_argument('--number-format', choices=['chinese', 'arabic'], default='chinese')

    s_split = sub.add_parser('split', help='无损切分单文件生肉 TXT 至书内章节目录（原件零修改）')
    s_split.set_defaults(func=split_raw_txt)
    s_split.add_argument('source', help='原始生肉 TXT 路径（只读不动，可位于作品目录外）')
    s_split.add_argument('--out', default=None, help='书内目标章节目录（默认读取 book.yaml 或 正文）')
    s_split.add_argument('--dry-run', action='store_true', help='仅预演编码、章数、卷标与缺重号，不写文件')
    s_split.add_argument('--overwrite', action='store_true', help='仅允许覆盖 草稿/ 下的同名暂存切分目录（严禁覆写已有正文或同章号异名文件）')
    s_split.add_argument('--no-config', action='store_true', help='忽略 book.yaml 默认配置')
    s_split.add_argument('--json', action='store_true', help='输出结构化 JSON')

    args = p.parse_args(argv)
    try:
        book = Path(args.C).expanduser().resolve()
        if not book.is_dir() or book.is_relative_to(ROOT):
            raise WorkbenchError('请选择 Skill 目录之外的实际作品目录')
        return args.func(book, args)
    except (WorkbenchError, OSError) as exc:
        print(f'错误：{exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
