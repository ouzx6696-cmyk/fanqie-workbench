"""Deterministic 5-layer context compiler (pack) with chained --delta folding and budget degradation."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

from . import history
from .bookstate import inspect_book_status
from .common import (
    SCHEMA_VERSION,
    WorkbenchError,
    cid,
    count_han,
    extract_h2_section,
    in_book,
    is_ignored_ai_name,
    load_book_config,
    parse_ignore_names,
    read,
    resolve_chapters_dir,
    scan_chapters,
    split_markdown_sections,
    split_title,
)
from .flavor import lint_flavor_contract, load_flavor_contract, render_flavor_for_pack
from .fs import atomic_write_text, resolve_drafts_dest, short_sha
from .metrics import (
    compute_voice_baseline,
    format_library_health,
    format_voice_baseline,
)
from .outline import (
    audit_native_samples,
    dedup_snapshot_against_hot,
    extract_chapter_brief,
    extract_h2_preamble,
    extract_irreversible_log,
    extract_latest_snapshot,
    extract_locked_boundaries,
    extract_meaningful_head,
    extract_meaningful_tail,
    find_chapter_outline,
    has_real_native_samples,
    lint_native_samples,
    match_sections,
    match_table_rows,
    parse_manifest,
    scan_foreshadowing_windows,
    strip_empty_fields,
    strip_future_act_lines,
    strip_future_cast_lines,
)
from .rules import (
    AI_NAME_PATTERN,
    ARCHIVED_CAST_H2_TITLES,
    TAKEOVER_PUBLISHED_MIN,
    VOICE_BASELINE_MIN_CHAPTERS,
    VOICE_BASELINE_WINDOW,
)

_PACK_AI_NAMES_RE = re.compile(AI_NAME_PATTERN)


def _parse_pack_layers(pack_text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    matches = list(re.finditer(r'^<!--\s*(L\d_[A-Z_]+|ENGINE_BRIEFING)\s*-->\s*$', pack_text, re.M))
    for i, m in enumerate(matches):
        lid = m.group(1)
        if lid == 'ENGINE_BRIEFING':
            continue
        start = m.end() + 1 if m.end() < len(pack_text) and pack_text[m.end():m.end() + 1] == '\n' else m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(pack_text)
        out[lid] = pack_text[start:end].strip()
    return out


def _split_h2_with_preamble(text: str) -> tuple[str, list[tuple[str, str]]]:
    lines = text.split('\n')
    pre_lines: list[str] = []
    rest_idx = len(lines)
    for idx, ln in enumerate(lines):
        if ln.startswith('## '):
            rest_idx = idx
            break
        pre_lines.append(ln)
    return '\n'.join(pre_lines).strip(), split_markdown_sections('\n'.join(lines[rest_idx:]), level=2)


def _delta_fold_h2(content: str, prev_layer_text: str) -> str:
    """Fold top-level ## sections and leading preamble unchanged since previous pack layer."""
    if not content or not prev_layer_text:
        return content
    if content.strip() == prev_layer_text.strip() or f'sha256:{short_sha(content)}' in prev_layer_text:
        return f'> 〔整层同前包未变 · sha256:{short_sha(content)}〕'
    preamble, secs = _split_h2_with_preamble(content)
    prev_preamble, prev_secs = _split_h2_with_preamble(prev_layer_text)
    if not preamble and not secs:
        return content
    prev_map = {t: b for t, b in prev_secs}
    out: list[str] = []
    if preamble:
        pre_tag = f'sha256:{short_sha(preamble)}'
        if (prev_preamble and prev_preamble == preamble) or (pre_tag in prev_layer_text):
            out.append(f'{preamble.splitlines()[0]}\n> 〔同前包未变 · {pre_tag}〕')
        else:
            out.append(preamble)
    for title, body in secs:
        sec_tag = f'sha256:{short_sha(body)}'
        if title in prev_map and (prev_map[title] == body or sec_tag in prev_map[title]):
            out.append(f'## {title}\n> 〔同前包未变 · {sec_tag}〕')
        else:
            out.append(body)
    return '\n\n'.join(out)


