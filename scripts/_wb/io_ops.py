"""Deterministic safe I/O operations: init scaffold, streaming export, and lossless split."""
from __future__ import annotations

import collections
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

from .common import (
    CN_NUM_CHARS,
    PROTECTED_BOOK_DIRS,
    ROOT,
    WorkbenchError,
    chapter_number,
    chinese,
    cid,
    count_han,
    in_book,
    is_default_chapters_dir,
    load_book_config,
    parse_cn_int,
    plain_title_ok,
    read,
    read_with_encoding,
    resolve_chapters_dir,
    resolve_export_dest,
    scan_chapters,
    short_ranges,
    split_title,
)
from .inspect import inspect_chapter

SPLIT_VOLUME_RE = re.compile(rf'^\s*(?:#{{1,3}}\s*)?第\s*(\d{{1,4}}|[{CN_NUM_CHARS}]+)\s*卷(?:[\s：:、.\-]+(.*))?$')
SPLIT_CHAPTER_RE = re.compile(
    rf'^\s*(?:#{{1,6}}\s*)?(?:第\s*(\d{{1,5}}|[{CN_NUM_CHARS}]+)\s*(?:章(?!程|节|宗|案|法|礼|规)(?:\s*[:：、.\-]\s*|\s*)|[节回](?:\s*[:：、.\-]\s*|\s+|$))|C(\d{{1,5}})(?!\d)(?:\s*[:：、.\-]\s*|\s+|$))(.*)$',
    re.I,
)
_SPLIT_CAND_RE = re.compile(r'^[^\S\n]*(?:#{1,6}[^\S\n]*)?(?:第|[Cc]\d)', re.M)
_SPLIT_PLAIN_JIE_RE = re.compile(rf'^第\s*(?:\d{{1,5}}|[{CN_NUM_CHARS}]+)\s*节')
_SPLIT_SHORT_BARE_C_RE = re.compile(r'^C\d{1,2}(?!\d)', re.I)

_INIT_PLAN: dict[str, tuple[tuple[str, ...], tuple[tuple[str, str], ...]]] = {
    'seed': (
        ('设定', '大纲', '正文'),
        (
            ('book.yaml', 'book.yaml'),
            ('bible.md', '设定/作品设定.md'),
            ('cast.md', '设定/人物.md'),
            ('outline.md', '大纲/全书规划.md'),
        ),
    ),
    'serial': (
        ('设定', '大纲', '正文', '记忆', '导出'),
        (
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
        raw_d = book / d_rel
        if raw_d.is_symlink():
            raise WorkbenchError(f'禁止写入符号链接目录：{d_rel}')
        d_path = in_book(book, d_rel)
        if d_path.exists():
            if not d_path.is_dir():
                raise WorkbenchError(f'目标目录被同名文件占用：{d_rel}')
        else:
            if not args.dry_run:
                d_path.mkdir(parents=True, exist_ok=True)
            created_dirs.append(d_rel)

    for tpl_name, dst_rel in file_pairs:
        src_tpl = tpl_root / tpl_name
        if not src_tpl.is_file():
            raise WorkbenchError(f'缺少内置模板：{tpl_name}')
        raw_dst = book / dst_rel
        if raw_dst.is_symlink():
            raise WorkbenchError(f'禁止写入符号链接路径：{dst_rel}')
        dst = in_book(book, dst_rel)
        if dst.is_dir():
            raise WorkbenchError(f'目标文件被同名目录占用：{dst_rel}')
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
            'stage': stage,
            'dry_run': bool(args.dry_run),
            'created_dirs': created_dirs,
            'created_files': created_files,
            'skipped_files': skipped_files,
        }, ensure_ascii=False, indent=2))
        return 0

    tag = '预演' if args.dry_run else '已初始化'
    print(f'{tag}（阶段 {stage}）｜新建目录 {len(created_dirs)} 个｜新建文件 {len(created_files)} 个｜跳过已有 {len(skipped_files)} 个')
    if created_files:
        print('  新建：' + '、'.join(created_files))
    if skipped_files:
        print('  保留未动：' + '、'.join(skipped_files))
    return 0


