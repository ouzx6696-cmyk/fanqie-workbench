"""Shared primitives: encodings, path guards, Chinese numerals, chapter scan, and dual counts."""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from typing import Any

from .rules import BOOK_CONFIG_KEYS, CHAPTER_WORDS_TOLERANCE

VERSION = '6.2.0'
SCHEMA_VERSION = '6.2'
ROOT = Path(__file__).resolve().parents[2]
MAX_FILE_BYTES = 200 * 1024 * 1024  # 200 MB safety guard

HAN_RUN = re.compile(
    r'[\u3007\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U0002fa1f\U00030000-\U000323af]+'
)
_EXTRA_FQ_SPEC = r'\u3001-\u303f\uff01-\uff5e0-9A-Za-z—…·“”‘’「」『』《》〈〉【】（）().,!?;:\-\'"'
EXTRA_FQ_RUN = re.compile(rf'[{_EXTRA_FQ_SPEC}]+')
SEPARATOR_LINE_RE = re.compile(r'^[ \t]*([-=*_~])\1{9,}[ \t]*$', re.M)
_INVISIBLE_CHARS_RE = re.compile(r'[\ufeff\u200b\u200c\u200d\u2060]')
_FULLWIDTH_DIGITS = str.maketrans('０１２３４５６７８９', '0123456789')

CN_NUM_CHARS = r'零〇一二两三四五六七八九十百千万廿卅壹贰叁肆伍陆柒捌玖拾佰仟萬'
_DATE_OR_DECIMAL_STEM_RE = re.compile(r'^(?:\d{4}[-_]\d{2}(?:[-_]\d{2})?(?:\b|\D)|\d+\.\d+)')
_BACKUP_STEM_RE = re.compile(r'(?:^|[\s_\-])(?:旧版|备份|副本|backup|old|bak|copy)(?:$|[\s_\-\d])', re.I)

CHAPTER = re.compile(
    rf'^(?:'
    rf'(?:(?:第\s*[{CN_NUM_CHARS}0-9]+\s*卷|卷\s*[{CN_NUM_CHARS}0-9]+|v(?:ol)?\.?\s*[0-9]+)[\s_\-—:：]+)?'
    rf'(?:C([0-9]{{1,5}})(?:[\s_：:、.\-].*)?|([0-9]{{1,5}})(?:[\s_：:、\-]+\D.*)?|第\s*([0-9]{{1,5}}|[{CN_NUM_CHARS}]+)\s*(?:[章节].*|回(?:[\s_：:、.\-].*)?))'
    rf'|[\[\【]C?([0-9]{{1,5}})[\]\】](?:.*)?)$',
    re.I,
)
TITLE = re.compile(
    rf'^\s*(?:#{{1,6}}\s*(?:C([0-9]{{1,5}})(?!\d)\s*[:：、.\-]?\s*|第\s*([0-9]{{1,5}}|[{CN_NUM_CHARS}]+)\s*(?:章(?:\s*[:：、.\-]\s*|\s+|(?![程节宗案法礼规的了着过]))|节(?:\s*[:：、.\-]\s*|\s+|$)|回(?:\s*[:：、.\-]\s*|\s+|$)))(.*)|'
    rf'(?:C([0-9]{{1,5}})(?!\d)(?:\s*[:：、.\-]\s*|\s+|$)|第\s*([0-9]{{1,5}}|[{CN_NUM_CHARS}]+)\s*(?:章(?!程|节|宗|案|法|礼|规)(?:\s*[:：、.\-]\s*|\s*)|回(?:\s*[:：、.\-]\s*|\s+|$)))(.*))$',
    re.I,
)
BARE_H1_TITLE = re.compile(r'^\s*#\s+(.+?)\s*$')
CHAPTER_SPAN_RE = re.compile(r'^\s*C?([0-9]{1,5})(?:\s*[-–~～]\s*C?([0-9]{1,5}))?\s*$', re.I)
SUFFIX_CHAPTER_STEM_RE = re.compile(r'^C0*([1-9]\d{0,4})(?:[b-z]|_[2-9]\d*)$', re.I)
_CHAPTER_WORDS_RANGE_RE = re.compile(r'^([0-9]{1,6})\s*[-–~～]\s*([0-9]{1,6})$')
SCENE_BREAK_RE = re.compile(r'^\s*(?:(?:[*＊]\s*){3,}|(?:-\s*){3,}|(?:※\s*)+|—{4,}|={4,}|~{4,})\s*$')
RESIDUE = re.compile(
    r'<!--|^\s*(?:```|~~~)|(?-i:(?<![A-Za-z0-9_])(?:TODO|TBD|FIXME)(?![A-Za-z0-9_]))'
    r'|【\s*(?:待补|待写|待续|待修改|施工|占位)[^】]*】|\[\s*(?:待补|待写|占位)[^\]]*\]'
    r'|\ufffd|<\s*i\s+class\s*=|<\s*/\s*i\s*>',
    re.I | re.M,
)
_ITALIC_LEAK_PAT = r'(?<!\*)\*(?!\s|\*)[^*\n]{2,120}(?<!\s|\*)\*(?!\*)'
INLINE_MARKDOWN_LEAK_RE = re.compile(rf'`[^`\n]+`|^\s*#{{1,6}}\s+\S|^\s*[-*+]\s+\S|{_ITALIC_LEAK_PAT}')
INLINE_MD_M_RE = re.compile(rf'`[^`\n]+`|^\s*#{{1,6}}\s+\S|^\s*[-*+]\s+\S|{_ITALIC_LEAK_PAT}', re.M)
BOLD = re.compile(r'\*\*[^*\n]+\*\*|__[^_\n]+__')

