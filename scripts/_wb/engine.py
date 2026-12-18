"""Lightweight unified engine facade and deterministic file-derived book stage router."""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from .adopt import cmd_adopt
from .common import (
    ROOT,
    SCHEMA_VERSION,
    VERSION,
    WorkbenchError,
    cid,
    count_han,
    extract_h2_section,
    in_book,
    load_book_config,
    read,
    scan_chapters,
    short_ranges,
    split_title,
)
from .flavor import lint_flavor_contract, load_flavor_contract
from .metrics import cmd_check, cmd_stats, compute_library_health, format_library_health
from .outline import find_chapter_outline, has_real_native_samples
from .pack import cmd_pack
from .project import cmd_export, cmd_init
from .rules import (
    normalize_register,
    resolve_carrier_tier,
    resolve_writing_routing,
)
from .split import cmd_split


def inspect_book_status(
    book: Path,
    *,
    target: int | None = None,
    chapters_dir: str | None = None,
    no_config: bool = False,
    quiet: bool = False,
) -> dict[str, Any]:
    """Deterministically infer book stage, gaps, doc routing, and next command from files on disk."""
    if not book.exists():
        routing = resolve_writing_routing('seed')
        return {
            'ok': True,
            'schema_version': SCHEMA_VERSION,
            'version': VERSION,
            'stage': 'seed',
            'substage': 'uninitialized',
            'book_dir': str(book),
            'config': {
                'title': None,
                'genre': '',
                'carrier': 'mobile',
                'register': 'balanced',
                'rhythm': 'fast',
                'published_chapter': 0,
                'chapters_dir': chapters_dir or '正文',
            },
            'progress': {
                'chapter_count': 0,
                'latest_chapter': 0,
                'latest_cid': None,
                'next_chapter': target or 1,
                'next_cid': cid(target or 1),
                'total_han': 0,
                'milestone_10k': False,
                'milestone_20k': False,
                'samples_locked': False,
                'state_initialized': False,
                'act_range': None,
            },
            'gaps': ['作品目录尚未初始化，请先运行 init --stage seed'],
            'routing': routing,
            'next_command': 'init --stage seed',
            'library_health': None,
        }

    cfg = load_book_config(book, disabled=no_config)
    directory = chapters_dir.strip() if chapters_dir else (str(cfg.get('chapters_dir') or '').strip() or '正文')
    genre = str(cfg.get('genre') or '').strip()
    rhythm = str(cfg.get('rhythm') or 'fast').strip() or 'fast'
    carrier = resolve_carrier_tier(str(cfg.get('carrier') or ''), rhythm_mode=rhythm, genre=genre)
    register = normalize_register(str(cfg.get('register') or ''), genre)
    raw_pub = cfg.get('published_chapter')
    published_ch = raw_pub if isinstance(raw_pub, int) else 0

    has_book_yaml = (book / 'book.yaml').is_file()
    flavor = load_flavor_contract(book)
    bible_path = book / '设定' / '作品设定.md'
    bible_txt = read(bible_path) if bible_path.is_file() else ''
    samples_locked = (
        has_real_native_samples(extract_h2_section(bible_txt, '原生样段', '原生品味样段'))
        if bible_txt
        else False
    )
    state_initialized = (book / '记忆' / '状态账.md').is_file()

    outline_dir = book / '大纲'
    has_outline = outline_dir.is_dir() and any(outline_dir.glob('*.md'))

    ch_map: dict[int, Path] = {}
    missing: list[int] = []
    gaps: list[str] = []
    prose_folder = in_book(book, directory)
    if prose_folder.is_dir():
        try:
            ch_map, missing, _ = scan_chapters(
                book,
                directory,
                None,
                start_from_one=False,
                allow_empty=True,
                quiet_ignored=quiet,
            )
        except WorkbenchError as exc:
            gaps.append(str(exc))

    total_han = 0
    empty_chapters: list[int] = []
    for n, p_ch in sorted(ch_map.items()):
        _, body, _ = split_title(read(p_ch), expected_n=n)
        han = count_han(body)
        total_han += han
        if han == 0:
            empty_chapters.append(n)

    chapter_count = len(ch_map)
    latest_n = max(ch_map) if ch_map else 0
    next_n = target if target is not None else (latest_n + 1 if latest_n else 1)

    _, next_ch_outline, next_act_s, next_act_e, _, _, _ = find_chapter_outline(book, next_n, None)
    latest_act_s: int | None = None
    latest_act_e: int | None = None
    if latest_n > 0:
        _, _, latest_act_s, latest_act_e, _, _, _ = find_chapter_outline(book, latest_n, None)

    if not has_book_yaml:
        gaps.append('缺少 book.yaml（请运行 init --stage seed 建档）')
    if not flavor.exists:
        gaps.append('缺少 设定/风味契约.md')
    else:
        for msg in lint_flavor_contract(flavor):
            if msg not in gaps:
                gaps.append(msg)
    if not has_outline:
        gaps.append('缺少 大纲/ 规划文件')
    elif not next_ch_outline:
        gaps.append(f'大纲中尚未找到 {cid(next_n)} 的章纲切片')
    if missing:
        gaps.append(f'正文存在缺章：{short_ranges(missing)}')
    if empty_chapters:
        gaps.append(f'存在空稿章：{"、".join(cid(n) for n in empty_chapters)}')

    lib_health = compute_library_health(book)
    if lib_health and lib_health['flags']:
        gaps.append(f'书库熵值预警：{format_library_health(lib_health)}')

    delta_flag = ' --delta' if next_n > 1 else ''
    if not has_book_yaml or (chapter_count == 0 and (not flavor.core_text or not has_outline)):
        stage = 'seed'
        substage = 'uninitialized' if not has_book_yaml else 'config_pending'
        next_command = 'init --stage seed' if not has_book_yaml else f'pack {cid(next_n)} --out 草稿/pack_{cid(next_n)}.md{delta_flag}'
    elif chapter_count < 3 and not samples_locked:
        stage, substage = 'debut', 'cold_start'
        next_command = f'pack {cid(next_n)} --out 草稿/pack_{cid(next_n)}.md{delta_flag}'
    elif not samples_locked or not state_initialized:
        stage, substage = 'debut', 'lock_pending'
        if not samples_locked:
            gaps.append('黄金三章已满，请抽洁净原句锁入 设定/作品设定.md ## 原生样段')
            next_command = 'check C001-C003 --brief --seams --hygiene'
        else:
            gaps.append('尚未初始化连载状态账，请运行 init --stage serial')
            next_command = 'init --stage serial'
    elif target is None and latest_act_e is not None and latest_n == latest_act_e and latest_act_s is not None:
        stage, substage = 'act_end', ''
        next_command = f'check {cid(latest_act_s)}-{cid(latest_n)} --brief --seams --hygiene'
    elif total_han < 20000:
        stage, substage = 'debut', 'sprint_20k'
        next_command = f'pack {cid(next_n)} --out 草稿/pack_{cid(next_n)}.md{delta_flag}'
    else:
        stage, substage = 'serial', ''
        next_command = f'pack {cid(next_n)} --out 草稿/pack_{cid(next_n)}.md{delta_flag}'

    routing = resolve_writing_routing(stage, substage=substage)
    act_range = (
        f'{cid(next_act_s)}-{cid(next_act_e)}'
        if (next_act_s is not None and next_act_e is not None)
        else (f'{cid(latest_act_s)}-{cid(latest_act_e)}' if (latest_act_s is not None and latest_act_e is not None) else None)
    )

    return {
        'ok': True,
        'schema_version': SCHEMA_VERSION,
        'version': VERSION,
        'stage': stage,
        'substage': substage,
        'book_dir': str(book),
        'config': {
            'title': str(cfg.get('title') or '').strip() or None,
            'genre': genre,
            'carrier': carrier,
            'register': register,
            'rhythm': rhythm,
            'published_chapter': published_ch,
            'chapters_dir': directory,
        },
        'progress': {
            'chapter_count': chapter_count,
            'latest_chapter': latest_n,
            'latest_cid': cid(latest_n) if latest_n else None,
            'next_chapter': next_n,
            'next_cid': cid(next_n),
            'total_han': total_han,
            'milestone_10k': total_han >= 10000,
            'milestone_20k': total_han >= 20000,
            'samples_locked': samples_locked,
            'state_initialized': state_initialized,
            'act_range': act_range,
        },
        'gaps': gaps,
        'routing': routing,
        'next_command': next_command,
        'library_health': lib_health,
    }


