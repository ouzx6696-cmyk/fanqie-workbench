"""Shared primitives: encodings, path guards, Chinese numerals, chapter scan, and dual counts."""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from typing import Any

VERSION = '3.2.0'
ROOT = Path(__file__).resolve().parents[2]

HAN_RUN = re.compile(r'[\u3400-\u4dbf\u4e00-\u9fff\U00020000-\U0002fa1f]+')
_EXTRA_FQ_SPEC = r'\u3001-\u303f\uff01-\uff5e0-9A-Za-z—…·“”‘’「」『』《》〈〉【】（）().,!?;:\-\'"'
EXTRA_FQ_RUN = re.compile(rf'[{_EXTRA_FQ_SPEC}]+')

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
CHAPTER_SPAN_RE = re.compile(r'^\s*C?(\d{1,5})(?:\s*[-–~～]\s*C?(\d{1,5}))?\s*$', re.I)
SCENE_BREAK_RE = re.compile(r'^\s*(?:(?:[*＊]\s*){3,}|(?:-\s*){3,}|(?:※\s*){3,}|—{4,}|…{2,}|\.{3,})\s*$')
RESIDUE = re.compile(
    r'<!--|^\s*(?:```|~~~)|(?-i:(?<![A-Za-z0-9_])(?:TODO|TBD|FIXME)(?![A-Za-z0-9_]))'
    r'|【\s*(?:待补|待写|待续|待修改|施工|占位)[^】]*】|\[\s*(?:待补|待写|占位)[^\]]*\]'
    r'|\ufffd|<\s*i\s+class\s*=|<\s*/\s*i\s*>',
    re.I | re.M,
)
INLINE_MARKDOWN_LEAK_RE = re.compile(r'`[^`\n]+`|^\s*#{1,6}\s+\S|^\s*[-*+]\s+\S')
INLINE_MD_M_RE = re.compile(r'`[^`\n]+`|^\s*#{1,6}\s+\S|^\s*[-*+]\s+\S', re.M)
BOLD = re.compile(r'\*\*[^*\n]+\*\*|__[^_\n]+__')

_TITLE_SENTENCE_PUNCT = re.compile(r'[。；…;]')
_TITLE_UNSEP_PUNCT = re.compile(r'[！？!?，、,]')
_TITLE_PROSE_LEAD = tuple('的了着过是也都就又还')

PROTECTED_BOOK_DIRS = ('正文', '草稿', '设定', '记忆', '大纲', '参考')
_CN_DIGITS = {'零': 0, '〇': 0, '一': 1, '二': 2, '两': 2, '三': 3, '四': 4, '五': 5, '六': 6, '七': 7, '八': 8, '九': 9}
_CN_UNITS = {'十': 10, '百': 100, '千': 1000, '万': 10000}

# Deterministic zero-tolerance hygiene constants (SSOT shared with tests/test_skill.py)
FIRST_ORDER_CLICHES = (
    '指节发白', '瞳孔微缩', '喉结', '嘴角勾起', '唇角勾起', '唇角一勾', '空气凝固',
    '倒吸', '倒抽一口凉气', '炸了锅', '炸开了锅', '鸦雀无声', '惨白如纸', '呼吸微窒',
)
SECOND_ORDER_CLICHES = (
    '猛地', '猛然', '骤然', '瞬间', '彻底', '冷笑', '冷哼', '挑眉',
    '死死盯', '死死望', '死死钉', '死死瞪', '眼皮一跳', '刷地白', '刷地发白',
    '从牙缝里挤出', '恰在此时', '差点笑出声', '慢条斯理', '差点乐出声', '双腿一软', '双膝一软',
    '手抖得像筛糠', '筛糠', '嘴角弯起', '唇角弯起', '嘴角弯出', '嘴角扬起', '唇角扬起',
    '心头一震', '心头一颤', '心头一紧', '心头一跳', '心里咯噔', '咯噔一跳', '七上八下', '骨节咔咔',
)
AI_COLLAPSED_NAMES = ('陆沉', '林渊', '沈砚', '苏清雪', '顾霆琛', '老周', '老许', '建国', '德海', '阿彪')
SYMMETRIC_CLICHE_RE = re.compile(r'不是[^。！？\n]{1,20}而是|与其说[^。！？\n]{1,20}不如说')
FOURTH_WALL_RE = re.compile(r'第[一二三四五六七八九十百千万0-9]+[章卷]|上一幕|全书')


class WorkbenchError(Exception):
    pass