_TITLE_SENTENCE_PUNCT = re.compile(r'[。；…;]')
_TITLE_UNSEP_PUNCT = re.compile(r'[！？!?，、,]')
_TITLE_PROSE_LEAD = tuple('的了着过是也都就又还里中前后时完写看说到讲')
_PLAIN_BARE_C_SHORT_RE = re.compile(r'^C[0-9]{1,2}(?!\d)', re.I)

PROTECTED_BOOK_DIRS = ('正文', '草稿', '设定', '记忆', '大纲', '参考')
_CN_DIGITS = {
    '零': 0, '〇': 0, '一': 1, '二': 2, '两': 2, '三': 3, '四': 4, '五': 5, '六': 6, '七': 7, '八': 8, '九': 9,
    '壹': 1, '贰': 2, '叁': 3, '肆': 4, '伍': 5, '陆': 6, '柒': 7, '捌': 8, '玖': 9,
}
_CN_UNITS = {'十': 10, '百': 100, '千': 1000, '万': 10000, '拾': 10, '佰': 100, '仟': 1000, '萬': 10000}
_CN_SPECIAL_TENS = {'廿': 20, '卅': 30}


class WorkbenchError(Exception):
    def __init__(self, message: str, *, code: str = 'error', exit_code: int = 2) -> None:
        super().__init__(message)
        self.code = code
        self.exit_code = exit_code


def normalize_digits(text: str) -> str:
    """Convert fullwidth ASCII digits ０-９ to ASCII 0-9 without altering superscripts like ²."""
    return text.translate(_FULLWIDTH_DIGITS)


def clean_invisible(text: str) -> str:
    """Remove mid-file BOM and zero-width characters."""
    if '\ufeff' in text or '\u200b' in text or '\u200c' in text or '\u200d' in text or '\u2060' in text:
        return _INVISIBLE_CHARS_RE.sub('', text)
    return text


def parse_cn_int(token: str) -> int | None:
    token = normalize_digits(token.strip())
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
        elif ch in _CN_SPECIAL_TENS:
            if 10 >= last_unit or has_num:
                return None
            section += _CN_SPECIAL_TENS[ch]
            seen_zero = False
            last_unit = 10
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
    # Colloquial omitted trailing unit: 一百五 -> 150, 二千五 -> 2500, 一万五 -> 15000
    if has_num and last_unit in (100, 1000, 10000):
        num *= last_unit // 10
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


