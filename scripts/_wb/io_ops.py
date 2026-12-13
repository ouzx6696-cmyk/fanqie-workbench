"""Deterministic safe I/O operations: init scaffold, atomic adopt, streaming export, and lossless split."""
from __future__ import annotations

import collections
import datetime as _dt
import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path
from typing import Any

from .common import (
    CN_NUM_CHARS,
    PROTECTED_BOOK_DIRS,
    ROOT,
    SCHEMA_VERSION,
    SEPARATOR_LINE_RE,
    WorkbenchError,
    chapter_number,
    chinese,
    cid,
    clean_invisible,
    count_han,
    count_han_and_fanqie,
    find_suffix_chapter_files,
    in_book,
    is_default_chapters_dir,
    load_book_config,
    normalize_digits,
    parse_cn_int,
    parse_ignore_names,
    plain_title_ok,
    range_list,
    read,
    read_with_encoding,
    resolve_chapters_dir,
    resolve_export_dest,
    scan_chapters,
    short_ranges,
    split_title,
)
from .inspect import inspect_chapter, inspect_hygiene

SPLIT_VOLUME_RE = re.compile(
    rf'^\s*(?:#{{1,3}}\s*)?第\s*([0-9]{{1,4}}|[{CN_NUM_CHARS}]+)\s*卷(?:[\s：:、.\-]+(.*))?$'
)
SPLIT_CHAPTER_RE = re.compile(
    rf'^\s*(#{{1,6}}\s*)?(?:第\s*([0-9]{{1,5}}|[{CN_NUM_CHARS}]+)\s*'
    rf'(?:章(?!程|节|宗|案|法|礼|规)(?:\s*[:：、.\-]\s*|\s*)|[节回](?:\s*[:：、.\-]\s*|\s+|$))'
    rf'|C([0-9]{{1,5}})(?!\d)(?:\s*[:：、.\-]\s*|\s+|$))(.*)$',
    re.I,
)
_SPLIT_EXTRA_RE = re.compile(
    r'^\s*(#{1,6}\s*)?(番外|外传|后记|完本感言|上架感言|单章感言|请假条?|卷末总结|作者的话|作者有话说)'
    r'(?:[\s：:、.\-—0-9一二三四五六七八九十零〇]+.*)?$'
)
_SPLIT_CAND_RE = re.compile(
    r'^[^\S\n]*(?:#{1,6}[^\S\n]*)?(?:第|[Cc][0-9０-９]|[0-9０-９]{1,5}章|番外|外传|后记|完本感言|上架感言|单章感言|请假|卷末总结|作者的话|作者有话说)',
    re.M,
)
_SPLIT_TYPO_NO_ZHANG_RE = re.compile(r'^\s*(#{1,6}\s*)?第\s*([0-9]{1,5})\s+(\S.*)$')
_SPLIT_TYPO_PIAN_RE = re.compile(rf'^\s*(#{{1,6}}\s*)?第\s*([0-9]{{1,5}}|[{CN_NUM_CHARS}]+)\s*篇(?:\s*[:：、.\-]\s*|\s+)(.*)$')
_SPLIT_TYPO_NO_DI_RE = re.compile(r'^\s*(#{1,6}\s*)?([0-9]{1,5})章(?!程|节|宗|案|法|礼|规)(?:\s*[:：、.\-]\s*|\s+)(.*)$')
_SPLIT_BRACKET_OPENERS = '《【（(「『['
_TYPO_NO_ZHANG_PROSE_LEAD = tuple('个次天年月日名位种件步条层重回遍项道把张句声阵股拳刀剑步')
_SPLIT_PLAIN_JIE_RE = re.compile(rf'^第\s*(?:[0-9]{{1,5}}|[{CN_NUM_CHARS}]+)\s*节')
_SPLIT_SHORT_BARE_C_RE = re.compile(r'^C[0-9]{1,2}(?!\d)', re.I)
_UNSEP_PROSE_LEAD = tuple('的了着过是也都就又还里中前后时完写看说到讲')
_UNSEP_PROSE_BODY_RE = re.compile(r'[。！？，,；;他她它我你]')
_AUTHOR_NOTE_HEAD_RE = re.compile(
    r'^(?:PS|P\.S\.|ps|作者有话说|作者的话|求(?:月票|推荐票|催更|助力|打赏|好评|书架)|'
    r'(?:第[一二三四五六七八九十0-9]+更|加更|爆更|今日(?:第|已)|感谢.*?(?:打赏|礼物|助力)))',
    re.I,
)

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


def _strip_chapter_notes(body: str) -> str:
    """Optionally strip trailing separator lines and author-note blocks from chapter prose."""
    lines = body.split('\n')
    while lines:
        tail = lines[-1].strip()
        if not tail:
            lines.pop()
            continue
        if SEPARATOR_LINE_RE.match(tail):
            lines.pop()
            continue
        if _AUTHOR_NOTE_HEAD_RE.match(tail) and len(tail) <= 120:
            lines.pop()
            continue
        break
    # Also drop standalone long separator lines at end of paragraphs
    cleaned = [ln for ln in lines if not SEPARATOR_LINE_RE.match(ln.strip())]
    return '\n'.join(cleaned).strip('\n')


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
            raise WorkbenchError(f'禁止写入符号链接目录：{d_rel}', code='symlink_blocked', exit_code=2)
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
        raw_dst = book / dst_rel
        if raw_dst.is_symlink():
            raise WorkbenchError(f'禁止写入符号链接路径：{dst_rel}', code='symlink_blocked', exit_code=2)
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
            'ok': True,
            'schema_version': SCHEMA_VERSION,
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


def _collect_extra_files(folder: Path) -> tuple[list[Path], list[Path]]:
    """Discover optional prefaces (楔子.md) and post-story extras (番外*.md, 附录*.md)."""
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


