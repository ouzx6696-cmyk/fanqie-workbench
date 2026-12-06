#!/usr/bin/env python3
"""Optional, read-only-on-prose CLI helpers for Chinese web fiction (Python 3.10+, stdlib only)."""
from __future__ import annotations

import argparse
import collections
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

VERSION = '1.1.0'
ROOT = Path(__file__).resolve().parents[1]

HAN = re.compile(r'[\u3400-\u4dbf\u4e00-\u9fff\U00020000-\U0002fa1f]')
FANQIE_CHAR = re.compile(
    r'[\u3400-\u4dbf\u4e00-\u9fff\U00020000-\U0002fa1f'
    r'\u3001-\u303f\uff01-\uff5e0-9A-Za-z—…·“”‘’「」『』《》〈〉【】（）().,!?;:\-\'"]'
)
CN_NUM_CHARS = r'零〇一二两三四五六七八九十百千万'
CHAPTER = re.compile(
    rf'^(?:'
    rf'(?:(?:第\s*[{CN_NUM_CHARS}0-9]+\s*卷|卷\s*[{CN_NUM_CHARS}0-9]+|v(?:ol)?\.?\s*\d+)[\s_\-—:：]+)?'
    rf'(?:C?(\d{{1,5}})(?:[\s_：:、.\-].*)?|第\s*(\d{{1,5}}|[{CN_NUM_CHARS}]+)\s*(?:[章节].*|回(?:[\s_：:、.\-].*)?))'
    rf'|[\[\【]C?(\d{{1,5}})[\]\】](?:.*)?)$',
    re.I,
)
TITLE = re.compile(
    rf'^\s*(?:#{{1,6}}\s*(?:C\d{{1,5}}(?!\d)\s*[:：、.\-]?\s*|第\s*[{CN_NUM_CHARS}0-9]+\s*(?:章(?:\s*[:：、.\-]\s*|\s+|(?![程节宗案法礼规的了着过]))|节(?:\s*[:：、.\-]\s*|\s+|$)|回(?:\s*[:：、.\-]\s*|\s+|$)))(.*)|'
    rf'(?:C\d{{1,5}}(?!\d)(?:\s*[:：、.\-]\s*|\s+|$)|第\s*[{CN_NUM_CHARS}0-9]+\s*(?:章(?!程|节|宗|案|法|礼|规)(?:\s*[:：、.\-]\s*|\s*)|回(?:\s*[:：、.\-]\s*|\s+|$)))(.*))$',
    re.I,
)
# 无 # 前缀的章题行只接受“章号 + 可选分隔 + 短标题”（见 plain_title_ok）；无 # 时不接受“第N节”紧连正文
_TITLE_SENTENCE_PUNCT = re.compile(r'[。；…;]')
_TITLE_PROSE_LEAD = tuple('的了着过是也都就又还')
BARE_H1_TITLE = re.compile(r'^\s*#\s+(.+?)\s*$')
CHAPTER_REF = re.compile(
    rf'(?<![A-Za-z0-9_\u4e00-\u9fff])C(\d{{1,5}})(?!\d)|第\s*(\d{{1,5}}|[{CN_NUM_CHARS}]+)\s*[章回](?!程|节|合|法|礼|规)',
    re.I,
)
SPLIT_VOLUME_RE = re.compile(
    rf'^\s*(?:#{{1,3}}\s*)?第\s*(\d{{1,4}}|[{CN_NUM_CHARS}]+)\s*卷(?:[\s：:、.\-]+(.*))?$',
)
SPLIT_CHAPTER_RE = re.compile(
    rf'^\s*(?:#{{1,6}}\s*)?(?:第\s*(\d{{1,5}}|[{CN_NUM_CHARS}]+)\s*(?:章(?!程|节|宗|案|法|礼|规)(?:\s*[:：、.\-]\s*|\s*)|[节回](?:\s*[:：、.\-]\s*|\s+|$))|C(\d{{1,5}})(?!\d)(?:\s*[:：、.\-]\s*|\s+|$))(.*)$',
    re.I,
)
FOURTH_WALL_RE = re.compile(
    rf'(?:上一|下一|前一|后一|本|全)[章卷幕](?!程|宗|案|轴|画|书|图|册|法|礼|规|账|戏|剧(?!情))'
    rf'|(?<![》〉])第\s*(?:\d{{1,5}}|[{CN_NUM_CHARS}]+)\s*[章卷幕](?!程|节|宗|案|轴|画|书|图|册|法|礼|规|账|戏|剧(?!情)|\s*第\s*(?:\d{{1,5}}|[{CN_NUM_CHARS}]+)\s*[条款项目节])'
    rf'|全书(?:最|第|终|完|核心|唯一|大结局)',
)
_PANEL_METRIC_RE = re.compile(
    r'([\u4e00-\u9fffA-Za-z]{2,12})\s*'
    r'(?:[:：]\s*(?:(Lv\.?)\s*|[\u4e00-\u9fff]{0,4})|(Lv\.?)\s*)'
    r'(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)(?!\d|[.,]\d)\s*(万)?'
    r'(?:\s*/\s*\d[\d,]*(?:\.\d+)?\s*万?)?\s*(%|级|层|阶|点)?',
    re.I,
)
_PANEL_VOLATILE_KEYS = (
    '剩余', '次数', '今日', '冷却', '倒计时', '余额', '铜钱', '灵石', '银两', '现金', '距离', '进度',
    '寿命', '寿元', '体力', '精力', '理智', 'SAN', '耐久', '护盾', '好感', '血量', '生命值',
)
_PANEL_VOLATILE_UNIT_RE = re.compile(r'\s*(?:元|块|天|日|小时|分钟|秒|年|个月)(?![\u4e00-\u9fffA-Za-z])')
PANEL_LONG_LIMIT = 60
_PANEL_LONG_EXEMPT_RE = re.compile(r'^【\s*(?:短信|信息|消息|私信|信函|书信|来信|公告|告示|通知|守则|规则|须知)')
SCENE_BREAK_RE = re.compile(
    r'^\s*(?:(?:[*＊]\s*){3,}|(?:-\s*){3,}|(?:※\s*){3,}|—{4,}|…{2,}|\.{3,})\s*$'
)
QUOTES = re.compile(r'“[^”\n]*”|「[^」\n]*」|『[^』\n]*』|"[^"\n]*"')
PANEL_BLOCK_RE = re.compile(r'【[^】\n]+】')
_INNER_DIALOGUE_PUNC = re.compile(r'[，。！？、；：…—,.!?;:]')
_DIALOGUE_TAG_ADJ_RE = re.compile(
    r'(?:说道|问道|答道|喝道|冷笑道|笑道|低声道|沉声道|淡淡道|轻声道|冷声道|厉声道|喃喃道|怒道|叹道|叫道|喊道|开口道|开口|接话|打断|回道|嘀咕道|嘀咕|嘱咐道|嘱咐|叮嘱|吩咐|反问|追问|质问|大骂|骂|低吼|吼|补充|解释|回答|提醒|说|问|答|喊|叫|道)[：:\s]*$'
)
_CITED_TEXT_LEAD_RE = re.compile(r'(?:写着|写道|念道|念|印着|标着|刻着|贴着|原话是|一句|一声)[：:\s]*$')
RESIDUE = re.compile(
    r'<!--|^\s*(?:```|~~~)|(?-i:(?<![A-Za-z0-9_])(?:TODO|TBD|FIXME)(?![A-Za-z0-9_]))'
    r'|【\s*(?:待补|待写|待续|待修改|施工|占位)[^】]*】|\[\s*(?:待补|待写|占位)[^\]]*\]'
    r'|\ufffd|<\s*i\s+class\s*=|<\s*/\s*i\s*>',
    re.I | re.M,
)
INLINE_MARKDOWN_LEAK_RE = re.compile(r'`[^`\n]+`|^\s*#{1,6}\s+\S|^\s*[-*+]\s+\S')
PUNCT_BAD = re.compile(r'？。|！。|——。')
PUNCT_SFX = re.compile(
    r'(?<![\u4e00-\u9fff、])(?:轰+|咔嚓|砰|轰隆+|嗡|铮|当|嗤|噗嗤|噗|啪|咚|哗啦|唰)。'
)
BOLD = re.compile(r'\*\*[^*\n]+\*\*|__[^_\n]+__')
_TRAILING_SINGLE_QUOTE_SPAN_RE = re.compile(r"(?:‘[^’。！？!?…\n]{1,30}’|'[^'。！？!?…\n]{1,30}')$")
_TERMINAL_PARA_CHARS = set('。！？!?…—~～·”」』"’)）】》〉：:.;；*]') | {"'"}
_DANGLING_END_CHARS = set('，,、；;（([“「『')

WALL_OF_TEXT_LIMIT = 180
EXCL_HIGH_LIMIT = 12.0
FAST_DIALOGUE_MAX_PCT = 50.0
PROTECTED_BOOK_DIRS = ('正文', '草稿', '设定', '记忆', '大纲', '参考')
VALID_RHYTHMS = ('fast', 'steady', 'slow', 'layered')
KNOWN_BOOK_KEYS = frozenset({
    'title', 'subtitle', 'author', 'genre', 'rhythm', 'perspective',
    'chapters_dir', 'target_chapter_words', 'daily_target',
    'published_chapter', 'total_volumes', 'status', 'notes',
})
BOOK_KEY_SUGGESTIONS = {
    'pace': 'rhythm',
    'pov': 'perspective',
    'published_through': 'published_chapter',
    'published': 'published_chapter',
    'chapter_dir': 'chapters_dir',
    'target_words': 'target_chapter_words',
    'daily': 'daily_target',
}
_OPEN_TIME_RE = re.compile(
    r'^(?:次日|第二天|第三天|第[一二三四五六七八九十\d]+天|[一二三四五六七八九十\d]+天(?:后|时间|过去)|'
    r'几天后|一周后|周[一二三四五六日天]|上午|下午|晚上|夜里|清晨|凌晨|傍晚|夜幕|深夜|正午|午夜|当晚|翌[日晨]|到了周|'
    r'\d{4}年|(?:十[一二]?|[一二三四五六七八九]|\d{1,2})月)'
)
_OPEN_WEATHER_RE = re.compile(
    r'^(?:铅灰|寒云|冷风|微风|阳光|晨光|海风|雨点|雪花|薄雾|浓雾|夜色)'
)
_ELLIPSIS_RE = re.compile(r'……+|…{2,}|\.{3,}')
_DASH_RE = re.compile(r'——')
CHAPTER_SPAN_RE = re.compile(r'^\s*C?(\d{1,5})(?:\s*[-–~～]\s*C?(\d{1,5}))?\s*$', re.I)

_CN_DIGITS = {
    '零': 0, '〇': 0, '一': 1, '二': 2, '两': 2, '三': 3,
    '四': 4, '五': 5, '六': 6, '七': 7, '八': 8, '九': 9,
}
_CN_UNITS = {'十': 10, '百': 100, '千': 1000, '万': 10000}


class WorkbenchError(Exception):
    pass


def parse_cn_int(token: str) -> int | None:
    token = token.strip()
    if not token:
        return None
    if token.isdigit():
        return int(token)
    if all(ch in _CN_DIGITS for ch in token):
        val = 0
        for ch in token:
            val = val * 10 + _CN_DIGITS[ch]
        return val
    total, section, num = 0, 0, 0
    for ch in token:
        if ch in _CN_DIGITS:
            num = _CN_DIGITS[ch]
        elif ch in _CN_UNITS:
            unit = _CN_UNITS[ch]
            if unit == 10000:
                section = (section + num) * unit
                total += section
                section, num = 0, 0
            else:
                if num == 0 and unit == 10 and section == 0 and total == 0:
                    num = 1
                section += num * unit
                num = 0
        else:
            return None
    return total + section + num


def read_with_encoding(path: Path) -> tuple[str, str]:
    raw = path.read_bytes()
    for encoding in ('utf-8-sig', 'gb18030'):
        try:
            return raw.decode(encoding).replace('\r\n', '\n').replace('\r', '\n'), encoding
        except UnicodeDecodeError:
            pass
    raise WorkbenchError(f'无法解码文件：{path}（支持 UTF-8 与 GB18030）')