def _delta_fold_blocks(blocks: list[str], prev_layer_text: str) -> list[str]:
    if not prev_layer_text:
        return blocks
    out: list[str] = []
    for blk in blocks:
        blk_s = blk.strip()
        blk_tag = f'sha256:{short_sha(blk_s)}' if blk_s else ''
        if blk_s and (blk_s in prev_layer_text or blk_tag in prev_layer_text):
            out.append(f'{blk_s.splitlines()[0]}\n> 〔已实读同前包 · {blk_tag}〕')
        else:
            out.append(blk)
    return out


def _estimate_tokens(text: str) -> int:
    return int(round(len(text) * 0.95))


def cmd_pack(book: Path, args) -> int:
    """Deterministic JIT Context Compiler aligned with KV-cache monotonic prefix order."""
    want_json = bool(getattr(args, 'json', False))
    target_n = args.chapter
    if target_n < 1:
        raise WorkbenchError('目标章号须从 1 开始（如 C001）', code='invalid_args', exit_code=2)
    if args.act_start is not None and args.act_start < 1:
        raise WorkbenchError('本幕起始章号须从 1 开始（如 C001）', code='invalid_args', exit_code=2)

    cfg = load_book_config(book, disabled=getattr(args, 'no_config', False))
    directory = resolve_chapters_dir(args, cfg)
    prose_folder = in_book(book, directory)
    outline_path, chapter_outline, inferred_act_start, inferred_act_end, act_outline, outline_txt, struct_warns = find_chapter_outline(
        book, target_n, args.outline
    )
    act_start = args.act_start if args.act_start is not None else (inferred_act_start or max(1, target_n - 6))
    if act_start > target_n:
        act_start = target_n
    include_act_contract = bool(getattr(args, 'include_act_contract', False))
    act_outline_filtered, act_contract_stripped = strip_future_act_lines(
        act_outline, target_n, inferred_act_end, include_act_contract=include_act_contract
    )

    if chapter_outline:
        manifest, saw_manifest_sec, saw_any_label = parse_manifest(chapter_outline)
    else:
        manifest = {'characters': [], 'rules': [], 'foreshadowing': [], 'foreshadowing_new': [], 'state_focus': ''}
        saw_manifest_sec, saw_any_label = False, False

    outline_warn: list[str] = []
    if not chapter_outline:
        outline_warn.append(f'未在 大纲/ 中找到 {cid(target_n)} 的章纲切片，请先在构盘态排本幕单章轻章纲')
    elif not extract_chapter_brief(outline_txt, target_n):
        outline_warn.append(f'{cid(target_n)} 章纲切片的「核心主戏」尚未填写')

    manifest_warn: list[str] = []
    if chapter_outline and saw_manifest_sec and not saw_any_label:
        manifest_warn.append(
            f'{cid(target_n)} 章纲包含召唤清单但未解析出有效标签，请检查标签名（出场人物/动用规则与器物/关联伏笔/状态关注）'
        )

    warnings: dict[str, list[str]] = {
        'missing_outline': outline_warn, 'structure_drift': struct_warns, 'empty_manifest': manifest_warn,
        'missing_prev_chapter': [], 'rewrite_spoiler_risk': [], 'missing_characters': [],
        'missing_rules': [], 'missing_foreshadowing': [], 'due_foreshadowing': [],
        'overdue_foreshadowing': [], 'budget_overflow': [], 'sample_hygiene': [], 'sample_provenance': [],
        'flavor_contract': [], 'ai_collapsed_names': [], 'library_entropy': [],
    }

    ch_map: dict[int, Path] = {}
    folder_rel = directory
    body_cache: dict[int, str] = {}
    han_cache: dict[int, int] = {}
    raw_cache: dict[int, str] = {}
    total_book_chapters = 0
    if prose_folder.is_dir():
        ch_map, _, folder_rel = scan_chapters(
            book, directory, None, start_from_one=False, allow_empty=True, quiet_ignored=want_json
        )
        total_book_chapters = len(ch_map)

    is_historical_rewrite = bool(ch_map) and max(ch_map) >= target_n
    if is_historical_rewrite:
        cutoff = cid(target_n - 1) if target_n > 1 else '开篇前'
        warnings['rewrite_spoiler_risk'] = [
            f'历史回写 {cid(target_n)}，证据截至{cutoff}。按来源章号筛选样段、人物、规则、热态、总账、快照与伏笔信息，'
            '缺少出处的动态资料可能省略。请总控用当时快照和此前采用正文核对缺口，补注来源章号后重新全量装包。'
        ]
        # Act plans can include the outcome even when the normal end-of-act
        # window is open. The target chapter outline remains authoritative.
        if act_outline_filtered and not include_act_contract:
            visible_act = history.act(act_outline_filtered, target_n)
            act_contract_stripped = act_contract_stripped or visible_act != act_outline_filtered
            act_outline_filtered = visible_act
    if target_n > 1:
        prev_n = target_n - 1
        if prev_n not in ch_map:
            warnings['missing_prev_chapter'] = [f'缺少紧前章 {cid(prev_n)} 正文（若非明确中段接管起点，请先补齐前章后再续写）']
        else:
            prev_raw = read(ch_map[prev_n]).strip()
            raw_cache[prev_n] = prev_raw
            _, prev_body, _ = split_title(prev_raw, expected_n=prev_n)
            body_cache[prev_n] = prev_body
            prev_han = count_han(prev_body)
            han_cache[prev_n] = prev_han
            if prev_han == 0:
                warnings['missing_prev_chapter'] = [f'紧前章 {cid(prev_n)} 为空稿，尚不具备连续续写前文']

    raw_pub = cfg.get('published_chapter')
    published_ch = raw_pub if isinstance(raw_pub, int) else 0
    is_takeover = published_ch >= TAKEOVER_PUBLISHED_MIN

    # L0 & L3 rules
    creative_genes = locked_boundaries = scale_preamble = native_samples = ''
    summoned_rules: list[str] = []
    cold_start = True
    sample_audit = audit_native_samples('')
    bible_path = book / '设定' / '作品设定.md'
    if bible_path.is_file():
        bible_txt = read(bible_path)
        creative_genes = strip_empty_fields(extract_h2_section(bible_txt, '创作基因'))
        locked_boundaries = strip_empty_fields(extract_locked_boundaries(bible_txt))
        if locked_boundaries and locked_boundaries in creative_genes:
            locked_boundaries = ''
        raw_samples = extract_h2_section(bible_txt, '原生样段', '原生品味样段')
        if is_historical_rewrite:
            raw_samples = history.samples(raw_samples, target_n)
            creative_genes = history.constants(creative_genes, target_n)
            locked_boundaries = history.constants(locked_boundaries, target_n)
        sample_audit = audit_native_samples(raw_samples, max_chapter=max(ch_map, default=0))
        if has_real_native_samples(raw_samples):
            native_samples = raw_samples
            cold_start = False
            warnings['sample_hygiene'] = lint_native_samples(
                raw_samples,
                is_takeover=is_takeover,
                carrier=str(cfg.get('carrier') or ''),
                rhythm_mode=str(cfg.get('rhythm') or 'fast'),
                genre=str(cfg.get('genre') or ''),
            )
            if not sample_audit['verified']:
                warnings['sample_provenance'] = [
                    '原生样段缺少可核来源或含超出当前采用范围的章号；按未核样段处理，请核对来源后重装。'
                ]
        sec2 = extract_h2_section(bible_txt, '世界刻度', '世界基础刻度', '硬规则')
        scale_body = strip_empty_fields(extract_h2_preamble(sec2))
        if scale_body:
            scale_preamble = sec2.splitlines()[0].strip() + '\n' + scale_body
            if is_historical_rewrite:
                scale_preamble = history.constants(scale_preamble, target_n)
        rule_secs = [(t, b) for t, b in split_markdown_sections(bible_txt, level=3) if not t.startswith('切片')]
        summoned_rules, warnings['missing_rules'] = match_sections(rule_secs, manifest['rules'])
        if is_historical_rewrite:
            summoned_rules = history.cards(summoned_rules, target_n, manifest['rules'])
    elif manifest['rules']:
        warnings['missing_rules'] = list(manifest['rules'])

    # L3 cast + early AI collapsed name check
    summoned_chars: list[str] = []
    cast_path = book / '设定' / '人物.md'
    cast_txt = read(cast_path) if cast_path.is_file() else ''
    if cast_txt and manifest['characters']:
        matched_cards, still_missing = match_sections(split_markdown_sections(cast_txt, level=3), manifest['characters'])
        if is_historical_rewrite:
            summoned_chars.extend(history.cards(matched_cards, target_n, manifest['characters']))
        else:
            summoned_chars.extend(strip_future_cast_lines(card) for card in matched_cards)
        if still_missing:
            minor_sec = extract_h2_section(cast_txt, '小人物')
            if is_historical_rewrite:
                minor_sec = history.cast_table(minor_sec, target_n)
            minor_rows, found_minors = match_table_rows(
                minor_sec, still_missing, first_col_only=True
            )
            if minor_rows:
                summoned_chars.append('\n'.join(minor_rows))
            still_missing2 = [t for t in still_missing if t not in found_minors]
            if still_missing2:
                arch_sec = extract_h2_section(cast_txt, *ARCHIVED_CAST_H2_TITLES)
                if is_historical_rewrite:
                    arch_sec = history.cast_table(arch_sec, target_n, archived=True)
                arch_rows, found_arch = match_table_rows(arch_sec, still_missing2, first_col_only=True)
                if arch_rows:
                    summoned_chars.append('### 召回已归档角色\n' + '\n'.join(arch_rows))
                still_missing2 = [t for t in still_missing2 if t not in found_arch]
            warnings['missing_characters'] = still_missing2
    elif manifest['characters']:
        warnings['missing_characters'] = list(manifest['characters'])

    ignored_names = parse_ignore_names(str(cfg.get('ignore_names') or ''))
    name_candidates: list[str] = list(manifest['characters'])
    if cast_txt and not is_historical_rewrite:
        for h3_title, _ in split_markdown_sections(cast_txt, level=3):
            name_candidates.append(h3_title)
        minor_sec = extract_h2_section(cast_txt, '小人物')
        for ln in minor_sec.splitlines():
            s = ln.strip()
            if s.startswith('|') and not re.match(r'^\|[\s\-:|]+\|$', s):
                cells = [c.strip() for c in s.strip('|').split('|')]
                if cells and cells[0] and '姓名' not in cells[0]:
                    name_candidates.append(cells[0])
    ai_name_hits: list[str] = []
    for cand in name_candidates:
        for m in _PACK_AI_NAMES_RE.finditer(cand):
            hit = m.group(0)
            if not is_ignored_ai_name(hit, ignored_names) and hit not in ai_name_hits:
                ai_name_hits.append(hit)
    if ai_name_hits:
        warnings['ai_collapsed_names'] = ai_name_hits

    # L1 state & L3 foreshadowing
    hot_state = irreversible_log = latest_snapshot = ''
    summoned_foreshadow: list[str] = []
    state_path = book / '记忆' / '状态账.md'
    state_initialized = state_path.is_file()
    if state_initialized:
        state_txt = read(state_path)
        if is_historical_rewrite:
            state_txt = history.state(state_txt, target_n)
        hot_state = strip_empty_fields(extract_h2_section(state_txt, '热态', '本幕起跑'))
        focus_tokens: list[str] = []
        if manifest.get('state_focus'):
            focus_tokens.extend(re.split(r'[、,，/／;；\s]+', manifest['state_focus']))
        focus_tokens.extend(manifest.get('rules', []))
        focus_tokens.extend(manifest.get('foreshadowing', []))
        focus_tokens.extend(manifest.get('characters', []))
        hist_cap = (target_n - 1) if is_historical_rewrite else None
        irreversible_log = extract_irreversible_log(
            extract_h2_section(state_txt, '不可逆总账', '不可逆后果', '里程碑'),
            limit=15, focus_tokens=focus_tokens, max_chapter=hist_cap,
        )
        latest_snapshot = extract_latest_snapshot(extract_h2_section(state_txt, '阶段快照'), max_chapter=hist_cap)
        if manifest['foreshadowing']:
            fs_rows, found_fs = match_table_rows(
                extract_h2_section(state_txt, '伏笔'), manifest['foreshadowing'], id_mode=True
            )
            summoned_foreshadow = fs_rows
            new_fs_low = {t.lower() for t in manifest.get('foreshadowing_new', [])}
            warnings['missing_foreshadowing'] = [
                t for t in manifest['foreshadowing'] if t not in found_fs and t.lower() not in new_fs_low
            ]
        due_fs, overdue_fs = scan_foreshadowing_windows(
            state_txt, target_n, historical_rewrite=is_historical_rewrite
        )
        warnings['due_foreshadowing'] = due_fs
        warnings['overdue_foreshadowing'] = overdue_fs
    elif manifest['foreshadowing'] and not cold_start:
        new_fs_low = {t.lower() for t in manifest.get('foreshadowing_new', [])}
        warnings['missing_foreshadowing'] = [t for t in manifest['foreshadowing'] if t.lower() not in new_fs_low]

    latest_snapshot = dedup_snapshot_against_hot(hot_state, latest_snapshot)
    l1_content = '\n\n'.join(x for x in [strip_empty_fields(act_outline_filtered), hot_state, irreversible_log, latest_snapshot] if x)
    fs_block = ('### 关联伏笔\n' + '\n'.join(summoned_foreshadow)) if summoned_foreshadow else ''
    l3_summoned_parts = summoned_rules + summoned_chars + ([fs_block] if fs_block else [])
    l3_content = '\n\n'.join(x for x in l3_summoned_parts if x)
    seed_untracked_fs = (
        [t for t in manifest['foreshadowing'] if t.lower() not in {x.lower() for x in manifest.get('foreshadowing_new', [])}]
        if (not state_initialized and cold_start and manifest['foreshadowing'])
        else []
    )

    # L2 prose + voice baseline
    no_prose = bool(getattr(args, 'no_prose', False))
    act_chapters: list[tuple[int, str, int, str, str]] = []
    voice_baseline: dict[str, Any] | None = None
    if ch_map:
        min_ch = act_start - 1 if target_n == act_start and act_start > 1 else act_start
        for n in sorted(ch_map):
            if min_ch <= n < target_n:
                p_ch = ch_map[n]
                rel_p = f'{folder_rel}/{p_ch.name}' if folder_rel != '.' else p_ch.name
                raw_t = raw_cache.get(n)
                if raw_t is None:
                    raw_t = read(p_ch).strip()
                    raw_cache[n] = raw_t
                if n in body_cache:
                    h_t = han_cache[n]
                else:
                    _, body_t, _ = split_title(raw_t, expected_n=n)
                    body_cache[n] = body_t
                    h_t = count_han(body_t)
                    han_cache[n] = h_t
                act_chapters.append((n, cid(n), h_t, raw_t, rel_p))

        non_empty_prior: list[int] = []
        for n in sorted(ch_map):
            if n >= target_n:
                continue
            if n not in han_cache:
                _, b_t, _ = split_title(read(ch_map[n]), expected_n=n)
                body_cache[n] = b_t
                han_cache[n] = count_han(b_t)
            if han_cache[n] > 0:
                non_empty_prior.append(n)
        if len(non_empty_prior) >= VOICE_BASELINE_MIN_CHAPTERS:
            win_nums = non_empty_prior[-VOICE_BASELINE_WINDOW:]
            voice_baseline = compute_voice_baseline([body_cache[n] for n in win_nums])

    flavor_contract = load_flavor_contract(book)
    if is_historical_rewrite:
        flavor_contract = history.visible_flavor(flavor_contract, target_n)
    warnings['flavor_contract'] = lint_flavor_contract(flavor_contract)
    flavor_block = render_flavor_for_pack(flavor_contract, cold_start=cold_start)

    voice_baseline_block = ''
    if voice_baseline:
        voice_baseline_block = (
            f'## 声线基准（近{voice_baseline["window_chapters"]}章实测）\n'
            f'> {format_voice_baseline(voice_baseline)}（近章漂移对照；本书风味契约与原生样段优先）'
        )
    l0_content = '\n\n'.join(
        x for x in [flavor_block, creative_genes, locked_boundaries, scale_preamble, native_samples, voice_baseline_block] if x
    )

    status = inspect_book_status(book, target=target_n, chapters_dir=directory, counts=han_cache,
                                 cross_act=getattr(args, 'cross_act', False),
                                 no_config=getattr(args, 'no_config', False), quiet=True,
                                 outline=args.outline, intent=getattr(args, 'intent', 'write'))
    routing = status['routing']
    pack_stage, pack_substage = status['stage'], status['substage']
    briefing_lines = [
        '<!-- ENGINE_BRIEFING -->',
        f'- 阶段：{pack_stage}{f"/{pack_substage}" if pack_substage else ""}｜目标：{cid(target_n)}',
        f'- 角色：{routing["role"]}｜当前动作：{routing["action"]}｜停止点：{routing["stop_after"]}',
        f'- 必读：{", ".join(routing["required_docs"])}',
        f'- 禁读：{", ".join(routing["forbidden_docs"]) or "无"}',
    ]
    if routing['adopt_command']:
        briefing_lines.append(f'- 仅获准定稿后：{routing["adopt_command"]}')
    pre_hints = warnings['rewrite_spoiler_risk'] if is_historical_rewrite else status['gaps']
    if pre_hints:
        briefing_lines.append(f'- 前置提示：{"；".join(pre_hints)}')
    briefing_block = '\n'.join(briefing_lines) + '\n'

    library_health = status['library_health']
    if library_health and library_health['flags']:
        warnings['library_entropy'] = [format_library_health(library_health)]

    want_delta = bool(getattr(args, 'delta', False))
    against_arg = getattr(args, 'against', None)
    delta_against_rel: str | None = None
    prev_layers: dict[str, str] = {}
    delta_mode = False
    delta_fallback = False
    if want_delta:
        against_path: Path | None = None
        if against_arg:
            cand_against = in_book(book, against_arg)
            if not cand_against.is_file():
                raise WorkbenchError(f'--against 指定的对照装包不存在：{against_arg}', code='against_not_found', exit_code=2)
            against_path = cand_against
        elif target_n > 1:
            auto_against = book / '草稿' / f'pack_{cid(target_n - 1)}.md'
            if auto_against.is_file():
                against_path = auto_against
        if against_path is not None and target_n != act_start and not is_historical_rewrite:
            parsed_prev = _parse_pack_layers(read(against_path))
            if parsed_prev:
                prev_layers = parsed_prev
                delta_mode = True
                delta_against_rel = against_path.relative_to(book).as_posix()
        if not delta_mode:
            delta_fallback = True

    total_act_han = sum(x[2] for x in act_chapters)
    budget_tokens = getattr(args, 'budget_tokens', None)
    raw_prose_window = getattr(args, 'prose_window', 3)
    prose_window = 3 if raw_prose_window is None else int(raw_prose_window)

    def _compile_pack(
        kept_chs: list[tuple[int, str, int, str, str]],
        dropped_chs: list[tuple[int, str, int, str, str]],
        *,
        use_delta: bool = False,
    ) -> tuple[str, list[tuple[str, str]], str, dict[str, str], int, int]:
        eff_l0 = _delta_fold_h2(l0_content, prev_layers.get('L0_BOOK_CONSTANTS', '')) if use_delta else l0_content
        eff_l1 = _delta_fold_h2(l1_content, prev_layers.get('L1_ACT_STATE', '')) if use_delta else l1_content
        if use_delta and l3_summoned_parts:
            eff_l3 = '\n\n'.join(_delta_fold_blocks(l3_summoned_parts, prev_layers.get('L3_SUMMONED', '')))
        else:
            eff_l3 = l3_content

        if no_prose:
            prose_manifest_lines = [f'- {c_id}：{rel_p}（{h_cnt:,} 汉字）' for _, c_id, h_cnt, _, rel_p in kept_chs]
            l2_txt = (
                '### 待用 read_file 实读的本幕正文清单\n' + '\n'.join(prose_manifest_lines)
                if prose_manifest_lines else ''
            )
        else:
            summarized_earlier: list[str] = []
            for ch_n, c_id, h_cnt, raw_t, _ in dropped_chs:
                t_title, b_txt, _ = split_title(raw_t, expected_n=ch_n)
                head = extract_meaningful_head(b_txt)
                tail = extract_meaningful_tail(b_txt)
                head_part = f'｜首段：{head}' if head and head != tail else ''
                summarized_earlier.append(f'- {c_id} {t_title}（{h_cnt} 汉字）{head_part}｜正文末段（非完整事实摘要）：{tail}')
            prev_l2 = prev_layers.get('L2_ACT_PROSE', '') if use_delta else ''
            kept_blocks: list[str] = []
            for ch_n, c_id, h_cnt, raw_t, _ in kept_chs:
                raw_s = raw_t.strip()
                raw_tag = f'sha256:{short_sha(raw_s)}' if raw_s else ''
                if use_delta and prev_l2 and ch_n < (target_n - 1) and raw_s and (raw_s in prev_l2 or raw_tag in prev_l2):
                    t_title, b_txt, _ = split_title(raw_t, expected_n=ch_n)
                    tail = extract_meaningful_tail(b_txt, max_chars=160)
                    kept_blocks.append(f'- {c_id} {t_title}（{h_cnt} 汉字｜已读同稿 {raw_tag}）｜衔接尾锚：{tail}')
                else:
                    kept_blocks.append(raw_t)
            l2_txt = '\n\n'.join(
                (['### 前段已渐进降级摘要（超预算）\n' + '\n'.join(summarized_earlier)] if summarized_earlier else [])
                + kept_blocks
            )
        cur_layers = [
            ('L0_BOOK_CONSTANTS', eff_l0), ('L1_ACT_STATE', eff_l1), ('L2_ACT_PROSE', l2_txt),
            ('L3_SUMMONED', eff_l3), ('L4_TARGET_OUTLINE', chapter_outline),
        ]
        parts: list[str] = []
        ranges: dict[str, str] = {}
        line_cursor = 1
        for lid, content in cur_layers:
            if not content:
                continue
            block = f'<!-- {lid} -->\n{content}\n\n'
            n_lines = block.count('\n')
            ranges[lid.split('_')[0]] = f'L{line_cursor}-L{line_cursor + n_lines - 1}'
            line_cursor += n_lines
            parts.append(block)
        assembled = ''.join(parts) + briefing_block
        brief_lines = briefing_block.count('\n')
        return l2_txt, cur_layers, assembled, ranges, line_cursor + brief_lines, _estimate_tokens(assembled)

    degraded = False
    dropped_chapters: list[tuple[int, str, int, str, str]] = []
    full_chapters = list(act_chapters)
    _, layers, prompt_text, layer_ranges, cur_line, est_tokens = _compile_pack(
        full_chapters, dropped_chapters, use_delta=delta_mode
    )

    if not no_prose:
        while len(full_chapters) > 1 and (
            (prose_window > 0 and len(full_chapters) > prose_window)
            or sum(x[2] for x in full_chapters) > args.max_act_han
            or (budget_tokens is not None and est_tokens > budget_tokens)
        ):
            degraded = True
            dropped_chapters.append(full_chapters.pop(0))
            _, layers, prompt_text, layer_ranges, cur_line, est_tokens = _compile_pack(
                full_chapters, dropped_chapters, use_delta=delta_mode
            )

    delta_saved_chars = 0
    if delta_mode:
        _, _, full_prompt_text, _, _, _ = _compile_pack(full_chapters, dropped_chapters, use_delta=False)
        delta_saved_chars = max(0, len(full_prompt_text) - len(prompt_text))

    loaded_han = 0 if no_prose else sum(x[2] for x in full_chapters)
    over_budget = bool(budget_tokens is not None and not no_prose and est_tokens > budget_tokens)
    budget_overflow_tokens = (est_tokens - budget_tokens) if (over_budget and budget_tokens is not None) else 0
    if over_budget and budget_tokens is not None:
        warnings['budget_overflow'] = [
            f'最终装包约 {est_tokens:,} token，超出 --budget-tokens={budget_tokens:,} 上限 {budget_overflow_tokens:,}（已保留保底最近 1 章全文）'
        ]

    active_warnings = {k: v for k, v in warnings.items() if v}

    out_arg = getattr(args, 'out', None)
    written_out: str | None = None
    if out_arg:
        dest = resolve_drafts_dest(book, out_arg, label='装包文件')
        atomic_write_text(dest, prompt_text)
        written_out = dest.relative_to(book).as_posix()

    takeover_pub_hint = total_book_chapters >= TAKEOVER_PUBLISHED_MIN and published_ch == 0
    meta = {
        'title': str(cfg.get('title') or '').strip() or None, 'target': cid(target_n), 'act_start': cid(act_start),
        'has_act_contract': bool(act_outline), 'act_contract_stripped': act_contract_stripped,
        'prose_window': prose_window, 'outline_file': outline_path.relative_to(book).as_posix() if outline_path else None,
        'has_flavor_contract': flavor_contract.exists,
        'flavor_banned_count': len(flavor_contract.banned_terms),
        'flavor_watch_count': len(flavor_contract.watch_terms),
        'cold_start': cold_start, 'state_initialized': state_initialized, 'no_prose': no_prose,
        'out': written_out, 'layer_ranges': layer_ranges,
        'included_chapters': [c for _, c, _, _, _ in full_chapters],
        'prose_files': [rel_p for _, _, _, _, rel_p in full_chapters],
        'summarized_chapters': [c for _, c, _, _, _ in dropped_chapters],
        'loaded_han': loaded_han, 'total_act_han': total_act_han, 'est_tokens': est_tokens,
        'budget_tokens': budget_tokens, 'over_budget': over_budget, 'budget_overflow_tokens': budget_overflow_tokens,
        'degraded': degraded, 'delta_mode': delta_mode, 'delta_fallback': delta_fallback,
        'delta_against': delta_against_rel, 'delta_saved_chars': delta_saved_chars,
        'historical_rewrite': is_historical_rewrite, 'voice_baseline': voice_baseline,
        'samples_verified': sample_audit['verified'], 'samples_status': (
            'missing' if not sample_audit['locked'] else 'verified' if sample_audit['verified'] else 'unverified'),
        'sample_sources': sample_audit['source_chapters'],
        'progress': status['progress'],
        'library_health': library_health, 'manifest': manifest, 'routing': routing, 'warnings': active_warnings,
    }

    if want_json:
        payload: dict[str, Any] = {'ok': True, 'schema_version': SCHEMA_VERSION, 'meta': meta}
        if not written_out:
            payload['layers'] = [{'id': lid, 'content': content} for lid, content in layers]
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        if written_out:
            ranges_txt = ' '.join(f'{k}:{v}' for k, v in layer_ranges.items())
            print(f'已无损写入装包：{written_out}（{len(prompt_text.encode("utf-8")):,} 字节 / {cur_line - 1} 行 / 约 {est_tokens:,} token｜{ranges_txt}）')
        else:
            sys.stdout.write(prompt_text)
        if active_warnings:
            print('装包校验提示：' + json.dumps(active_warnings, ensure_ascii=False), file=sys.stderr)
            if active_warnings.get('ai_collapsed_names'):
                print(
                    '坍缩名提示：设定/人物.md 或召唤清单含高危坍缩名；若为本书刻意保留角色，请写入 book.yaml 的 ignore_names 豁免。',
                    file=sys.stderr,
                )
        if cold_start:
            print('冷启动提示：尚未锁定原生品味样段，请将黄金三章（旧书取截末 1–2 幕）2–4 段洁净正文写入 设定/作品设定.md 锁定 L0。', file=sys.stderr)
        if not state_initialized:
            print('冷启动提示：尚未启用 记忆/状态账.md，锁样后运行 init --stage serial 建账。', file=sys.stderr)
        if seed_untracked_fs:
            print(
                f'冷启动提示：本章召唤清单含未建账伏笔（{"、".join(seed_untracked_fs)}），启用 记忆/状态账.md 后将自动召回。',
                file=sys.stderr,
            )
        if act_contract_stripped:
            print('防剧透隔离：当前为幕前中段，已自动剥离幕末状态变更合同（写幕末 2 章或传 --include-act-contract 时可见）。', file=sys.stderr)
        if takeover_pub_hint:
            print(f'接管提示：正文目录已有 {total_book_chapters} 章但 book.yaml 中 published_chapter 为 0，若为已发旧书请先填实际已发章号以锁定不可逆保护。', file=sys.stderr)
        if est_tokens > 19000 and not no_prose:
            print(f'体积提示：当前装包约 {est_tokens:,} token，若需进一步收紧上下文可加 --budget-tokens 14000 或 --prose-window 2。', file=sys.stderr)
        if no_prose:
            han_desc = f'纯结构包（待实读 {len(full_chapters)} 章 / 幕内累计 {total_act_han:,} 汉字）'
        elif degraded:
            han_desc = f'装入全文 {len(full_chapters)} 章 + 摘要 {len(dropped_chapters)} 章（{loaded_han:,} / {total_act_han:,} 汉字，约 {est_tokens:,} token）'
        else:
            han_desc = f'装入全文 {len(full_chapters)} 章（{loaded_han:,} 汉字，约 {est_tokens:,} token）'
        print(
            f'[pack] {cid(target_n)}｜本幕起算 {cid(act_start)}｜{han_desc}'
            + ('｜已增量折叠' if delta_mode else '')
            + ('｜已渐进降级' if degraded else ''),
            file=sys.stderr,
        )
    return 0
