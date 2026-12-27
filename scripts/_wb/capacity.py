"""Read-only chapter & word-count budget calculator from 草稿/构盘/容量.md."""
from __future__ import annotations

import json
from pathlib import Path
import re

from .common import (
    SCHEMA_VERSION, VERSION, WorkbenchError, assert_no_symlink, in_book, is_placeholder,
    load_book_config, parse_chapter_words, read_text,
)

SOURCE = '草稿/构盘/容量.md'
HEADER = ['卷', '幕', '方案', '主戏', '删去损失']


def lengths(book: Path) -> tuple[int, int]:
    assert_no_symlink(book, 'book.yaml')
    parsed = parse_chapter_words(load_book_config(book).get('chapter_words'))
    if parsed:
        return parsed[0], parsed[1]
    raise WorkbenchError('请在 book.yaml 填写正整数或递增区间 chapter_words', code='invalid_length', exit_code=2)


def estimate(book: Path, target: int | None) -> dict:
    assert_no_symlink(book, SOURCE)
    path = in_book(book, SOURCE)
    if not path.is_file():
        raise WorkbenchError(f'未找到 {SOURCE}', code='missing_budget', exit_code=2)
    low, high = lengths(book)
    volumes: dict[str, list[int]] = {}
    acts: dict[tuple[str, str], int] = {}
    titles: dict[str, int] = {}
    current: tuple[str, str] | None = None
    state = 'header'
    clean_source = re.sub(r'<!--.*?-->', lambda m: '\n' * m.group(0).count('\n'), read_text(path), flags=re.S)
    for pos, line in enumerate(clean_source.splitlines(), 1):
        raw = line.strip()
        if not raw or raw.startswith('#'):
            continue
        row = [s.strip() for s in raw[1:-1].split('|')]
        problem = f'{SOURCE} 第{pos}行'
        if not raw.startswith('|') or not raw.endswith('|') or len(row) != 5 or not all(row):
            raise WorkbenchError(f'{problem} 需要五个非空表格单元', code='invalid_row', exit_code=2)
        if state == 'header':
            if row != HEADER:
                raise WorkbenchError(f'{problem} 表头应为 卷、幕、方案、主戏、删去损失', code='bad_header', exit_code=2)
            state = 'separator'
            continue
        if state == 'separator':
            if not all(re.fullmatch(r':?-{3,}:?', col) for col in row):
                raise WorkbenchError(f'{problem} 缺少表头分隔线', code='bad_header', exit_code=2)
            state = 'data'
            continue
        vol, act, kind, title, loss = row
        if kind not in ('必演', '展开') or is_placeholder(title) or is_placeholder(loss):
            raise WorkbenchError(f'{problem} 需要必演或展开，并写清主戏与损失', code='invalid_row', exit_code=2)
        if title in titles:
            raise WorkbenchError(f'{problem} 主戏与第{titles[title]}行重名：{title}', code='duplicate_scene', exit_code=2)
        titles[title] = pos
        key = (vol, act)
        if current != key:
            if key in acts or (vol in volumes and current is not None and current[0] != vol):
                raise WorkbenchError(f'{problem} 同卷同幕须连续排列', code='order', exit_code=2)
            current = key
        totals = volumes.setdefault(vol, [0, 0])
        required = int(kind == '必演')
        acts[key] = acts.get(key, 0) + required
        totals[0] += required
        totals[1] += 1
    if not acts or not all(acts.values()):
        raise WorkbenchError('请列出章位，每幕至少一场必演', code='empty_act', exit_code=2)

    def scenario(count: int) -> dict[str, int]:
        return {'chapters': count, 'han_min': count * low, 'han_max': count * high}

    compact, expanded = scenario(sum(acts.values())), scenario(len(titles))
    result: dict = {
        'ok': True,
        'version': VERSION,
        'schema_version': SCHEMA_VERSION,
        'compact': compact,
        'expanded': expanded,
        'acts': len(acts),
        'volumes': [
            {'name': v, 'compact': scenario(a), 'expanded': scenario(b)}
            for v, (a, b) in volumes.items()
        ],
        'scope': '仅按列出的独立章位和计划章长复算，展开版包含必演章位',
    }
    if target is not None:
        result['target'] = target
        result['gap_han'] = max(0, target - expanded['han_max'])
        result['excess_han'] = max(0, compact['han_min'] - target)
        result['minimum_extra_chapters'] = (result['gap_han'] + high - 1) // high
    return result


def cmd_capacity(book: Path, args) -> int:
    data = estimate(book, args.target)
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0
    for item in data['volumes']:
        print(f"{item['name']}：{item['compact']['chapters']} 至 {item['expanded']['chapters']} 章")
    for key, name in (('compact', '紧凑版'), ('expanded', '展开版')):
        print(f"{name}：{data[key]['chapters']} 章，{data[key]['han_min']}–{data[key]['han_max']} 汉字")
    if args.target:
        print(
            '目标 {target}，展开上限仍缺 {gap_han} 字，至少还差 {minimum_extra_chapters} 章，紧凑下限超出 {excess_han} 字'.format(
                **data
            )
        )
    print(data['scope'])
    return 0