def read(path: Path) -> str:
    text, _ = read_with_encoding(path)
    return text


def in_book(book: Path, relative: str | Path) -> Path:
    path = (book / relative).resolve()
    if not path.is_relative_to(book) or path.is_relative_to(ROOT):
        raise WorkbenchError(f'路径不在作品目录内：{relative}')
    return path


def resolve_export_dest(book: Path, out_arg: str | Path, allow_outside: bool = False) -> Path:
    raw_p = Path(out_arg).expanduser()
    dest = raw_p.resolve() if raw_p.is_absolute() else (book / raw_p).resolve()
    if dest.is_relative_to(ROOT):
        raise WorkbenchError(f'禁止写入 Skill 自身目录：{out_arg}')
    if not allow_outside and not dest.is_relative_to(book):
        raise WorkbenchError(f'路径不在作品目录内：{out_arg}（如需导出至外部交付目录请加 --allow-outside）')
    return dest


def _parse_yaml_scalar(val: str) -> str:
    if val and val[0] in ('"', "'") and len(val) >= 2:
        if val[0] == '"':
            chars_out: list[str] = []
            escaped = False
            for ch in val[1:]:
                if escaped:
                    chars_out.append(ch)
                    escaped = False
                elif ch == '\\':
                    escaped = True
                elif ch == '"':
                    break
                else:
                    chars_out.append(ch)
            return ''.join(chars_out)
        end = val.find("'", 1)
        return val[1:end] if end != -1 else val[1:]
    cm = re.search(r'[ \t]#', val)
    if cm:
        return val[:cm.start()].strip()
    return '' if val.startswith('#') else val


def load_book_config(book: Path) -> dict[str, Any]:
    cfg_path = book / 'book.yaml'
    if not cfg_path.is_file():
        return {}
    cfg: dict[str, Any] = {}
    for raw_line in read(cfg_path).splitlines():
        if raw_line[:1] in (' ', '\t'):
            continue
        line = raw_line.strip()
        if not line or line.startswith('#') or ':' not in line:
            continue
        key, raw_val = line.split(':', 1)
        key = key.strip()
        if not key:
            continue
        val = _parse_yaml_scalar(raw_val.strip())
        cfg[key] = int(val) if val.isdigit() else val
        if key == 'published_chapter' and isinstance(cfg[key], str):
            pm = re.fullmatch(r'C?(\d{1,5})', val, re.I)
            if pm:
                cfg[key] = int(pm[1])
    return cfg


def validate_book_config(cfg: dict[str, Any]) -> list[dict[str, str]]:
    """Return warnings for unknown or non-standard alias keys in book.yaml."""
    warnings: list[dict[str, str]] = []
    for k in cfg:
        if k in BOOK_KEY_SUGGESTIONS:
            std = BOOK_KEY_SUGGESTIONS[k]
            warnings.append({
                'key': k,
                'suggested': std,
                'message': f'book.yaml 非标准键名 "{k}"（脚本读取标准键为 "{std}"）',
            })
        elif k not in KNOWN_BOOK_KEYS:
            warnings.append({
                'key': k,
                'suggested': '',
                'message': f'book.yaml 存在未识别扩展键 "{k}"（不影响运行，但不会被 CLI 读取）',
            })
    return warnings


def _warn_book_config_aliases(cfg: dict[str, Any]) -> None:
    for w in validate_book_config(cfg):
        if w['suggested']:
            print(f'提示：{w["message"]}', file=sys.stderr)


def _load_book_cfg(book: Path, args, warn_aliases: bool = True) -> dict[str, Any]:
    if getattr(args, 'no_config', False):
        return {}
    cfg = load_book_config(book)
    if cfg and warn_aliases:
        _warn_book_config_aliases(cfg)
    return cfg


def chapter_number(path: Path) -> int | None:
    match = CHAPTER.fullmatch(path.stem)
    if not match:
        return None
    raw = match[1] or match[2] or match[3]
    return parse_cn_int(raw)


def cid(n: int) -> str:
    return f'C{n:03d}'


def span(value: str) -> tuple[int, int]:
    m = CHAPTER_SPAN_RE.fullmatch(value)
    if not m:
        raise WorkbenchError(f'无效章号：{value}（例如 C001-C010）')
    a, b = int(m[1]), int(m[2] or m[1])
    if not 1 <= a <= b:
        raise WorkbenchError('章号从1开始，范围须按升序填写')
    return a, b


def short_ranges(nums) -> str:
    runs = []
    for n in sorted(set(nums)):
        if runs and runs[-1][1] + 1 == n:
            runs[-1][1] = n
        else:
            runs.append([n, n])
    return '、'.join(cid(a) if a == b else f'{cid(a)}-{cid(b)}' for a, b in runs)


def chapters(
    book: Path, directory: str, selected: str | None, *, start_from_one: bool = True
) -> tuple[dict[int, Path], list[int]]:
    folder = in_book(book, directory)
    if not folder.is_dir():
        raise WorkbenchError(f'稿件目录不存在：{directory}')
    found = {}
    ignored = []
    for p in sorted(folder.iterdir()):
        if p.suffix.lower() not in ('.md', '.txt') or not p.is_file():
            continue
        n = chapter_number(p)
        if n is None:
            ignored.append(p.name)
            continue
        if n == 0:
            raise WorkbenchError(
                f'章号 0 不纳入章节序列：{p.name}（楔子/序章请改用不含章号的文件名如 楔子.md，或并入 C001）'
            )
        if n in found:
            raise WorkbenchError(f'重复章号：{p.name} 与 {found[n].name} 均为 {cid(n)}')
        found[n] = in_book(book, p)
    if ignored:
        print('未识别章号（未纳入）：' + '、'.join(ignored), file=sys.stderr)
    if not found and not selected:
        raise WorkbenchError(f'{directory} 没有可识别的章节文件')
    lo, hi = span(selected) if selected else ((1 if start_from_one else min(found)), max(found))
    return (
        {n: found[n] for n in sorted(found) if lo <= n <= hi},
        [n for n in range(lo, hi + 1) if n not in found],
    )


def plain_title_ok(title: str, separated: bool) -> bool:
    """Heading-less chapter line guard: short title without sentence punctuation or prose-like lead.

    Separated form（第一章 重生，回到十八岁 / 退婚？你也配！）tolerates inner ，、！？; the glued form
    (第一章破晓) must be punctuation-free and must not start with a function word (第三章的内容).
    """
    t = title.strip()
    if len(t) > 30 or _TITLE_SENTENCE_PUNCT.search(t) or t.endswith(('，', '、', ',')):
        return False
    if not separated and (re.search(r'[！？!?，、,]', t) or t.startswith(_TITLE_PROSE_LEAD)):
        return False
    return True


def split_title(text: str) -> tuple[str, str, int]:
    lines = text.split('\n')
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped:
            m = TITLE.match(line)
            if m:
                if stripped.startswith('#'):
                    title_txt = (m.group(1) or '').strip()
                    return title_txt, '\n'.join(lines[i + 1:]), i + 2
                title_txt = (m.group(2) or '').strip()
                separated = m.start(2) == 0 or line[m.start(2) - 1] not in '章回'
                if len(stripped) <= 45 and plain_title_ok(title_txt, separated):
                    return title_txt, '\n'.join(lines[i + 1:]), i + 2
            bm = BARE_H1_TITLE.match(line)
            if bm:
                title_txt = bm.group(1).strip()
                if title_txt and len(title_txt) <= 45 and '。' not in title_txt and '……' not in title_txt:
                    return title_txt, '\n'.join(lines[i + 1:]), i + 2
            break
    return '', text, 1


def count_han(text: str) -> int:
    return len(HAN.findall(text))


def count_fanqie(text: str) -> int:
    return len(FANQIE_CHAR.findall(text))


def _iter_dialogue_quotes(text: str) -> list[tuple[int, int, str]]:
    """Extract dialogue quotes while excluding short inline concept quotes (e.g. “守夜人”)."""
    out: list[tuple[int, int, str]] = []
    for m in QUOTES.finditer(text):
        inner = m.group(0)[1:-1].strip()
        if not inner:
            continue
        ls = text.rfind('\n', 0, m.start()) + 1
        le = text.find('\n', m.end())
        if le == -1:
            le = len(text)
        left_inline = text[ls : m.start()].strip()
        right_inline = text[m.end() : le].strip()
        if len(inner) <= 5 and not _INNER_DIALOGUE_PUNC.search(inner) and left_inline and right_inline:
            left_w = text[max(ls, m.start() - 12) : m.start()]
            right_w = text[m.end() : min(le, m.end() + 12)]
            if not _DIALOGUE_TAG_ADJ_RE.search(left_w) and not re.match(r'^\s*(?:他|她|它|我|你)?\s*(?:道|说|问|答)', right_w):
                continue
        out.append((m.start(), m.end(), m.group(0)))
    return out


def _check_para_mechanical_punct(stripped: str, para_han: int) -> str | None:
    """Detect unclosed quotes/brackets or mid-sentence chopped paragraphs without terminal punctuation."""
    if stripped.count('“') != stripped.count('”'):
        return '双引号未闭合待复核'
    if stripped.count('「') != stripped.count('」') or stripped.count('『') != stripped.count('』'):
        return '直角引号未闭合待复核'
    if stripped.count('【') != stripped.count('】'):
        return '方头括号未闭合待复核'
    if stripped.count('《') != stripped.count('》'):
        return '书名号未闭合待复核'
    if (stripped.count('"') % 2) != 0:
        return '直引号未闭合待复核'
    if stripped[-1] in _DANGLING_END_CHARS:
        return '段末疑似切句断腰未收尾'
    if para_han >= 12 and any(c in stripped for c in '，,、；;'):
        wrapped = (
            (stripped[0] in '【（(《〈' and stripped[-1] in '】）)》〉')
            or stripped.startswith(('#', '-', '*', '>'))
        )
        if not wrapped:
            probe = _TRAILING_SINGLE_QUOTE_SPAN_RE.sub('', stripped).rstrip()
            if probe and probe[-1] not in _TERMINAL_PARA_CHARS:
                return '段末疑似切句断腰缺终止标点'
    return None


