"""Project scaffolding (init), lossless raw TXT splitter (split), and verified TXT exporter (export)."""
from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any

from .common import (
    ROOT, SCHEMA_VERSION, VERSION, WorkbenchError, assert_no_symlink, atomic_write, chinese_num,
    cid, count_fanqie, count_han, in_book, load_book_config, parse_cn_int, parse_range, read_text,
    read_with_encoding, scan_chapters, split_title,
)

_INIT_DIRS = ('设定', '大纲', '正文', '草稿')
_INIT_FILES = (
    ('book.yaml', 'book.yaml'),
    ('flavor.md', '设定/风味契约.md'),
    ('bible.md', '设定/作品设定.md'),
    ('cast.md', '设定/人物.md'),
    ('outline.md', '大纲/全书规划.md'),
    ('acts.md', '大纲/幕次总结.md'),
)
_VOL_RE = re.compile(r'^(?:#+\s*)?第\s*([0-9一二三四五六七八九十百千万零〇两]+)\s*[卷部集](?:[\s：:．.、_-].*)?$')
_SPLIT_CH_RE = re.compile(
    r'^(?:#+\s*)?第\s*([0-9一二三四五六七八九十百千万零〇两]+)\s*[章回](?![程节宗案法礼规的了着过])(?:[\s：:．.、_-]*(.*))?$'
)
_EXTRA_RE = re.compile(r'^(?:#+\s*)?(番外|后记|完本感言|作者感言|终章感言|附录)(?:[\s：:．.、_-]*(.*))?$')


def cmd_init(book: Path, args) -> int:
    tpl_root = ROOT / 'assets' / 'templates'
    created_dirs, created_files, skipped = [], [], []
    for d_rel in _INIT_DIRS:
        assert_no_symlink(book, d_rel)
        d = in_book(book, d_rel)
        if not d.exists():
            if not args.dry_run:
                d.mkdir(parents=True, exist_ok=True)
            created_dirs.append(d_rel)
    for tpl_name, dst_rel in _INIT_FILES:
        src = tpl_root / tpl_name
        assert_no_symlink(book, dst_rel)
        dst = in_book(book, dst_rel)
        if dst.exists():
            skipped.append(dst_rel)
            continue
        if not args.dry_run:
            dst.parent.mkdir(parents=True, exist_ok=True)
            content = read_text(src)
            if tpl_name == 'book.yaml':
                title_val = (getattr(args, 'title', None) or '').strip()
                genre_val = (getattr(args, 'genre', None) or '').strip()
                if title_val:
                    content = re.sub(r'(?m)^title:.*$', f'title: {title_val}', content, count=1)
                if genre_val:
                    content = re.sub(r'(?m)^genre:.*$', f'genre: {genre_val}', content, count=1)
            dst.write_text(content, encoding='utf-8', newline='\n')
        created_files.append(dst_rel)

    if getattr(args, 'json', False):
        print(json.dumps({
            'ok': True, 'version': VERSION, 'schema_version': SCHEMA_VERSION,
            'dry_run': bool(args.dry_run), 'created_dirs': created_dirs,
            'created_files': created_files, 'skipped_files': skipped,
        }, ensure_ascii=False, indent=2))
    else:
        tag = '预演' if args.dry_run else '已初始化'
        print(f'{tag}｜新建目录 {len(created_dirs)}｜新建文件 {len(created_files)}｜跳过已有 {len(skipped)}')
    return 0