def cmd_status(book: Path, args) -> int:
    """Read-only deterministic book status, doc routing, and next-step command advisor."""
    want_json = bool(getattr(args, 'json', False))
    payload = inspect_book_status(
        book,
        target=getattr(args, 'target', None),
        chapters_dir=getattr(args, 'dir', None),
        no_config=bool(getattr(args, 'no_config', False)),
        quiet=want_json,
    )
    if want_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    cfg = payload['config']
    prog = payload['progress']
    rt = payload['routing']
    stage_desc = f'{payload["stage"]}/{payload["substage"]}' if payload['substage'] else payload['stage']
    title_lbl = cfg['title'] or Path(payload['book_dir']).name
    print(
        f'作品状态：{title_lbl}｜阶段 {stage_desc}｜'
        f'carrier={cfg["carrier"]} register={cfg["register"]} rhythm={cfg["rhythm"]}'
    )
    print(
        f'进度：已采用 {prog["chapter_count"]} 章（最新 {prog["latest_cid"] or "无"}）｜'
        f'累计 {prog["total_han"]:,} 汉字（1万:{"已过" if prog["milestone_10k"] else "未过"} / '
        f'2万:{"已过" if prog["milestone_20k"] else "未过"}）｜'
        f'原生样段:{"已锁" if prog["samples_locked"] else "未锁"}｜已发至:{cfg["published_chapter"]}'
    )
    print(f'角色态：{rt["role"]}｜必读：{", ".join(rt["required_docs"])}')
    print(f'物理禁读：{", ".join(rt["forbidden_docs"]) or "无"}')
    if payload['gaps']:
        print('前置缺口与提醒：')
        for g in payload['gaps']:
            print(f'  - {g}')
    print(f'推荐下一步：{payload["next_command"]}')
    return 0


