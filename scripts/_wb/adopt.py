"""Atomic chapter adoption command: validate Track-1 hygiene, enforce locks, and write with SHA-256 verification."""
from __future__ import annotations

import datetime as _dt
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Any

from .audit import inspect_cast_name_typos, inspect_chapter, inspect_hygiene
from .common import (
    SCHEMA_VERSION,
    WorkbenchError,
    chinese,
    cid,
    extract_h2_section,
    is_default_chapters_dir,
    load_book_config,
    normalize_digits,
    parse_ignore_names,
    read,
    resolve_chapters_dir,
)
from .flavor import load_flavor_contract
from .fs import (
    assert_no_symlink,
    assert_writable_chapter_dir,
    atomic_write_bytes,
    atomic_write_text,
    clean_invisible,
    in_book,
    resolve_drafts_dest,
    sha256_bytes,
)
from .outline import extract_cast_names, find_chapter_outline, has_real_native_samples
from .rules import build_revision_guide


def cmd_adopt(book: Path, args) -> int:
    """Validate candidate chapter (Track 1 hygiene + heading/published guard) and atomically adopt into 正文/."""
    want_json = bool(getattr(args, 'json', False))
    dry_run = bool(getattr(args, 'dry_run', False))
    want_strict_single = bool(getattr(args, 'strict_single', False))
    want_strict_flavor = bool(getattr(args, 'strict_flavor', False))
    backup_existing = bool(getattr(args, 'backup_existing', False))

    target_n = args.chapter
    if target_n < 1:
        raise WorkbenchError('目标章号须从 1 开始（如 C001）', code='invalid_args', exit_code=2)

    cfg = load_book_config(book, disabled=getattr(args, 'no_config', False))
    directory = resolve_chapters_dir(args, cfg)
    is_default_dir = is_default_chapters_dir(args, cfg, directory, book=book)
    target_dir = assert_writable_chapter_dir(book, directory, cmd_label='adopt ')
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

    assert_no_symlink(book, args.source, action='读取候选稿')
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
        receipt_path = resolve_drafts_dest(book, receipt_arg, label='回执文件', code='invalid_receipt_path')

    raw_bytes = src.read_bytes()
    raw_text_bytes = raw_bytes[3:] if raw_bytes.startswith(b'\xef\xbb\xbf') else raw_bytes
    try:
        text = raw_text_bytes.decode('utf-8')
    except UnicodeDecodeError as exc:
        raise WorkbenchError(f'候选稿 UTF-8 解码失败：{exc}', code='encoding_error', exit_code=2) from exc
    if '\r' in text:
        text = text.replace('\r\n', '\n').replace('\r', '\n')
    text = clean_invisible(text)
    out_bytes = text.encode('utf-8')
    cand_sha = sha256_bytes(raw_bytes)
    expected_out_sha = sha256_bytes(out_bytes)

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
    cast_path = book / '设定' / '人物.md'
    if cast_path.is_file():
        cast_names = extract_cast_names(read(cast_path))
        if cast_names:
            det['hints'].extend(inspect_cast_name_typos(text, cast_names, ignore_names=ignored, expected_n=target_n))
    flavor_contract = load_flavor_contract(book)
    hyg = inspect_hygiene(
        text,
        ignore_names=ignored,
        carrier=str(cfg.get('carrier') or ''),
        rhythm_mode=str(cfg.get('rhythm') or 'fast'),
        genre=str(cfg.get('genre') or ''),
        register=str(cfg.get('register') or ''),
        expected_n=target_n,
        strict_single=want_strict_single,
        banned_terms=flavor_contract.banned_terms,
        watch_terms=flavor_contract.watch_terms,
        exempt_terms=flavor_contract.exempt_terms,
    )

    blockers: list[dict[str, Any]] = []
    for item in det['hard']:
        blockers.append({'track': 'mechanical', 'code': item.get('type', 'hard'), 'message': item['message']})
    for item in hyg['issues']:
        blockers.append({'track': 'hygiene', 'code': item['code'], 'message': item['message']})
    if want_strict_flavor:
        for fc in hyg.get('flavor_clashes', []):
            if fc.get('severity', 'hard') != 'watch':
                blockers.append({'track': 'flavor', 'code': fc['code'], 'message': fc['message']})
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

        atomic_write_bytes(target_file, out_bytes)
        adopted_sha = sha256_bytes(target_file.read_bytes())
        if adopted_sha != expected_out_sha:
            raise WorkbenchError('写入后 SHA-256 读回核验不一致', code='integrity_mismatch', exit_code=2)
        adopted = True

    revision_guide: dict[str, Any] | None = None
    milestone_hints: list[str] = []
    if blocked:
        revision_guide = build_revision_guide(
            blockers,
            genre=str(cfg.get('genre') or ''),
            carrier=str(cfg.get('carrier') or ''),
        )
    else:
        if target_n == 3:
            bible_path = book / '设定' / '作品设定.md'
            bible_txt = read(bible_path) if bible_path.is_file() else ''
            raw_samples = extract_h2_section(bible_txt, '原生样段', '原生品味样段') if bible_txt else ''
            if not has_real_native_samples(raw_samples):
                milestone_hints.append(
                    '黄金三章已齐但尚未锁入原生样段：建议跑 check C001-C003 --brief --seams --hygiene，'
                    '抽洁净原句锁入 设定/作品设定.md ## 原生样段 后运行 init --stage serial'
                )
        _, _, act_s, act_e, _, _, _ = find_chapter_outline(book, target_n, None)
        if act_s is not None and act_e is not None and act_e == target_n:
            ch_span = f'{cid(act_s)}-{cid(target_n)}'
            milestone_hints.append(
                f'本幕已收尾（{ch_span}）：建议跑 check {ch_span} --brief --seams --hygiene 完成幕末接缝、漂移与清熵结算'
            )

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
        'flavor_clashes': hyg.get('flavor_clashes', []),
        'strict_single_hits': hyg.get('strict_single_hits', []),
        'rhythm': hyg['rhythm'],
        'blockers': blockers,
        'revision_guide': revision_guide,
        'milestone_hints': milestone_hints,
    }

    receipt_warning: str | None = None
    if receipt_path is not None and not blocked and not dry_run:
        try:
            atomic_write_text(receipt_path, json.dumps(result, ensure_ascii=False, indent=2) + '\n')
        except OSError as exc:
            receipt_warning = f'正式章已采用，但回执写入失败（{exc}）：{receipt_path.relative_to(book).as_posix()}'
    if receipt_warning:
        result['receipt_warning'] = receipt_warning

    if want_json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return int(blocked)

    if blocked:
        track_label = {'hygiene': '卫生', 'mechanical': '机械', 'flavor': '风味'}
        print(f'拒绝采用 {cid(target_n)}（命中 {len(blockers)} 项阻断项，未写入正文）：')
        for b in blockers:
            print(f'  - [{track_label.get(b["track"], b["track"])}/{b["code"]}] {b["message"]}')
        if revision_guide:
            ex = revision_guide['recommended_example']
            print(f'  审改必读：{"、".join(revision_guide["required_docs"])}｜异题材对照：{ex["path"]}（{ex["label"]}）')
            for sg in revision_guide['surgeries']:
                print(f'  手术指引 [{sg["code"]}]：{sg["action"]}')
            print(f'  纪律：{revision_guide["rule"]}')
        return 1

    tag = '预演通过' if dry_run else '已原子采用'
    bak_msg = f'（旧稿已备份至 {backup_rel}）' if backup_rel else ''
    print(
        f'{tag}：{result["source"]} -> {result["target"]}｜'
        f'{det["han"]:,} 汉字（番茄约 {det["fanqie"]:,}）｜sha256:{(adopted_sha or expected_out_sha)[:12]}{bak_msg}'
    )
    if hyg.get('flavor_clashes'):
        hard_cnt = sum(1 for fc in hyg['flavor_clashes'] if fc.get('severity', 'hard') != 'watch')
        watch_cnt = len(hyg['flavor_clashes']) - hard_cnt
        if hard_cnt and watch_cnt:
            hint_desc = f'共 {len(hyg["flavor_clashes"])} 处（硬穿帮 {hard_cnt} 处加 --strict-flavor 可硬拦；语境复核 {watch_cnt} 处仅作提醒）'
        elif hard_cnt:
            hint_desc = f'共 {hard_cnt} 处，未阻断；加 --strict-flavor 可硬拦'
        else:
            hint_desc = f'语境复核 {watch_cnt} 处（审词不禁用，仅作提醒）'
        print(f'  本书破味词提示（{hint_desc}）：')
        for fc in hyg['flavor_clashes'][:12]:
            print(f'    - [风味/flavor_clash] {fc["message"]}')
    other_vh = [v for v in hyg.get('vitality_hints', []) if v['code'] != 'flavor_clash']
    if other_vh:
        print('  轨 2 生命力复盘提示（非阻断）：' + '；'.join(v['message'] for v in other_vh))
    if det.get('hints'):
        print(f'  排版与呆板自查提示（非阻断，共 {len(det["hints"])} 处）：')
        for dh in det['hints'][:10]:
            print(f'    - [排版/{dh["type"]}] {dh["message"]}')
    if hyg.get('strict_single_hits'):
        print(f'  终审单处提示：{len(hyg["strict_single_hits"])} 处')
    for mh in milestone_hints:
        print(f'  里程碑提示：{mh}')
    if receipt_warning:
        print(f'  {receipt_warning}', file=sys.stderr)
    return 0