def inspect_detailed(text: str, rhythm: str = 'fast') -> dict[str, Any]:
    lines = text.split('\n')
    title, body, offset = split_title(text)
    size = count_han(body)
    fanqie_size = count_fanqie(body)
    quoted = sum(count_han(qtext) for _, _, qtext in _iter_dialogue_quotes(body))
    quoted_pct = quoted * 100.0 / max(size, 1)

    hard: list[dict[str, Any]] = []
    hints: list[dict[str, Any]] = []
    long_paragraphs: list[dict[str, Any]] = []

    for lead_no in range(1, offset):
        lead_line = lines[lead_no - 1]
        if RESIDUE.search(lead_line):
            hard.append({'line': lead_no, 'type': 'residue', 'message': f'第{lead_no}行疑似施工或乱码残留'})
        if BOLD.search(lead_line):
            hints.append({'line': lead_no, 'type': 'bold', 'message': f'第{lead_no}行粗体标记待复核'})
    if title:
        fw_t = FOURTH_WALL_RE.search(title)
        if fw_t:
            hints.append({'line': max(offset - 1, 1), 'type': 'fourth_wall', 'message': f'章题疑似含第四面墙用语（{fw_t.group(0)}）待复核'})

    if not body.strip():
        hard.append({'line': offset, 'type': 'empty', 'message': '空稿'})

    for i, line in enumerate(body.split('\n'), offset):
        stripped = line.strip()
        if not stripped or SCENE_BREAK_RE.match(stripped):
            continue
        if RESIDUE.search(line):
            hard.append({'line': i, 'type': 'residue', 'message': f'第{i}行疑似施工或乱码残留'})
        if BOLD.search(line):
            hints.append({'line': i, 'type': 'bold', 'message': f'第{i}行粗体标记待复核'})
        if INLINE_MARKDOWN_LEAK_RE.search(line):
            hints.append({'line': i, 'type': 'markdown_leak', 'message': f'第{i}行疑似残留行内反引号、子标题或Markdown列表符'})
        fw_m = FOURTH_WALL_RE.search(line)
        if fw_m:
            hints.append({'line': i, 'type': 'fourth_wall', 'message': f'第{i}行疑似含第四面墙用语（{fw_m.group(0)}）待复核'})

        para_han = count_han(stripped)
        pm = PUNCT_BAD.search(line)
        if pm is None:
            sfx_m = PUNCT_SFX.search(line)
            if sfx_m is not None and stripped != sfx_m.group(0):
                pm = sfx_m
        if pm is not None:
            hints.append({'line': i, 'type': 'punct', 'message': f'第{i}行标点待复核（命中：{pm.group(0)}）'})
        mech_issue = _check_para_mechanical_punct(stripped, para_han)
        if mech_issue:
            hints.append({'line': i, 'type': 'punct', 'message': f'第{i}行{mech_issue}'})

        if para_han > WALL_OF_TEXT_LIMIT:
            long_paragraphs.append({'line': i, 'han': para_han})
            hints.append({
                'line': i,
                'type': 'wall_of_text',
                'message': f'第{i}行段落偏长（{para_han}字，手机竖屏易形成文字墙）',
            })

    excl_raw_count = body.count('！') + body.count('!')
    excl_round = round(excl_raw_count * 1000.0 / max(size, 1), 1)
    if size >= 2000 and excl_raw_count == 0:
        hints.append({'line': None, 'type': 'zero_excl', 'message': '长章零感叹号（核对是否过度压平情绪）'})
    elif size >= 500 and excl_round > EXCL_HIGH_LIMIT:
        hints.append({
            'line': None,
            'type': 'high_excl',
            'message': f'感叹号高密（{excl_round:.1f}/千字，超过 {EXCL_HIGH_LIMIT:.0f}/千字复核线）',
        })

    if rhythm == 'fast' and size >= 1000:
        if quoted_pct < 18.0:
            hints.append({
                'line': None,
                'type': 'low_dialogue',
                'message': f'快爽档纯对话占比偏低（{quoted_pct:.1f}%；低对白本身不等于战报腔，核对是否缺感官现场、短段脉冲与人物声口）',
            })
        elif quoted_pct > FAST_DIALOGUE_MAX_PCT:
            hints.append({
                'line': None,
                'type': 'high_dialogue',
                'message': f'快爽档对话占比偏高（{quoted_pct:.1f}%，超过 {FAST_DIALOGUE_MAX_PCT:.0f}% 复核线，核对是否缺少现场动作支撑）',
            })

    return {
        'title': title,
        'han': size,
        'fanqie': fanqie_size,
        'quoted_pct': round(quoted_pct, 1),
        'excl_per_1k': excl_round,
        'long_paragraphs': long_paragraphs,
        'hard': hard,
        'hints': hints,
    }