class WorkbenchEngine:
    """Unified programmatic facade over the deterministic fanqie-workbench toolkit."""

    def __init__(self, book_dir: Path | str, *, no_config: bool = False) -> None:
        resolved = Path(book_dir).expanduser().resolve()
        if resolved.is_relative_to(ROOT):
            raise WorkbenchError('请选择 Skill 目录之外的实际作品目录', code='path_in_skill', exit_code=2)
        self.book = resolved
        self.no_config = no_config

    def _ns(self, **kwargs: Any) -> SimpleNamespace:
        kwargs.setdefault('no_config', self.no_config)
        kwargs.setdefault('json', False)
        return SimpleNamespace(**kwargs)

    def status(self, target: int | None = None, *, chapters_dir: str | None = None) -> dict[str, Any]:
        return inspect_book_status(
            self.book,
            target=target,
            chapters_dir=chapters_dir,
            no_config=self.no_config,
            quiet=True,
        )

    def init(self, *, stage: str = 'seed', dry_run: bool = False, as_json: bool = False) -> int:
        if not self.book.exists() and not dry_run:
            self.book.mkdir(parents=True, exist_ok=True)
        return cmd_init(self.book, self._ns(stage=stage, dry_run=dry_run, json=as_json))

    def pack(
        self,
        chapter: int,
        *,
        delta: bool = False,
        out: str | None = None,
        against: str | None = None,
        act_start: int | None = None,
        outline: str | None = None,
        chapters_dir: str | None = None,
        max_act_han: int = 40000,
        prose_window: int = 3,
        include_act_contract: bool = False,
        budget_tokens: int | None = None,
        no_prose: bool = False,
        as_json: bool = False,
    ) -> int:
        return cmd_pack(
            self.book,
            self._ns(
                chapter=chapter,
                delta=delta,
                out=out,
                against=against,
                act_start=act_start,
                outline=outline,
                dir=chapters_dir,
                max_act_han=max_act_han,
                prose_window=prose_window,
                include_act_contract=include_act_contract,
                budget_tokens=budget_tokens,
                no_prose=no_prose,
                json=as_json,
            ),
        )

    def adopt(
        self,
        chapter: int,
        source: str,
        *,
        chapters_dir: str | None = None,
        strict_single: bool = False,
        strict_flavor: bool = False,
        backup_existing: bool = False,
        receipt: str | None = None,
        dry_run: bool = False,
        ignore_names: str | None = None,
        as_json: bool = False,
    ) -> int:
        return cmd_adopt(
            self.book,
            self._ns(
                chapter=chapter,
                source=source,
                dir=chapters_dir,
                strict_single=strict_single,
                strict_flavor=strict_flavor,
                backup_existing=backup_existing,
                receipt=receipt,
                dry_run=dry_run,
                ignore_names=ignore_names,
                json=as_json,
            ),
        )

    def check(
        self,
        chapters: str | None = None,
        *,
        chapters_dir: str | None = None,
        brief: bool = False,
        summary_only: bool = False,
        codes: str | None = None,
        limit: int | None = None,
        seams: bool = False,
        hygiene: bool = False,
        strict: bool = False,
        strict_flavor: bool = False,
        strict_single: bool = False,
        ignore_names: str | None = None,
        merge_dirs: list[str] | None = None,
        as_json: bool = False,
    ) -> int:
        return cmd_check(
            self.book,
            self._ns(
                chapters=chapters,
                dir=chapters_dir,
                brief=brief,
                summary_only=summary_only,
                codes=codes,
                limit=limit,
                seams=seams,
                hygiene=hygiene,
                strict=strict,
                strict_flavor=strict_flavor,
                strict_single=strict_single,
                ignore_names=ignore_names,
                merge_dirs=merge_dirs,
                json=as_json,
            ),
        )

    def stats(
        self,
        chapters: str | None = None,
        *,
        chapters_dir: str | None = None,
        published: int | None = None,
        daily: int | None = None,
        per_chapter: bool = False,
        as_json: bool = False,
    ) -> int:
        return cmd_stats(
            self.book,
            self._ns(
                chapters=chapters,
                dir=chapters_dir,
                published=published,
                daily=daily,
                per_chapter=per_chapter,
                json=as_json,
            ),
        )

    def split(
        self,
        source: str,
        *,
        out: str | None = None,
        dry_run: bool = False,
        on_duplicate: str = 'refuse',
        preface: str = 'file',
        allow_empty: bool = False,
        allow_gaps: bool = False,
        keep_dup_headings: bool = False,
        strip_notes: bool = False,
        overwrite: bool = False,
        as_json: bool = False,
    ) -> int:
        return cmd_split(
            self.book,
            self._ns(
                source=source,
                out=out,
                dry_run=dry_run,
                on_duplicate=on_duplicate,
                preface=preface,
                allow_empty=allow_empty,
                allow_gaps=allow_gaps,
                keep_dup_headings=keep_dup_headings,
                strip_notes=strip_notes,
                overwrite=overwrite,
                json=as_json,
            ),
        )

    def export(
        self,
        chapters: str | None = None,
        *,
        out: str = '导出/成稿.txt',
        chapters_dir: str | None = None,
        preview: bool = False,
        dry_run: bool = False,
        include_extras: bool = False,
        overwrite: bool = False,
        allow_outside: bool = False,
        number_format: str = 'chinese',
        ignore_suffix: bool = False,
        as_json: bool = False,
    ) -> int:
        return cmd_export(
            self.book,
            self._ns(
                chapters=chapters,
                out=out,
                dir=chapters_dir,
                preview=preview,
                dry_run=dry_run,
                include_extras=include_extras,
                overwrite=overwrite,
                allow_outside=allow_outside,
                number_format=number_format,
                ignore_suffix=ignore_suffix,
                json=as_json,
            ),
        )