def cmd_export(book: Path, args) -> int:
    cfg = load_book_config(book, disabled=getattr(args, 'no_config', False))
    directory = resolve_chapters_dir(args, cfg)
    ch_map, missing, _ = scan_chapters(
        book, directory, args.chapters, start_from_one=is_default_chapters_dir(args, cfg, directory)
    )
    if not ch_map:
        raise WorkbenchError('指定范围内无实际章节')

    bad: list[int] = []
    hints: list[int] = []
    headings: list[tuple[int, Path, str]] = []

    for n, p in ch_map.items():
        det = inspect_chapter(read(p))
        if det['hard']:
            bad.append(n)
        if det['hints']:
            hints.append(n)
        number = str(n) if args.number_format == 'arabic' else chinese(n)
        heading = f'第{number}章' + (f' {det["title"]}' if det['title'] else '')
        headings.append((n, p, heading))

    if missing:
        print('缺章：' + short_ranges(missing), file=sys.stderr)
    if bad:
        print('空稿或疑似施工残留：' + short_ranges(bad), file=sys.stderr)
    if hints:
        print('格式复核提示：' + short_ranges(hints), file=sys.stderr)

    def _stream(writer) -> None:
        for idx, (_, p, heading) in enumerate(headings):
            _, body, _ = split_title(read(p))
            if idx:
                writer('\n\n')
            writer(heading + '\n\n' + body.strip('\n'))
        writer('\n')

    want_json = bool(getattr(args, 'json', False))
    if want_json and args.preview:
        raise WorkbenchError('--json 与 --preview 不能同时使用')
    if args.preview:
        _stream(sys.stdout.write)
        print(f'预览 {len(headings)} 章（仅输出到标准输出，未写入任何文件）', file=sys.stderr)
        return int(bool(missing or bad))
    if missing or bad:
        if want_json:
            print(json.dumps({
                'exported': False,
                'chapter_count': len(headings),
                'out': None,
                'missing': missing,
                'bad': bad,
                'hints': hints,
            }, ensure_ascii=False, indent=2))
        else:
            print('未导出；核对稿件，或使用 --preview 预览。', file=sys.stderr)
        return 1

    raw_dest = Path(args.out).expanduser()
    unresolved_dest = raw_dest if raw_dest.is_absolute() else (book / raw_dest)
    if unresolved_dest.is_symlink():
        raise WorkbenchError(f'禁止通过符号链接导出：{args.out}')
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
    if overwrite and dest.exists():
        tmp_dest = dest.with_name(f'.{dest.name}.{os.getpid()}.tmp')
        tmp_created = False
        try:
            with tmp_dest.open('x', encoding='utf-8', newline='\n') as f:
                tmp_created = True
                _stream(f.write)
            os.replace(tmp_dest, dest)
        except BaseException:
            if tmp_created:
                tmp_dest.unlink(missing_ok=True)
            raise
    else:
        created = False
        try:
            with dest.open('x', encoding='utf-8', newline='\n') as f:
                created = True
                _stream(f.write)
        except FileExistsError:
            hint = '可加 --overwrite 覆盖或更换文件名' if dest.is_relative_to((book / '导出').resolve()) else '请更换 --out 文件名或先移走已有文件'
            raise WorkbenchError(f'目标文件已存在：{dest}（{hint}）')
        except BaseException:
            if created:
                dest.unlink(missing_ok=True)
            raise
    if want_json:
        print(json.dumps({
            'exported': True,
            'chapter_count': len(headings),
            'out': str(dest),
            'missing': missing,
            'bad': bad,
            'hints': hints,
        }, ensure_ascii=False, indent=2))
    else:
        print(f'已导出 {len(headings)} 章：{dest}')
    return 0