def cmd_split(book: Path, args) -> int:
    src = Path(args.source).expanduser().resolve()
    if not src.is_file():
        raise WorkbenchError(f'生肉文件不存在：{args.source}', code='source_not_found', exit_code=2)
    text, enc = read_with_encoding(src)
    lines = text.splitlines()

    preface_lines: list[str] = []
    entries: list[dict[str, Any]] = []
    extras: list[dict[str, Any]] = []
    volumes = 0
    offset = 0
    last_raw_num = 0
    cur: dict[str, Any] | None = None
    cur_extra: dict[str, Any] | None = None

    def flush_cur() -> None:
        nonlocal cur, cur_extra
        if cur is not None:
            entries.append(cur)
            cur = None
        if cur_extra is not None:
            extras.append(cur_extra)
            cur_extra = None

    for i, raw_ln in enumerate(lines, 1):
        s = raw_ln.strip()
        if s and len(s) <= 80 and _VOL_RE.match(s):
            volumes += 1
            continue
        m_ch = _SPLIT_CH_RE.match(s) if s and len(s) <= 80 else None
        if m_ch:
            raw_n = parse_cn_int(m_ch.group(1))
            if raw_n and raw_n > 0:
                flush_cur()
                if raw_n == 1 and last_raw_num >= 2 and volumes > 0:
                    offset = entries[-1]['num'] if entries else offset
                last_raw_num = raw_n
                cur = {'num': raw_n + offset, 'title': (m_ch.group(2) or '').strip(), 'lines': [], 'line': i}
                continue
        m_ex = _EXTRA_RE.match(s) if s and len(s) <= 60 and (cur is not None or entries) else None
        if m_ex:
            flush_cur()
            cur_extra = {'head': s.lstrip('#').strip(), 'lines': []}
            continue
        if cur is not None:
            cur['lines'].append(raw_ln)
        elif cur_extra is not None:
            cur_extra['lines'].append(raw_ln)
        else:
            preface_lines.append(raw_ln)
    flush_cur()

    if not entries:
        raise WorkbenchError('未识别到任何正文章节标题', code='no_chapters_found', exit_code=1)

    on_dup = getattr(args, 'on_duplicate', 'refuse')
    if on_dup == 'sequential':
        for idx, e in enumerate(entries, 1):
            e['num'] = idx

    counts: dict[int, int] = {}
    dups: list[int] = []
    empty: list[int] = []
    for e in entries:
        e['body'] = '\n'.join(e['lines']).strip()
        e['han'] = count_han(e['body'])
        if e['han'] == 0:
            empty.append(e['num'])
        counts[e['num']] = counts.get(e['num'], 0) + 1
        if counts[e['num']] == 2:
            dups.append(e['num'])

    preface_body = '\n'.join(preface_lines).strip()
    preface_han = count_han(preface_body)
    preface_mode = getattr(args, 'preface', 'file')

    nums = sorted({e['num'] for e in entries})
    missing = [x for x in range(nums[0], nums[-1] + 1) if x not in set(nums)]
    blocked = (bool(dups) and on_dup == 'refuse') or (bool(missing) and not getattr(args, 'allow_gaps', False)) or (
        bool(empty) and not getattr(args, 'allow_empty', False)
    )

    out_rel = getattr(args, 'out_dir', None) or '正文'
    assert_no_symlink(book, out_rel)
    out_dir = in_book(book, out_rel)
    written = 0
    extra_written: list[str] = []
    if not args.dry_run and not blocked:
        out_dir.mkdir(parents=True, exist_ok=True)
        if preface_mode == 'file' and preface_han >= 30:
            pf = out_dir / '楔子.md'
            if not pf.exists() or getattr(args, 'overwrite', False):
                atomic_write(pf, f'# 楔子\n\n{preface_body}\n')
                extra_written.append(pf.name)
        seen_n: dict[int, int] = {}
        for e in entries:
            n = e['num']
            seen_n[n] = seen_n.get(n, 0) + 1
            suffix = '' if seen_n[n] == 1 else chr(ord('a') + seen_n[n] - 1)
            dst = out_dir / f'{cid(n)}{suffix}.md'
            if dst.exists() and not getattr(args, 'overwrite', False):
                raise WorkbenchError(f'目标已存在（拒覆写）：{dst.name}', code='exists', exit_code=2)
            head = f'# 第{n}章 {e["title"]}'.strip()
            atomic_write(dst, f'{head}\n\n{e["body"]}\n')
            written += 1
        for idx, ex in enumerate(extras, 1):
            body = '\n'.join(ex['lines']).strip()
            if count_han(body) == 0:
                continue
            ef = out_dir / f'番外{idx:02d}.md'
            if not ef.exists() or getattr(args, 'overwrite', False):
                atomic_write(ef, f'# {ex["head"]}\n\n{body}\n')
                extra_written.append(ef.name)

    payload = {
        'ok': not blocked, 'version': VERSION, 'schema_version': SCHEMA_VERSION,
        'source': str(src), 'encoding': enc, 'dry_run': bool(args.dry_run),
        'chapter_count': len(entries), 'total_han': sum(e['han'] for e in entries),
        'preface_han': preface_han, 'extras_count': len(extras), 'extra_files_written': extra_written,
        'volumes': volumes, 'duplicates': dups, 'missing': missing, 'empty': empty, 'written': written,
    }
    if getattr(args, 'json', False):
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        tag = '预演' if args.dry_run else ('拦截' if blocked else '已切分')
        print(f'{tag} {len(entries)} 章｜编码 {enc}｜总汉字 {payload["total_han"]:,}｜写入 {written}（附篇 {len(extra_written)}）')
    return 1 if blocked else 0


def cmd_export(book: Path, args) -> int:
    cfg = load_book_config(book)
    rel_dir = str(cfg.get('chapters_dir') or '正文').strip()
    chapters, dup_files = scan_chapters(book, rel_dir)
    if dup_files:
        raise WorkbenchError('正文目录存在重号文件，导出前请先清理', code='duplicate_chapters', exit_code=1)
    wanted = parse_range(getattr(args, 'range', None), list(chapters))
    missing = [n for n in wanted if n not in chapters]
    if missing:
        raise WorkbenchError(f'导出范围缺少章节：{", ".join(cid(n) for n in missing[:10])}', code='missing_chapters', exit_code=1)

    blocks: list[str] = []
    expected_heads: list[str] = []
    total_han = total_fq = 0
    for n in wanted:
        title, body, _ = split_title(read_text(chapters[n]), expected_n=n)
        total_han += count_han(body)
        total_fq += count_fanqie(body)
        head = f'第{chinese_num(n)}章 {title}'.strip()
        expected_heads.append(head)
        blocks.append(f'{head}\n\n{body}')
    rendered = '\n\n'.join(blocks) + '\n'

    out_arg = getattr(args, 'out', None) or '导出/成稿.txt'
    dest = in_book(book, out_arg)
    rel_out = dest.relative_to(book.resolve()).as_posix()
    assert_no_symlink(book, rel_out)
    if dest.exists() and not args.dry_run:
        if not getattr(args, 'overwrite', False) or not rel_out.startswith('导出/'):
            raise WorkbenchError(f'导出目标已存在（仅 导出/ 下允许 --overwrite）：{rel_out}', code='exists', exit_code=2)

    exported = verified = False
    if not args.dry_run:
        atomic_write(dest, rendered)
        readback = dest.read_text('utf-8')
        verified = all(h in readback for h in expected_heads)
        exported = True

    payload = {
        'ok': True, 'version': VERSION, 'schema_version': SCHEMA_VERSION,
        'dry_run': bool(args.dry_run), 'out': rel_out, 'chapter_count': len(wanted),
        'total_han': total_han, 'total_fanqie': total_fq, 'exported': exported, 'verified': verified,
    }
    if getattr(args, 'json', False):
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        tag = '预演' if args.dry_run else '已导出'
        print(f'{tag} {len(wanted)} 章 → {rel_out}（总汉字 {total_han:,}｜核验 {verified}）')
    return 0