def _percentile(sorted_vals: list[float], q: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return float(sorted_vals[0])
    pos = (len(sorted_vals) - 1) * q
    lo = int(pos)
    hi = min(lo + 1, len(sorted_vals) - 1)
    frac = pos - lo
    return float(sorted_vals[lo]) * (1.0 - frac) + float(sorted_vals[hi]) * frac


def _mean_and_cv(vals: list[int | float]) -> tuple[float, float]:
    if not vals:
        return 0.0, 0.0
    mean = sum(vals) / len(vals)
    if mean <= 0 or len(vals) < 2:
        return round(mean, 1), 0.0
    var = sum((v - mean) ** 2 for v in vals) / len(vals)
    return round(mean, 1), round(math.sqrt(var) / mean, 3)


def _scan_chapter_rhythm(text: str) -> dict[str, Any]:
    """Extract per-chapter structural rhythm telemetry for profile aggregation."""
    _, body, _ = split_title(text)
    ch_han = count_han(body)
    dlg_spans = _iter_dialogue_quotes(body)
    quoted_han = sum(count_han(qt) for _, _, qt in dlg_spans)

    lines_with_offsets: list[tuple[int, int, str]] = []
    pos = 0
    for raw_ln in body.split('\n'):
        end = pos + len(raw_ln)
        lines_with_offsets.append((pos, end, raw_ln.strip()))
        pos = end + 1

    non_empty_prev: dict[int, str] = {}
    last_non_empty = ''
    for l_start, _, l_strip in lines_with_offsets:
        non_empty_prev[l_start] = last_non_empty
        if SCENE_BREAK_RE.match(l_strip):
            last_non_empty = ''
        elif l_strip:
            last_non_empty = l_strip
    punct_body = '\n'.join(l_strip for _, _, l_strip in lines_with_offsets if not SCENE_BREAK_RE.match(l_strip))

    colon_leads = explicit_tags = 0
    explicit_colon = action_colon = period_action = bare_turn = 0
    dlg_paras = standalone_paras = 0
    last_end_by_line: dict[int, int] = {}
    for s_idx, e_idx, _ in dlg_spans:
        ls = body.rfind('\n', 0, s_idx) + 1
        prev_end = last_end_by_line.get(ls)
        last_end_by_line[ls] = e_idx
        seg = body[(prev_end if prev_end is not None else ls) : s_idx].strip()
        if prev_end is None:
            dlg_paras += 1
            if not seg:
                standalone_paras += 1
        if prev_end is not None and seg and seg[-1] in ('，', ','):
            continue
        prev_p = non_empty_prev.get(ls, '')
        if seg.endswith(('：', ':')):
            colon_leads += 1
            if _DIALOGUE_TAG_ADJ_RE.search(seg) or _CITED_TEXT_LEAD_RE.search(seg):
                explicit_tags += 1
                explicit_colon += 1
            else:
                action_colon += 1
        elif not seg and prev_p.endswith(('：', ':')):
            colon_leads += 1
            if _DIALOGUE_TAG_ADJ_RE.search(prev_p) or _CITED_TEXT_LEAD_RE.search(prev_p):
                explicit_tags += 1
                explicit_colon += 1
            else:
                action_colon += 1
        elif seg:
            period_action += 1
        elif prev_p and prev_p[-1] not in ('”', '」', '』', '"') and not (prev_p.startswith('【') and prev_p.endswith('】')):
            period_action += 1
        else:
            bare_turn += 1

    paras = [ln.strip() for ln in body.split('\n') if ln.strip() and not SCENE_BREAK_RE.match(ln.strip())]
    first_p = paras[0] if paras else ''
    para_lens: list[int] = []
    panel_lens: list[int] = []
    nar_sent_lens: list[int] = []
    nar_clause_lens: list[int] = []

    for p in paras:
        ph = count_han(p)
        if ph > 0:
            para_lens.append(ph)
        if p.startswith('【') and p.endswith('】'):
            if ph > 0:
                panel_lens.append(ph)
            continue
        nar_p = PANEL_BLOCK_RE.sub(' ', QUOTES.sub(' ', p))
        if count_han(nar_p) == 0:
            continue
        for sent in re.split(r'(?:[。！？!?]+|……+|…{2,})', nar_p):
            sh = count_han(sent)
            if sh == 0:
                continue
            nar_sent_lens.append(sh)
            for cl in re.split(r'[，,；;：:]+', sent):
                ch_c = count_han(cl)
                if ch_c > 0:
                    nar_clause_lens.append(ch_c)

    return {
        'han': ch_han,
        'dlg_pct': round(quoted_han * 100.0 / max(ch_han, 1), 1),
        'ellipsis': len(_ELLIPSIS_RE.findall(punct_body)),
        'dash': len(_DASH_RE.findall(punct_body)),
        'question': body.count('？') + body.count('?'),
        'excl': body.count('！') + body.count('!'),
        'time_weather_open': int(bool(first_p and (_OPEN_TIME_RE.search(first_p) or _OPEN_WEATHER_RE.search(first_p)))),
        'dialogue_open': int(bool(first_p and first_p[:1] in ('“', '「', '『', '"'))),
        'panel_end': int(bool(paras and paras[-1].startswith('【') and paras[-1].endswith('】'))),
        'colon_leads': colon_leads,
        'explicit_tags': explicit_tags,
        'explicit_colon': explicit_colon,
        'action_colon': action_colon,
        'period_action': period_action,
        'bare_turn': bare_turn,
        'dlg_paras': dlg_paras,
        'standalone_paras': standalone_paras,
        'para_lens': para_lens,
        'panel_lens': panel_lens,
        'nar_sent_lens': nar_sent_lens,
        'nar_clause_lens': nar_clause_lens,
    }


def compute_rhythm_profile(texts: list[str]) -> dict[str, Any]:
    """Compute objective, genre-neutral structural rhythm telemetry across chapters."""
    ch_hans: list[int] = []
    para_lens: list[int] = []
    nar_sent_lens: list[int] = []
    nar_clause_lens: list[int] = []
    dlg_pcts: list[float] = []
    panel_lens: list[int] = []
    panel_end_chaps = explicit_tags = colon_leads = 0
    explicit_colon = action_colon = period_action = bare_turn = 0
    dlg_paras = standalone_paras = 0
    ellipsis_cnt = dash_cnt = question_cnt = excl_cnt = 0
    time_weather_opens = dialogue_opens = 0

    for text in texts:
        m = _scan_chapter_rhythm(text)
        ch_hans.append(m['han'])
        dlg_pcts.append(m['dlg_pct'])
        dlg_paras += m['dlg_paras']
        standalone_paras += m['standalone_paras']
        ellipsis_cnt += m['ellipsis']
        dash_cnt += m['dash']
        question_cnt += m['question']
        excl_cnt += m['excl']
        time_weather_opens += m['time_weather_open']
        dialogue_opens += m['dialogue_open']
        panel_end_chaps += m['panel_end']
        colon_leads += m['colon_leads']
        explicit_tags += m['explicit_tags']
        explicit_colon += m['explicit_colon']
        action_colon += m['action_colon']
        period_action += m['period_action']
        bare_turn += m['bare_turn']
        para_lens.extend(m['para_lens'])
        panel_lens.extend(m['panel_lens'])
        nar_sent_lens.extend(m['nar_sent_lens'])
        nar_clause_lens.extend(m['nar_clause_lens'])

    sorted_han = sorted(float(x) for x in ch_hans)
    total_han_all = max(sum(ch_hans), 1)
    han_mean, han_cv = _mean_and_cv(ch_hans)
    para_mean, _ = _mean_and_cv(para_lens)
    short_para_pct = round(sum(1 for x in para_lens if x <= 18) * 100.0 / max(len(para_lens), 1), 1)
    long_para_pct = round(sum(1 for x in para_lens if x >= 60) * 100.0 / max(len(para_lens), 1), 1)
    standalone_pct = round(standalone_paras * 100.0 / dlg_paras, 1) if dlg_paras else 0.0
    sent_mean, sent_cv = _mean_and_cv(nar_sent_lens)
    short_sent_pct = round(sum(1 for x in nar_sent_lens if x <= 8) * 100.0 / max(len(nar_sent_lens), 1), 1)
    clause_mean, _ = _mean_and_cv(nar_clause_lens)
    long_clause_pct = round(sum(1 for x in nar_clause_lens if x >= 18) * 100.0 / max(len(nar_clause_lens), 1), 1)
    sorted_dlg = sorted(dlg_pcts)
    explicit_tag_pct = round(explicit_tags * 100.0 / colon_leads, 1) if colon_leads else 0.0
    turn_count = explicit_colon + action_colon + period_action + bare_turn
    denom_turns = max(turn_count, 1)
    period_action_pct = round(period_action * 100.0 / denom_turns, 1) if turn_count else 0.0
    bare_turn_pct = round(bare_turn * 100.0 / denom_turns, 1) if turn_count else 0.0
    explicit_colon_pct = round(explicit_colon * 100.0 / denom_turns, 1) if turn_count else 0.0
    action_colon_pct = round(action_colon * 100.0 / denom_turns, 1) if turn_count else 0.0
    panel_mean = round(sum(panel_lens) / len(panel_lens), 1) if panel_lens else 0.0
    ch_cnt = max(len(texts), 1)
    panel_end_pct = round(panel_end_chaps * 100.0 / ch_cnt, 1)

    return {
        'chapter_count': len(texts),
        'han': {
            'min': int(sorted_han[0]) if sorted_han else 0,
            'p20': int(round(_percentile(sorted_han, 0.20))),
            'p50': int(round(_percentile(sorted_han, 0.50))),
            'p80': int(round(_percentile(sorted_han, 0.80))),
            'max': int(sorted_han[-1]) if sorted_han else 0,
            'mean': int(round(han_mean)),
            'cv': han_cv,
        },
        'paragraph': {
            'mean_han': para_mean,
            'short_le18_pct': short_para_pct,
            'long_ge60_pct': long_para_pct,
        },
        'narration_sentence': {
            'mean_han': sent_mean,
            'cv': sent_cv,
            'short_le8_pct': short_sent_pct,
        },
        'narration_clause': {
            'mean_han': clause_mean,
            'long_ge18_pct': long_clause_pct,
        },
        'dialogue': {
            'p20_pct': round(_percentile(sorted_dlg, 0.20), 1),
            'p50_pct': round(_percentile(sorted_dlg, 0.50), 1),
            'p80_pct': round(_percentile(sorted_dlg, 0.80), 1),
            'turn_count': turn_count,
            'period_action_pct': period_action_pct,
            'bare_turn_pct': bare_turn_pct,
            'explicit_colon_pct': explicit_colon_pct,
            'action_colon_pct': action_colon_pct,
            'explicit_tag_pct': explicit_tag_pct,
            'standalone_pct': standalone_pct,
        },
        'punctuation': {
            'ellipsis_per_10k': round(ellipsis_cnt * 10000.0 / total_han_all, 1),
            'dash_per_10k': round(dash_cnt * 10000.0 / total_han_all, 1),
            'question_per_10k': round(question_cnt * 10000.0 / total_han_all, 1),
            'excl_per_10k': round(excl_cnt * 10000.0 / total_han_all, 1),
        },
        'openings': {
            'time_weather_pct': round(time_weather_opens * 100.0 / ch_cnt, 1),
            'dialogue_open_pct': round(dialogue_opens * 100.0 / ch_cnt, 1),
        },
        'panel': {
            'count': len(panel_lens),
            'mean_han': panel_mean,
            'chapter_end_pct': panel_end_pct,
        },
    }


def compute_phrase_shift(cur_texts: list[str], base_texts: list[str], top_n: int = 5) -> dict[str, Any] | None:
    """Zero-dictionary pure-statistical phrase shift between target and baseline spans (>=5 chapters each)."""
    if len(cur_texts) < 5 or len(base_texts) < 5:
        return None

    def _chapter_4gram_df(texts: list[str]) -> tuple[collections.Counter[str], collections.Counter[str], int]:
        df: collections.Counter[str] = collections.Counter()
        tf: collections.Counter[str] = collections.Counter()
        for t in texts:
            _, body, _ = split_title(t)
            seen: set[str] = set()
            for run in re.findall(r'[\u4e00-\u9fff]{4,}', body):
                for idx in range(len(run) - 3):
                    g = run[idx:idx + 4]
                    tf[g] += 1
                    seen.add(g)
            for g in seen:
                df[g] += 1
        return df, tf, len(texts)

    def _clause_opener_2gram(texts: list[str]) -> tuple[collections.Counter[str], int]:
        cnt: collections.Counter[str] = collections.Counter()
        tot = 0
        for t in texts:
            _, body, _ = split_title(t)
            for seg in re.split(r'[，。！？；：…—\n“”「」『』"]+', body):
                seg = seg.strip()
                if len(seg) >= 2 and re.match(r'^[\u4e00-\u9fff]{2}', seg):
                    cnt[seg[:2]] += 1
                    tot += 1
        return cnt, max(tot, 1)

    cur_df, cur_tf, cur_n = _chapter_4gram_df(cur_texts)
    base_df, _, base_n = _chapter_4gram_df(base_texts)
    raw_over: list[tuple[float, float, int, float, str]] = []
    for gram, c_cnt in cur_df.items():
        c_pct = c_cnt * 100.0 / cur_n
        b_pct = base_df[gram] * 100.0 / base_n
        if c_pct >= 20.0 and (c_pct - b_pct) >= 15.0 and c_pct >= max(b_pct * 2.5, 20.0):
            raw_over.append((c_pct - b_pct, round(c_pct, 1), cur_tf[gram], round(b_pct, 1), gram))
    raw_over.sort(key=lambda x: (-x[0], -x[1], -x[2], x[4]))

    overused: list[dict[str, Any]] = []
    chosen_grams: list[str] = []
    for _, c_pct, _, b_pct, gram in raw_over:
        if any(gram[:3] in prev or gram[1:] in prev or prev[:3] in gram or prev[1:] in gram for prev in chosen_grams):
            continue
        chosen_grams.append(gram)
        overused.append({'phrase': gram, 'cur_chapter_pct': c_pct, 'base_chapter_pct': b_pct})
        if len(overused) >= top_n:
            break

    cur_op, cur_tot = _clause_opener_2gram(cur_texts)
    base_op, base_tot = _clause_opener_2gram(base_texts)
    raw_under: list[tuple[float, float, float, str]] = []
    for tok, b_cnt in base_op.items():
        b_rate = b_cnt * 1000.0 / base_tot
        c_rate = cur_op[tok] * 1000.0 / cur_tot
        if b_rate >= 4.0 and c_rate <= b_rate * 0.35:
            raw_under.append((b_rate - c_rate, round(c_rate, 2), round(b_rate, 2), tok))
    raw_under.sort(key=lambda x: (-x[0], x[3]))
    underused = [
        {'opener': tok, 'cur_per_1k_clauses': c_rate, 'base_per_1k_clauses': b_rate}
        for _, c_rate, b_rate, tok in raw_under[:top_n]
    ]
    return {'overused_4grams': overused, 'underused_openers': underused}


def compare_rhythm_profiles(cur: dict[str, Any], base: dict[str, Any]) -> dict[str, Any]:
    def _ratio(a: float, b: float) -> float | None:
        return round(a / b, 2) if b > 0 else None

    return {
        'han_p50_ratio': _ratio(cur['han']['p50'], base['han']['p50']),
        'han_cv_ratio': _ratio(cur['han']['cv'], base['han']['cv']),
        'sent_mean_ratio': _ratio(cur['narration_sentence']['mean_han'], base['narration_sentence']['mean_han']),
        'short_sent_le8_delta': round(
            cur['narration_sentence']['short_le8_pct'] - base['narration_sentence']['short_le8_pct'], 1
        ),
        'long_clause_ge18_ratio': _ratio(
            cur['narration_clause']['long_ge18_pct'], base['narration_clause']['long_ge18_pct']
        ),
        'period_action_delta': round(
            cur['dialogue']['period_action_pct'] - base['dialogue']['period_action_pct'], 1
        ),
        'explicit_colon_delta': round(
            cur['dialogue']['explicit_colon_pct'] - base['dialogue']['explicit_colon_pct'], 1
        ),
        'action_colon_delta': round(
            cur['dialogue']['action_colon_pct'] - base['dialogue']['action_colon_pct'], 1
        ),
        'explicit_tag_delta': round(
            cur['dialogue']['explicit_tag_pct'] - base['dialogue']['explicit_tag_pct'], 1
        ),
        'long_para_ge60_delta': round(
            cur['paragraph']['long_ge60_pct'] - base['paragraph']['long_ge60_pct'], 1
        ),
        'standalone_delta': round(
            cur['dialogue']['standalone_pct'] - base['dialogue']['standalone_pct'], 1
        ),
        'ellipsis_per_10k_ratio': _ratio(
            cur['punctuation']['ellipsis_per_10k'], base['punctuation']['ellipsis_per_10k']
        ),
        'time_weather_open_delta': round(
            cur['openings']['time_weather_pct'] - base['openings']['time_weather_pct'], 1
        ),
        'panel_mean_ratio': _ratio(cur['panel']['mean_han'], base['panel']['mean_han']),
    }


def _print_profile_block(
    prof: dict[str, Any],
    base: dict[str, Any] | None = None,
    base_label: str = '',
    phrase_shift: dict[str, Any] | None = None,
) -> None:
    h = prof['han']
    p = prof['paragraph']
    ns = prof['narration_sentence']
    nc = prof['narration_clause']
    d = prof['dialogue']
    pu = prof['punctuation']
    op = prof['openings']
    pn = prof['panel']
    if base is None:
        print('结构呼吸画像：')
        print(f'  单章汉字分位 : P20={h["p20"]:,} / P50={h["p50"]:,} / P80={h["p80"]:,}（区间 {h["min"]:,}–{h["max"]:,}, CV={h["cv"]:.3f}）')
        print(f'  段落与极短段 : 段均 {p["mean_han"]:.1f} 字, <=18字短段 {p["short_le18_pct"]:.1f}%, >=60字长段 {p["long_ge60_pct"]:.1f}%')
        print(f'  旁白句法脉冲 : 句均 {ns["mean_han"]:.1f} 字 (CV={ns["cv"]:.3f}), <=8字极短句 {ns["short_le8_pct"]:.1f}%')
        print(f'  逗分小句密度 : 小句均长 {nc["mean_han"]:.1f} 字, >=18字无逗长小句 {nc["long_ge18_pct"]:.1f}%')
        print(
            f'  对白与衔接式 : 对白中位 {d["p50_pct"]:.1f}%（P20–P80: {d["p20_pct"]:.1f}%–{d["p80_pct"]:.1f}%）｜'
            f'句号动作 {d["period_action_pct"]:.1f}% / 零引导 {d["bare_turn_pct"]:.1f}% / '
            f'言说冒号 {d["explicit_colon_pct"]:.1f}% / 动作冒号 {d["action_colon_pct"]:.1f}%｜'
            f'对白独立成段 {d["standalone_pct"]:.1f}%'
        )
        print(f'  标点呼吸万字 : 省略号 {pu["ellipsis_per_10k"]:.1f} / 破折号 {pu["dash_per_10k"]:.1f} / 问号 {pu["question_per_10k"]:.1f} / 叹号 {pu["excl_per_10k"]:.1f}')
        print(f'  章首起手形态 : 时间气象打卡 {op["time_weather_pct"]:.1f}%, 对白直入 {op["dialogue_open_pct"]:.1f}%')
        print(f'  提示框与收尾 : 【…】共 {pn["count"]} 条（均长 {pn["mean_han"]:.1f} 字）, 章末【…】硬切率 {pn["chapter_end_pct"]:.1f}%')
        print('  说明 : 以上结构画像仅作旧书摸底与长篇阶段诊断参考，非写作硬指标。')
    else:
        bh = base['han']
        bp = base['paragraph']
        bns = base['narration_sentence']
        bnc = base['narration_clause']
        bd = base['dialogue']
        bpu = base['punctuation']
        bop = base['openings']
        bpn = base['panel']
        cmp = compare_rhythm_profiles(prof, base)
        ratio_str = f' [P50 {cmp["han_p50_ratio"]:.2f}x' if cmp['han_p50_ratio'] is not None else ''
        if ratio_str and cmp['han_cv_ratio'] is not None:
            ratio_str += f', CV {cmp["han_cv_ratio"]:.2f}x]'
        elif ratio_str:
            ratio_str += ']'
        print(f'结构呼吸画像（对比基准 {base_label} 共 {base["chapter_count"]} 章）：')
        print(f'  单章汉字分位 : P20={h["p20"]:,} / P50={h["p50"]:,} / P80={h["p80"]:,} (CV={h["cv"]:.3f}) ｜ 基准 P50={bh["p50"]:,} (CV={bh["cv"]:.3f}){ratio_str}')
        print(f'  段落与极短段 : 段均 {p["mean_han"]:.1f} 字, <=18字短段 {p["short_le18_pct"]:.1f}%, >=60字长段 {p["long_ge60_pct"]:.1f}% ｜ 基准 段均 {bp["mean_han"]:.1f} 字, 短段 {bp["short_le18_pct"]:.1f}%, 长段 {bp["long_ge60_pct"]:.1f}%')
        print(f'  旁白句法脉冲 : 句均 {ns["mean_han"]:.1f} 字 (CV={ns["cv"]:.3f}), <=8字极短句 {ns["short_le8_pct"]:.1f}% ｜ 基准 句均 {bns["mean_han"]:.1f} 字 (CV={bns["cv"]:.3f}), 极短句 {bns["short_le8_pct"]:.1f}%')
        print(f'  逗分小句密度 : 小句均长 {nc["mean_han"]:.1f} 字, >=18字无逗长小句 {nc["long_ge18_pct"]:.1f}% ｜ 基准 小句 {bnc["mean_han"]:.1f} 字, 长小句 {bnc["long_ge18_pct"]:.1f}%')
        print(
            f'  对白与衔接式 : 中位 {d["p50_pct"]:.1f}%（句号 {d["period_action_pct"]:.1f}% / 零引 {d["bare_turn_pct"]:.1f}% / 言说冒号 {d["explicit_colon_pct"]:.1f}% / 动作冒号 {d["action_colon_pct"]:.1f}% / 独立成段 {d["standalone_pct"]:.1f}%）'
            f' ｜ 基准 中位 {bd["p50_pct"]:.1f}%（句号 {bd["period_action_pct"]:.1f}% / 零引 {bd["bare_turn_pct"]:.1f}% / 言说冒号 {bd["explicit_colon_pct"]:.1f}% / 动作冒号 {bd["action_colon_pct"]:.1f}% / 独立成段 {bd["standalone_pct"]:.1f}%）'
        )
        print(f'  标点呼吸万字 : 省略号 {pu["ellipsis_per_10k"]:.1f} / 破折号 {pu["dash_per_10k"]:.1f} / 问号 {pu["question_per_10k"]:.1f} / 叹号 {pu["excl_per_10k"]:.1f} ｜ 基准 省略号 {bpu["ellipsis_per_10k"]:.1f} / 破折号 {bpu["dash_per_10k"]:.1f} / 问号 {bpu["question_per_10k"]:.1f} / 叹号 {bpu["excl_per_10k"]:.1f}')
        print(f'  章首起手形态 : 时间气象打卡 {op["time_weather_pct"]:.1f}%, 对白直入 {op["dialogue_open_pct"]:.1f}% ｜ 基准 打卡 {bop["time_weather_pct"]:.1f}%, 对白直入 {bop["dialogue_open_pct"]:.1f}%')
        print(f'  提示框与收尾 : 【…】均长 {pn["mean_han"]:.1f} 字, 章末【…】硬切率 {pn["chapter_end_pct"]:.1f}% ｜ 基准 【…】均长 {bpn["mean_han"]:.1f} 字, 硬切率 {bpn["chapter_end_pct"]:.1f}%')
        if phrase_shift:
            if phrase_shift['overused_4grams']:
                items = '、'.join(
                    f'“{x["phrase"]}”({x["cur_chapter_pct"]:.0f}% vs {x["base_chapter_pct"]:.0f}%)'
                    for x in phrase_shift['overused_4grams']
                )
                print(f'  过高频复现词 : {items}')
            if phrase_shift['underused_openers']:
                items = '、'.join(
                    f'“{x["opener"]}”({x["cur_per_1k_clauses"]:.1f} vs {x["base_per_1k_clauses"]:.1f})'
                    for x in phrase_shift['underused_openers']
                )
                print(f'  原声流失起手 : {items}')
        print('  说明 : 以上结构画像仅作旧书摸底与长篇阶段诊断参考，非写作硬指标。')


def _resolve_rhythm(args, cfg: dict[str, Any]) -> str:
    if getattr(args, 'rhythm', None):
        return args.rhythm
    if not getattr(args, 'no_config', False):
        cfg_r = str(cfg.get('rhythm', '')).strip().lower()
        if cfg_r in VALID_RHYTHMS:
            return cfg_r
    return 'fast'


def _resolve_dir(args, cfg: dict[str, Any]) -> str:
    if getattr(args, 'dir', None):
        return args.dir
    if not getattr(args, 'no_config', False) and cfg.get('chapters_dir'):
        return str(cfg['chapters_dir'])
    return '正文'


def _is_default_chapters_dir(args, cfg: dict[str, Any], directory: str) -> bool:
    if not getattr(args, 'dir', None):
        return True
    default_ch_dir = str(cfg.get('chapters_dir') or '正文') if not getattr(args, 'no_config', False) else '正文'
    return Path(directory) == Path(default_ch_dir)


def stats(book: Path, args) -> int:
    cfg = _load_book_cfg(book, args)
    directory = _resolve_dir(args, cfg)
    files, missing = chapters(
        book, directory, args.chapters, start_from_one=_is_default_chapters_dir(args, cfg, directory)
    )
    han_sizes: dict[int, int] = {}
    fq_sizes: dict[int, int] = {}
    raw_texts: list[str] = []
    for n, p in files.items():
        raw_t = read(p)
        raw_texts.append(raw_t)
        _, body, _ = split_title(raw_t)
        han_sizes[n] = count_han(body)
        fq_sizes[n] = count_fanqie(body)

    total_han = sum(han_sizes.values())
    total_fq = sum(fq_sizes.values())
    avg_han = total_han // max(len(files), 1)
    avg_fq = total_fq // max(len(files), 1)

    compare_span = getattr(args, 'compare', None)
    if getattr(args, 'compare_dir', None) and not compare_span:
        raise WorkbenchError('--compare-dir 须与 --compare 基准章区同时使用')
    want_profile = bool(getattr(args, 'profile', False) or compare_span)
    prof_data = compute_rhythm_profile(raw_texts) if want_profile else None
    base_prof_data = None
    cmp_data = None
    phrase_shift_data = None
    base_missing: list[int] = []
    if compare_span:
        base_dir = getattr(args, 'compare_dir', None)
        if base_dir:
            base_files, base_missing = chapters(book, base_dir, compare_span)
        else:
            default_ch_dir = str(cfg.get('chapters_dir') or '正文') if not getattr(args, 'no_config', False) else '正文'
            try_files, try_missing = chapters(book, directory, compare_span)
            if try_files and not try_missing:
                base_files, base_missing = try_files, try_missing
            elif default_ch_dir != directory and (book / default_ch_dir).is_dir():
                fb_files, fb_missing = chapters(book, default_ch_dir, compare_span)
                if len(fb_files) > len(try_files):
                    base_files, base_missing = fb_files, fb_missing
                else:
                    base_files, base_missing = try_files, try_missing
            else:
                base_files, base_missing = try_files, try_missing
        if not base_files:
            raise WorkbenchError(f'基准章区无可用章节：{compare_span}')
        base_texts = [read(p) for p in base_files.values()]
        base_prof_data = compute_rhythm_profile(base_texts)
        cmp_data = compare_rhythm_profiles(prof_data, base_prof_data)
        phrase_shift_data = compute_phrase_shift(raw_texts, base_texts)

    pub = args.published
    daily = args.daily
    if not args.chapters and not getattr(args, 'no_config', False):
        if pub is None and isinstance(cfg.get('published_chapter'), int):
            pub = cfg['published_chapter']
        if daily is None and isinstance(cfg.get('daily_target'), int) and cfg['daily_target'] > 0:
            daily = cfg['daily_target']

    stock_info = None
    if args.published is not None or args.daily is not None or (pub is not None and not args.chapters):
        if args.chapters and (args.published is not None or args.daily is not None):
            raise WorkbenchError('存量估算请使用完整目录，不指定范围')
        if not args.chapters:
            pub_val = pub or 0
            n_cur, stock_han, stock_fq = pub_val + 1, 0, 0
            while n_cur in han_sizes and han_sizes[n_cur] > 0:
                stock_han += han_sizes[n_cur]
                stock_fq += fq_sizes[n_cur]
                n_cur += 1
            cont_count = n_cur - pub_val - 1
            stock_info = {
                'published': pub_val,
                'continuous_chapters': cont_count,
                'stock_han': stock_han,
                'stock_fanqie': stock_fq,
                'daily': daily,
                'days_han': round(stock_han / daily, 1) if daily else None,
                'days_fanqie': round(stock_fq / daily, 1) if daily else None,
            }

    if getattr(args, 'json', False):
        payload: dict[str, Any] = {
            'chapter_count': len(files),
            'total_han': total_han,
            'total_fanqie': total_fq,
            'avg_han': avg_han,
            'avg_fanqie': avg_fq,
            'min_han': min(han_sizes.values()) if han_sizes else 0,
            'max_han': max(han_sizes.values()) if han_sizes else 0,
            'missing': missing,
            'stock': stock_info,
        }
        if prof_data is not None:
            payload['profile'] = prof_data
        if base_prof_data is not None:
            payload['baseline_profile'] = base_prof_data
            payload['baseline_missing'] = base_missing
            payload['comparison'] = cmp_data
        if phrase_shift_data is not None:
            payload['phrase_shift'] = phrase_shift_data
        if getattr(args, 'per_chapter', False):
            payload['per_chapter'] = [
                {'chapter': n, 'cid': cid(n), 'han': han_sizes[n], 'fanqie': fq_sizes[n]}
                for n in files
            ]
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return int(bool(missing))

    print(
        f'{len(files)} 章｜正文汉字 {total_han:,}（番茄口径约 {total_fq:,} 字）｜'
        f'均章 {avg_han:,} 汉字（番茄约 {avg_fq:,}）'
    )
    if missing:
        print('缺章：' + short_ranges(missing))
    if getattr(args, 'per_chapter', False):
        for n in files:
            print(f'  {cid(n)}｜{han_sizes[n]:,} 汉字（番茄约 {fq_sizes[n]:,}）')
    if stock_info:
        pub_val = stock_info['published']
        cont_count = stock_info['continuous_chapters']
        if pub_val == 0:
            print(
                f'尚未发布（从 C001 起算）连续正文 {cont_count} 章，'
                f'{stock_info["stock_han"]:,} 汉字 / 番茄约 {stock_info["stock_fanqie"]:,} 字（不等于可发布稿）'
            )
        else:
            print(
                f'已发布到 {cid(pub_val)} 后连续正文 {cont_count} 章，'
                f'{stock_info["stock_han"]:,} 汉字 / 番茄约 {stock_info["stock_fanqie"]:,} 字（不等于可发布稿）'
            )
        if stock_info['daily']:
            print(
                f'按日更 {stock_info["daily"]:,} 字估算：'
                f'纯汉字 {stock_info["days_han"]:.1f} 天 / 番茄口径 {stock_info["days_fanqie"]:.1f} 天'
            )
    if prof_data is not None:
        if base_missing:
            print(
                f'注意：基准章区 {compare_span} 缺 {len(base_missing)} 章（{short_ranges(base_missing)}），'
                f'仅按实有 {base_prof_data["chapter_count"]} 章比对'
            )
        _print_profile_block(
            prof_data,
            base=base_prof_data,
            base_label=compare_span or '',
            phrase_shift=phrase_shift_data,
        )
    return int(bool(missing))


def _extract_seams(files: dict[int, Path], paras_each: int = 2) -> list[dict[str, Any]]:
    """Extract chapter-to-chapter direct seams (title stripped) for rapid act continuity inspection."""
    ordered = sorted(files.items())
    if len(ordered) < 2:
        return []
    cached: dict[int, list[str]] = {}
    for n, p in ordered:
        _, body, _ = split_title(read(p))
        cached[n] = [ln.strip() for ln in body.splitlines() if ln.strip()]

    seams: list[dict[str, Any]] = []
    for idx in range(len(ordered) - 1):
        n1, _ = ordered[idx]
        n2, _ = ordered[idx + 1]
        if n2 != n1 + 1:
            continue
        p1 = cached[n1][-paras_each:] if cached[n1] else []
        p2 = cached[n2][:paras_each] if cached[n2] else []
        flags: list[str] = []
        if p2 and (_OPEN_TIME_RE.search(p2[0]) or _OPEN_WEATHER_RE.search(p2[0])):
            flags.append('下章首段为时间或气象起手（非跨多日跳切建议直连上章动作）')
        if p1 and p2:
            prose_tail = [ln for ln in cached[n1] if not (ln.startswith('【') and ln.endswith('】'))][-paras_each:]
            tail_han = ''.join(HAN.findall(''.join(prose_tail or p1)))
            head_han = ''.join(HAN.findall(p2[0]))
            overlap = ''
            if len(tail_han) >= 6 and len(head_han) >= 6:
                for k in range(len(head_han) - 5):
                    chunk = head_han[k : k + 6]
                    if chunk in tail_han:
                        overlap = chunk
                        break
            if overlap:
                flags.append(f'首尾出现高度重合短语“{overlap}”（核对是否动作倒带复述）')
        seams.append({
            'from_cid': cid(n1),
            'to_cid': cid(n2),
            'tail': p1,
            'head': p2,
            'flags': flags,
        })
    return seams


def qa(book: Path, args) -> int:
    cfg = _load_book_cfg(book, args)
    directory = _resolve_dir(args, cfg)
    rhythm = _resolve_rhythm(args, cfg)
    files, missing = chapters(
        book, directory, args.chapters, start_from_one=_is_default_chapters_dir(args, cfg, directory)
    )
    hard_found = bool(missing)
    rows = []
    tot_han, tot_fq, sum_q, sum_e = 0, 0, 0.0, 0.0
    for n, p in files.items():
        d = inspect_detailed(read(p), rhythm=rhythm)
        tot_han += d['han']
        tot_fq += d['fanqie']
        sum_q += d['quoted_pct']
        sum_e += d['excl_per_1k']
        hard_found |= bool(d['hard'])
        rows.append({'chapter': n, 'cid': cid(n), 'file': p.relative_to(book).as_posix(), **d})

    cnt = max(len(rows), 1)
    flagged = sum(1 for r in rows if r['hard'] or r['hints'])
    want_seams = bool(getattr(args, 'seams', False))
    seams_data = _extract_seams(files) if want_seams else None

    if getattr(args, 'json', False):
        payload: dict[str, Any] = {
            'rhythm': rhythm,
            'summary': {
                'chapter_count': len(rows),
                'total_han': tot_han,
                'total_fanqie': tot_fq,
                'avg_han': tot_han // cnt,
                'avg_fanqie': tot_fq // cnt,
                'avg_quoted_pct': round(sum_q / cnt, 1),
                'avg_excl_per_1k': round(sum_e / cnt, 1),
                'flagged_chapters': flagged,
                'missing': missing,
                'hard_found': hard_found,
            },
            'chapters': [r for r in rows if (not args.brief or r['hard'] or r['hints'])],
        }
        if seams_data is not None:
            payload['seams'] = seams_data
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return int(hard_found)

    print(
        f'范围汇总（节奏：{rhythm}）：{len(rows)} 章｜正文汉字 {tot_han:,}（番茄约 {tot_fq:,}）｜'
        f'均章 {tot_han // cnt:,}｜引号均值 {sum_q / cnt:.1f}%｜感叹号均值 {sum_e / cnt:.1f}/千字｜有提示 {flagged} 章'
    )
    if missing:
        print('缺章：' + short_ranges(missing))
    for r in rows:
        if args.brief and not (r['hard'] or r['hints']):
            continue
        print(
            f'{r["cid"]}｜{r["han"]} 汉字（番茄约 {r["fanqie"]}）｜'
            f'引号内 {r["quoted_pct"]:.1f}%（对白近似）｜感叹号 {r["excl_per_1k"]:.1f}/千字'
        )
        for issue in r['hard'] + r['hints']:
            print(f'  - {issue["message"]}')
    if seams_data is not None:
        print(f'去章题直连接缝预览（共 {len(seams_data)} 处相邻接缝）：')
        for sm in seams_data:
            print(f'  [{sm["from_cid"]} -> {sm["to_cid"]}]')
            for ln in sm['tail']:
                print(f'    尾｜{ln}')
            for ln in sm['head']:
                print(f'    首｜{ln}')
            for fl in sm['flags']:
                print(f'    * 提示：{fl}')
    print('以上仅为机械检查与基础统计，文学质量、去AI味与整幕连续性请由 Agent 实读核验。')
    return int(hard_found)


def _detect_panel_regressions(matches: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Flag suspected monotonic drops on non-volatile numeric metrics across chapter-ordered panels."""
    last_seen: dict[str, tuple[float, str, int, str]] = {}
    anomalies: list[dict[str, Any]] = []
    for m in matches:
        snip = m.get('_raw_line', m['snippet'])
        scope = m['_scope'] if '_scope' in m else (m['file'].split('/', 1)[0] if '/' in m['file'] else '')
        for km in _PANEL_METRIC_RE.finditer(snip):
            raw_key = km.group(1).strip()
            raw_key_up = raw_key.upper()
            lv_tag = km.group(2) or km.group(3) or ''
            if _PANEL_VOLATILE_UNIT_RE.match(snip, km.end()) or any(v.upper() in raw_key_up for v in _PANEL_VOLATILE_KEYS):
                continue
            val = float(km.group(4).replace(',', ''))
            if km.group(5):
                val *= 10000
            unit = km.group(6) or ('Lv' if lv_tag else '')
            metric_key = f'{scope}::{raw_key}({unit})' if unit else f'{scope}::{raw_key}'
            if metric_key in last_seen:
                prev_val, prev_file, prev_line, _ = last_seen[metric_key]
                if val < prev_val:
                    anomalies.append({
                        'metric': raw_key,
                        'prev_value': prev_val,
                        'cur_value': val,
                        'prev_loc': f'{prev_file}:{prev_line}',
                        'cur_loc': f'{m["file"]}:{m["line"]}',
                        'message': f'面板指标“{raw_key}”疑似回退：{prev_val:g}（{prev_file}:{prev_line}）-> {val:g}（{m["file"]}:{m["line"]}）',
                    })
            last_seen[metric_key] = (val, m['file'], m['line'], snip)
    return anomalies


def trace(book: Path, args) -> int:
    panels_mode = bool(getattr(args, 'panels', False))
    raw_word = (getattr(args, 'word', None) or '').strip()
    raw_chapters = getattr(args, 'chapters', None)
    if panels_mode and raw_word and raw_chapters is None and CHAPTER_SPAN_RE.fullmatch(raw_word):
        raw_chapters = raw_word
        raw_word = ''
    words = [w.strip().casefold() for w in ([raw_word] if raw_word else []) + list(args.keyword) if w.strip()]
    if not words and not panels_mode:
        raise WorkbenchError('关键词不能为空（或使用 --panels 抽取全部面板行）')
    cfg = _load_book_cfg(book, args)
    ch_dir = str(cfg.get('chapters_dir') or '正文').strip() or '正文'
    lo_hi = span(raw_chapters) if raw_chapters else None

    paths: set[Path] = set()
    path_scope: dict[Path, str] = {}
    if args.dir:
        scan_dirs = args.dir
    elif getattr(args, 'chapters_only', False) or panels_mode or lo_hi:
        scan_dirs = [ch_dir]
    else:
        scan_dirs = [ch_dir, '设定', '记忆', '大纲']

    for directory in scan_dirs:
        folder = in_book(book, directory)
        if not folder.exists() and not args.dir:
            continue
        if not folder.is_dir():
            raise WorkbenchError(f'检索目录不存在：{directory}')
        scope_name = folder.relative_to(book).as_posix() if folder != book else ''
        for p in folder.rglob('*'):
            if p.is_file() and p.suffix.lower() in ('.md', '.txt'):
                resolved_p = p.resolve()
                if resolved_p.is_relative_to(ROOT):
                    continue
                if '旧版' in p.relative_to(folder).parts:
                    continue
                if lo_hi is not None:
                    n_ch = chapter_number(p)
                    if n_ch is None or not (lo_hi[0] <= n_ch <= lo_hi[1]):
                        continue
                rp = in_book(book, p)
                paths.add(rp)
                prev_scope = path_scope.get(rp)
                if prev_scope is None or len(scope_name) > len(prev_scope):
                    path_scope[rp] = scope_name
    if not args.dir and not lo_hi and not getattr(args, 'chapters_only', False) and not panels_mode:
        for p in book.iterdir():
            if p.is_file() and p.suffix.lower() in ('.md', '.txt'):
                rp = in_book(book, p)
                paths.add(rp)
                path_scope.setdefault(rp, '')

    def sort_key(p):
        # 同一扫描目录/顶层目录内先按章号排序，再按子目录与文件名
        n = chapter_number(p)
        return (path_scope.get(p, ''), n is None, n or 0, str(p.parent.relative_to(book)), p.name)

    matches: list[dict[str, Any]] = []
    for p in sorted(paths, key=sort_key):
        rel_p = p.relative_to(book).as_posix()
        cur_scope = path_scope.get(p, '')
        for i, line in enumerate(read(p).split('\n'), 1):
            if panels_mode:
                sline = line.strip()
                if not (sline.startswith('【') and PANEL_BLOCK_RE.search(sline)):
                    continue
                if words:
                    folded = sline.casefold()
                    if not any(w in folded for w in words):
                        continue
                snippet = sline
                if len(snippet) > 160:
                    snippet = snippet[:160] + '…'
                matches.append({'file': rel_p, 'line': i, 'snippet': snippet, '_raw_line': sline, '_scope': cur_scope})
            else:
                folded = line.casefold()
                locations = [folded.find(w) for w in words if w in folded]
                if locations:
                    pos = min(locations)
                    start = max(pos - 45, 0)
                    snippet = ('…' if start else '') + line[start:start + 150] + ('…' if start + 150 < len(line) else '')
                    matches.append({'file': rel_p, 'line': i, 'snippet': snippet})

    panel_anomalies = _detect_panel_regressions(matches) if panels_mode else []
    long_panels: list[dict[str, Any]] = []
    if panels_mode:
        for m in matches:
            raw = m.get('_raw_line', m['snippet'])
            if _PANEL_LONG_EXEMPT_RE.match(raw):
                continue
            ph = sum(count_han(b) for b in PANEL_BLOCK_RE.findall(raw))
            if ph > PANEL_LONG_LIMIT:
                long_panels.append({'file': m['file'], 'line': m['line'], 'han': ph})
    for m in matches:
        m.pop('_raw_line', None)
        m.pop('_scope', None)

    if getattr(args, 'json', False):
        payload: dict[str, Any] = {'hit_count': len(matches), 'panels_mode': panels_mode, 'matches': matches}
        if panels_mode:
            payload['panel_anomalies'] = panel_anomalies
            payload['long_panels'] = long_panels
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    for m in matches:
        print(f'{m["file"]}:{m["line"]}: {m["snippet"]}')
    if panel_anomalies:
        print(f'疑似面板数值回退提示（共 {len(panel_anomalies)} 处，请结合上下文复核）：')
        for a in panel_anomalies:
            print(f'  - {a["message"]}')
    if long_panels:
        print(f'面板偏长提示（超过 {PANEL_LONG_LIMIT} 字共 {len(long_panels)} 条；短信、信函、公告与守则类不计）：')
        for lp in long_panels:
            print(f'  - {lp["file"]}:{lp["line"]}（{lp["han"]}字）')
    tail = '共抽取 {0} 条面板行；请核查数值与子技能单调守恒。' if panels_mode else '共命中 {0} 行；请回读相关原文。'
    print(tail.format(len(matches)))
    return 0


def _resolve_audit_mode(args, cfg: dict[str, Any]) -> str:
    mode = getattr(args, 'mode', None)
    if mode in ('serialized', 'complete'):
        return mode
    if not getattr(args, 'no_config', False) and str(cfg.get('status', '')).strip() == '已完本':
        return 'complete'
    return 'serialized'


def _is_standalone_foreshadow_file(path: Path) -> bool:
    """Return True if a file named with 伏笔 has no Markdown section headings (pure foreshadow table)."""
    if '伏笔' not in path.name:
        return False
    return not any(ln.lstrip().startswith(('## ', '### ')) for ln in read(path).splitlines())


def _collect_audit_targets(book: Path, include_future_plans: bool = False) -> list[Path]:
    targets: list[Path] = []
    folders = ('设定', '大纲', '记忆', '参考') if include_future_plans else ('设定', '记忆')
    for folder_name in folders:
        folder = book / folder_name
        if folder.is_dir():
            for p in sorted(folder.rglob('*')):
                if p.is_file() and p.suffix.lower() in ('.md', '.txt', '.yaml', '.yml'):
                    if '旧版' in p.relative_to(folder).parts:
                        continue
                    if folder_name == '参考' and '借用' in p.name:
                        continue
                    if not include_future_plans and _is_standalone_foreshadow_file(p):
                        continue
                    targets.append(in_book(book, p))
    if not include_future_plans and (book / '参考').is_dir():
        for p in sorted((book / '参考').rglob('*')):
            if p.is_file() and p.suffix.lower() in ('.md', '.txt') and '旧版' not in p.relative_to(book / '参考').parts:
                if '审稿' in p.name and '借用' not in p.name:
                    targets.append(in_book(book, p))
    for p in sorted(book.iterdir()):
        if p.is_file() and (p.suffix.lower() in ('.md', '.txt') or p.name == 'book.yaml'):
            if not include_future_plans and _is_standalone_foreshadow_file(p):
                continue
            targets.append(in_book(book, p))
    return targets


def scan_overflow_refs(book: Path, max_chapter: int, include_future_plans: bool = False) -> list[dict[str, Any]]:
    targets = _collect_audit_targets(book, include_future_plans=include_future_plans)
    findings: list[dict[str, Any]] = []
    for p in targets:
        rel = p.relative_to(book).as_posix()
        foreshadow_level: int | None = None
        for line_no, line in enumerate(read(p).split('\n'), 1):
            stripped = line.strip()
            if not include_future_plans and stripped.startswith('#'):
                hm = re.match(r'^(#{1,6})\s+', stripped)
                if hm:
                    level = len(hm.group(1))
                    if level >= 2 and '伏笔' in stripped:
                        foreshadow_level = level
                        continue
                    if foreshadow_level is not None and level <= foreshadow_level:
                        foreshadow_level = None
            if foreshadow_level is not None:
                continue
            for m in CHAPTER_REF.finditer(line):
                raw_num = m.group(1) or m.group(2)
                num = parse_cn_int(raw_num)
                if num is not None and num > max_chapter:
                    start = max(m.start() - 30, 0)
                    snippet = line[start:m.end() + 40].strip()
                    findings.append({
                        'file': rel,
                        'line': line_no,
                        'token': m.group(0),
                        'chapter_num': num,
                        'max_chapter': max_chapter,
                        'snippet': snippet,
                    })
    return findings


def scan_valid_refs_summary(
    book: Path, max_chapter: int, include_future_plans: bool = False
) -> dict[str, list[dict[str, Any]]]:
    """Group valid in-range (1..max_chapter) references by chapter id for single-pass verification."""
    targets = _collect_audit_targets(book, include_future_plans=include_future_plans)
    grouped: dict[int, list[dict[str, Any]]] = collections.defaultdict(list)
    for p in targets:
        rel = p.relative_to(book).as_posix()
        for line_no, line in enumerate(read(p).split('\n'), 1):
            seen_in_line: set[int] = set()
            for m in CHAPTER_REF.finditer(line):
                raw_num = m.group(1) or m.group(2)
                num = parse_cn_int(raw_num)
                if num is not None and 1 <= num <= max_chapter and num not in seen_in_line:
                    seen_in_line.add(num)
                    start = max(m.start() - 24, 0)
                    snippet = line[start:m.end() + 36].strip()
                    grouped[num].append({
                        'file': rel,
                        'line': line_no,
                        'token': m.group(0),
                        'snippet': snippet,
                    })
    return {cid(num): grouped[num] for num in sorted(grouped)}


def audit_refs(book: Path, args) -> int:
    cfg = _load_book_cfg(book, args, warn_aliases=False)
    cfg_warnings = validate_book_config(cfg) if cfg else []
    directory = _resolve_dir(args, cfg)
    mode = _resolve_audit_mode(args, cfg)
    if args.max_chapter is not None:
        max_ch = args.max_chapter
    else:
        files, _ = chapters(book, directory, None)
        max_ch = max(files)
    include_future = (mode == 'complete')
    findings = scan_overflow_refs(book, max_ch, include_future_plans=include_future)
    want_summary = bool(getattr(args, 'summary', False))
    ref_summary = (
        scan_valid_refs_summary(book, max_ch, include_future_plans=include_future)
        if want_summary
        else None
    )
    if getattr(args, 'json', False):
        payload: dict[str, Any] = {
            'mode': mode,
            'max_chapter': max_ch,
            'overflow_count': len(findings),
            'findings': findings,
            'config_warnings': cfg_warnings,
        }
        if ref_summary is not None:
            payload['ref_summary'] = ref_summary
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return int(bool(findings))

    if cfg_warnings:
        for w in cfg_warnings:
            print(f'配置提示：{w["message"]}')
    if not findings:
        print(f'溢出章号审计通过（{mode} 模式）：未发现大于 {cid(max_ch)}（第{max_ch}章）的异常旧章号引用。')
    else:
        print(f'发现 {len(findings)} 处大于 {cid(max_ch)}（第{max_ch}章）的溢出旧章号引用（{mode} 模式）：')
        for f in findings:
            print(f'  - {f["file"]}:{f["line"]} [{f["token"]}] {f["snippet"]}')
        if mode == 'serialized':
            print('提示：状态账热态区若指代待写后续，请改写“下一章/下幕”而非未落盘的未来章号。')
    if ref_summary is not None:
        print(f'卷内引用汇总（共覆盖 {len(ref_summary)} 章，范围 C001-{cid(max_ch)}）：')
        for ch_key, refs in ref_summary.items():
            locs = '；'.join(f'{r["file"]}:{r["line"]}' for r in refs)
            print(f'  {ch_key} ({len(refs)} 处): {locs}')
    return int(bool(findings))


def chinese(n: int) -> str:
    if n > 9999:
        return str(n)
    digits, result, zero = '零一二三四五六七八九', '', False
    for base, unit in [(1000, '千'), (100, '百'), (10, '十'), (1, '')]:
        d, n = divmod(n, base)
        if d:
            if zero:
                result += '零'
            result += ('' if base == 10 and d == 1 and not result else digits[d]) + unit
            zero = False
        elif result and n:
            zero = True
    return result or '零'


def export(book: Path, args) -> int:
    cfg = _load_book_cfg(book, args)
    directory = _resolve_dir(args, cfg)
    rhythm = _resolve_rhythm(args, cfg)
    files, missing = chapters(
        book, directory, args.chapters, start_from_one=_is_default_chapters_dir(args, cfg, directory)
    )
    if not files:
        raise WorkbenchError('指定范围内无实际章节')
    bad, hints, parts = [], [], []
    for n, p in files.items():
        text = read(p)
        det = inspect_detailed(text, rhythm=rhythm)
        hard = [x['message'] for x in det['hard']]
        soft = [x['message'] for x in det['hints']]
        if hard:
            bad.append(n)
        if soft:
            hints.append(n)
        title, body, _ = split_title(text)
        number = str(n) if args.number_format == 'arabic' else chinese(n)
        heading = f'第{number}章' + (f' {title}' if title else '')
        parts.append(heading + '\n\n' + body.strip('\n'))
    if missing:
        print('缺章：' + short_ranges(missing), file=sys.stderr)
    if bad:
        print('空稿或疑似施工残留：' + short_ranges(bad), file=sys.stderr)
    if hints:
        print('复核提示：' + short_ranges(hints), file=sys.stderr)
    if args.preview:
        print('\n\n'.join(parts))
        print(f'预览 {len(parts)} 章（仅输出到标准输出，未写入任何文件）', file=sys.stderr)
        return int(bool(missing or bad))
    if missing or bad:
        print('未导出；核对稿件，或使用 --preview 预览。', file=sys.stderr)
        return 1
    dest = resolve_export_dest(book, args.out, allow_outside=getattr(args, 'allow_outside', False))
    src_dir = in_book(book, directory)
    if dest.suffix.lower() != '.txt' or dest.is_relative_to(src_dir):
        raise WorkbenchError('输出须为独立 TXT 文件，不能放在输入稿件目录内')
    if dest.is_relative_to(book) and any(dest.is_relative_to(book / name) for name in PROTECTED_BOOK_DIRS):
        raise WorkbenchError('请将输出放在独立导出目录')
    overwrite = getattr(args, 'overwrite', False)
    if overwrite and dest.exists() and not dest.is_relative_to((book / '导出').resolve()):
        raise WorkbenchError(
            f'--overwrite 仅允许覆盖作品目录 导出/ 下的旧导出文件；{dest} 已存在且不在 导出/ 内'
            '（可能是生肉原稿或其他稿件），请改用新文件名或手动移走后再导出'
        )
    dest.parent.mkdir(parents=True, exist_ok=True)
    mode = 'w' if overwrite else 'x'
    created = False
    try:
        with dest.open(mode, encoding='utf-8', newline='\n') as f:
            created = (mode == 'x')
            f.write('\n\n'.join(parts) + '\n')
    except FileExistsError:
        hint = '为防覆盖旧导出，请更换 --out 文件名或显式加 --overwrite' if dest.is_relative_to((book / '导出').resolve()) else '请更换 --out 文件名或先手动移走已有文件'
        raise WorkbenchError(f'目标文件已存在：{dest}（{hint}）')
    except BaseException:
        if created:
            dest.unlink(missing_ok=True)
        raise
    print(f'已导出 {len(parts)} 章：{dest}')
    return 0


def parse_raw_txt_chapters(text: str) -> dict[str, Any]:
    """Parse a single raw TXT novel into chapter records without modifying the source."""
    volumes: list[dict[str, Any]] = []
    preface_lines: list[str] = []
    zero_chapters: list[dict[str, Any]] = []
    entries: list[dict[str, Any]] = []
    sink: list[str] = preface_lines
    cur_volume = ''

    norm_text = text.replace('\r\n', '\n').replace('\r', '\n')
    for line_no, raw_line in enumerate(norm_text.split('\n'), 1):
        stripped = raw_line.strip()
        if stripped and len(stripped) <= 50 and '。' not in stripped and '……' not in stripped:
            vm = SPLIT_VOLUME_RE.match(stripped)
            if vm:
                vol_title = (vm.group(2) or '').strip()
                if stripped.startswith('#') or not vol_title or plain_title_ok(vol_title, separated=True):
                    cur_volume = stripped.lstrip('#').strip()
                    volumes.append({'line': line_no, 'label': cur_volume, 'lines': []})
                    sink = volumes[-1]['lines']
                    continue
            cm = SPLIT_CHAPTER_RE.match(stripped)
            if cm:
                if not stripped.startswith('#') and re.match(rf'^第\s*(?:\d{{1,5}}|[{CN_NUM_CHARS}]+)\s*节', stripped):
                    pass
                else:
                    title = (cm.group(3) or '').strip()
                    separated = cm.start(3) == 0 or stripped[cm.start(3) - 1] not in '章节回'
                    num = parse_cn_int(cm.group(1) or cm.group(2))
                    if num is not None and (stripped.startswith('#') or plain_title_ok(title, separated)):
                        rec = {'chapter': num, 'title': title, 'volume': cur_volume, 'line': line_no, 'lines': []}
                        (zero_chapters if num == 0 else entries).append(rec)
                        sink = rec['lines']
                        continue
        if sink is not preface_lines or stripped:
            sink.append(raw_line)

    seen_counts: collections.Counter[int] = collections.Counter(e['chapter'] for e in entries)
    duplicates = sorted(n for n, c in seen_counts.items() if c > 1)
    unique_nums = sorted(seen_counts)
    missing = [n for n in range(unique_nums[0], unique_nums[-1] + 1) if n not in seen_counts] if unique_nums else []
    garble_count = text.count('\ufffd')

    for e in entries + zero_chapters:
        body = '\n'.join(e['lines']).strip('\n')
        e['body'] = body
        e['han'] = count_han(body)
        del e['lines']
    for v in volumes:
        v['preface_han'] = count_han('\n'.join(v.pop('lines')))

    return {
        'volumes': volumes,
        'preface_han': count_han('\n'.join(preface_lines)),
        'zero_chapters': [{'line': z['line'], 'title': z['title'], 'han': z['han']} for z in zero_chapters],
        'entries': entries,
        'duplicates': duplicates,
        'missing': missing,
        'garble_count': garble_count,
    }


def split_raw_txt(book: Path, args) -> int:
    raw_in = Path(args.source).expanduser()
    src = raw_in.resolve() if raw_in.is_absolute() else (book / raw_in).resolve()
    if not src.is_file():
        raise WorkbenchError(f'原始生肉文件不存在：{args.source}')
    if src.is_relative_to(ROOT):
        raise WorkbenchError('禁止从 Skill 自身目录读取切分源')
    text, encoding = read_with_encoding(src)
    parsed = parse_raw_txt_chapters(text)
    entries = parsed['entries']
    if not entries:
        raise WorkbenchError(f'未能从 {src.name} 识别到任何标准章节标题（如“第一章 标题”或“C001 标题”）')

    cfg = _load_book_cfg(book, args)
    out_rel = args.out or str(cfg.get('chapters_dir') or '正文').strip() or '正文'
    out_dir = in_book(book, out_rel)
    if out_dir.resolve() == book.resolve():
        raise WorkbenchError('切分输出请指向书内独立章节子目录（如 正文）')
    if any(out_dir.is_relative_to(book / name) for name in ('设定', '记忆', '大纲', '参考')):
        raise WorkbenchError(f'切分目标不能指向非正文目录：{out_rel}')
    if out_dir.exists() and not out_dir.is_dir():
        raise WorkbenchError(f'切分目标不是目录：{out_rel}')

    first_num = min(e['chapter'] for e in entries)
    max_num = max(e['chapter'] for e in entries)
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
                n_old = chapter_number(p) if p.is_file() and p.suffix.lower() in ('.md', '.txt') else None
                if n_old in new_names:
                    (same_name if p.name == new_names[n_old] else other_name).append(p.name)
        if other_name:
            raise WorkbenchError(
                f'目标目录已有 {len(other_name)} 个同章号但不同文件名的章节文件（如 {other_name[0]}），'
                '写入会造成重复章号（--overwrite 也不处理）；请更换 --out 或先移走旧稿'
            )
        if same_name and not args.overwrite:
            raise WorkbenchError(
                f'目标目录已存在 {len(same_name)} 个同名章节文件（如 {same_name[0]}），'
                '为防覆盖旧稿请更换 --out 或显式加 --overwrite'
            )
        out_dir.mkdir(parents=True, exist_ok=True)
        for e in entries:
            dest_file = out_dir / new_names[e['chapter']]
            heading = f'# 第{e["chapter"]}章' + (f' {e["title"]}' if e['title'] else '')
            content = heading + '\n\n' + (e['body'] + '\n' if e['body'] else '')
            dest_file.write_text(content, encoding='utf-8', newline='\n')
            written += 1

    vol_prefaces = [v for v in parsed['volumes'] if v['preface_han']]
    if getattr(args, 'json', False):
        payload = {
            'source': str(src),
            'encoding': encoding,
            'dry_run': bool(args.dry_run),
            'out_dir': out_dir.relative_to(book).as_posix(),
            'chapter_count': len(entries),
            'first_chapter': first_num,
            'last_chapter': max_num,
            'total_han': total_han,
            'preface_han': parsed['preface_han'],
            'volume_preface_han': sum(v['preface_han'] for v in parsed['volumes']),
            'zero_chapters': parsed['zero_chapters'],
            'volumes': parsed['volumes'],
            'duplicates': parsed['duplicates'],
            'missing': parsed['missing'],
            'garble_count': parsed['garble_count'],
            'written': written,
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return int(has_blocking or bool(parsed['missing']))

    tag = '预演' if args.dry_run else ('已拒绝切分' if has_blocking else '已切分')
    print(
        f'{tag} {len(entries)} 章（{cid(first_num)}–{cid(max_num)}）｜'
        f'编码 {encoding}｜总汉字 {total_han:,}｜识别卷标 {len(parsed["volumes"])} 个'
    )
    if parsed['preface_han']:
        print(f'  卷首序言/简介跳过：{parsed["preface_han"]} 汉字')
    if vol_prefaces:
        print('  卷标后引言跳过（未并入任何章）：' + '；'.join(f'{v["label"]} {v["preface_han"]} 汉字' for v in vol_prefaces))
    for z in parsed['zero_chapters']:
        print(f'  第0章/楔子跳过（第{z["line"]}行，{z["han"]} 汉字；章号从1起，请手动另存为 楔子.md 或并入 C001）')
    if parsed['missing']:
        print('  缺章提醒：' + short_ranges(parsed['missing']))
    if parsed['duplicates']:
        suffix = '（已拒绝写入）' if not args.dry_run else ''
        print(f'  重复章号拦截{suffix}：' + short_ranges(parsed['duplicates']))
    if parsed['garble_count']:
        print(f'  乱码残字提醒：检测到 {parsed["garble_count"]} 处 U+FFFD，请结合上下文定点补全')
    if not args.dry_run and not has_blocking:
        print(f'  已安全写入：{out_dir.relative_to(book).as_posix()}（原始生肉文件只读零修改）')
    return int(has_blocking or bool(parsed['missing']))


def _ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconf = getattr(stream, 'reconfigure', None)
        enc = (getattr(stream, 'encoding', None) or '').lower()
        if callable(reconf) and 'utf' not in enc:
            try:
                reconf(encoding='utf-8', errors='replace')
            except Exception:
                pass


def chapter_index(value: str) -> int:
    m = re.fullmatch(r'C?(\d{1,5})', value.strip(), re.I)
    if not m:
        raise argparse.ArgumentTypeError('请输入非负章号（如 0 或 C010）')
    return int(m[1])


def positive_int(value: str) -> int:
    if not re.fullmatch(r'\d{1,9}', value.strip()) or int(value.strip()) <= 0:
        raise argparse.ArgumentTypeError('请输入大于0的纯数字整数')
    return int(value.strip())


def main(argv=None):
    _ensure_utf8_stdio()
    epilog_text = (
        '退出码约定：\n'
        '  0  成功（qa 仍可能输出基础格式与指标提示）\n'
        '  1  缺章、空稿、施工乱码残留、溢出旧章号或切分缺号预警或重号拦截\n'
        '  2  参数或路径非法、文件错误或目标已存在\n\n'
        '契约：绝不修改已有正文与原始生肉；stats / qa / trace / audit-refs / split 支持 --json。'
    )
    p = argparse.ArgumentParser(
        description=f'番茄工作台 · 极简只读辅助工具（v{VERSION}）',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=epilog_text,
    )
    p.add_argument('-C', default='.', metavar='作品目录')
    sub = p.add_subparsers(dest='command', required=True)

    for name, func, help_text in [
        ('stats', stats, '章数、双口径字数、存量统计与客观结构呼吸画像'),
        ('qa', qa, '机械硬伤、第四面墙、排版复核与可选去章题直连接缝预览'),
        ('export', export, '合并规范 TXT 成稿'),
    ]:
        s = sub.add_parser(name, help=help_text)
        s.set_defaults(func=func)
        s.add_argument('chapters', nargs='?', help='C001 或 C001-C010；默认全范围')
        s.add_argument('--dir', '--chapters-dir', dest='dir', default=None, help='书内稿件目录（默认读取 book.yaml 或 正文）')
        s.add_argument('--no-config', action='store_true', help='忽略 book.yaml 默认配置')
        if name == 'qa':
            s.add_argument('--brief', action='store_true', help='仅显示存在待复核提示的章节')
            s.add_argument('--seams', action='store_true', help='抽取相邻章节去章题直连首尾2段并提示疑似倒带或报时起手')
            s.add_argument('--rhythm', choices=VALID_RHYTHMS, default=None, help='节奏档位（影响对话占比提示）')
            s.add_argument('--json', action='store_true', help='输出结构化 JSON')
        if name == 'stats':
            s.add_argument('--published', type=chapter_index, help='已发布至章号（0 表示尚未发布）')
            s.add_argument('--daily', type=positive_int, help='日更字数（正整数）')
            s.add_argument('--per-chapter', action='store_true', help='逐章列出汉字数与番茄口径字数')
            s.add_argument('--profile', action='store_true', help='输出章长分位、句段脉冲、对白引导与提示框呼吸画像')
            s.add_argument('--compare', default=None, metavar='基准章区', help='与指定基准章区（如 C020-C050）并排比对结构呼吸画像')
            s.add_argument('--compare-dir', default=None, metavar='基准目录', help='基准章区所在目录（跨草稿目录比对时使用）')
            s.add_argument('--json', action='store_true', help='输出结构化 JSON')
        if name == 'export':
            s.add_argument('--out', default='导出/成稿.txt')
            s.add_argument('--preview', action='store_true', help='仅把合并成稿打印到标准输出，不写文件（有缺章或残留时退出码 1）')
            s.add_argument('--overwrite', action='store_true', help='显式允许覆盖 导出/ 目录下的同名旧导出文件（其他位置已存在的文件一律拒绝）')
            s.add_argument('--allow-outside', action='store_true', help='允许导出至作品目录之外的独立交付路径')
            s.add_argument('--number-format', choices=['chinese', 'arabic'], default='chinese')
            s.add_argument('--rhythm', choices=VALID_RHYTHMS, default=None)

    s_trace = sub.add_parser('trace', help='跨文件或指定章区关键词检索，或按章序抽取面板行并提示数值回退')
    s_trace.set_defaults(func=trace)
    s_trace.add_argument('word', nargs='?', default=None, help='检索关键词（使用 --panels 时可省略或直接传章号范围）')
    s_trace.add_argument('chapters', nargs='?', default=None, help='可选章号范围（如 C050-C100）')
    s_trace.add_argument('--keyword', action='append', default=[])
    s_trace.add_argument('--panels', action='store_true', help='按章序抽取全部【…】面板/提示框行并提示疑似数值倒退')
    s_trace.add_argument('--dir', '--chapters-dir', dest='dir', action='append')
    s_trace.add_argument('--chapters-only', action='store_true', help='仅检索正文目录（与 --dir 同用时检索所给目录，且不扫书根文件）')
    s_trace.add_argument('--no-config', action='store_true', help='忽略 book.yaml 默认配置')
    s_trace.add_argument('--json', action='store_true', help='输出结构化 JSON')

    s_audit = sub.add_parser('audit-refs', help='扫描大于最大章号的异常溢出旧章号，可选按章序汇总卷内引用')
    s_audit.set_defaults(func=audit_refs)
    s_audit.add_argument('--dir', '--chapters-dir', dest='dir', default=None, help='正文目录')
    s_audit.add_argument('--max-chapter', type=positive_int, default=None, help='手动指定最大章号')
    s_audit.add_argument('--mode', choices=['serialized', 'complete'], default=None, help='连载期跳过大纲与伏笔未来计划；完本模式全库扫描')
    s_audit.add_argument('--summary', action='store_true', help='按章序汇总卷内（1..最大章）各档案引用，辅助单点交叉核章')
    s_audit.add_argument('--no-config', action='store_true', help='忽略 book.yaml 默认配置')
    s_audit.add_argument('--json', action='store_true', help='输出结构化 JSON')

    s_split = sub.add_parser('split', help='只读切分单文件生肉 TXT 至书内章节目录（原件零修改）')
    s_split.set_defaults(func=split_raw_txt)
    s_split.add_argument('source', help='原始生肉 TXT 路径（只读不动，可位于作品目录外）')
    s_split.add_argument('--out', default=None, help='书内目标章节目录（默认读取 book.yaml 的 chapters_dir，否则 正文）')
    s_split.add_argument('--dry-run', action='store_true', help='仅预演编码、章数、卷标与缺重号，不写文件')
    s_split.add_argument('--overwrite', action='store_true', help='显式允许覆盖目标目录同名章文件（同章号异名文件始终拒绝）')
    s_split.add_argument('--no-config', action='store_true', help='忽略 book.yaml 默认配置')
    s_split.add_argument('--json', action='store_true', help='输出结构化 JSON')

    args = p.parse_args(argv)
    try:
        book = Path(args.C).expanduser().resolve()
        if not book.is_dir() or book.is_relative_to(ROOT):
            raise WorkbenchError('请选择 Skill 目录之外的实际作品目录')
        return args.func(book, args)
    except (WorkbenchError, OSError) as exc:
        print(f'错误：{exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
