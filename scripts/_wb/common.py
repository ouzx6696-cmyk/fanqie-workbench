"""Safe file I/O, Chinese chapter parsing, tolerant book.yaml config, and Markdown slicing."""
from __future__ import annotations

import os
from pathlib import Path
import re
from typing import Any

from .rules import HAN_RUN

ROOT = Path(__file__).resolve().parents[2]
VERSION = '1.0.0-pro'
SCHEMA_VERSION = '1.0-pro'
MAX_FILE_BYTES = 200 * 1024 * 1024
VOLUME_RE = re.compile(r'##\s+第[^（(\n]*卷[^（(\n]*[（(]\s*C?(\d{1,5})\s*[-–~～]\s*C?(\d{1,5})\s*[）)]', re.I)
ACT_RE = re.compile(r'###\s*第[^\n（(]*[（(]\s*C?(\d{1,5})\s*[-–~～]\s*C?(\d{1,5})\s*[）)]', re.I)
_INVISIBLE_RE = re.compile(r'[\ufeff\u200b\u200c\u200d\u2060]')
_CN_DIGITS = {'零': 0, '〇': 0, '一': 1, '二': 2, '两': 2, '三': 3, '四': 4, '五': 5, '六': 6, '七': 7, '八': 8, '九': 9}
_CN_UNITS = {'十': 10, '百': 100, '千': 1000, '万': 10000}
_CH_STEM_RE = re.compile(r'^(?:[Cc]0*(\d+)|第\s*([0-9一二三四五六七八九十百千万零〇两]+)\s*章|0*(\d+)(?:[\s._-]|$))')
_HEADING_RE = re.compile(r'^(?:#+\s*)?第\s*([0-9一二三四五六七八九十百千万零〇两]+)\s*章(?:[\s：:．.、_-]*(.*))?$')
_SEP_LINE_RE = re.compile(r'^[\s\-=_*~—─…·•◆◇■□★☆]+$')


def prose_paragraphs(text: str) -> list[str]:
    """Return non-empty lines excluding pure decorative separator lines (e.g. '----')."""
    return [ln.strip() for ln in text.splitlines() if ln.strip() and not _SEP_LINE_RE.match(ln.strip())]


class WorkbenchError(Exception):
    def __init__(self, message: str, *, code: str = 'error', exit_code: int = 2) -> None:
        super().__init__(message)
        self.code = code
        self.exit_code = exit_code


def cid(n: int) -> str:
    return f'C{n:03d}' if n < 1000 else f'C{n}'


def normalize_digits(s: str) -> str:
    return s.translate(str.maketrans('０１２３４５６７８９', '0123456789'))


def parse_cn_int(token: str) -> int | None:
    s = normalize_digits((token or '').strip())
    if not s:
        return None
    if s.isascii() and s.isdigit():
        return int(s) if len(s) <= 12 else None
    if len(s) >= 2 and all(ch in _CN_DIGITS for ch in s):
        return int(''.join(str(_CN_DIGITS[ch]) for ch in s))
    total = sec = num = 0
    last_unit = 0
    saw_zero = False
    for ch in s:
        if ch in _CN_DIGITS:
            d = _CN_DIGITS[ch]
            if d == 0:
                saw_zero = True
                last_unit = 0
            else:
                num = d
        elif ch in _CN_UNITS:
            unit = _CN_UNITS[ch]
            if unit == 10000:
                total += (sec + num) * 10000
                sec = num = 0
            else:
                sec += (num or (1 if unit == 10 and sec == 0 else 0)) * unit
                num = 0
            last_unit = unit
            saw_zero = False
        else:
            return None
    if num and not saw_zero and last_unit >= 100:
        num *= last_unit // 10
    return total + sec + num


def chinese_num(n: int) -> str:
    if n <= 0 or n >= 100000:
        return str(n)
    digits = '零一二三四五六七八九'
    units = ['', '十', '百', '千', '万']
    s = str(n)
    out = ''
    zero = False
    for i, ch in enumerate(s):
        d = int(ch)
        pos = len(s) - 1 - i
        if d == 0:
            zero = True
        else:
            if zero and out:
                out += '零'
            zero = False
            if not (d == 1 and pos == 1 and not out):
                out += digits[d]
            out += units[pos]
    return out


def assert_book_outside_skill(book: Path) -> Path:
    resolved = book.expanduser().resolve()
    skill_resolved = ROOT.resolve()
    if resolved == skill_resolved or skill_resolved in resolved.parents or resolved in skill_resolved.parents:
        raise WorkbenchError('作品目录必须放在技能目录之外', code='book_inside_skill', exit_code=2)
    return resolved