def parse_cn_int(token: str) -> int | None:
    token = token.strip()
    if not token:
        return None
    if token.isascii() and token.isdigit():
        return int(token)
    if all(ch in _CN_DIGITS for ch in token):
        val = 0
        for ch in token:
            val = val * 10 + _CN_DIGITS[ch]
        return val
    total, section, num = 0, 0, 0
    has_num = False
    seen_zero = False
    seen_wan = False
    last_unit = 10**9
    for ch in token:
        if ch in _CN_DIGITS:
            d = _CN_DIGITS[ch]
            if d == 0:
                if seen_zero or has_num or (total == 0 and section == 0):
                    return None
                seen_zero = True
            else:
                if has_num:
                    return None
                num = d
                has_num = True
                seen_zero = False
        elif ch in _CN_UNITS:
            unit = _CN_UNITS[ch]
            if unit == 10000:
                if seen_wan or seen_zero or (section == 0 and not has_num):
                    return None
                total += (section + num) * unit
                section, num = 0, 0
                has_num = False
                seen_wan = True
                last_unit = 10000
            else:
                if unit >= last_unit:
                    return None
                if not has_num:
                    if unit == 10 and (not seen_zero or total > 0 or section > 0):
                        num = 1
                        seen_zero = False
                    else:
                        return None
                section += num * unit
                num = 0
                has_num = False
                last_unit = unit
        else:
            return None
    if seen_zero:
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
            text = raw.decode(encoding)
            if '\r' in text:
                text = text.replace('\r\n', '\n').replace('\r', '\n')
            return text, encoding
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
        raise WorkbenchError(f'路径不在作品目录内：{out_arg}（如需导出至外部目录请加 --allow-outside）')
    return dest


def _parse_yaml_scalar(val: str) -> str:
    if val and val[0] in ('"', "'") and len(val) >= 2:
        if val[0] == '"':
            out: list[str] = []
            esc = False
            for ch in val[1:]:
                if esc:
                    out.append(ch)
                    esc = False
                elif ch == '\\':
                    esc = True
                elif ch == '"':
                    break
                else:
                    out.append(ch)
            return ''.join(out)
        end = val.find("'", 1)
        return val[1:end] if end != -1 else val[1:]
    cm = re.search(r'[ \t]#', val)
    if cm:
        return val[:cm.start()].strip()
    return '' if val.startswith('#') else val


def load_book_config(book: Path, *, disabled: bool = False) -> dict[str, Any]:
    if disabled:
        return {}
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
        cfg[key] = int(val) if (val.isascii() and val.isdigit()) else val
        if key == 'published_chapter' and isinstance(cfg[key], str):
            pm = re.fullmatch(r'C?(\d{1,5})', val, re.I)
            if pm:
                cfg[key] = int(pm[1])
    return cfg


def resolve_chapters_dir(args, cfg: dict[str, Any]) -> str:
    if getattr(args, 'dir', None):
        return args.dir.strip()
    return str(cfg.get('chapters_dir') or '').strip() or '正文'


def is_default_chapters_dir(args, cfg: dict[str, Any], directory: str) -> bool:
    if not getattr(args, 'dir', None):
        return True
    default_dir = str(cfg.get('chapters_dir') or '').strip() or '正文'
    return Path(directory) == Path(default_dir)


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
        raise WorkbenchError('章号从 1 开始，范围须按升序填写')
    return a, b


def short_ranges(nums) -> str:
    runs: list[list[int]] = []
    for n in sorted(set(nums)):
        if runs and runs[-1][1] + 1 == n:
            runs[-1][1] = n
        else:
            runs.append([n, n])
    return '、'.join(cid(a) if a == b else f'{cid(a)}-{cid(b)}' for a, b in runs)