def cmd_export(book: Path, args) -> int:
    want_json = bool(getattr(args, 'json', False))
    is_preview = bool(getattr(args, 'preview', False))
    is_dry_run = bool(getattr(args, 'dry_run', False))
    if want_json and is_preview:
        raise WorkbenchError('--json 与 --preview 不能同时使用', code='invalid_args', exit_code=2)

    cfg = load_book_config(book, disabled=getattr(args, 'no_config', False))
    directory = resolve_chapters_dir(args, cfg)
    ch_map, missing, _ = scan_chapters(
        book,
        directory,
        args.chapters,
        start_from_one=is_default_chapters_dir(args, cfg, directory),
        quiet_ignored=want_json,
    )
    if not ch_map:
        raise WorkbenchError('指定范围内无实际章节', code='no_chapters', exit_code=1)

    bad: list[int] = []
    hints: list[int] = []
    records: list[tuple[int, str, str]] = []  # (n, heading, body)

    # Single disk read per chapter (L7)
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
    if getattr(args, 'include_extras', False):
        src_dir_tmp = in_book(book, directory)
        front_paths, back_paths = _collect_extra_files(src_dir_tmp)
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

    src_dir_chk = in_book(book, directory)
    if args.chapters:
        lo_ch, hi_ch = min(ch_map), max(ch_map)
        suffix_files = find_suffix_chapter_files(src_dir_chk, lo=lo_ch, hi=hi_ch)
    else:
        suffix_files = find_suffix_chapter_files(src_dir_chk)
    unexported_suffix = [] if getattr(args, 'ignore_suffix', False) else suffix_files
    has_blocking = bool(missing or bad or bad_extras or unexported_suffix)

    if not want_json:
        if missing:
            print('缺章：' + short_ranges(missing), file=sys.stderr)
        if bad:
            print('空稿或疑似施工残留：' + short_ranges(bad), file=sys.stderr)
        if bad_extras:
            print('附加稿存在空稿或施工残留：' + '、'.join(x['file'] for x in bad_extras), file=sys.stderr)
        if unexported_suffix:
            print('存在未纳入导出的后缀副章（核留删后改名或加 --ignore-suffix）：' + '、'.join(unexported_suffix), file=sys.stderr)
        if hints:
            print('格式复核提示：' + short_ranges(hints), file=sys.stderr)

    # Validate output destination before dry-run/real write so --dry-run and real export agree on path/conflict checks
    dest: Path | None = None
    in_real_export_dir = False
    overwrite = getattr(args, 'overwrite', False)
    if not is_preview:
        raw_dest = Path(args.out).expanduser()
        unresolved_dest = raw_dest if raw_dest.is_absolute() else (book / raw_dest)
        if unresolved_dest.is_symlink():
            raise WorkbenchError(f'禁止通过符号链接导出：{args.out}', code='symlink_blocked', exit_code=2)
        dest = resolve_export_dest(book, args.out, allow_outside=getattr(args, 'allow_outside', False))
        src_dir = in_book(book, directory)
        if dest.suffix.lower() != '.txt' or dest.is_relative_to(src_dir):
            raise WorkbenchError('输出须为独立 TXT 文件，不能放在输入稿件目录内', code='invalid_dest', exit_code=2)
        if dest.is_relative_to(book) and any(dest.is_relative_to((book / name).resolve()) for name in PROTECTED_BOOK_DIRS):
            raise WorkbenchError('请将输出放在独立导出目录', code='invalid_dest', exit_code=2)
        export_dir_raw = book / '导出'
        in_real_export_dir = (
            not export_dir_raw.is_symlink()
            and dest.is_relative_to(export_dir_raw.resolve())
            and (
                raw_dest.is_absolute()
                or not any((book / part).is_symlink() for part in raw_dest.parts[:1])
            )
        )
        if overwrite and dest.exists() and not in_real_export_dir:
            raise WorkbenchError(
                f'--overwrite 仅允许覆盖作品目录 导出/ 下的旧导出文件；{dest} 已存在且不在真实 导出/ 内',
                code='overwrite_blocked',
                exit_code=2,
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
            'ok': not has_blocking,
            'schema_version': SCHEMA_VERSION,
            'dry_run': True,
            'exported': False,
            'chapter_count': len(records),
            'extras_included': len(front_extras) + len(back_extras),
            'out': None,
            'missing': missing,
            'missing_ranges': range_list(missing),
            'bad': bad,
            'bad_extras': bad_extras,
            'unexported_suffix_files': unexported_suffix,
            'hints': hints,
        }, ensure_ascii=False, indent=2))
        return int(has_blocking)
    if is_preview or is_dry_run:
        _stream(sys.stdout.write)
        print(f'预览 {len(records)} 章（仅输出到标准输出，未写入任何文件）', file=sys.stderr)
        return int(has_blocking)
    if has_blocking:
        if want_json:
            print(json.dumps({
                'ok': False,
                'schema_version': SCHEMA_VERSION,
                'exported': False,
                'chapter_count': len(records),
                'out': None,
                'missing': missing,
                'missing_ranges': range_list(missing),
                'bad': bad,
                'bad_extras': bad_extras,
                'unexported_suffix_files': unexported_suffix,
                'hints': hints,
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
            hint = '可加 --overwrite 覆盖或更换文件名' if in_real_export_dir else '请更换 --out 文件名或先移走已有文件'
            raise WorkbenchError(f'目标文件已存在：{dest}（{hint}）', code='file_exists', exit_code=2)
        except BaseException:
            if created:
                dest.unlink(missing_ok=True)
            raise

    # Read-back verification (E04)
    rb_lines = read(dest).split('\n')
    pos_idx = 0
    matched_headings = 0
    for _, heading, _ in records:
        while pos_idx < len(rb_lines):
            if rb_lines[pos_idx] == heading:
                matched_headings += 1
                pos_idx += 1
                break
            pos_idx += 1
    if matched_headings != len(records):
        raise WorkbenchError(
            f'导出读回核验失败：预期 {len(records)} 章，实读仅命中 {matched_headings} 章',
            code='export_verify_failed',
            exit_code=2,
        )

    out_display = dest.relative_to(book).as_posix() if dest.is_relative_to(book) else str(dest)
    if want_json:
        print(json.dumps({
            'ok': True,
            'schema_version': SCHEMA_VERSION,
            'exported': True,
            'verified': True,
            'chapter_count': len(records),
            'extras_included': len(front_extras) + len(back_extras),
            'out': out_display,
            'missing': missing,
            'missing_ranges': range_list(missing),
            'bad': bad,
            'bad_extras': bad_extras,
            'unexported_suffix_files': unexported_suffix,
            'hints': hints,
        }, ensure_ascii=False, indent=2))
    else:
        print(f'已导出并读回核验 {len(records)} 章：{dest}')
    return 0


def parse_raw_txt_chapters(
    text: str,
    *,
    include_body: bool = True,
    strip_notes: bool = False,
    collapse_empty_dup_headings: bool = True,
) -> dict[str, Any]:
    """Two-pass sequentiality-aware raw TXT chapter splitter."""
    if '\r' in text:
        text = text.replace('\r\n', '\n').replace('\r', '\n')
    text = clean_invisible(text)
    n_len = len(text)

    # Pass 1: collect candidate headers and vote on dominant chapter format / Markdown level
    raw_cands: list[dict[str, Any]] = []
    cn_votes = 0
    c_votes = 0
    md_level_counts: collections.Counter[int] = collections.Counter()
    plain_votes = 0

    for m in _SPLIT_CAND_RE.finditer(text):
        s = m.start()
        nl = text.find('\n', s)
        e = n_len if nl == -1 else nl
        body_start = n_len if nl == -1 else nl + 1
        stripped = text[s:e].strip()
        if not stripped:
            continue
        is_md = stripped.startswith('#')
        if not is_md and len(stripped) > 60:
            continue
        norm_stripped = normalize_digits(stripped)

        vm = SPLIT_VOLUME_RE.match(norm_stripped)
        if vm:
            vol_title = (vm.group(2) or '').strip()
            inline_cm = SPLIT_CHAPTER_RE.match(vol_title) if vol_title else None
            if inline_cm:
                in_md_prefix = (inline_cm.group(1) or '').strip()
                in_md_lv = len(in_md_prefix) if in_md_prefix else (len(stripped) - len(stripped.lstrip('#')) if is_md else 0)
                in_num = parse_cn_int(inline_cm.group(2) or inline_cm.group(3))
                in_title = (inline_cm.group(4) or '').strip()
                in_sep = inline_cm.start(4) == 0 or vol_title[inline_cm.start(4) - 1] not in '章节回'
                if in_num is not None and (is_md or not _SPLIT_PLAIN_JIE_RE.match(vol_title)):
                    raw_cands.append({
                        'kind': 'vol_inline', 's': s, 'body_start': body_start, 'stripped': stripped,
                        'vol_label': stripped[:vm.start(2)].lstrip('#').strip().rstrip(' ：:、.-'),
                        'num': in_num, 'title': in_title, 'separated': in_sep,
                        'style': 'cn' if inline_cm.group(2) else 'c',
                        'md_level': in_md_lv, 'is_md': is_md,
                    })
                    if inline_cm.group(2):
                        cn_votes += 1
                    else:
                        c_votes += 1
                    continue
            if is_md or not vol_title or plain_title_ok(vol_title, separated=True):
                raw_cands.append({
                    'kind': 'volume', 's': s, 'body_start': body_start,
                    'stripped': stripped, 'label': stripped.lstrip('#').strip(), 'is_md': is_md,
                })
                continue

        em = _SPLIT_EXTRA_RE.match(norm_stripped)
        if em and len(stripped) <= 40:
            has_quote = any(q in stripped for q in '“”「」『』"')
            if is_md or (not has_quote and not stripped.endswith(('，', '、', ','))):
                tag_kw = em.group(2)
                ekind = 'extra' if tag_kw in ('番外', '外传') else 'appendix'
                raw_cands.append({
                    'kind': ekind, 's': s, 'body_start': body_start,
                    'stripped': stripped, 'title': stripped.lstrip('#').strip(), 'is_md': is_md,
                })
                continue

        cm = SPLIT_CHAPTER_RE.match(norm_stripped)
        if cm:
            md_prefix = (cm.group(1) or '').strip()
            md_lv = len(md_prefix)
            is_jie = not is_md and bool(_SPLIT_PLAIN_JIE_RE.match(norm_stripped))
            is_short_c = not is_md and bool(_SPLIT_SHORT_BARE_C_RE.match(norm_stripped))
            style = 'cn' if cm.group(2) else 'c'
            num = parse_cn_int(cm.group(2) or cm.group(3))
            if num is None or is_jie:
                continue
            title = (cm.group(4) or '').strip()
            separated = (
                cm.start(4) == 0
                or norm_stripped[cm.start(4) - 1] not in '章节回'
                or (bool(title) and title[0] in _SPLIT_BRACKET_OPENERS)
            )
            if style == 'cn' and (md_lv > 0 or (separated and plain_title_ok(title, True))):
                cn_votes += 1
            elif style == 'c' and (md_lv > 0 or not is_short_c):
                c_votes += 1
            if md_lv > 0:
                if separated or style == 'c':
                    md_level_counts[md_lv] += 1
            elif separated and (style == 'cn' or not is_short_c):
                plain_votes += 1
            raw_cands.append({
                'kind': 'chapter', 's': s, 'body_start': body_start, 'stripped': stripped,
                'num': num, 'title': title, 'separated': separated, 'style': style,
                'md_level': md_lv, 'is_md': is_md, 'is_short_c': is_short_c, 'typo': '',
            })
            continue

        # Strictly-sequential author-typo fallback candidates (accepted in Pass 2 ONLY if eff_num == last_num + 1)
        tm = _SPLIT_TYPO_PIAN_RE.match(norm_stripped)
        typo_kind = 'pian'
        if not tm:
            tm = _SPLIT_TYPO_NO_DI_RE.match(norm_stripped)
            typo_kind = 'no_di'
        if not tm:
            tm = _SPLIT_TYPO_NO_ZHANG_RE.match(norm_stripped)
            typo_kind = 'no_zhang'
        if tm:
            t_num = parse_cn_int(tm.group(2))
            t_title = (tm.group(3) or '').strip()
            t_md_lv = len((tm.group(1) or '').strip())
            if t_num is not None and t_num > 0:
                raw_cands.append({
                    'kind': 'chapter', 's': s, 'body_start': body_start, 'stripped': stripped,
                    'num': t_num, 'title': t_title, 'separated': True, 'style': 'cn',
                    'md_level': t_md_lv, 'is_md': is_md, 'is_short_c': False, 'typo': typo_kind,
                })

    prefer_cn = cn_votes > 0 and (c_votes == 0 or cn_votes >= c_votes * 2)
    dominant_md_level: int | None = None
    if md_level_counts and sum(md_level_counts.values()) >= plain_votes:
        dominant_md_level = md_level_counts.most_common(1)[0][0]

    # Pre-scan: set of chapter numbers that have a separated candidate (used to reject unseparated prose collision)
    sep_nums = {
        c['num'] for c in raw_cands
        if c['kind'] in ('chapter', 'vol_inline') and (c['separated'] or c['is_md'])
    }

    # Pass 2: sequentiality-aware acceptance & volume-reset offset handling
    volumes: list[dict[str, Any]] = []
    zero_chapters: list[dict[str, Any]] = []
    entries: list[dict[str, Any]] = []
    extras: list[dict[str, Any]] = []

    segments: list[tuple[str, dict[str, Any] | None, int]] = [('preface', None, 0)]
    seg_ends: list[int] = []
    cur_volume, prev_pos, cur_line = '', 0, 1
    last_num: int | None = None
    saw_volume_since_ch = False
    vol_offset = 0
    volume_resets: list[dict[str, Any]] = []

    for c in raw_cands:
        kind = c['kind']
        s = c['s']
        body_start = c['body_start']

        if kind == 'volume':
            cur_line += text.count('\n', prev_pos, s)
            prev_pos = s
            seg_ends.append(s)
            cur_volume = c['label']
            v_rec = {'line': cur_line, 'label': cur_volume, 'preface_han': 0}
            volumes.append(v_rec)
            segments.append(('volume', v_rec, body_start))
            saw_volume_since_ch = True
            continue

        if kind in ('extra', 'appendix'):
            # Only split extras/appendices once story has started or via explicit Markdown heading
            if last_num is None and not c['is_md']:
                continue
            cur_line += text.count('\n', prev_pos, s)
            prev_pos = s
            seg_ends.append(s)
            ex_rec = {'kind': kind, 'line': cur_line, 'title': c['title'], 'volume': cur_volume, 'han': 0}
            extras.append(ex_rec)
            segments.append((kind, ex_rec, body_start))
            continue

        # Chapter or vol_inline
        style = c['style']
        md_lv = c['md_level']
        is_md = c['is_md']
        if kind == 'chapter':
            if style == 'c' and not is_md and (prefer_cn or c.get('is_short_c')):
                continue
            if md_lv > 0:
                if dominant_md_level is not None and md_lv != dominant_md_level:
                    continue
                if dominant_md_level is None and md_lv >= 3:
                    continue

        num = c['num']
        title = c['title']
        separated = c['separated']
        stripped = c['stripped']

        # Volume-level chapter numbering reset detection (Case B)
        eff_num = num
        if num > 0:
            if saw_volume_since_ch and num == 1 and last_num is not None and last_num >= 2:
                vol_offset = last_num
                volume_resets.append({'volume': cur_volume, 'offset': vol_offset})
            eff_num = num + vol_offset

        is_first_ch = last_num is None and eff_num in (0, 1)
        is_seq = last_num is not None and (1 <= eff_num - last_num <= 5)
        is_exact_next = last_num is not None and (eff_num == last_num + 1)

        accepted = False
        typo_kind = c.get('typo', '')
        if typo_kind:
            if is_exact_next and len(stripped) <= 60:
                if typo_kind == 'no_zhang':
                    accepted = (
                        bool(title)
                        and not title.startswith(_TYPO_NO_ZHANG_PROSE_LEAD)
                        and not title.endswith(('。', '，', ','))
                    )
                else:
                    accepted = True
        elif num == 0:
            accepted = is_md or (separated and len(stripped) <= 60)
        elif not separated and not is_md:
            # Unseparated `第N章X`: strict prose guard + exact sequentiality
            if (
                len(stripped) <= 35
                and (is_first_ch or is_exact_next)
                and (not title or (not title.startswith(_UNSEP_PROSE_LEAD) and not _UNSEP_PROSE_BODY_RE.search(title)))
                and num not in sep_nums
            ):
                accepted = True
        else:
            if is_md:
                accepted = True
            elif is_seq or is_first_ch:
                # Sequentiality priority: accept titles containing ； / …… / 。 up to 60 chars
                accepted = len(stripped) <= 60
            else:
                # Non-sequential jump (including duplicates or big gaps): strict punctuation rule + sanity jump guard
                if plain_title_ok(title, True):
                    if style == 'c' and last_num is not None and eff_num - last_num > 50:
                        accepted = False
                    else:
                        accepted = True

        if not accepted:
            continue

        cur_line += text.count('\n', prev_pos, s)
        prev_pos = s
        seg_ends.append(s)

        if kind == 'vol_inline':
            cur_volume = c['vol_label']
            volumes.append({'line': cur_line, 'label': cur_volume, 'preface_han': 0})

        rec = {
            'chapter': eff_num,
            'raw_chapter': num,
            'title': title,
            'volume': cur_volume,
            'line': cur_line,
        }
        (zero_chapters if eff_num == 0 else entries).append(rec)
        segments.append(('zero' if eff_num == 0 else 'entry', rec, body_start))
        if eff_num > 0:
            last_num = eff_num
            saw_volume_since_ch = False

    seg_ends.append(n_len)
    preface_han = 0
    preface_body = ''
    for (kind, target, b_start), b_end in zip(segments, seg_ends):
        chunk = text[b_start:b_end] if b_end > b_start else ''
        if kind == 'preface':
            preface_body = chunk.strip('\n')
            preface_han = count_han(preface_body)
        elif kind == 'volume' and target is not None:
            v_body = chunk.strip('\n')
            target['preface_han'] = count_han(v_body)
            if include_body:
                target['body'] = v_body
        elif kind in ('extra', 'appendix') and target is not None:
            e_body = chunk.strip('\n')
            target['han'] = count_han(e_body)
            if include_body:
                target['body'] = e_body
        elif target is not None:
            body = chunk.strip('\n')
            if strip_notes and kind == 'entry':
                body = _strip_chapter_notes(body)
            han_cnt, fq_cnt = count_han_and_fanqie(body)
            target['han'] = han_cnt
            target['fanqie'] = fq_cnt
            if include_body:
                target['body'] = body

    collapsed_dup_headings: list[dict[str, Any]] = []
    if collapse_empty_dup_headings and len(entries) >= 2:
        filtered_entries: list[dict[str, Any]] = []
        idx_e = 0
        while idx_e < len(entries):
            cur_e = entries[idx_e]
            if (
                idx_e + 1 < len(entries)
                and cur_e['han'] == 0
                and entries[idx_e + 1]['chapter'] == cur_e['chapter']
                and entries[idx_e + 1]['han'] > 0
            ):
                collapsed_dup_headings.append({
                    'chapter': cur_e['chapter'],
                    'line': cur_e['line'],
                    'title': cur_e['title'],
                })
                idx_e += 1
                continue
            filtered_entries.append(cur_e)
            idx_e += 1
        entries = filtered_entries

    seen = collections.Counter(e['chapter'] for e in entries)
    duplicates = sorted(n for n, cnt in seen.items() if cnt > 1)
    duplicate_details = [
        {
            'chapter': n,
            'occurrences': [{'line': e['line'], 'title': e['title']} for e in entries if e['chapter'] == n],
        }
        for n in duplicates
    ]
    unique = sorted(seen)
    missing = [n for n in range(unique[0], unique[-1] + 1) if n not in seen] if unique else []
    empty_chapters = [e['chapter'] for e in entries if e['han'] == 0]

    return {
        'volumes': volumes,
        'volume_resets': volume_resets,
        'preface_han': preface_han,
        'preface_body': preface_body if include_body else '',
        'zero_chapters': [
            {'line': z['line'], 'title': z['title'], 'han': z['han'], **({'body': z.get('body', '')} if include_body else {})}
            for z in zero_chapters
        ],
        'extras': [
            {'kind': ex['kind'], 'line': ex['line'], 'title': ex['title'], 'han': ex['han'], **({'body': ex.get('body', '')} if include_body else {})}
            for ex in extras
        ],
        'entries': entries,
        'duplicates': duplicates,
        'duplicate_details': duplicate_details,
        'collapsed_duplicate_headings': collapsed_dup_headings,
        'missing': missing,
        'empty_chapters': empty_chapters,
        'garble_count': text.count('\ufffd'),
    }


def _suffix_for_dup(idx: int) -> str:
    """0 -> '', 1 -> 'b', 2 -> 'c', ..."""
    if idx <= 0:
        return ''
    if idx < 26:
        return chr(ord('a') + idx)
    return f'_{idx + 1}'


def cmd_split(book: Path, args) -> int:
    raw_in = Path(args.source).expanduser()
    if raw_in.is_absolute():
        src = raw_in.resolve()
    else:
        cand_book = (book / raw_in).resolve()
        cand_cwd = (Path.cwd() / raw_in).resolve()
        src = cand_book if cand_book.is_file() else cand_cwd
    if not src.is_file():
        raise WorkbenchError(f'原始生肉文件不存在：{args.source}', code='source_not_found', exit_code=2)
    if src.is_relative_to(ROOT):
        raise WorkbenchError('禁止从 Skill 自身目录读取切分源', code='path_in_skill', exit_code=2)

    strip_notes = bool(getattr(args, 'strip_notes', False))
    on_duplicate = getattr(args, 'on_duplicate', 'refuse') or 'refuse'
    preface_mode = getattr(args, 'preface', 'file') or 'file'
    allow_empty = bool(getattr(args, 'allow_empty', False))

    text, encoding = read_with_encoding(src)
    parsed = parse_raw_txt_chapters(
        text,
        include_body=not args.dry_run,
        strip_notes=strip_notes,
        collapse_empty_dup_headings=not getattr(args, 'keep_dup_headings', False),
    )
    entries = parsed['entries']
    if not entries:
        raise WorkbenchError(
            f'未能从 {src.name} 识别到任何标准章节标题（如“第一章 标题”或“C001 标题”）',
            code='no_chapters_found',
            exit_code=1,
        )

    cfg = load_book_config(book, disabled=getattr(args, 'no_config', False))
    out_rel = args.out or str(cfg.get('chapters_dir') or '正文').strip() or '正文'
    out_dir = in_book(book, out_rel)
    if out_dir.resolve() == book.resolve():
        raise WorkbenchError('切分输出请指向书内独立章节子目录（如 正文）', code='invalid_dest', exit_code=2)
    if any(out_dir.is_relative_to((book / name).resolve()) for name in ('设定', '记忆', '大纲', '参考', '导出')):
        raise WorkbenchError(f'切分目标不能指向非正文目录：{out_rel}', code='invalid_dest', exit_code=2)
    if out_dir.exists() and not out_dir.is_dir():
        raise WorkbenchError(f'切分目标不是目录：{out_rel}', code='path_conflict', exit_code=2)

    # Apply duplicate resolution strategy
    renumber_map: list[dict[str, Any]] = []
    if parsed['duplicates'] and on_duplicate == 'sequential':
        start_num = entries[0]['chapter'] if entries[0]['chapter'] >= 1 else 1
        for idx, e in enumerate(entries):
            new_n = start_num + idx
            if new_n != e['chapter']:
                renumber_map.append({'from': e['chapter'], 'to': new_n, 'line': e['line'], 'title': e['title']})
            e['chapter'] = new_n
        parsed['duplicates'] = []
        parsed['missing'] = []

    first_num = min(e['chapter'] for e in entries)
    max_num = max(e['chapter'] for e in entries)
    pad = max(3, len(str(max_num)))
    total_han = sum(e['han'] for e in entries)
    total_fq = sum(e.get('fanqie', 0) for e in entries)

    dup_blocking = bool(parsed['duplicates']) and on_duplicate == 'refuse'
    empty_blocking = bool(parsed['empty_chapters']) and not allow_empty
    gap_blocking = bool(parsed['missing']) and not getattr(args, 'allow_gaps', False)
    has_blocking = dup_blocking or empty_blocking or gap_blocking

    # Build target filenames for chapters
    dup_seen: collections.Counter[int] = collections.Counter()
    entry_filenames: list[tuple[dict[str, Any], str]] = []
    for e in entries:
        n = e['chapter']
        occ = dup_seen[n]
        dup_seen[n] += 1
        sfx = _suffix_for_dup(occ) if on_duplicate == 'suffix' else ''
        entry_filenames.append((e, f'C{n:0{pad}d}{sfx}.md'))

    # Build optional lossless extra files (preface / zero chapters / volume prefaces / extras)
    extra_writes: list[tuple[str, str, dict[str, Any]]] = []  # (filename, payload, seg_meta)
    skipped_segments: list[dict[str, Any]] = []

    if preface_mode == 'merge-into-first' and not args.dry_run and entries:
        merged_parts: list[str] = []
        if parsed['preface_han'] and parsed.get('preface_body'):
            merged_parts.append(parsed['preface_body'])
            skipped_segments.append({'kind': 'preface', 'line': 1, 'han': parsed['preface_han'], 'written_to': entry_filenames[0][1]})
        for z in parsed['zero_chapters']:
            if z['han'] and z.get('body'):
                zh = f'【{z["title"]}】\n\n' if z['title'] else ''
                merged_parts.append(zh + z['body'])
                skipped_segments.append({'kind': 'zero_chapter', 'line': z['line'], 'han': z['han'], 'written_to': entry_filenames[0][1]})
        if merged_parts:
            entries[0]['body'] = '\n\n'.join(merged_parts + ([entries[0]['body']] if entries[0].get('body') else []))
    else:
        preface_blocks: list[str] = []
        if parsed['preface_han']:
            target_f = '楔子.md' if preface_mode == 'file' else None
            skipped_segments.append({'kind': 'preface', 'line': 1, 'han': parsed['preface_han'], 'written_to': target_f})
            if preface_mode == 'file' and not args.dry_run and parsed.get('preface_body'):
                preface_blocks.append('# 序言\n\n' + parsed['preface_body'])
        for z in parsed['zero_chapters']:
            target_f = '楔子.md' if preface_mode == 'file' else None
            skipped_segments.append({'kind': 'zero_chapter', 'line': z['line'], 'han': z['han'], 'written_to': target_f})
            if preface_mode == 'file' and not args.dry_run and z.get('body'):
                z_title = f'# 第0章 {z["title"]}'.strip()
                preface_blocks.append(z_title + '\n\n' + z['body'])
        if preface_blocks:
            extra_writes.append(('楔子.md', '\n\n'.join(preface_blocks) + '\n', {'kind': 'preface'}))

    for v_idx, v in enumerate(parsed['volumes'], 1):
        if v['preface_han']:
            vf = f'卷{v_idx:02d}_卷首.md' if preface_mode == 'file' else None
            skipped_segments.append({'kind': 'volume_preface', 'line': v['line'], 'han': v['preface_han'], 'written_to': vf})
            if preface_mode == 'file' and not args.dry_run and v.get('body'):
                extra_writes.append((vf, f'# {v["label"]}\n\n{v["body"]}\n', {'kind': 'volume_preface'}))

    extra_idx = 0
    app_idx = 0
    for ex in parsed['extras']:
        if ex['kind'] == 'extra':
            extra_idx += 1
            ef = f'番外{extra_idx:02d}.md'
        else:
            app_idx += 1
            ef = f'附录{app_idx:02d}.md'
        skipped_segments.append({'kind': ex['kind'], 'line': ex['line'], 'han': ex['han'], 'written_to': ef})
        if not args.dry_run:
            body_txt = ex.get('body', '')
            extra_writes.append((ef, f'# {ex["title"]}\n\n' + (body_txt + '\n' if body_txt else ''), {'kind': ex['kind']}))

    written = 0
    extra_written: list[str] = []
    if not args.dry_run:
        all_target_names = [fname for _, fname in entry_filenames] + [fname for fname, _, _ in extra_writes]
        new_num_names = {e['chapter']: fname for e, fname in entry_filenames if not fname.endswith(('b.md', 'c.md'))}
        if any((out_dir / name).resolve() == src for name in all_target_names):
            raise WorkbenchError(
                f'切分目标文件与原始输入文件重合（{src.name}），禁止覆写原件；请更换 --out 目录',
                code='source_collision',
                exit_code=2,
            )
        out_resolved = out_dir.resolve()
        for name in all_target_names:
            cand = out_dir / name
            if cand.is_symlink():
                raise WorkbenchError(f'禁止写入或覆盖符号链接目标：{name}', code='symlink_blocked', exit_code=2)
            if cand.is_dir():
                raise WorkbenchError(f'目标文件名被同名子目录占用：{name}', code='path_conflict', exit_code=2)
            if not cand.resolve().is_relative_to(out_resolved):
                raise WorkbenchError(f'目标路径越界：{name}', code='path_outside_book', exit_code=2)

    if not args.dry_run and not has_blocking:
        same_name, other_name = [], []
        if out_dir.is_dir():
            for p in sorted(out_dir.iterdir()):
                if (p.is_symlink() or p.is_file()) and p.suffix.lower() in ('.md', '.txt'):
                    if p.name in all_target_names:
                        same_name.append(p.name)
                    else:
                        n_old = chapter_number(p)
                        if n_old in new_num_names:
                            other_name.append(p.name)
        if other_name:
            raise WorkbenchError(
                f'目标目录已有同章号但不同文件名的章节文件（如 {other_name[0]}），写入会造成重复章号',
                code='duplicate_chapter',
                exit_code=1,
            )
        if same_name:
            in_drafts = out_dir.is_relative_to((book / '草稿').resolve())
            if not args.overwrite:
                hint = '请更换 --out 或显式加 --overwrite' if in_drafts else '为防覆盖已有正文，请更换 --out 至草稿/暂存目录'
                raise WorkbenchError(
                    f'目标目录已存在 {len(same_name)} 个同名章节文件（如 {same_name[0]}），{hint}',
                    code='file_exists',
                    exit_code=2,
                )
            if not in_drafts:
                raise WorkbenchError(
                    f'--overwrite 仅允许覆盖 草稿/ 下的暂存切分目录；禁止覆写已有正文目录 {out_rel}',
                    code='overwrite_blocked',
                    exit_code=2,
                )

        # L6: Transactional staging write
        dir_existed = out_dir.exists()
        if not dir_existed:
            out_dir.parent.mkdir(parents=True, exist_ok=True)
            stage_dir = out_dir.with_name(f'.{out_dir.name}.{os.getpid()}.stage')
            stage_dir.mkdir(parents=False, exist_ok=False)
            try:
                for e, fname in entry_filenames:
                    heading = f'# 第{e["chapter"]}章' + (f' {e["title"]}' if e['title'] else '')
                    body = e['body']
                    payload_txt = heading + '\n\n' + (body + '\n' if body else '')
                    with (stage_dir / fname).open('x', encoding='utf-8', newline='\n') as f:
                        f.write(payload_txt)
                    written += 1
                for fname, payload_txt, _ in extra_writes:
                    with (stage_dir / fname).open('x', encoding='utf-8', newline='\n') as f:
                        f.write(payload_txt)
                    extra_written.append(fname)
                os.replace(stage_dir, out_dir)
            except BaseException:
                shutil.rmtree(stage_dir, ignore_errors=True)
                raise
        else:
            created_new: list[Path] = []
            try:
                for e, fname in entry_filenames:
                    dest_file = out_dir / fname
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
                        created_new.append(dest_file)
                    written += 1
                for fname, payload_txt, _ in extra_writes:
                    dest_file = out_dir / fname
                    if args.overwrite and dest_file.exists():
                        tmp_file = dest_file.with_name(f'.{dest_file.name}.{os.getpid()}.tmp')
                        with tmp_file.open('x', encoding='utf-8', newline='\n') as f:
                            f.write(payload_txt)
                        os.replace(tmp_file, dest_file)
                    elif not dest_file.exists():
                        with dest_file.open('x', encoding='utf-8', newline='\n') as f:
                            f.write(payload_txt)
                        created_new.append(dest_file)
                    extra_written.append(fname)
            except BaseException:
                for p_new in created_new:
                    p_new.unlink(missing_ok=True)
                raise

    # Strip body from volumes/zero_chapters for JSON summary
    json_volumes = [{'line': v['line'], 'label': v['label'], 'preface_han': v['preface_han']} for v in parsed['volumes']]
    json_zeros = [{'line': z['line'], 'title': z['title'], 'han': z['han']} for z in parsed['zero_chapters']]
    exit_code = int(has_blocking)

    if getattr(args, 'json', False):
        print(json.dumps({
            'ok': not has_blocking,
            'schema_version': SCHEMA_VERSION,
            'source': str(src),
            'encoding': encoding,
            'dry_run': bool(args.dry_run),
            'out_dir': out_dir.relative_to(book).as_posix(),
            'chapter_count': len(entries),
            'first_chapter': first_num,
            'last_chapter': max_num,
            'total_han': total_han,
            'total_fanqie': total_fq,
            'preface_han': parsed['preface_han'],
            'volume_preface_han': sum(v['preface_han'] for v in parsed['volumes']),
            'zero_chapters': json_zeros,
            'volumes': json_volumes,
            'volume_resets': parsed['volume_resets'],
            'skipped_segments': skipped_segments,
            'duplicates': parsed['duplicates'],
            'duplicate_details': parsed['duplicate_details'],
            'collapsed_duplicate_headings': parsed['collapsed_duplicate_headings'],
            'renumber_map': renumber_map,
            'missing': parsed['missing'],
            'missing_ranges': range_list(parsed['missing']),
            'empty_chapters': parsed['empty_chapters'],
            'garble_count': parsed['garble_count'],
            'written': written,
            'extra_files_written': extra_written,
        }, ensure_ascii=False, indent=2))
        return exit_code

    vol_prefaces = [v for v in parsed['volumes'] if v['preface_han']]
    tag = '预演' if args.dry_run else ('已拒绝切分' if has_blocking else '已切分')
    print(
        f'{tag} {len(entries)} 章（{cid(first_num)}–{cid(max_num)}）｜编码 {encoding}｜'
        f'总汉字 {total_han:,}（番茄约 {total_fq:,}）｜识别卷标 {len(parsed["volumes"])} 个'
    )
    if parsed['volume_resets']:
        print('  已自动检测卷内重编号并累计偏移：' + '；'.join(f'{r["volume"]}(+{r["offset"]})' for r in parsed['volume_resets']))
    if parsed['preface_han']:
        action = '落盘至 楔子.md' if preface_mode == 'file' else ('并入首章' if preface_mode == 'merge-into-first' else '跳过')
        print(f'  卷首序言/简介（{parsed["preface_han"]} 汉字）：{action}')
    if vol_prefaces:
        print('  卷标后引言：' + '；'.join(f'{v["label"]} {v["preface_han"]} 汉字' for v in vol_prefaces))
    for z in parsed['zero_chapters']:
        action = '落盘至 楔子.md' if preface_mode == 'file' else ('并入首章' if preface_mode == 'merge-into-first' else '跳过')
        print(f'  第0章/楔子（第{z["line"]}行，{z["han"]} 汉字）：{action}')
    if parsed['extras']:
        print(f'  非正文章（番外/感言/附录）：识别 {len(parsed["extras"])} 篇')
    if parsed['missing']:
        print('  缺章提醒：' + short_ranges(parsed['missing']))
    if parsed['empty_chapters']:
        print('  空章提醒：' + short_ranges(parsed['empty_chapters']) + ('（已拦截，如确认保留请加 --allow-empty）' if empty_blocking else ''))
    if parsed['duplicates']:
        print('  重复章号拦截：' + short_ranges(parsed['duplicates']) + '（可用 --on-duplicate sequential|suffix 处理）')
    if renumber_map:
        print(f'  已按出现顺序重编号 {len(renumber_map)} 章')
    if parsed['garble_count']:
        print(f'  乱码残字提醒：检测到 {parsed["garble_count"]} 处 U+FFFD')
    if not args.dry_run and not has_blocking:
        extra_hint = f'（另写出 {len(extra_written)} 个非正文章文件）' if extra_written else ''
        print(f'  已安全写入：{out_dir.relative_to(book).as_posix()}{extra_hint}（原始生肉文件只读零修改）')
    return exit_code


def cmd_adopt(book: Path, args) -> int:
    """Validate candidate chapter (Track 1 hygiene + heading/published guard) and atomically adopt into 正文/."""
    want_json = bool(getattr(args, 'json', False))
    dry_run = bool(getattr(args, 'dry_run', False))
    want_strict_single = bool(getattr(args, 'strict_single', False))
    backup_existing = bool(getattr(args, 'backup_existing', False))

    target_n = args.chapter
    if target_n < 1:
        raise WorkbenchError('目标章号须从 1 开始（如 C001）', code='invalid_args', exit_code=2)

    cfg = load_book_config(book, disabled=getattr(args, 'no_config', False))
    directory = resolve_chapters_dir(args, cfg)
    is_default_dir = is_default_chapters_dir(args, cfg, directory)
    raw_dir_p = Path(directory).expanduser()
    unresolved_dir = raw_dir_p if raw_dir_p.is_absolute() else (book / raw_dir_p)
    if unresolved_dir.is_symlink():
        raise WorkbenchError(f'禁止写入符号链接目录：{directory}', code='symlink_blocked', exit_code=2)
    target_dir = in_book(book, directory)
    if target_dir.resolve() == book.resolve() or any(
        target_dir.is_relative_to((book / name).resolve()) for name in ('设定', '记忆', '大纲', '参考', '导出')
    ):
        raise WorkbenchError(f'adopt 目标目录不能指向作品根目录或非正文目录：{directory}', code='invalid_dest', exit_code=2)
    target_file = target_dir / f'{cid(target_n)}.md'

    if is_default_dir:
        raw_pub = cfg.get('published_chapter')
        pub_ch = raw_pub if isinstance(raw_pub, int) else 0
        if pub_ch > 0 and target_n <= pub_ch:
            raise WorkbenchError(
                f'{cid(target_n)} 在已发布范围（published_chapter={pub_ch}）内，严禁通过 adopt 覆写或重采',
                code='published_locked',
                exit_code=2,
            )

    raw_src_p = Path(args.source).expanduser()
    unresolved_src = raw_src_p if raw_src_p.is_absolute() else (book / raw_src_p)
    if unresolved_src.is_symlink():
        raise WorkbenchError(f'禁止从符号链接读取候选稿：{args.source}', code='symlink_blocked', exit_code=2)
    src = in_book(book, args.source)
    if not src.exists():
        raise WorkbenchError(f'候选稿不存在：{args.source}', code='source_not_found', exit_code=2)
    if not src.is_file():
        raise WorkbenchError(f'候选稿须为书内普通文件：{args.source}', code='invalid_source', exit_code=2)
    if src.resolve() == target_file.resolve():
        raise WorkbenchError('候选稿与目标正式章路径相同，禁止自采覆写', code='source_collision', exit_code=2)

    if target_file.is_symlink():
        raise WorkbenchError(f'禁止覆盖符号链接目标：{target_file.relative_to(book).as_posix()}', code='symlink_blocked', exit_code=2)
    if target_file.is_dir():
        raise WorkbenchError(f'目标路径被目录占用：{target_file.relative_to(book).as_posix()}', code='path_conflict', exit_code=2)
    if target_file.exists() and not backup_existing:
        raise WorkbenchError(
            f'目标正式章已存在：{target_file.relative_to(book).as_posix()}（防覆写拦截；确需替换请加 --backup-existing）',
            code='target_exists',
            exit_code=2,
        )

    receipt_path: Path | None = None
    receipt_arg = getattr(args, 'receipt', None)
    if receipt_arg:
        raw_rec_p = Path(receipt_arg).expanduser()
        unresolved_rec = raw_rec_p if raw_rec_p.is_absolute() else (book / raw_rec_p)
        if unresolved_rec.is_symlink():
            raise WorkbenchError(f'禁止通过符号链接写入回执：{receipt_arg}', code='symlink_blocked', exit_code=2)
        receipt_path = in_book(book, receipt_arg)
        drafts_root = (book / '草稿').resolve()
        if not receipt_path.is_relative_to(drafts_root) or receipt_path == drafts_root:
            raise WorkbenchError(
                f'回执文件仅允许写入作品目录 草稿/ 下：{receipt_arg}',
                code='invalid_receipt_path',
                exit_code=2,
            )
        if receipt_path.is_dir():
            raise WorkbenchError('回执路径不能是目录', code='path_conflict', exit_code=2)

    raw_bytes = src.read_bytes()
    if raw_bytes.startswith(b'\xef\xbb\xbf'):
        raw_text_bytes = raw_bytes[3:]
    else:
        raw_text_bytes = raw_bytes
    try:
        text = raw_text_bytes.decode('utf-8')
    except UnicodeDecodeError as exc:
        raise WorkbenchError(f'候选稿 UTF-8 解码失败：{exc}', code='encoding_error', exit_code=2) from exc
    if '\r' in text:
        text = text.replace('\r\n', '\n').replace('\r', '\n')
    text = clean_invisible(text)
    out_bytes = text.encode('utf-8')
    cand_sha = hashlib.sha256(raw_bytes).hexdigest()
    expected_out_sha = hashlib.sha256(out_bytes).hexdigest()
    first_nonempty = next((ln.strip() for ln in text.splitlines() if ln.strip()), '')
    norm_first = normalize_digits(first_nonempty)
    if not re.match(rf'^#\s+第\s*(?:0*{target_n}|{re.escape(chinese(target_n))})\s*章(?:\s+.*|[：:、.\-].*)?$', norm_first):
        raise WorkbenchError(
            f'候选稿首行须以「# 第{target_n}章 」开头（当前为：{first_nonempty[:40]}）',
            code='heading_mismatch',
            exit_code=1,
        )

    det = inspect_chapter(text, expected_n=target_n)
    ignored = parse_ignore_names(str(cfg.get('ignore_names') or ''), getattr(args, 'ignore_names', None) or '')
    hyg = inspect_hygiene(
        text,
        ignore_names=ignored,
        rhythm_mode=str(cfg.get('rhythm') or 'fast'),
        genre=str(cfg.get('genre') or ''),
        register=str(cfg.get('register') or ''),
        expected_n=target_n,
        strict_single=want_strict_single,
    )

    blockers: list[dict[str, Any]] = []
    for item in det['hard']:
        blockers.append({'track': 'mechanical', 'code': item.get('type', 'hard'), 'message': item['message']})
    for item in hyg['issues']:
        blockers.append({'track': 'hygiene', 'code': item['code'], 'message': item['message']})
    if det['han'] == 0 and not blockers:
        blockers.append({'track': 'mechanical', 'code': 'empty', 'message': '候选稿正文汉字数为 0'})

    blocked = bool(blockers)
    backup_rel: str | None = None
    adopted_sha: str | None = None
    adopted = False

    if not blocked and not dry_run:
        target_dir.mkdir(parents=True, exist_ok=True)
        if target_file.exists() and backup_existing:
            old_dir = target_dir / '旧版'
            old_dir.mkdir(parents=True, exist_ok=True)
            stamp = _dt.datetime.now(_dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
            bak_path = old_dir / f'{cid(target_n)}_{stamp}.md'
            idx = 1
            while bak_path.exists():
                bak_path = old_dir / f'{cid(target_n)}_{stamp}_{idx}.md'
                idx += 1
            shutil.copy2(target_file, bak_path)
            backup_rel = bak_path.relative_to(book).as_posix()

        tmp_file = target_file.with_name(f'.{target_file.name}.{os.getpid()}.tmp')
        tmp_created = False
        try:
            with tmp_file.open('wb') as f:
                tmp_created = True
                f.write(out_bytes)
            os.replace(tmp_file, target_file)
            tmp_created = False
        finally:
            if tmp_created:
                tmp_file.unlink(missing_ok=True)

        adopted_bytes = target_file.read_bytes()
        adopted_sha = hashlib.sha256(adopted_bytes).hexdigest()
        if adopted_sha != expected_out_sha:
            raise WorkbenchError('写入后 SHA-256 读回核验不一致', code='integrity_mismatch', exit_code=2)
        adopted = True

    result = {
        'ok': not blocked,
        'schema_version': SCHEMA_VERSION,
        'adopted': adopted,
        'dry_run': dry_run,
        'chapter': target_n,
        'cid': cid(target_n),
        'source': src.relative_to(book).as_posix(),
        'target': target_file.relative_to(book).as_posix(),
        'backup_path': backup_rel,
        'candidate_sha256': cand_sha,
        'adopted_sha256': adopted_sha,
        'han': det['han'],
        'fanqie': det['fanqie'],
        'hints': det['hints'],
        'hygiene_issues': hyg['issues'],
        'vitality_hints': hyg.get('vitality_hints', []),
        'strict_single_hits': hyg.get('strict_single_hits', []),
        'rhythm': hyg['rhythm'],
        'blockers': blockers,
    }

    if receipt_path is not None and not blocked and not dry_run:
        receipt_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_rec = receipt_path.with_name(f'.{receipt_path.name}.{os.getpid()}.tmp')
        rec_created = False
        try:
            with tmp_rec.open('w', encoding='utf-8', newline='\n') as f:
                rec_created = True
                f.write(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
            os.replace(tmp_rec, receipt_path)
            rec_created = False
        finally:
            if rec_created:
                tmp_rec.unlink(missing_ok=True)

    if want_json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return int(blocked)

    if blocked:
        print(f'拒绝采用 {cid(target_n)}（命中 {len(blockers)} 项轨 1/机械硬伤，未写入正文）：')
        for b in blockers:
            print(f'  - [{b["track"]}/{b["code"]}] {b["message"]}')
        return 1

    tag = '预演通过' if dry_run else '已原子采用'
    bak_msg = f'（旧稿已备份至 {backup_rel}）' if backup_rel else ''
    print(
        f'{tag}：{result["source"]} -> {result["target"]}｜'
        f'{det["han"]:,} 汉字（番茄约 {det["fanqie"]:,}）｜sha256:{(adopted_sha or expected_out_sha)[:12]}{bak_msg}'
    )
    if hyg.get('vitality_hints'):
        print('  轨 2 生命力复盘提示（非阻断）：' + '；'.join(v['message'] for v in hyg['vitality_hints']))
    if hyg.get('strict_single_hits'):
        print(f'  终审单处提示：{len(hyg["strict_single_hits"])} 处')
    return 0