def _gb2312_level1_ratio(text: str) -> tuple[int, float]:
    """Estimate fraction of Han characters falling in GB2312 Level-1 common range (0xB0-0xD7)."""
    sample = text[:50000]
    han_chars = ''.join(HAN_RUN.findall(sample))
    total = len(han_chars)
    if total == 0:
        return 0, 1.0
    common = 0
    for ch in han_chars:
        try:
            b = ch.encode('gb2312')
        except UnicodeEncodeError:
            continue
        if len(b) == 2 and 0xB0 <= b[0] <= 0xD7:
            common += 1
    return total, common / total


def read_with_encoding(path: Path) -> tuple[str, str]:
    size = path.stat().st_size
    if size > MAX_FILE_BYTES:
        raise WorkbenchError(
            f'文件过大（{size / (1024 * 1024):.1f} MB，上限 {MAX_FILE_BYTES // (1024 * 1024)} MB）：{path}',
            code='file_too_large',
            exit_code=2,
        )
    raw = path.read_bytes()

    # 1) Explicit UTF-16 BOM
    if raw.startswith((b'\xff\xfe', b'\xfe\xff')):
        try:
            text = raw.decode('utf-16')
            if '\r' in text:
                text = text.replace('\r\n', '\n').replace('\r', '\n')
            return clean_invisible(text), 'utf-16'
        except UnicodeDecodeError as exc:
            raise WorkbenchError(
                f'无法按 UTF-16 解码文件：{path}（首个坏字节偏移 {exc.start}）',
                code='encoding_error',
                exit_code=2,
            )

    # 2) Strict UTF-8 (with optional BOM)
    utf8_err_offset: int | None = None
    try:
        text = raw.decode('utf-8-sig')
        if '\r' in text:
            text = text.replace('\r\n', '\n').replace('\r', '\n')
        return clean_invisible(text), 'utf-8-sig'
    except UnicodeDecodeError as exc:
        utf8_err_offset = exc.start

    # 3) Strict GB18030 with Big5 mis-decode guard
    gb_err_offset: int | None = None
    try:
        gb_text = raw.decode('gb18030')
        han_cnt, l1_ratio = _gb2312_level1_ratio(gb_text)
        if han_cnt >= 20 and l1_ratio < 0.65:
            # Verify whether raw looks like Big5 or UTF-8 with sparse corruption
            rep_utf8 = raw.decode('utf-8-sig', errors='replace')
            bad_utf8 = rep_utf8.count('\ufffd')
            if bad_utf8 > 0 and bad_utf8 <= max(4, int(len(raw) * 0.0002)):
                if '\r' in rep_utf8:
                    rep_utf8 = rep_utf8.replace('\r\n', '\n').replace('\r', '\n')
                return clean_invisible(rep_utf8), 'utf-8-sig(recovered)'
            suspected = 'Big5'
            try:
                raw.decode('big5')
            except UnicodeDecodeError:
                suspected = 'Big5 / UTF-16 或损坏编码'
            raise WorkbenchError(
                f'无法可靠解码文件：{path}（GB18030 常用字占比仅 {l1_ratio * 100:.1f}%，疑似 {suspected}，请先转为 UTF-8）',
                code='encoding_error',
                exit_code=2,
            )
        if '\r' in gb_text:
            gb_text = gb_text.replace('\r\n', '\n').replace('\r', '\n')
        return clean_invisible(gb_text), 'gb18030'
    except UnicodeDecodeError as exc:
        gb_err_offset = exc.start

    # 4) Sparse bad-byte recovery for otherwise valid UTF-8 (< 0.01% or <= 2 bytes in small files)
    rep_text = raw.decode('utf-8-sig', errors='replace')
    bad_cnt = rep_text.count('\ufffd')
    if bad_cnt > 0 and bad_cnt <= max(4, int(len(raw) * 0.0002)):
        han_cnt, _ = _gb2312_level1_ratio(rep_text)
        if han_cnt > 0 or len(raw) < 200:
            if '\r' in rep_text:
                rep_text = rep_text.replace('\r\n', '\n').replace('\r', '\n')
            return clean_invisible(rep_text), 'utf-8-sig(recovered)'

    off_hint = f'UTF-8 首个坏字节偏移 {utf8_err_offset}' if utf8_err_offset is not None else ''
    if gb_err_offset is not None:
        off_hint = (off_hint + f'，GB18030 首个坏字节偏移 {gb_err_offset}').lstrip('，')
    raise WorkbenchError(
        f'无法解码文件：{path}（支持 UTF-8 / GB18030 / UTF-16；{off_hint}）',
        code='encoding_error',
        exit_code=2,
    )


