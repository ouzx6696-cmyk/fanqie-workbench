"""One read-only view of the book, with separate whole-book and target coordinates."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .common import (SCHEMA_VERSION, VERSION, WorkbenchError, cid, count_han, extract_h2_section,
                     in_book, load_book_config, read, scan_chapters, short_ranges, split_title)
from .flavor import lint_flavor_contract, load_flavor_contract
from .metrics import compute_library_health, format_library_health
from .outline import audit_native_samples, extract_chapter_brief, find_chapter_outline
from .routes import INTENTS, route
from .rules import normalize_register, resolve_carrier_tier


def _ledger(text: str) -> tuple[int | None, set[int]]:
    hot = extract_h2_section(text, '本幕热态', '本幕起跑')
    mark = re.search(r'^\s*-\s*截至章号(?:与所属卷幕)?\s*[：:]\s*C(\d+)', hot, re.M | re.I)
    snapshots = extract_h2_section(text, '阶段快照')
    settled = set()
    for section in re.split(r'(?m)(?=^### )', snapshots):
        head = re.match(r'###\s*截至\s*C(\d+)', section, re.I)
        done = re.search(r'(?mi)^-\s*结算完成\s*[：:]\s*C(\d+)\s*$', section)
        if head and done and int(head[1]) == int(done[1]):
            settled.add(int(head[1]))
    return int(mark[1]) if mark else None, settled


def decide(*, intent: str, stage: str, substage: str, target: int, pending: list[str],
           act: str | None, opening: bool, cross_act: bool) -> dict[str, Any]:
    """An intent limits recommendations. It never authorizes an actual disk write."""
    chapter = cid(target)
    task = 'opening' if opening else 'write'
    action, stop = 'draft', '交候选即停，不改正文、不记账'
    command = f'pack {chapter} --intent {intent}' + (' --cross-act' if cross_act else '')
    if intent in ('review', 'plan', 'library'):
        task = action = intent
        stop, command = route(task)['stop_after'], None
    elif 'verify_continuity' in pending:
        task, action, stop, command = 'library', 'verify_continuity', '核实缺章、空稿或接管起点', None
    elif 'published_lock' in pending:
        task, action, stop, command = 'serial', 'blocked_published', '目标在已发布范围，停止写入或改号', None
    elif intent == 'settle':
        task, action, stop = 'serial', 'settle', '核对本幕与快照，未获授权不跨幕'
        command = f'check {act} --brief --seams --hygiene --strict' if act and 'settle_act' in pending else None
    elif 'initialize' in pending:
        task, action, stop = 'start', 'initialize', '仅正式立项建档，试读按给定材料完成'
        command = None if intent == 'draft' else 'init --stage seed'
    elif 'historical_rewrite' in pending:
        task, action, stop = 'revision', 'review_history', '核对当时可见事实和改稿授权，不直接覆盖原稿'
    elif 'settle_act' in pending and intent == 'draft':
        task, action, stop, command = 'serial', 'settle', '先核本幕结算与跨幕范围', None
    elif intent != 'draft' and 'lock_samples' in pending:
        task, action, stop = 'start', 'lock_samples', '核对三章，选取有出处的样段'
        command = 'check C001-C003 --brief --seams --hygiene --strict'
    elif intent != 'draft' and 'initialize_state' in pending:
        task, action, stop, command = 'start', 'initialize_state', '建账并回填采用事实', 'init --stage serial'
    elif intent != 'draft' and 'settle_act' in pending:
        task, action, stop = 'serial', 'settle', '按采用版补账，核对本幕与快照，未获授权不跨幕'
        command = f'check {act} --brief --seams --hygiene --strict'
    elif intent != 'draft' and 'sync_ledger' in pending:
        task, action, stop, command = 'serial', 'sync_ledger', '先按采用版核对账本截至章，勿重复采用', None
    elif 'cross_act' in pending and not cross_act:
        task, action, stop, command = 'serial', 'confirm_scope', '核对跨幕授权，获准后按下一幕轻纲装包', None
    elif 'fill_flavor' in pending:
        task, action, stop, command = 'flavor', 'fill_flavor', '补足目光、体温与表达约定', None
    elif 'outline' in pending and intent != 'draft':
        task, action, stop, command = 'plan', 'outline', '补当章主戏与揭示上限后重新装包', None
    elif intent == 'adopt' and 'published_lock' not in pending:
        action, stop = 'prepare_adoption', '核对选稿、授权和检查结果，采用成功后再记账'
    return {**route(task), 'intent': intent, 'action': action, 'stop_after': stop,
            'stage': stage, 'substage': substage, 'target': chapter, 'pending': pending,
            'next_command': command, 'adopt_command': (
                f'adopt {chapter} --from 草稿/候选/{chapter}.md --receipt 草稿/证据/{chapter}.adopt.json'
                if action == 'prepare_adoption' else None)}


def inspect_book_status(book: Path, *, target: int | None = None, chapters_dir: str | None = None,
                        no_config: bool = False, quiet: bool = False, intent: str = 'write',
                        outline: str | None = None, counts: dict[int, int] | None = None,
                        cross_act: bool = False) -> dict[str, Any]:
    if intent not in INTENTS or (target is not None and target < 1):
        raise WorkbenchError('任务或目标章号无效', code='invalid_args', exit_code=2)
    book_cfg = load_book_config(book)
    cfg = {} if no_config else book_cfg
    directory = (chapters_dir or str(cfg.get('chapters_dir') or '正文')).strip()
    genre, rhythm = str(cfg.get('genre') or ''), str(cfg.get('rhythm') or 'fast')
    published = book_cfg.get('published_chapter', 0)
    if type(published) is not int or published < 0:
        raise WorkbenchError('请核实 published_chapter', code='invalid_published_chapter', exit_code=2)
    config = {'title': cfg.get('title') or None, 'genre': genre, 'rhythm': rhythm,
              'carrier': resolve_carrier_tier(str(cfg.get('carrier') or ''), rhythm_mode=rhythm, genre=genre),
              'register': normalize_register(str(cfg.get('register') or ''), genre),
              'published_chapter': published, 'chapters_dir': directory}
    chapters = {}
    missing = []
    if in_book(book, directory).is_dir():
        chapters, missing, _ = scan_chapters(book, directory, None, start_from_one=False,
                                             allow_empty=True, quiet_ignored=quiet)
    han = dict(counts or {})
    # Counts are metadata only. A historical pack still computes whole-book
    # totals; prose from later chapters never enters the compiled context.
    for n, path in chapters.items():
        if n not in han:
            han[n] = count_han(split_title(read(path), expected_n=n)[1])
    latest = max(chapters, default=0)
    n = target or latest + 1
    total = sum(han.values())
    before = sum(v for k, v in han.items() if k < n)
    empty = sorted(k for k, v in han.items() if not v)
    continuous = 0
    while han.get(continuous + 1):
        continuous += 1
    flavor = load_flavor_contract(book)
    bible = book / '设定/作品设定.md'
    samples = extract_h2_section(read(bible), '原生样段', '原生品味样段') if bible.is_file() else ''
    sample_audit = audit_native_samples(samples, max_chapter=latest)
    locked = sample_audit['locked']
    state = book / '记忆/状态账.md'
    initialized = state.is_file()
    through, settled = _ledger(read(state)) if initialized else (None, set())
    _, _, start, end, _, text, _ = find_chapter_outline(book, n, outline)
    last_start, last_end = find_chapter_outline(book, latest, None)[2:4] if latest else (None, None)
    at_end = bool(last_start and latest == last_end)
    last_act = f'{cid(last_start)}-{cid(last_end)}' if last_start and last_end else None
    target_act = f'{cid(start)}-{cid(end)}' if start is not None and end is not None else None
    has_config = (book / 'book.yaml').is_file()
    pending, gaps = [], []

    def need(key: str, reason: str) -> None:
        pending.append(key)
        gaps.append(reason)

    if not has_config:
        need('initialize', '缺少 book.yaml，先区分旧稿接管和新书立项')
    if not flavor.exists:
        gaps.append('缺少 设定/风味契约.md，旧库可用原文和样段定味')
    gaps.extend(lint_flavor_contract(flavor))
    if not latest and not flavor.core_text:
        need('fill_flavor', '首章前先确定本书风味')
    if n <= published:
        need('published_lock', '目标在已发布范围内，禁止采用覆盖')
    if n <= latest:
        need('historical_rewrite', '目标在已有正文范围内，按当时可见事实处理')
    if n > latest and (missing or empty or n > latest + 1 or (latest and not continuous)):
        need('verify_continuity', f'核实续写起点，连续有效至 {cid(continuous) if continuous else "未确认"}')
        if missing:
            gaps.append('正文缺章：' + short_ranges(missing))
        if empty:
            gaps.append('正文空稿：' + short_ranges(empty))
    if continuous >= 3 and n > latest:
        if not locked:
            need('lock_samples', '核对黄金三章，锁入有出处的原生样段')
        if not initialized:
            need('initialize_state', '缺少连载状态账')
        elif through != latest:
            need('sync_ledger', f'状态账截至章与 {cid(latest)} 未核齐，请核对采用事实')
    if at_end and n > latest and continuous == latest:
        if latest in settled:
            need('cross_act', '已有本幕结算标记，跨幕前核对授权')
        else:
            need('settle_act', '本幕待结算，检查后补快照与结算标记')
    if not extract_chapter_brief(text, n):
        need('outline', f'请补 {cid(n)} 的核心主戏和揭示上限')
    health = compute_library_health(book)
    if health and health['flags']:
        gaps.append(format_library_health(health))
    if not has_config:
        stage, sub = 'seed', 'uninitialized'
    elif not latest and ('fill_flavor' in pending or 'outline' in pending):
        stage, sub = 'seed', 'config_pending'
    elif 'lock_samples' in pending or 'initialize_state' in pending:
        stage, sub = 'debut', 'lock_pending'
    elif 'settle_act' in pending:
        stage, sub = 'act_end', ''
    elif n <= 3 or before < 20000:
        stage, sub = 'debut', 'cold_start' if n <= 3 else 'sprint_20k'
    else:
        stage, sub = 'serial', ''
    routing = decide(intent=intent, stage=stage, substage=sub, target=n, pending=pending,
                     act=last_act, opening=n <= 3 or before < 20000, cross_act=cross_act)
    progress = {'chapter_count': len(chapters), 'latest_chapter': latest, 'latest_cid': cid(latest) if latest else None,
                'continuous_to': continuous, 'next_chapter': n, 'next_cid': cid(n), 'total_han': total,
                'before_target_han': before, 'milestone_10k': total >= 10000, 'milestone_20k': total >= 20000,
                'samples_locked': locked, 'state_initialized': initialized, 'ledger_through': through,
                'samples_verified': sample_audit['verified'], 'samples_status': (
                    'missing' if not locked else 'verified' if sample_audit['verified'] else 'unverified'),
                'samples_unsourced': sample_audit['unsourced'],
                'samples_future': sample_audit['future'],
                'sample_sources': sample_audit['source_chapters'],
                'act_settled': at_end and latest in settled,
                'target_act_end': bool(start is not None and end == n),
                'current_act_range': last_act,
                'target_act_range': target_act,
                'act_range': target_act or last_act}
    return {'ok': True, 'schema_version': SCHEMA_VERSION, 'version': VERSION, 'book_dir': str(book),
            'config': config, 'progress': progress, 'stage': stage, 'substage': sub, 'routing': routing,
            'gaps': gaps, 'next_command': routing['next_command'], 'library_health': health}
