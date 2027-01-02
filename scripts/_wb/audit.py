"""Mechanical check, 20-code dual-track hygiene, rhythm & stockpile stats, seams, and title audit."""
from __future__ import annotations

import collections
import json
import math
from pathlib import Path
import re
from typing import Any

from .common import (
    SCHEMA_VERSION, VERSION, WorkbenchError, chapter_number_from_stem, cid, count_fanqie,
    count_han, load_book_config, parse_chapter_words, parse_cn_int, parse_range, prose_paragraphs,
    read_text, scan_chapters, split_title,
)
from .rules import (
    AI_NAME_RE, AI_TONE_RE, AUTHOR_NOTE_RE, CARRIER_THRESHOLDS, COUNT_BEAT_RE, DASH_RE, EXCL_RE,
    FIRST_ORDER_RE, FOURTH_WALL_RE, HAN_RUN, INLINE_QUOTE_RE, JIANGUO_PLACE_RE,
    LEDGER_ACCOUNTING_RE, LEDGER_ACTION_RE, LUCHEN_IDIOM_RE, MECH_SWAP_GROUPS, ONOMATOPOEIA_RE,
    PAIRED_DASH_RE, REPORT_LABEL_COLON_RE, REPORT_SEQ_RE, REPORT_SUM_RE, RESIDUE_PATTERNS,
    SECOND_ORDER_RE, SECOND_ORDER_WEIGHTS, SEMI_CLASSICAL_RE, STRUCT_COLLOQ_RE, SYMMETRIC_CLICHE_RE,
    inspect_flavor_clashes, load_flavor_contract, normalize_register, resolve_carrier_tier,
    semi_classical_ceiling,
)

_TITLE_NORM_RE = re.compile(r'[\s，。、：:；;！？!?\-—·《》“”\"\'（）()【】\[\]]+')
_TITLE_HEADING_RE = re.compile(r'^(?:#+\s*)?第\s*(\d+|[一二三四五六七八九十百千万零〇两]+)\s*章(?![程节宗案法礼规的了着过])[\s：:．.、_-]*(.+)$')
_UI_INTERACTION_RE = re.compile(r'【[^】\n]{2,}】')
_MD_STYLE_RE = re.compile(r'\*\*[^*\n]{1,40}\*\*|`[^`\n]{1,40}`')
_ENDING_AI_RE = re.compile(r'命运的齿轮|拉开了?序幕|新的征程|风暴(?:才)?刚刚开始|一切(?:才)?刚刚开始|真正的考验(?:才)?刚')


def _norm_title(title: str) -> str:
    return _TITLE_NORM_RE.sub('', (title or '').strip())


def _han_only(text: str) -> str:
    return ''.join(HAN_RUN.findall(text))


def _is_interactive_para(para: str) -> bool:
    s = para.strip()
    return s.startswith(('“', '「', '『', '"')) or ('“' in s and '”' in s) or bool(_UI_INTERACTION_RE.search(s))


def _chapter_word_bounds(raw: Any) -> tuple[int, int] | None:
    parsed = parse_chapter_words(raw)
    if not parsed:
        return None
    lo, hi, is_range = parsed
    return (lo, hi) if is_range else (int(lo * 0.7), int(lo * 1.3))


def _collect_hits(paras: list[str], pat: re.Pattern[str], *, limit: int = 8) -> list[dict[str, Any]]:
    counts: dict[str, int] = {}
    locs: dict[str, list[int]] = {}
    for idx, p in enumerate(paras, 1):
        for m in pat.finditer(p):
            term = m.group(0).strip()
            counts[term] = counts.get(term, 0) + 1
            p_list = locs.setdefault(term, [])
            if idx not in p_list and len(p_list) < 5:
                p_list.append(idx)
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], locs[kv[0]][0]))[:limit]
    return [{'term': term, 'count': cnt, 'paras': locs[term]} for term, cnt in ranked]


def _fmt_matches(matches: list[dict[str, Any]], *, limit: int = 5) -> str:
    parts = []
    for item in matches[:limit]:
        p_tag = f"@P{item['paras'][0]}" if item.get('paras') else ''
        cnt_tag = f"×{item['count']}" if item['count'] > 1 else ''
        parts.append(f"{item['term']}{cnt_tag}{p_tag}")
    return '、'.join(parts)