def read(path: Path) -> str:
    text, _ = read_with_encoding(path)
    return text


def in_book(book: Path, relative: str | Path) -> Path:
    path = (book / relative).resolve()
    if not path.is_relative_to(book) or path.is_relative_to(ROOT):
        raise WorkbenchError(f'路径不在作品目录内：{relative}', code='path_outside_book', exit_code=2)
    return path


def resolve_export_dest(book: Path, out_arg: str | Path, allow_outside: bool = False) -> Path:
    raw_p = Path(out_arg).expanduser()
    dest = raw_p.resolve() if raw_p.is_absolute() else (book / raw_p).resolve()
    if dest.is_relative_to(ROOT):
        raise WorkbenchError(f'禁止写入 Skill 自身目录：{out_arg}', code='path_in_skill', exit_code=2)
    if not allow_outside and not dest.is_relative_to(book):
        raise WorkbenchError(
            f'路径不在作品目录内：{out_arg}（如需导出至外部目录请加 --allow-outside）',
            code='path_outside_book',
            exit_code=2,
        )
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


def parse_ignore_names(*parts: str) -> set[str]:
    """Parse comma/space/semicolon-separated ignore_names (tolerating optional YAML [...] brackets and quotes)."""
    names: set[str] = set()
    for part in parts:
        s = (part or '').strip()
        if s.startswith('[') and s.endswith(']'):
            s = s[1:-1]
        for tok in re.split(r'[、,，;\s]+', s):
            cleaned = tok.strip().strip('"').strip("'").strip()
            if cleaned:
                names.add(cleaned)
    return names


def is_ignored_ai_name(name: str, ignored: set[str]) -> bool:
    """Exact match, or suffix match strictly for the Xiaoman family when '小满' is explicitly ignored."""
    return name in ignored or (name.endswith('小满') and '小满' in ignored)


def load_book_config(book: Path, *, disabled: bool = False) -> dict[str, Any]:
    if disabled:
        return {}
    cfg_path = book / 'book.yaml'
    if not cfg_path.is_file():
        return {}
    cfg: dict[str, Any] = {}
    nested_indent: int | None = None
    indented_keys: list[str] = []
    for raw_line in read(cfg_path).split('\n'):
        stripped = raw_line.strip()
        if not stripped or stripped.startswith('#'):
            continue
        indent = len(raw_line) - len(raw_line.lstrip(' \t'))
        if nested_indent is not None:
            if indent > nested_indent:
                continue
            nested_indent = None
        if ':' not in stripped:
            continue
        key, raw_val = stripped.split(':', 1)
        key = key.strip()
        if not key:
            continue
        raw_s = raw_val.strip()
        cm = re.search(r'[ \t]#', raw_s)
        raw_clean = '' if raw_s.startswith('#') else (raw_s[:cm.start()].strip() if cm else raw_s)
        if key not in BOOK_CONFIG_KEYS:
            if raw_clean == '':
                nested_indent = indent
            continue
        if indent > 0 and key not in indented_keys:
            indented_keys.append(key)
        val = _parse_yaml_scalar(raw_s)
        norm_val = normalize_digits(val)
        cfg[key] = int(norm_val) if (norm_val.isascii() and norm_val.isdigit()) else val
        if key == 'published_chapter' and isinstance(cfg[key], str):
            pm = re.fullmatch(r'C?([0-9]{1,5})', norm_val, re.I)
            if pm:
                cfg[key] = int(pm[1])
    if indented_keys:
        print(
            f'book.yaml 提示：顶层键 {"、".join(indented_keys)} 存在前导空格，已自动容错读取，建议左对齐。',
            file=sys.stderr,
        )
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
    stem = normalize_digits(path.stem)
    if _DATE_OR_DECIMAL_STEM_RE.match(stem) or _BACKUP_STEM_RE.search(stem):
        return None
    match = CHAPTER.fullmatch(stem)
    if not match:
        return None
    return parse_cn_int(match[1] or match[2] or match[3] or match[4])