def parse_raw_txt_chapters(text: str, *, include_body: bool = True) -> dict[str, Any]:
    """Offset-slicing lossless raw TXT chapter splitter."""
    if '\r' in text:
        text = text.replace('\r\n', '\n').replace('\r', '\n')
    n_len = len(text)
    volumes: list[dict[str, Any]] = []
    zero_chapters: list[dict[str, Any]] = []
    entries: list[dict[str, Any]] = []

    segments: list[tuple[str, dict[str, Any] | None, int]] = [('preface', None, 0)]
    seg_ends: list[int] = []
    cur_volume, prev_pos, cur_line = '', 0, 1

    for m in _SPLIT_CAND_RE.finditer(text):
        s = m.start()
        nl = text.find('\n', s)
        e = n_len if nl == -1 else nl
        body_start = n_len if nl == -1 else nl + 1
        stripped = text[s:e].strip()
        is_md = stripped.startswith('#')
        if not (stripped and (is_md or (len(stripped) <= 50 and '。' not in stripped and '……' not in stripped))):
            continue

        vm = SPLIT_VOLUME_RE.match(stripped)
        if vm:
            vol_title = (vm.group(2) or '').strip()
            inline_cm = SPLIT_CHAPTER_RE.match(vol_title) if vol_title else None
            if inline_cm and (is_md or not _SPLIT_PLAIN_JIE_RE.match(vol_title)):
                inline_title = (inline_cm.group(3) or '').strip()
                inline_sep = inline_cm.start(3) == 0 or vol_title[inline_cm.start(3) - 1] not in '章节回'
                inline_num = parse_cn_int(inline_cm.group(1) or inline_cm.group(2))
                if inline_num is not None and (is_md or plain_title_ok(inline_title, inline_sep)):
                    cur_line += text.count('\n', prev_pos, s)
                    prev_pos = s
                    seg_ends.append(s)
                    cur_volume = stripped[:vm.start(2)].lstrip('#').strip().rstrip(' ：:、.-')
                    volumes.append({'line': cur_line, 'label': cur_volume, 'preface_han': 0})
                    rec = {'chapter': inline_num, 'title': inline_title, 'volume': cur_volume, 'line': cur_line}
                    (zero_chapters if inline_num == 0 else entries).append(rec)
                    segments.append(('zero' if inline_num == 0 else 'entry', rec, body_start))
                    continue
            if is_md or not vol_title or plain_title_ok(vol_title, separated=True):
                cur_line += text.count('\n', prev_pos, s)
                prev_pos = s
                seg_ends.append(s)
                cur_volume = stripped.lstrip('#').strip()
                v_rec = {'line': cur_line, 'label': cur_volume, 'preface_han': 0}
                volumes.append(v_rec)
                segments.append(('volume', v_rec, body_start))
                continue

        cm = SPLIT_CHAPTER_RE.match(stripped)
        if cm and (is_md or (not _SPLIT_PLAIN_JIE_RE.match(stripped) and not _SPLIT_SHORT_BARE_C_RE.match(stripped))):
            title = (cm.group(3) or '').strip()
            separated = cm.start(3) == 0 or stripped[cm.start(3) - 1] not in '章节回'
            num = parse_cn_int(cm.group(1) or cm.group(2))
            if num is not None and (is_md or plain_title_ok(title, separated)):
                cur_line += text.count('\n', prev_pos, s)
                prev_pos = s
                seg_ends.append(s)
                rec = {'chapter': num, 'title': title, 'volume': cur_volume, 'line': cur_line}
                (zero_chapters if num == 0 else entries).append(rec)
                segments.append(('zero' if num == 0 else 'entry', rec, body_start))

    seg_ends.append(n_len)
    preface_han = 0
    for (kind, target, b_start), b_end in zip(segments, seg_ends):
        chunk = text[b_start:b_end] if b_end > b_start else ''
        if kind == 'preface':
            preface_han = count_han(chunk)
        elif kind == 'volume' and target is not None:
            target['preface_han'] = count_han(chunk)
        elif target is not None:
            body = chunk.strip('\n')
            target['han'] = count_han(body)
            if include_body:
                target['body'] = body

    seen = collections.Counter(e['chapter'] for e in entries)
    duplicates = sorted(n for n, c in seen.items() if c > 1)
    unique = sorted(seen)
    missing = [n for n in range(unique[0], unique[-1] + 1) if n not in seen] if unique else []

    return {
        'volumes': volumes,
        'preface_han': preface_han,
        'zero_chapters': [{'line': z['line'], 'title': z['title'], 'han': z['han']} for z in zero_chapters],
        'entries': entries,
        'duplicates': duplicates,
        'missing': missing,
        'garble_count': text.count('\ufffd'),
    }


def cmd_split(book: Path, args) -> int:
    raw_in = Path(args.source).expanduser()
    if raw_in.is_absolute():
        src = raw_in.resolve()
    else:
        cand_book = (book / raw_in).resolve()
        cand_cwd = (Path.cwd() / raw_in).resolve()
        src = cand_book if cand_book.is_file() else cand_cwd
    if not src.is_file():
        raise WorkbenchError(f'原始生肉文件不存在：{args.source}')
    if src.is_relative_to(ROOT):
        raise WorkbenchError('禁止从 Skill 自身目录读取切分源')
    text, encoding = read_with_encoding(src)
    parsed = parse_raw_txt_chapters(text, include_body=not args.dry_run)
    entries = parsed['entries']
    if not entries:
        raise WorkbenchError(f'未能从 {src.name} 识别到任何标准章节标题（如“第一章 标题”或“C001 标题”）')

    cfg = load_book_config(book, disabled=getattr(args, 'no_config', False))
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
                if (p.is_symlink() or p.is_file()) and p.suffix.lower() in ('.md', '.txt'):
                    n_old = chapter_number(p)
                    if n_old in new_names:
                        (same_name if p.name == new_names[n_old] else other_name).append(p.name)
        if other_name:
            raise WorkbenchError(f'目标目录已有同章号但不同文件名的章节文件（如 {other_name[0]}），写入会造成重复章号')
        # Single-file symlink / directory / escape guard BEFORE any writes
        out_resolved = out_dir.resolve()
        for name in new_names.values():
            cand = out_dir / name
            if cand.is_symlink():
                raise WorkbenchError(f'禁止写入或覆盖符号链接目标：{name}')
            if cand.is_dir():
                raise WorkbenchError(f'目标文件名被同名子目录占用：{name}')
            if not cand.resolve().is_relative_to(out_resolved):
                raise WorkbenchError(f'目标路径越界：{name}')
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
            body = e['body']
            payload_txt = heading + '\n\n' + (body + '\n' if body else '')
            if args.overwrite and dest_file.exists():
                tmp_file = dest_file.with_name(f'.{dest_file.name}.{os.getpid()}.tmp')
                tmp_created = False
                try:
                    with tmp_file.open('x', encoding='utf-8', newline='\n') as f:
                        tmp_created = True
                        f.write(payload_txt)
                    os.replace(tmp_file, dest_file)
                except BaseException:
                    if tmp_created:
                        tmp_file.unlink(missing_ok=True)
                    raise
            else:
                with dest_file.open('x', encoding='utf-8', newline='\n') as f:
                    f.write(payload_txt)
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