def _inspect_syntax_and_ledger(
    paras: list[str], body: str, *, k: float, register: str, carrier: str = 'mobile',
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Track-2 probes for telegraph staccato, report lists, mechanical swaps, and in-prose bookkeeping."""
    hints: list[dict[str, Any]] = []
    narr_sents: list[tuple[str, int]] = []
    narr_clauses: list[int] = []
    colon_non_dlg = 0
    label_colon = 0
    dash_chop = 0
    dun3 = 0
    consec_frag_p = frag_p_runs = 0
    consec_short_s = short_s_runs = 0
    short_clause_runs4 = 0
    ledger_act: list[str] = []
    ledger_acc: list[str] = []
    narr_text_parts: list[str] = []

    for i, p in enumerate(paras):
        # Ledger probe strips inline dialogue/UI quotes; skip open multi-paragraph speeches/memorials for report probe
        starts_quote = p.startswith(('“', '「', '『', '"'))
        stripped_narr = '' if starts_quote else INLINE_QUOTE_RE.sub('', p).strip()
        if stripped_narr:
            narr_text_parts.append(stripped_narr)
            ledger_act.extend(m.group(0) for m in LEDGER_ACTION_RE.finditer(stripped_narr))
            ledger_acc.extend(m.group(0) for m in LEDGER_ACCOUNTING_RE.finditer(stripped_narr))

        is_dlg = _is_interactive_para(p)
        next_p = paras[i + 1] if i + 1 < len(paras) else ''
        next_is_dlg = bool(next_p) and (
            next_p.startswith(('“', '「', '『', '"', '【'))
            or ('“' in next_p and '”' in next_p and next_p.index('“') < 12)
        )
        if is_dlg:
            consec_frag_p = 0
            consec_short_s = 0
            continue
        ph = count_han(p)
        if ph == 0:
            continue

        if p.endswith(('：', ':')) and not next_is_dlg:
            colon_non_dlg += 1
        p_no_time = re.sub(r'\d+\s*[:：]\s*\d+', '', p)
        if not p.endswith(('：', ':')):
            label_colon += len(REPORT_LABEL_COLON_RE.findall(p_no_time))

        p_no_paired = PAIRED_DASH_RE.sub('', p)
        for m in re.finditer(r'([^\s——])——([^——。！？\n]+)(?:[。！？]|$)', p_no_paired):
            tail = m.group(2).strip()
            th = count_han(tail)
            if 1 <= th <= 10 and not ONOMATOPOEIA_RE.match(tail):
                dash_chop += 1

        if ph <= 10 and not next_is_dlg and not ONOMATOPOEIA_RE.match(p):
            consec_frag_p += 1
            if consec_frag_p == 2:
                frag_p_runs += 1
        else:
            consec_frag_p = 0

        sents = [s.strip() for s in re.split(r'[。！？]+', p) if count_han(s) > 0]
        for idx_s, s in enumerate(sents):
            sh = count_han(s)
            is_lead = (idx_s == len(sents) - 1) and next_is_dlg and sh <= 10
            if ONOMATOPOEIA_RE.match(s) or COUNT_BEAT_RE.match(s) or is_lead:
                consec_short_s = 0
                continue
            narr_sents.append((s, sh))
            if s.count('、') >= 3:
                dun3 += 1
            if sh <= 8 and '，' not in s:
                consec_short_s += 1
                if consec_short_s == 3:
                    short_s_runs += 1
            else:
                consec_short_s = 0

            clauses = [c.strip() for c in re.split(r'[，,；;]+', s) if count_han(c) > 0]
            c_run = 0
            for c in clauses:
                ch = count_han(c)
                narr_clauses.append(ch)
                if ch <= 4:
                    c_run += 1
                    if c_run == 4:
                        short_clause_runs4 += 1
                else:
                    c_run = 0

    n_ns = len(narr_sents)
    avg_ns = round(sum(h for _, h in narr_sents) / n_ns, 1) if n_ns else 0.0
    bare8_pct = round(100.0 * sum(1 for s, h in narr_sents if h <= 8 and '，' not in s) / n_ns, 1) if n_ns else 0.0
    avg_cl = round(sum(narr_clauses) / len(narr_clauses), 1) if narr_clauses else 0.0
    le4_cl_pct = round(100.0 * sum(1 for x in narr_clauses if x <= 4) / len(narr_clauses), 1) if narr_clauses else 0.0

    # 1. telegraph_staccato (on mobile with natural full sentences >=18 han, tolerate occasional comedy/action beats)
    frag_p_lim = 6 if (carrier == 'mobile' and avg_ns >= 18.0) else 3
    tel_parts: list[str] = []
    if n_ns >= 12 and (
        (avg_ns < 13.0 and bare8_pct >= 30.0)
        or (bare8_pct >= 38.0 and short_s_runs >= 2)
        or short_s_runs >= 3
        or frag_p_runs >= frag_p_lim
    ):
        tel_parts.append(f'碎句/残段密集（叙句均 {avg_ns} 字、裸短句 {bare8_pct}%）')
    if short_clause_runs4 >= 2 or (len(narr_clauses) >= 20 and avg_cl < 5.5 and le4_cl_pct >= 40.0):
        tel_parts.append(f'逗号电报流（分句均 {avg_cl} 字、连碎 {short_clause_runs4} 处）')
    dash_chop_lim = 4.0 if register == 'translated' else 2.0
    if dash_chop >= 3 and dash_chop / k >= dash_chop_lim:
        tel_parts.append(f'单破折号砸半句 {dash_chop} 处（{dash_chop/k:.1f}/千字）')
    if tel_parts:
        hints.append({'code': 'telegraph_staccato', 'message': '电报碎句/硬断句：' + '；'.join(tel_parts)})

    # 2. report_list_style (high-confidence report/checklist signals; ignore normal Chinese narrative colons)
    narr_joined = '\n'.join(narr_text_parts)
    seq_hits = len(REPORT_SEQ_RE.findall(narr_joined))
    sum_hits = len(REPORT_SUM_RE.findall(narr_joined))
    rep_score = colon_non_dlg * 2 + label_colon * 2 + dun3 * 2 + seq_hits * 2 + sum_hits * 2
    if (
        (seq_hits + sum_hits >= 2)
        or label_colon >= 2
        or (colon_non_dlg >= 3 and colon_non_dlg / k >= 0.6)
        or (dun3 >= 3 and dun3 / k >= 0.8)
        or (rep_score >= 6 and (seq_hits + sum_hits + label_colon >= 1 or colon_non_dlg >= 2))
    ):
        rep_parts: list[str] = []
        if colon_non_dlg >= 2 or (colon_non_dlg and (seq_hits + sum_hits + label_colon)):
            rep_parts.append(f'非对话段末冒号 {colon_non_dlg} 处')
        if label_colon:
            rep_parts.append(f'句内标签清单 {label_colon} 处')
        if dun3 >= 2:
            rep_parts.append(f'顿号履历串 {dun3} 句')
        if seq_hits:
            rep_parts.append(f'公文分点 {seq_hits} 处')
        if sum_hits:
            rep_parts.append(f'汇报总结词 {sum_hits} 处')
        if rep_parts:
            hints.append({'code': 'report_list_style', 'message': '汇报腔/清单骨架：' + '、'.join(rep_parts)})

    # 3. mech_swap_repeat
    swap_parts: list[str] = []
    for label, pat in MECH_SWAP_GROUPS:
        cnt = len(pat.findall(narr_joined))
        if cnt >= 5 and cnt / k >= 3.0:
            swap_parts.append(f'{label} {cnt} 处（{cnt/k:.1f}/千字）')
    if swap_parts:
        hints.append({'code': 'mech_swap_repeat', 'message': '机械替词/构式单章高频复读：' + '、'.join(swap_parts)})

    # 4. ledger_in_prose
    if len(ledger_act) >= 2 or len(ledger_acc) >= 2 or (ledger_act and ledger_acc):
        samples = list(dict.fromkeys(ledger_act + ledger_acc))[:3]
        hints.append({
            'code': 'ledger_in_prose',
            'count': len(ledger_act) + len(ledger_acc),
            'samples': samples,
            'message': f'正文出现记账/流水盘点桥段 {len(ledger_act) + len(ledger_acc)} 处（如「{"」「".join(samples)}」），账目应留后台维护',
        })

    metrics = {
        'narr_avg_sent_han': avg_ns,
        'narr_bare_short_pct': bare8_pct,
        'narr_avg_clause_han': avg_cl,
    }
    return hints, metrics


def inspect_chapter(
    n: int, text: str, *, cfg: dict[str, Any], fc, want_hygiene: bool = False,
) -> dict[str, Any]:
    title, body, heading_n = split_title(text, expected_n=n)
    han = count_han(body)
    fq = count_fanqie(body)
    hard: list[dict[str, Any]] = []
    hints: list[dict[str, Any]] = []

    if han == 0:
        hard.append({'code': 'empty_chapter', 'message': f'{cid(n)} 正文为空'})
    if heading_n is not None and heading_n != n:
        hard.append({'code': 'heading_mismatch', 'message': f'文件章号 {cid(n)} 与首行第{heading_n}章不一致'})
    for pat, msg in RESIDUE_PATTERNS:
        if pat.search(body):
            hard.append({'code': 'residue', 'message': msg})
    md_hits = []
    for h in _MD_STYLE_RE.findall(body):
        if h.startswith('**') and h.endswith('**'):
            inner = h[2:-2]
            if re.search(r'[，。！？、；：]', inner):
                continue
            # Platform censor asterisks around 1-2 char Chinese terms (e.g., **我**) are not Markdown bold
            if len(inner) == 1 and '\u4e00' <= inner <= '\u9fff':
                continue
            if len(inner) == 2 and all('\u4e00' <= ch <= '\u9fff' for ch in inner) and any(h in q for q in INLINE_QUOTE_RE.findall(body)):
                continue
        md_hits.append(h)
    if md_hits:
        sample = '、'.join(dict.fromkeys(md_hits[:3]))
        hard.append({'code': 'markdown_residue', 'count': len(md_hits), 'samples': list(dict.fromkeys(md_hits[:5])),
                     'message': f'正文含粗体/反引号 Markdown 格式符残留（如：{sample}）'})
    for ln in body.splitlines()[-5:]:
        if AUTHOR_NOTE_RE.match(ln.strip()):
            hints.append({'code': 'author_note', 'message': f'章末疑似作者附言：{ln.strip()[:24]}'})
            break

    bounds = _chapter_word_bounds(cfg.get('chapter_words'))
    if bounds and han > 0:
        lo, hi = bounds
        if han < lo:
            hints.append({'code': 'chapter_short', 'message': f'章长偏短（{han} 字 < 参考下限 {lo}）'})
        elif han > hi:
            hints.append({'code': 'chapter_long', 'message': f'章长偏长（{han} 字 > 参考上限 {hi}）'})

    hygiene: dict[str, Any] = {'hard': [], 'vitality': [], 'rhythm': {}}
    if want_hygiene and han > 0:
        rhythm_mode = str(cfg.get('rhythm') or 'fast')
        genre = str(cfg.get('genre') or '')
        carrier = resolve_carrier_tier(str(cfg.get('carrier') or ''), rhythm_mode=rhythm_mode, genre=genre)
        register = normalize_register(str(cfg.get('register') or ''), genre)
        scale = CARRIER_THRESHOLDS[carrier]
        ignore_names = {x.strip() for x in re.split(r'[、,，\s]+', str(cfg.get('ignore_names') or '')) if x.strip()}
        k = max(han / 1000.0, 0.2)

        paras = [p.strip() for p in body.splitlines() if p.strip()]
        p_lens = [count_han(p) for p in paras if count_han(p) > 0]
        p_cnt = len(p_lens) or 1
        avg_p = sum(p_lens) / p_cnt
        std_p = math.sqrt(sum((x - avg_p) ** 2 for x in p_lens) / p_cnt)
        cv = round(std_p / avg_p, 2) if avg_p > 0 else 0.0
        dlg_pct = round(100.0 * sum(1 for p in paras if _is_interactive_para(p)) / max(len(paras), 1), 1)
        long_pct = round(100.0 * sum(1 for x in p_lens if x >= scale['brick_long_han']) / p_cnt, 1)
        gt100_pct = round(100.0 * sum(1 for x in p_lens if x > 100) / p_cnt, 1)
        ge80_pct = round(100.0 * sum(1 for x in p_lens if x >= 80) / p_cnt, 1)

        fo_hits = FIRST_ORDER_RE.findall(body)
        if len(fo_hits) >= 2:
            fo_matches = _collect_hits(paras, FIRST_ORDER_RE)
            hygiene['hard'].append({
                'code': 'first_order_cliche', 'count': len(fo_hits), 'matches': fo_matches,
                'message': f'一阶套话 {len(fo_hits)} 处（{_fmt_matches(fo_matches)}）',
            })

        ai_hits = AI_TONE_RE.findall(body)
        if len(ai_hits) >= 2 and len(ai_hits) / k >= 1.5:
            ai_matches = _collect_hits(paras, AI_TONE_RE)
            hygiene['hard'].append({
                'code': 'ai_tone_density', 'count': len(ai_hits), 'matches': ai_matches,
                'message': f'AI 腔高频 {len(ai_hits)} 处（{len(ai_hits)/k:.2f}/千字；{_fmt_matches(ai_matches)}）',
            })

        so_hits = SECOND_ORDER_RE.findall(body)
        so_weight = sum(SECOND_ORDER_WEIGHTS.get(w, 1.0) for w in so_hits)
        if so_weight >= 2.0 and so_weight / k >= 3.0:
            so_matches = _collect_hits(paras, SECOND_ORDER_RE)
            hygiene['hard'].append({
                'code': 'second_order_density', 'count': len(so_hits), 'matches': so_matches,
                'message': f'二阶套词密集（加权 {so_weight/k:.2f}/千字；高频：{_fmt_matches(so_matches)}）',
            })

        sym_hits = SYMMETRIC_CLICHE_RE.findall(body)
        if len(sym_hits) >= 3 and len(sym_hits) / k >= 1.0:
            sym_matches = _collect_hits(paras, SYMMETRIC_CLICHE_RE)
            hygiene['hard'].append({
                'code': 'symmetric_cliche', 'count': len(sym_hits), 'matches': sym_matches,
                'message': f'对称套句 {len(sym_hits)} 处（{_fmt_matches(sym_matches, limit=3)}）',
            })

        pd_hits = PAIRED_DASH_RE.findall(body)
        if len(pd_hits) >= 3:
            hygiene['hard'].append({'code': 'dash_dense', 'count': len(pd_hits), 'message': f'成对破折号 {len(pd_hits)} 对'})

        if p_cnt >= 4 and (avg_p >= scale['brick_avg'] or long_pct >= scale['brick_long_pct']
                           or gt100_pct >= scale['brick_gt100_pct'] or ge80_pct >= scale['brick_ge80_pct']):
            hygiene['hard'].append({'code': 'para_brick_wall', 'message': f'段落成砖块墙（段均 {avg_p:.1f} 字，载体 {carrier}）'})

        masked = LUCHEN_IDIOM_RE.sub('□□□□', JIANGUO_PLACE_RE.sub('□□□', body))
        for ign in sorted(ignore_names, key=len, reverse=True):
            masked = masked.replace(ign, '□' * len(ign))
        bad_names = sorted({m.group(0) for m in AI_NAME_RE.finditer(masked) if m.group(0) not in ignore_names})
        if bad_names:
            hygiene['hard'].append({'code': 'ai_collapsed_name', 'names': bad_names, 'message': 'AI 趋同人名：' + '、'.join(bad_names)})

        fw_hits = FOURTH_WALL_RE.findall(body)
        if fw_hits:
            fw_matches = _collect_hits(paras, FOURTH_WALL_RE, limit=5)
            hygiene['hard'].append({
                'code': 'fourth_wall', 'count': len(fw_hits), 'matches': fw_matches,
                'message': f'疑似第四墙/工程章号泄露：{_fmt_matches(fw_matches, limit=3)}',
            })

        # Track 2: Vitality & flavor hints
        thick_lim = scale['thick_fast'] if rhythm_mode == 'fast' else scale['thick_steady']
        if p_cnt >= 4 and round(avg_p, 1) > thick_lim and not any(x['code'] == 'para_brick_wall' for x in hygiene['hard']):
            hygiene['vitality'].append({'code': 'para_thick', 'message': f'段落偏厚（段均 {avg_p:.1f} > {thick_lim:.0f}）'})

        colloq = len(STRUCT_COLLOQ_RE.findall(body)) / k
        if han >= 600 and colloq < 25.0:
            hygiene['vitality'].append({'code': 'colloq_dehydration', 'message': f'口语脱水（的/了/着 {colloq:.1f}/千字）'})

        semi_per_10k = len(SEMI_CLASSICAL_RE.findall(body)) / (han / 10000.0)
        semi_lim = semi_classical_ceiling(register)
        if han >= 600 and semi_per_10k > semi_lim:
            hygiene['vitality'].append({'code': 'semi_classical_hardening', 'message': f'半文言偏高（{semi_per_10k:.1f}/万字，语域 {register} 上限 {semi_lim:.0f}）'})

        if han >= 800 and dlg_pct < 10.0:
            hygiene['vitality'].append({'code': 'low_dialogue_share', 'message': f'对话/交互段偏低（{dlg_pct:.1f}%；独处/梦境/奇观章可按实读忽略）'})

        dash_cnt = len(DASH_RE.findall(body))
        lead_dash_cnt = sum(1 for p in paras if p.startswith('——'))
        dash_w = dash_cnt - 0.5 * lead_dash_cnt
        dash_lim = 5.5 if register == 'translated' else 3.5
        if dash_w >= 6 and dash_w / k > dash_lim:
            hygiene['vitality'].append({'code': 'dash_overuse', 'message': f'破折号偏多（{dash_cnt} 处，加权 {dash_w/k:.1f}/千字）'})

        dlg_excl = sum(
            len(EXCL_RE.findall(p)) if p.startswith(('“', '「', '『', '"'))
            else sum(len(EXCL_RE.findall(q)) for q in INLINE_QUOTE_RE.findall(p))
            for p in paras
        )
        excl_cnt = len(EXCL_RE.findall(body))
        excl_w = (excl_cnt - dlg_excl) + 0.5 * dlg_excl
        if excl_w >= 22 and excl_w / k > 25.0:
            hygiene['vitality'].append({'code': 'excl_overuse', 'message': f'感叹号过量（{excl_cnt} 处）'})

        hard_clash, watch_clash = inspect_flavor_clashes(body, fc)
        if hard_clash or watch_clash:
            hygiene['vitality'].append({
                'code': 'flavor_clash',
                'hard': hard_clash,
                'watch': watch_clash,
                'message': '破味词命中：' + _fmt_matches(hard_clash + watch_clash, limit=8),
            })

        syntax_hints, syntax_metrics = _inspect_syntax_and_ledger(paras, body, k=k, register=register, carrier=carrier)
        hygiene['vitality'].extend(syntax_hints)

        hygiene['rhythm'] = {
            'carrier': carrier, 'register': register, 'para_count': p_cnt,
            'avg_para_han': round(avg_p, 1), 'para_cv': cv, 'dialogue_pct': dlg_pct,
            'colloq_per_1k': round(colloq, 1), 'semi_per_10k': round(semi_per_10k, 1),
            'excl_per_1k': round(excl_cnt / k, 2),
            **syntax_metrics,
        }

    return {
        'chapter': n, 'cid': cid(n), 'title': title, 'han': han, 'fanqie': fq,
        'hard': hard, 'hints': hints, 'hygiene': hygiene if want_hygiene else None,
        '_body': body,
    }


def _scan_title_ref(book: Path, ref_raw: str) -> list[dict[str, Any]]:
    raw_path = Path(ref_raw).expanduser()
    target = raw_path.resolve() if raw_path.is_absolute() else (
        (book / raw_path).resolve() if (book / raw_path).exists() else raw_path.resolve()
    )
    if not target.exists():
        raise WorkbenchError(f'章题参照路径不存在：{ref_raw}', code='title_ref_not_found', exit_code=2)
    out: list[dict[str, Any]] = []
    if target.is_dir():
        for p in sorted(target.iterdir(), key=lambda x: x.name):
            if not p.is_file() or p.suffix.lower() not in ('.md', '.txt'):
                continue
            n = chapter_number_from_stem(p.stem)
            if not n:
                continue
            t, _, _ = split_title(read_text(p)[:1024], expected_n=n)
            nm = _norm_title(t)
            if nm:
                out.append({'chapter': n, 'cid': cid(n), 'title': t, 'norm': nm,
                            'source': f'{target.name}/{cid(n)}', 'key': (str(p.resolve()), n)})
        return out
    resolved = str(target.resolve())
    seen: set[int] = set()
    for line_no, raw_ln in enumerate(read_text(target).splitlines(), 1):
        s = raw_ln.strip()
        if not s or len(s) > 80:
            continue
        m = _TITLE_HEADING_RE.match(s)
        if not m:
            continue
        n = parse_cn_int(m.group(1))
        if not n or n <= 0:
            continue
        t = m.group(2).strip().strip('#').strip()
        nm = _norm_title(t)
        if not nm:
            continue
        rep = n in seen
        seen.add(n)
        out.append({'chapter': n, 'cid': cid(n), 'title': t, 'norm': nm,
                    'source': f'{target.stem}/{cid(n)}' + (f'@L{line_no}' if rep else ''),
                    'key': (resolved, -line_no if rep else n)})
    return out


def _audit_titles(targets: list[dict[str, Any]], extras: list[dict[str, Any]]) -> tuple[list[dict], list[dict]]:
    seen_keys: set[tuple[str, int]] = set()
    pool: list[dict[str, Any]] = []
    for item in targets:
        seen_keys.add(item['key'])
        pool.append({**item, 'in_target': True})
    for item in extras:
        if item['key'] not in seen_keys:
            seen_keys.add(item['key'])
            pool.append({**item, 'in_target': False})

    groups: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for item in pool:
        if item['norm']:
            groups[item['norm']].append(item)
    dups = []
    for nm, items in groups.items():
        if len(items) < 2 or not any(x['in_target'] for x in items):
            continue
        chs = sorted(x['chapter'] for x in items)
        is_callback = len(items) == 2 and chs[0] <= 10 and (chs[-1] - chs[0]) >= 100
        entry: dict[str, Any] = {
            'title': items[0]['title'], 'norm_title': nm,
            'chapters': [{'cid': x['cid'], 'title': x['title'], 'source': x['source']} for x in items],
        }
        if is_callback:
            entry['callback'] = True
        dups.append(entry)

    sims = []
    _series_re = re.compile(r'[一二三四五六七八九十上中下\d]+$')
    han_pool = [(x, _han_only(x['norm']), set(_han_only(x['norm']))) for x in pool if len(_han_only(x['norm'])) >= 3]
    for i, (a, ha, sa) in enumerate(han_pool):
        if not a['in_target']:
            break
        for b, hb, sb in han_pool[i + 1:]:
            if a['norm'] == b['norm']:
                continue
            if ha == hb and re.search(r'\d', a['norm']) and re.search(r'\d', b['norm']):
                continue
            sa_stem, sb_stem = _series_re.sub('', a['norm']), _series_re.sub('', b['norm'])
            if sa_stem and sa_stem == sb_stem and sa_stem != a['norm'] and sb_stem != b['norm']:
                continue
            ov = len(sa & sb)
            jac = ov / (len(sa) + len(sb) - ov)
            contained = (len(ha) >= 4 and len(hb) >= 4) and (ha in hb or hb in ha)
            if contained or (ov >= 3 and jac >= 0.65):
                sims.append({
                    'chapters': [{'cid': a['cid'], 'title': a['title'], 'source': a['source']},
                                 {'cid': b['cid'], 'title': b['title'], 'source': b['source']}],
                    'jaccard': round(jac, 2), 'contained': contained,
                })
    return dups, sims[:50]


def cmd_check(book: Path, args) -> int:
    cfg = load_book_config(book)
    rel_dir = (getattr(args, 'dir', None) or str(cfg.get('chapters_dir') or '正文')).strip()
    chapters, dup_files = scan_chapters(book, rel_dir)
    if not chapters:
        raise WorkbenchError(f'目录中未找到章节文件：{rel_dir}', code='no_chapters', exit_code=1)
    wanted = parse_range(getattr(args, 'range', None), list(chapters))
    missing = [n for n in wanted if n not in chapters]
    fc = load_flavor_contract(book)
    want_hyg = bool(getattr(args, 'hygiene', False) or getattr(args, 'strict', False) or getattr(args, 'strict_flavor', False))
    brief = bool(getattr(args, 'brief', False))

    results = []
    for n in wanted:
        if n in chapters:
            results.append(inspect_chapter(n, read_text(chapters[n]), cfg=cfg, fc=fc, want_hygiene=want_hyg))

    if want_hyg and len(results) >= 2:
        word_chs: dict[str, list[int]] = collections.defaultdict(list)
        for r in results:
            for w in set(FIRST_ORDER_RE.findall(r['_body'])):
                word_chs[w].append(r['chapter'])
        for w, chs in word_chs.items():
            if len(chs) >= 2:
                for r in results:
                    if r['chapter'] == chs[-1]:
                        r['hygiene']['vitality'].append({'code': 'cliche_cross_repeat', 'message': f'跨章重复套话「{w}」'})

    seams = []
    if getattr(args, 'seams', False) and len(results) >= 2:
        for a, b in zip(results, results[1:]):
            a_p = prose_paragraphs(a['_body'])
            b_p = prose_paragraphs(b['_body'])
            tail_txt = '\n'.join(a_p[-2:])
            seam_hints = ['ending_ai_cliche'] if _ENDING_AI_RE.search(tail_txt) else []
            seams.append({'from': a['cid'], 'to': b['cid'], 'tail': a_p[-1:] if a_p else [],
                          'head': b_p[:1] if b_p else [], 'hints': seam_hints})

    title_refs = list(getattr(args, 'title_ref', None) or [])
    want_titles = bool(getattr(args, 'titles', False) or title_refs)
    dup_titles: list[dict] | None = None
    sim_titles: list[dict] | None = None
    if want_titles:
        target_entries = [
            {'chapter': r['chapter'], 'cid': r['cid'], 'title': r['title'], 'norm': _norm_title(r['title']),
             'source': r['cid'], 'key': (str(chapters[r['chapter']].resolve()), r['chapter'])}
            for r in results if _norm_title(r['title'])
        ]
        extra_entries = []
        target_set = {r['chapter'] for r in results}
        for n, p in chapters.items():
            if n not in target_set:
                t, _, _ = split_title(read_text(p)[:1024], expected_n=n)
                nm = _norm_title(t)
                if nm:
                    extra_entries.append({'chapter': n, 'cid': cid(n), 'title': t, 'norm': nm,
                                          'source': cid(n), 'key': (str(p.resolve()), n)})
        for ref in title_refs:
            extra_entries.extend(_scan_title_ref(book, ref))
        dup_titles, sim_titles = _audit_titles(target_entries, extra_entries)

    hard_mech = bool(missing or dup_files or any(r['hard'] for r in results))
    hard_hyg = any(r['hygiene'] and r['hygiene']['hard'] for r in results)
    hard_flavor = any(
        r['hygiene'] and any(v['code'] == 'flavor_clash' and v.get('hard') for v in r['hygiene']['vitality'])
        for r in results
    )
    blocked = hard_mech or (bool(getattr(args, 'strict', False)) and hard_hyg) or (
        bool(getattr(args, 'strict_flavor', False)) and hard_flavor
    )

    for r in results:
        r.pop('_body', None)
        if brief and r['hygiene']:
            r['hygiene'].pop('rhythm', None)

    hans = [r['han'] for r in results]
    total_han = sum(hans)
    pub = cfg.get('published_chapter', 0)
    pub_ch = pub if isinstance(pub, int) and pub >= 0 else 0
    stock_chs = [r for r in results if r['chapter'] > pub_ch]
    stock_han = sum(r['han'] for r in stock_chs)
    daily = cfg.get('daily_target', 0)
    daily_n = daily if isinstance(daily, int) and daily > 0 else 0

    summary: dict[str, Any] = {
        'chapter_count': len(results),
        'total_han': total_han,
        'total_fanqie': sum(r['fanqie'] for r in results),
        'avg_han': round(total_han / len(results)) if results else 0,
        'min_han': min(hans, default=0),
        'max_han': max(hans, default=0),
        'published_chapter': pub_ch,
        'stockpile_chapters': len(stock_chs),
        'stockpile_days': round(stock_han / daily_n, 1) if daily_n else None,
        'missing': [cid(n) for n in missing],
        'duplicates': {cid(k): v for k, v in dup_files.items()},
        'hard_found': hard_mech or hard_hyg or (bool(getattr(args, 'strict_flavor', False)) and hard_flavor),
    }
    if want_titles:
        summary['duplicate_titles'] = dup_titles
        summary['similar_titles'] = sim_titles

    if getattr(args, 'json', False):
        payload: dict[str, Any] = {'ok': not blocked, 'version': VERSION, 'schema_version': SCHEMA_VERSION,
                                   'summary': summary, 'chapters': results}
        if seams:
            payload['seams'] = seams
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        stock_str = f"｜未发存稿 {summary['stockpile_chapters']} 章" + (
            f"（约 {summary['stockpile_days']} 天）" if summary['stockpile_days'] is not None else ''
        )
        print(f"检查完成：{summary['chapter_count']} 章｜总汉字 {total_han:,}（均 {summary['avg_han']}）{stock_str}")
        for r in results:
            issues = [x['message'] for x in r['hard']] + [x['message'] for x in r['hints']]
            if r['hygiene']:
                issues.extend(f"[轨1] {x['message']}" for x in r['hygiene']['hard'])
                issues.extend(f"[轨2] {x['message']}" for x in r['hygiene']['vitality'])
            if issues:
                print(f"  {r['cid']} {r['title']}：{'；'.join(issues)}")
        if dup_titles:
            print(f'  章题重名：{len(dup_titles)} 组')
        if sim_titles:
            print(f'  章题高度撞词：{len(sim_titles)} 对')
        for sm in seams:
            if sm['hints']:
                print(f"  接缝 {sm['from']}→{sm['to']}：{'、'.join(sm['hints'])}")
    return 1 if blocked else 0