def parse_chapter_words_band(raw_val: Any) -> tuple[int, int, str] | None:
    """Parse book.yaml chapter_words as single positive int (±30% band) or 'min-max' range."""
    if isinstance(raw_val, bool):
        return None
    if isinstance(raw_val, int):
        if raw_val <= 0:
            return None
        lo = int(raw_val * (1.0 - CHAPTER_WORDS_TOLERANCE))
        hi = int(raw_val * (1.0 + CHAPTER_WORDS_TOLERANCE))
        return lo, hi, f'{raw_val} ±30%'
    if isinstance(raw_val, str):
        s = normalize_digits(raw_val).strip()
        if not s:
            return None
        if s.isascii() and s.isdigit():
            val = int(s)
            if val <= 0:
                return None
            lo = int(val * (1.0 - CHAPTER_WORDS_TOLERANCE))
            hi = int(val * (1.0 + CHAPTER_WORDS_TOLERANCE))
            return lo, hi, f'{val} ±30%'
        m = _CHAPTER_WORDS_RANGE_RE.fullmatch(s)
        if m:
            lo, hi = int(m[1]), int(m[2])
            if 0 < lo <= hi:
                return lo, hi, f'{lo}-{hi}'
    return None


def find_suffix_chapter_files(
    folder: Path, lo: int | None = None, hi: int | None = None
) -> list[str]:
    """Detect split duplicate-suffix chapter files (e.g. C002b.md) in folder."""
    if not folder.is_dir():
        return []
    found: list[str] = []
    with os.scandir(folder) as it:
        for entry in sorted(it, key=lambda e: e.name):
            name = entry.name
            dot = name.rfind('.')
            if dot <= 0 or name[dot:].lower() not in ('.md', '.txt'):
                continue
            if not entry.is_file(follow_symlinks=True):
                continue
            stem = normalize_digits(name[:dot])
            m = SUFFIX_CHAPTER_STEM_RE.fullmatch(stem)
            if not m:
                continue
            n = int(m[1])
            if lo is not None and n < lo:
                continue
            if hi is not None and n > hi:
                continue
            found.append(name)
    return found


def cid(n: int) -> str:
    return f'C{n:03d}'


def span(value: str) -> tuple[int, int]:
    norm = normalize_digits(value)
    m = CHAPTER_SPAN_RE.fullmatch(norm)
    if not m:
        raise WorkbenchError(f'无效章号：{value}（例如 C001-C010）', code='invalid_span', exit_code=2)
    a, b = int(m[1]), int(m[2] or m[1])
    if not 1 <= a <= b:
        raise WorkbenchError('章号从 1 开始，范围须按升序填写', code='invalid_span', exit_code=2)
    return a, b


def range_list(nums) -> list[str]:
    runs: list[list[int]] = []
    for n in sorted(set(nums)):
        if runs and runs[-1][1] + 1 == n:
            runs[-1][1] = n
        else:
            runs.append([n, n])
    return [cid(a) if a == b else f'{cid(a)}-{cid(b)}' for a, b in runs]


def short_ranges(nums) -> str:
    return '、'.join(range_list(nums))


