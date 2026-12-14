"""Project lifecycle I/O commands: progressive non-overwriting init and streaming verified export."""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any

from .audit import inspect_chapter
from .common import (
    SCHEMA_VERSION,
    WorkbenchError,
    chinese,
    find_suffix_chapter_files,
    is_default_chapters_dir,
    load_book_config,
    range_list,
    resolve_chapters_dir,
    scan_chapters,
    short_ranges,
    split_title,
)
from .fs import PROTECTED_BOOK_DIRS, ROOT, assert_no_symlink, in_book, read, resolve_export_dest

_INIT_PLAN: dict[str, tuple[tuple[str, ...], tuple[tuple[str, str], ...]]] = {
    'seed': (
        ('设定', '大纲', '正文'),
        (
            ('book.yaml', 'book.yaml'),
            ('flavor.md', '设定/风味契约.md'),
            ('bible.md', '设定/作品设定.md'),
            ('cast.md', '设定/人物.md'),
            ('outline.md', '大纲/全书规划.md'),
        ),
    ),
    'serial': (
        ('设定', '大纲', '正文', '记忆', '导出'),
        (
            ('flavor.md', '设定/风味契约.md'),
            ('bible.md', '设定/作品设定.md'),
            ('cast.md', '设定/人物.md'),
            ('outline.md', '大纲/全书规划.md'),
            ('state.md', '记忆/状态账.md'),
            ('book.yaml', 'book.yaml'),
        ),
    ),
}


def cmd_init(book: Path, args) -> int:
    """Progressive, strictly non-overwriting project scaffolder from assets/templates/."""
    stage = args.stage
    dirs, file_pairs = _INIT_PLAN[stage]
    tpl_root = ROOT / 'assets' / 'templates'

    created_dirs: list[str] = []
    created_files: list[str] = []
    skipped_files: list[str] = []

    for d_rel in dirs:
        assert_no_symlink(book, d_rel, action='写入目录')
        d_path = in_book(book, d_rel)
        if d_path.exists():
            if not d_path.is_dir():
                raise WorkbenchError(f'目标目录被同名文件占用：{d_rel}', code='path_conflict', exit_code=2)
        else:
            if not args.dry_run:
                d_path.mkdir(parents=True, exist_ok=True)
            created_dirs.append(d_rel)

    for tpl_name, dst_rel in file_pairs:
        src_tpl = tpl_root / tpl_name
        if not src_tpl.is_file():
            raise WorkbenchError(f'缺少内置模板：{tpl_name}', code='missing_template', exit_code=2)
        assert_no_symlink(book, dst_rel, action='写入模板文件')
        dst = in_book(book, dst_rel)
        if dst.is_dir():
            raise WorkbenchError(f'目标文件被同名目录占用：{dst_rel}', code='path_conflict', exit_code=2)
        if dst.exists():
            skipped_files.append(dst_rel)
            continue
        if not args.dry_run:
            dst.parent.mkdir(parents=True, exist_ok=True)
            content = read(src_tpl)
            with dst.open('x', encoding='utf-8', newline='\n') as f:
                f.write(content)
        created_files.append(dst_rel)

    if getattr(args, 'json', False):
        print(json.dumps({
            'ok': True, 'schema_version': SCHEMA_VERSION, 'stage': stage,
            'dry_run': bool(args.dry_run), 'created_dirs': created_dirs,
            'created_files': created_files, 'skipped_files': skipped_files,
        }, ensure_ascii=False, indent=2))
        return 0

    tag = '预演' if args.dry_run else '已初始化'
    print(f'{tag}（阶段 {stage}）｜新建目录 {len(created_dirs)} 个｜新建文件 {len(created_files)} 个｜跳过已有 {len(skipped_files)} 个')
    if created_files:
        print('  新建：' + '、'.join(created_files))
    if skipped_files:
        print('  保留未动：' + '、'.join(skipped_files))
    return 0


def _collect_extra_files(folder: Path) -> tuple[list[Path], list[Path]]:
    front: list[Path] = []
    back: list[Path] = []
    for p in sorted(folder.iterdir(), key=lambda x: x.name):
        if not p.is_file() or p.suffix.lower() not in ('.md', '.txt'):
            continue
        if p.stem in ('楔子', '序章', '序言'):
            front.append(p)
        elif p.stem.startswith(('番外', '外传', '附录', '后记')):
            back.append(p)
    return front, back


_VOLUME_PREFACE_STEM_RE = re.compile(r'^卷\d+_卷首$')


def _find_unexported_volume_prefaces(folder: Path) -> list[str]:
    """Volume prefaces written by split (卷NN_卷首.md): export cannot place them, so block by name instead of dropping."""
    if not folder.is_dir():
        return []
    found: list[str] = []
    with os.scandir(folder) as it:
        for entry in it:
            name = entry.name
            dot = name.rfind('.')
            if dot <= 0 or name[dot:].lower() not in ('.md', '.txt'):
                continue
            if entry.is_file(follow_symlinks=True) and _VOLUME_PREFACE_STEM_RE.fullmatch(name[:dot]):
                found.append(name)
    return sorted(found)