def in_book(book: Path, rel: str | Path) -> Path:
    base = book.resolve()
    p = Path(rel)
    target = (p if p.is_absolute() else base / p).resolve()
    if target != base and base not in target.parents:
        raise WorkbenchError(f'路径越出作品目录：{rel}', code='path_escape', exit_code=2)
    return target


def assert_no_symlink(book: Path, rel: str | Path) -> None:
    cur = book
    for part in Path(rel).parts:
        cur = cur / part
        if cur.is_symlink():
            raise WorkbenchError(f'拒绝写入符号链接路径：{rel}', code='symlink_forbidden', exit_code=2)


def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f'.{path.name}.tmp.{os.getpid()}')
    try:
        with tmp.open('w', encoding='utf-8', newline='\n') as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


def _gb2312_ratio(text: str) -> tuple[int, float]:
    chars = ''.join(HAN_RUN.findall(text[:40000]))
    if not chars:
        return 0, 1.0
    common = 0
    for ch in chars:
        try:
            b = ch.encode('gb2312')
            if len(b) == 2 and 0xB0 <= b[0] <= 0xD7:
                common += 1
        except UnicodeEncodeError:
            pass
    return len(chars), common / len(chars)


def read_with_encoding(path: Path) -> tuple[str, str]:
    size = path.stat().st_size
    if size > MAX_FILE_BYTES:
        raise WorkbenchError(f'文件过大：{path}', code='file_too_large', exit_code=2)
    raw = path.read_bytes()
    if raw.startswith((b'\xff\xfe', b'\xfe\xff')):
        try:
            txt = raw.decode('utf-16')
            return _INVISIBLE_RE.sub('', txt.replace('\r\n', '\n').replace('\r', '\n')), 'utf-16'
        except UnicodeDecodeError as e:
            raise WorkbenchError(f'UTF-16 解码失败：{path}', code='encoding_error', exit_code=2) from e
    try:
        txt = raw.decode('utf-8-sig')
        return _INVISIBLE_RE.sub('', txt.replace('\r\n', '\n').replace('\r', '\n')), 'utf-8-sig'
    except UnicodeDecodeError:
        pass
    try:
        gb = raw.decode('gb18030')
        cnt, ratio = _gb2312_ratio(gb)
        if cnt >= 20 and ratio < 0.65:
            rep = raw.decode('utf-8-sig', errors='replace')
            bad = rep.count('\ufffd')
            if 0 < bad <= max(4, int(len(raw) * 0.0002)):
                return _INVISIBLE_RE.sub('', rep.replace('\r\n', '\n').replace('\r', '\n')), 'utf-8-sig(recovered)'
            raise WorkbenchError(f'编码疑似 Big5 或损坏，请先转 UTF-8：{path}', code='encoding_error', exit_code=2)
        return _INVISIBLE_RE.sub('', gb.replace('\r\n', '\n').replace('\r', '\n')), 'gb18030'
    except UnicodeDecodeError as e:
        rep = raw.decode('utf-8-sig', errors='replace')
        bad = rep.count('\ufffd')
        if 0 < bad <= max(4, int(len(raw) * 0.0002)):
            cnt, _ = _gb2312_ratio(rep)
            if cnt > 0 or len(raw) < 200:
                return _INVISIBLE_RE.sub('', rep.replace('\r\n', '\n').replace('\r', '\n')), 'utf-8-sig(recovered)'
        raise WorkbenchError(f'无法解码文件（支持 UTF-8 / GB18030 / UTF-16）：{path}', code='encoding_error', exit_code=2) from e


def read_text(path: Path) -> str:
    return read_with_encoding(path)[0]


def load_book_config(book: Path) -> dict[str, Any]:
    path = book / 'book.yaml'
    if not path.is_file():
        return {}
    cfg: dict[str, Any] = {}
    for raw in read_text(path).splitlines():
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        if ':' not in line:
            continue
        key, val = line.split(':', 1)
        key = key.strip()
        val = re.sub(r'\s+#.*$', '', val).strip().strip('"\'')
        if key in ('chapter_words', 'daily_target', 'published_chapter'):
            n = parse_cn_int(val)
            cfg[key] = n if n is not None else val
        else:
            cfg[key] = val
    return cfg


_PLACEHOLDER_PUNCT_RE = re.compile(r'[\s。.,，、；;：:！!？?…~—\-·()（）\[\]【】"\'“”‘’]+')
_PLACEHOLDER_WORDS = frozenset({
    '', '无', '暂无', '略', '待定', '待解', '待补', '未定', '待完善', '待填', '待续', '待补充', '占位', 'tbd', 'todo',
})


