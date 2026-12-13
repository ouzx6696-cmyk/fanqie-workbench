"""Safe filesystem primitives: encoding detection, path/symlink guards, atomic writes, and SHA-256."""
from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path

from .rules import HAN_RUN

ROOT = Path(__file__).resolve().parents[2]
MAX_FILE_BYTES = 200 * 1024 * 1024  # 200 MB safety guard
PROTECTED_BOOK_DIRS = ('正文', '草稿', '设定', '记忆', '大纲', '参考')
PROTECTED_NON_PROSE_DIRS = ('设定', '记忆', '大纲', '参考', '导出')
_INVISIBLE_CHARS_RE = re.compile(r'[\ufeff\u200b\u200c\u200d\u2060]')


class WorkbenchError(Exception):
    def __init__(self, message: str, *, code: str = 'error', exit_code: int = 2) -> None:
        super().__init__(message)
        self.code = code
        self.exit_code = exit_code


def clean_invisible(text: str) -> str:
    """Remove mid-file BOM and zero-width characters."""
    if '\ufeff' in text or '\u200b' in text or '\u200c' in text or '\u200d' in text or '\u2060' in text:
        return _INVISIBLE_CHARS_RE.sub('', text)
    return text


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def short_sha(text: str) -> str:
    return hashlib.sha256(text.encode('utf-8')).hexdigest()[:12]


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

    # 4) Sparse bad-byte recovery for otherwise valid UTF-8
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


def assert_no_symlink(book: Path, raw_arg: str | Path, *, action: str = '操作') -> Path:
    """Check raw unresolved path for symlinks before resolution."""
    raw_p = Path(raw_arg).expanduser()
    unresolved = raw_p if raw_p.is_absolute() else (book / raw_p)
    if unresolved.is_symlink():
        raise WorkbenchError(f'禁止通过符号链接{action}：{raw_arg}', code='symlink_blocked', exit_code=2)
    return unresolved


def in_book(book: Path, relative: str | Path) -> Path:
    path = (book / relative).resolve()
    if not path.is_relative_to(book) or path.is_relative_to(ROOT):
        raise WorkbenchError(f'路径不在作品目录内：{relative}', code='path_outside_book', exit_code=2)
    return path


def resolve_drafts_dest(book: Path, raw_arg: str | Path, *, label: str, code: str = 'invalid_dest') -> Path:
    """Resolve and guard a write destination strictly inside 作品目录/草稿/."""
    assert_no_symlink(book, raw_arg, action=f'写入{label}')
    dest = in_book(book, raw_arg)
    drafts_root = (book / '草稿').resolve()
    if not dest.is_relative_to(drafts_root) or dest == drafts_root:
        raise WorkbenchError(f'{label}仅允许写入作品目录 草稿/ 下：{raw_arg}', code=code, exit_code=2)
    if dest.is_dir():
        raise WorkbenchError(f'目标{label}路径被同名目录占用：{raw_arg}', code='path_conflict', exit_code=2)
    return dest


def assert_writable_chapter_dir(book: Path, raw_dir: str, *, cmd_label: str) -> Path:
    """Resolve and guard a writable chapter directory inside book (forbidding root and non-prose dirs)."""
    assert_no_symlink(book, raw_dir, action=f'写入{cmd_label}目录')
    target_dir = in_book(book, raw_dir)
    if target_dir.resolve() == book.resolve() or any(
        target_dir.is_relative_to((book / name).resolve()) for name in PROTECTED_NON_PROSE_DIRS
    ):
        raise WorkbenchError(f'{cmd_label}目标目录不能指向作品根目录或非正文目录：{raw_dir}', code='invalid_dest', exit_code=2)
    if target_dir.exists() and not target_dir.is_dir():
        raise WorkbenchError(f'{cmd_label}目标不是目录：{raw_dir}', code='path_conflict', exit_code=2)
    return target_dir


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


def atomic_write_bytes(dest: Path, data: bytes) -> None:
    """Atomically write bytes to dest via pid-scoped temp file + os.replace."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(f'.{dest.name}.{os.getpid()}.tmp')
    tmp_created = False
    try:
        with tmp.open('xb') as f:
            tmp_created = True
            f.write(data)
        os.replace(tmp, dest)
        tmp_created = False
    finally:
        if tmp_created:
            tmp.unlink(missing_ok=True)


def atomic_write_text(dest: Path, content: str) -> None:
    """Atomically write UTF-8 LF text to dest."""
    if '\r' in content:
        content = content.replace('\r\n', '\n').replace('\r', '\n')
    atomic_write_bytes(dest, content.encode('utf-8'))