def scan_chapters(
    book: Path,
    directory: str,
    selected: str | None,
    *,
    start_from_one: bool = True,
    allow_empty: bool = False,
) -> tuple[dict[int, Path], list[int], str]:
    """Fast os.scandir chapter discovery; calls resolve() only for symlinks."""
    folder = in_book(book, directory)
    if not folder.is_dir():
        raise WorkbenchError(f'稿件目录不存在：{directory}')
    folder_rel = folder.relative_to(book).as_posix()
    found: dict[int, Path] = {}
    ignored: list[str] = []

    with os.scandir(folder) as it:
        entries = sorted(it, key=lambda e: e.name)

    for entry in entries:
        name = entry.name
        dot = name.rfind('.')
        if dot <= 0 or name[dot:].lower() not in ('.md', '.txt'):
            continue
        if entry.is_symlink():
            p = in_book(book, entry.path)
            if not p.is_file():
                continue
        else:
            if not entry.is_file(follow_symlinks=False):
                continue
            p = Path(entry.path)

        m = CHAPTER.fullmatch(name[:dot])
        n = parse_cn_int(m[1] or m[2] or m[3]) if m else None
        if n is None:
            ignored.append(name)
            continue
        if n == 0:
            raise WorkbenchError(
                f'章号 0 不纳入章节序列：{name}（楔子/序章请改用不含章号的文件名如 楔子.md，或并入 C001）'
            )
        if n in found:
            raise WorkbenchError(f'重复章号：{name} 与 {found[n].name} 均为 {cid(n)}')
        found[n] = p

    if ignored:
        print('未识别章号（未纳入）：' + '、'.join(ignored), file=sys.stderr)
    if not found and not selected:
        if allow_empty:
            return {}, [], folder_rel
        raise WorkbenchError(f'{directory} 没有可识别的章节文件')
    lo, hi = span(selected) if selected else ((1 if start_from_one else min(found)), max(found))
    selected_map = {n: found[n] for n in sorted(found) if lo <= n <= hi}
    missing = [n for n in range(lo, hi + 1) if n not in found]
    return selected_map, missing, folder_rel


def plain_title_ok(title: str, separated: bool) -> bool:
    t = title.strip()
    if len(t) > 30 or _TITLE_SENTENCE_PUNCT.search(t) or t.endswith(('，', '、', ',')):
        return False
    if not separated and (_TITLE_UNSEP_PUNCT.search(t) or t.startswith(_TITLE_PROSE_LEAD)):
        return False
    return True


def split_title(text: str) -> tuple[str, str, int]:
    pos, line_no, n = 0, 1, len(text)
    while pos <= n:
        nl = text.find('\n', pos)
        line = text[pos:] if nl == -1 else text[pos:nl]
        stripped = line.strip()
        if not stripped:
            if nl == -1:
                break
            pos = nl + 1
            line_no += 1
            continue
        m = TITLE.match(line)
        if m:
            rest = '' if nl == -1 else text[nl + 1:]
            if stripped.startswith('#'):
                return (m.group(1) or '').strip(), rest, line_no + 1
            title_txt = (m.group(2) or '').strip()
            separated = m.start(2) == 0 or line[m.start(2) - 1] not in '章回'
            if len(stripped) <= 45 and plain_title_ok(title_txt, separated):
                return title_txt, rest, line_no + 1
        bm = BARE_H1_TITLE.match(line)
        if bm:
            title_txt = bm.group(1).strip()
            if title_txt and len(title_txt) <= 45 and '。' not in title_txt and '……' not in title_txt:
                rest = '' if nl == -1 else text[nl + 1:]
                return title_txt, rest, line_no + 1
        break
    return '', text, 1


def count_han(text: str) -> int:
    return len(text) - len(HAN_RUN.sub('', text))


def count_han_and_fanqie(text: str) -> tuple[int, int]:
    """Single-pass dual count exploiting HAN ⊂ FANQIE_CHAR."""
    rem = HAN_RUN.sub('', text)
    han = len(text) - len(rem)
    fq = han + len(rem) - len(EXTRA_FQ_RUN.sub('', rem))
    return han, fq


def split_markdown_sections(text: str, level: int = 3) -> list[tuple[str, str]]:
    """Split markdown text into (heading_title, full_section_text) for exact heading level."""
    prefix = '#' * level + ' '
    higher = tuple('#' * lv + ' ' for lv in range(1, level))
    sections: list[tuple[str, str]] = []
    cur_title: str | None = None
    buf: list[str] = []
    for line in text.split('\n'):
        if line.startswith(prefix):
            if cur_title is not None:
                sections.append((cur_title, '\n'.join(buf).strip()))
            cur_title = line[len(prefix):].strip()
            buf = [line]
        elif line.startswith(higher):
            if cur_title is not None:
                sections.append((cur_title, '\n'.join(buf).strip()))
                cur_title = None
                buf = []
        elif cur_title is not None:
            buf.append(line)
    if cur_title is not None:
        sections.append((cur_title, '\n'.join(buf).strip()))
    return sections


def extract_h2_section(text: str, *keywords: str) -> str:
    for kw in keywords:
        for title, body in split_markdown_sections(text, level=2):
            if kw in title:
                return body
    return ''