def is_placeholder(text: str) -> bool:
    """Return True if text is empty or a stripped placeholder token (ignoring whitespace/punctuation)."""
    cleaned = _PLACEHOLDER_PUNCT_RE.sub('', (text or '').strip()).lower()
    return cleaned in _PLACEHOLDER_WORDS


def parse_chapter_words(raw: Any) -> tuple[int, int, bool] | None:
    """Parse book.yaml chapter_words as (low, high, is_range) or None."""
    if raw is None or raw == '':
        return None
    if isinstance(raw, int):
        return (raw, raw, False) if 0 < raw <= 999999 else None
    s = normalize_digits(str(raw).strip())
    m = re.fullmatch(r'(\d{1,6})\s*[-–~～]\s*(\d{1,6})', s)
    if m:
        lo, hi = int(m.group(1)), int(m.group(2))
        return (lo, hi, True) if 0 < lo <= hi else None
    n = parse_cn_int(s)
    return (n, n, False) if n and 0 < n <= 999999 else None


def count_han(text: str) -> int:
    return sum(len(m) for m in HAN_RUN.findall(text))


def count_fanqie(text: str) -> int:
    return len(re.sub(r'\s+', '', text))


def chapter_number_from_stem(stem: str) -> int | None:
    m = _CH_STEM_RE.match(stem.strip())
    if not m:
        return None
    token = m.group(1) or m.group(2) or m.group(3)
    n = parse_cn_int(token)
    return n if n and n > 0 else None


def split_title(text: str, expected_n: int | None = None) -> tuple[str, str, int | None]:
    lines = text.splitlines()
    for idx, ln in enumerate(lines[:5]):
        s = ln.strip()
        if not s:
            continue
        m = _HEADING_RE.match(s)
        if m:
            n = parse_cn_int(m.group(1))
            title = (m.group(2) or '').strip().strip('#').strip()
            body = '\n'.join(lines[idx + 1:]).strip()
            return title, body, n
        if s.startswith('# '):
            body = '\n'.join(lines[idx + 1:]).strip()
            return s[2:].strip(), body, expected_n
        break
    return '', text.strip(), None


def parse_range(spec: str | None, available: list[int]) -> list[int]:
    if not spec or spec.strip().lower() in ('all', '全部'):
        return sorted(available)
    out: set[int] = set()
    for part in re.split(r'[,，\s]+', spec.strip()):
        if not part:
            continue
        m = re.fullmatch(r'C?(\d+)(?:[-~～]C?(\d+))?', normalize_digits(part), re.I)
        if not m:
            raise WorkbenchError(f'无效章节范围：{part}', code='invalid_range', exit_code=2)
        a = int(m.group(1))
        b = int(m.group(2)) if m.group(2) else a
        if a < 1 or b < a:
            raise WorkbenchError(f'无效章节区间：{part}', code='invalid_range', exit_code=2)
        out.update(range(a, b + 1))
    return sorted(out)


def scan_chapters(book: Path, rel_dir: str = '正文') -> tuple[dict[int, Path], dict[int, list[str]]]:
    folder = in_book(book, rel_dir)
    if not folder.is_dir():
        return {}, {}
    found: dict[int, list[Path]] = {}
    for p in sorted(folder.iterdir(), key=lambda x: x.name):
        if not p.is_file() or p.suffix.lower() not in ('.md', '.txt'):
            continue
        n = chapter_number_from_stem(p.stem)
        if n:
            found.setdefault(n, []).append(p)
    chapters = {n: ps[0] for n, ps in found.items()}
    dups = {n: [x.name for x in ps] for n, ps in found.items() if len(ps) > 1}
    return chapters, dups


def extract_h2(text: str, *keywords: str) -> str:
    for block in re.split(r'(?m)(?=^## )', text):
        head = block.partition('\n')[0]
        if head.startswith('## ') and any(k in head for k in keywords):
            return block.strip()
    return ''


_OUTLINE_SKIP_NAMES = frozenset({'幕次总结.md', '卷次总结.md'})


def iter_outline_files(book: Path) -> list[Path]:
    """Return sorted outline markdown files, skipping summary ledgers and hidden files."""
    outline_dir = book / '大纲'
    if not outline_dir.is_dir():
        return []
    return sorted(
        p for p in outline_dir.glob('*.md')
        if p.name not in _OUTLINE_SKIP_NAMES and not p.name.startswith('.')
    )


def split_sections(text: str, level: int = 3) -> list[tuple[str, str]]:
    prefix = '#' * level + ' '
    out: list[tuple[str, str]] = []
    for block in re.split(rf'(?m)(?=^#{{1,{level}}} )', text):
        if block.startswith(prefix):
            title, _, body = block.partition('\n')
            out.append((title[len(prefix):].strip(), body.strip()))
    return out