def scan_chapters(
    book: Path,
    directory: str,
    selected: str | None,
    *,
    start_from_one: bool = True,
    allow_empty: bool = False,
    quiet_ignored: bool = False,
) -> tuple[dict[int, Path], list[int], str]:
    """Fast os.scandir chapter discovery; calls resolve() only for symlinks."""
    folder = in_book(book, directory)
    if not folder.is_dir():
        raise WorkbenchError(f'稿件目录不存在：{directory}', code='dir_not_found', exit_code=2)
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

        stem = normalize_digits(name[:dot])
        if _DATE_OR_DECIMAL_STEM_RE.match(stem) or _BACKUP_STEM_RE.search(stem):
            ignored.append(name)
            continue
        m = CHAPTER.fullmatch(stem)
        n = parse_cn_int(m[1] or m[2] or m[3] or m[4]) if m else None
        if n is None:
            ignored.append(name)
            continue
        if n == 0:
            ignored.append(name)
            if not quiet_ignored:
                print(
                    f'章号 0 已跳过（未纳入章节序列）：{name}（楔子/序章建议命名为 楔子.md）',
                    file=sys.stderr,
                )
            continue
        if n in found:
            raise WorkbenchError(
                f'重复章号：{name} 与 {found[n].name} 均为 {cid(n)}',
                code='duplicate_chapter',
                exit_code=1,
            )
        found[n] = p

    if ignored and not quiet_ignored:
        print('未识别章号（未纳入）：' + '、'.join(ignored), file=sys.stderr)
    if not found and not selected:
        if allow_empty:
            return {}, [], folder_rel
        raise WorkbenchError(f'{directory} 没有可识别的章节文件', code='no_chapters', exit_code=1)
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


def split_title_with_num(text: str, *, expected_n: int | None = None) -> tuple[str, str, int, int | None]:
    """Return (title_text, body_text, body_start_line_no, parsed_heading_chapter_num)."""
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
        norm_line = normalize_digits(line)
        norm_stripped = norm_line.strip()
        m = TITLE.match(norm_line)
        if m:
            rest = '' if nl == -1 else text[nl + 1:]
            if norm_stripped.startswith('#'):
                parsed_n = parse_cn_int(m.group(1) or m.group(2))
                return (m.group(3) or '').strip(), rest, line_no + 1, parsed_n
            parsed_n = parse_cn_int(m.group(4) or m.group(5))
            title_txt = (m.group(6) or '').strip()
            separated = m.start(6) == 0 or norm_line[m.start(6) - 1] not in '章回'
            if expected_n is not None:
                if parsed_n == expected_n:
                    if separated and len(norm_stripped) <= 60:
                        return title_txt, rest, line_no + 1, parsed_n
                    if not separated and len(norm_stripped) <= 45 and plain_title_ok(title_txt, False):
                        return title_txt, rest, line_no + 1, parsed_n
                # Plain line whose chapter number disagrees with filename is prose (e.g. C3 货架), not a heading
                break
            if (
                len(norm_stripped) <= 45
                and not _PLAIN_BARE_C_SHORT_RE.match(norm_stripped)
                and plain_title_ok(title_txt, separated)
            ):
                return title_txt, rest, line_no + 1, parsed_n
        bm = BARE_H1_TITLE.match(line)
        if bm:
            title_txt = bm.group(1).strip()
            if title_txt and len(title_txt) <= 60:
                rest = '' if nl == -1 else text[nl + 1:]
                return title_txt, rest, line_no + 1, None
        break
    return '', text, 1, None


def split_title(text: str, *, expected_n: int | None = None) -> tuple[str, str, int]:
    title_txt, body, offset, _ = split_title_with_num(text, expected_n=expected_n)
    return title_txt, body, offset


def count_han(text: str) -> int:
    return len(text) - len(HAN_RUN.sub('', text))


def count_han_and_fanqie(text: str) -> tuple[int, int]:
    """Single-pass dual count exploiting HAN ⊂ FANQIE_CHAR; excludes pure separator lines."""
    cleaned = SEPARATOR_LINE_RE.sub('', text)
    rem = HAN_RUN.sub('', cleaned)
    han = len(cleaned) - len(rem)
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
