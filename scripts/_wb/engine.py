"""Lightweight unified engine facade and deterministic file-derived book stage router."""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from .adopt import cmd_adopt
from .common import ROOT, WorkbenchError
from .bookstate import inspect_book_status
from .metrics import cmd_check, cmd_stats
from .pack import cmd_pack
from .project import cmd_export, cmd_init
from .split import cmd_split


def cmd_status(book: Path, args) -> int:
    """Read-only deterministic book status, doc routing, and next-step command advisor."""
    want_json = bool(getattr(args, 'json', False))
    payload = inspect_book_status(
        book,
        target=getattr(args, 'target', None),
        intent=getattr(args, 'intent', 'write'),
        cross_act=getattr(args, 'cross_act', False),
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
        f'进度：扫描到 {prog["chapter_count"]} 章（最新 {prog["latest_cid"] or "无"}）｜'
        f'累计 {prog["total_han"]:,} 汉字（1万:{"已过" if prog["milestone_10k"] else "未过"} / '
        f'2万:{"已过" if prog["milestone_20k"] else "未过"}）｜'
        f'原生样段:{"已锁" if prog["samples_locked"] else "未锁"}｜已发至:{cfg["published_chapter"]}'
    )
    print(f'角色态：{rt["role"]}｜必读：{", ".join(rt["required_docs"])}')
    print(f'当前动作：{rt["action"]}｜停止点：{rt["stop_after"]}')
    print(f'禁读：{", ".join(rt["forbidden_docs"]) or "无"}')
    if payload['gaps']:
        print('前置缺口与提醒：')
        for g in payload['gaps']:
            print(f'  - {g}')
    print(f'下一步：{payload["next_command"] or rt["stop_after"]}')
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

    def status(self, target: int | None = None, *, chapters_dir: str | None = None,
               intent: str = 'write', cross_act: bool = False) -> dict[str, Any]:
        return inspect_book_status(
            self.book,
            target=target,
            intent=intent,
            cross_act=cross_act,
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
        intent: str = 'write',
        cross_act: bool = False,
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
                intent=intent,
                cross_act=cross_act,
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
        titles: bool = False,
        title_refs: list[str] | None = None,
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
                titles=titles,
                title_ref=title_refs,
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