def cmd_export(book: Path, args) -> int:
    want_json = bool(getattr(args, 'json', False))
    is_preview = bool(getattr(args, 'preview', False))
    is_dry_run = bool(getattr(args, 'dry_run', False))
    if want_json and is_preview:
        raise WorkbenchError('--json 与 --preview 不能同时使用', code='invalid_args', exit_code=2)

    cfg = load_book_config(book, disabled=getattr(args, 'no_config', False))
    directory = resolve_chapters_dir(args, cfg)
    ch_map, missing, _ = scan_chapters(
        book, directory, args.chapters,
        start_from_one=is_default_chapters_dir(args, cfg, directory, book=book),
        quiet_ignored=want_json,
    )
    if not ch_map:
        raise WorkbenchError('指定范围内无实际章节', code='no_chapters', exit_code=1)

    bad: list[int] = []
    hints: list[int] = []
    records: list[tuple[int, str, str]] = []
    for n, p in ch_map.items():
        raw_text = read(p)
        det = inspect_chapter(raw_text, expected_n=n)
        if det['hard']:
            bad.append(n)
        if det['hints']:
            hints.append(n)
        number = str(n) if args.number_format == 'arabic' else chinese(n)
        heading = f'第{number}章' + (f' {det["title"]}' if det['title'] else '')
        _, body, _ = split_title(raw_text, expected_n=n)
        records.append((n, heading, body.strip('\n')))

    bad_extras: list[dict[str, Any]] = []
    front_extras: list[tuple[str, str]] = []
    back_extras: list[tuple[str, str]] = []
    src_dir = in_book(book, directory)
    if getattr(args, 'include_extras', False):
        front_paths, back_paths = _collect_extra_files(src_dir)
        for ep in front_paths:
            ep_txt = read(ep)
            ep_det = inspect_chapter(ep_txt)
            if ep_det['hard']:
                bad_extras.append({'file': ep.name, 'hard': ep_det['hard']})
            front_extras.append((ep.stem, ep_txt.strip('\n')))
        for ep in back_paths:
            ep_txt = read(ep)
            ep_det = inspect_chapter(ep_txt)
            if ep_det['hard']:
                bad_extras.append({'file': ep.name, 'hard': ep_det['hard']})
            back_extras.append((ep.stem, ep_txt.strip('\n')))

    if args.chapters:
        suffix_files = find_suffix_chapter_files(src_dir, lo=min(ch_map), hi=max(ch_map))
    else:
        suffix_files = find_suffix_chapter_files(src_dir)
    unexported_suffix = [] if getattr(args, 'ignore_suffix', False) else suffix_files
    unexported_prefaces = _find_unexported_volume_prefaces(src_dir)
    has_blocking = bool(missing or bad or bad_extras or unexported_suffix or unexported_prefaces)

    if not want_json:
        if missing:
            print('缺章：' + short_ranges(missing), file=sys.stderr)
        if bad:
            print('空稿或疑似施工残留：' + short_ranges(bad), file=sys.stderr)
        if bad_extras:
            print('附加稿存在空稿或施工残留：' + '、'.join(x['file'] for x in bad_extras), file=sys.stderr)
        if unexported_suffix:
            print('存在未纳入导出的后缀副章（核留删后改名或加 --ignore-suffix）：' + '、'.join(unexported_suffix), file=sys.stderr)
        if unexported_prefaces:
            print('存在未纳入导出的卷首语（请先并入该卷首章，或移走该文件）：' + '、'.join(unexported_prefaces), file=sys.stderr)
        if hints:
            print('格式复核提示：' + short_ranges(hints), file=sys.stderr)

    dest: Path | None = None
    in_real_export_dir = False
    overwrite = getattr(args, 'overwrite', False)
    if not is_preview:
        assert_no_symlink(book, args.out, action='导出')
        raw_dest = Path(args.out).expanduser()
        dest = resolve_export_dest(book, args.out, allow_outside=getattr(args, 'allow_outside', False))
        if dest.suffix.lower() != '.txt' or dest.is_relative_to(src_dir):
            raise WorkbenchError('输出须为独立 TXT 文件，不能放在输入稿件目录内', code='invalid_dest', exit_code=2)
        if dest.is_relative_to(book) and any(dest.is_relative_to((book / name).resolve()) for name in PROTECTED_BOOK_DIRS):
            raise WorkbenchError('请将输出放在独立导出目录', code='invalid_dest', exit_code=2)
        export_dir_raw = book / '导出'
        in_real_export_dir = (
            not export_dir_raw.is_symlink()
            and dest.is_relative_to(export_dir_raw.resolve())
            and (raw_dest.is_absolute() or not any((book / part).is_symlink() for part in raw_dest.parts[:1]))
        )
        if overwrite and dest.exists() and not in_real_export_dir:
            raise WorkbenchError(
                f'--overwrite 仅允许覆盖作品目录 导出/ 下的旧导出文件；{dest} 已存在且不在真实 导出/ 内',
                code='overwrite_blocked', exit_code=2,
            )
        if dest.exists() and not overwrite:
            hint = '可加 --overwrite 覆盖或更换文件名' if in_real_export_dir else '请更换 --out 文件名或先移走已有文件'
            raise WorkbenchError(f'目标文件已存在：{dest}（{hint}）', code='file_exists', exit_code=2)

    def _stream(writer) -> None:
        first = True
        for name, txt in front_extras:
            if not first:
                writer('\n\n')
            writer(txt if txt.lstrip().startswith('#') else f'{name}\n\n{txt}')
            first = False
        for _, heading, body in records:
            if not first:
                writer('\n\n')
            writer(heading + '\n\n' + body)
            first = False
        for name, txt in back_extras:
            if not first:
                writer('\n\n')
            writer(txt if txt.lstrip().startswith('#') else f'{name}\n\n{txt}')
            first = False
        writer('\n')

    if is_dry_run and want_json:
        print(json.dumps({
            'ok': not has_blocking, 'schema_version': SCHEMA_VERSION, 'dry_run': True, 'exported': False,
            'chapter_count': len(records), 'extras_included': len(front_extras) + len(back_extras),
            'out': None, 'missing': missing, 'missing_ranges': range_list(missing),
            'bad': bad, 'bad_extras': bad_extras, 'unexported_suffix_files': unexported_suffix,
            'unexported_volume_prefaces': unexported_prefaces, 'hints': hints,
        }, ensure_ascii=False, indent=2))
        return int(has_blocking)
    if is_preview or is_dry_run:
        _stream(sys.stdout.write)
        print(f'预览 {len(records)} 章（仅输出到标准输出，未写入任何文件）', file=sys.stderr)
        return int(has_blocking)
    if has_blocking:
        if want_json:
            print(json.dumps({
                'ok': False, 'schema_version': SCHEMA_VERSION, 'exported': False,
                'chapter_count': len(records), 'out': None, 'missing': missing,
                'missing_ranges': range_list(missing), 'bad': bad, 'bad_extras': bad_extras,
                'unexported_suffix_files': unexported_suffix,
                'unexported_volume_prefaces': unexported_prefaces, 'hints': hints,
            }, ensure_ascii=False, indent=2))
        else:
            print('未导出；核对稿件，或使用 --preview 预览。', file=sys.stderr)
        return 1

    assert dest is not None
    dest.parent.mkdir(parents=True, exist_ok=True)
    if overwrite and dest.exists():
        tmp_dest = dest.with_name(f'.{dest.name}.{os.getpid()}.tmp')
        tmp_created = False
        try:
            with tmp_dest.open('x', encoding='utf-8', newline='\n') as f:
                tmp_created = True
                _stream(f.write)
            os.replace(tmp_dest, dest)
            tmp_created = False
        finally:
            if tmp_created:
                tmp_dest.unlink(missing_ok=True)
    else:
        created = False
        try:
            with dest.open('x', encoding='utf-8', newline='\n') as f:
                created = True
                _stream(f.write)
        except FileExistsError:
            hint = '可加 --overwrite 覆盖或更换文件名' if in_real_export_dir else '请更换 --out 文件名或先移走已有文件'
            raise WorkbenchError(f'目标文件已存在：{dest}（{hint}）', code='file_exists', exit_code=2)
        except BaseException:
            if created:
                dest.unlink(missing_ok=True)
            raise

    rb_lines = read(dest).split('\n')
    pos_idx = matched_headings = 0
    for _, heading, _ in records:
        while pos_idx < len(rb_lines):
            if rb_lines[pos_idx] == heading:
                matched_headings += 1
                pos_idx += 1
                break
            pos_idx += 1
    if matched_headings != len(records):
        bad_path = dest.with_name(dest.name + '.bad')
        try:
            os.replace(dest, bad_path)
        except OSError:
            bad_path = dest
        raise WorkbenchError(
            f'导出读回核验失败：预期 {len(records)} 章，实读仅命中 {matched_headings} 章；'
            f'已写出的文件保留为 {bad_path.name}，请勿发布',
            code='export_verify_failed', exit_code=2,
        )

    out_display = dest.relative_to(book).as_posix() if dest.is_relative_to(book) else str(dest)
    if want_json:
        print(json.dumps({
            'ok': True, 'schema_version': SCHEMA_VERSION, 'exported': True, 'verified': True,
            'chapter_count': len(records), 'extras_included': len(front_extras) + len(back_extras),
            'out': out_display, 'missing': missing, 'missing_ranges': range_list(missing),
            'bad': bad, 'bad_extras': bad_extras, 'unexported_suffix_files': unexported_suffix,
            'unexported_volume_prefaces': unexported_prefaces, 'hints': hints,
        }, ensure_ascii=False, indent=2))
    else:
        print(f'已导出并读回核验 {len(records)} 章：{dest}')
    return 0
