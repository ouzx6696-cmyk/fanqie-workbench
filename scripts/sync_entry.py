"""Maintainer tool. Validate or regenerate only the routing table in SKILL.md."""
import argparse
from pathlib import Path

from _wb.fs import atomic_write_text
from _wb.routes import DOCS, entry_table


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check', action='store_true')
    mode.add_argument('--write', action='store_true')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    path = root / 'SKILL.md'
    current = path.read_text(encoding='utf8')
    start, end = '<!-- routes -->', '<!-- /routes -->'
    if current.count(start) != 1 or current.count(end) != 1 or current.index(start) >= current.index(end):
        parser.error('入口缺少唯一的任务表边界')
    for doc in set(DOCS.values()):
        if not (root / doc).is_file():
            parser.error(f'资源缺失：{doc}')
    prefix = current.partition(start)[0]
    suffix = current.partition(end)[2]
    expected = f'{prefix}{start}\n{entry_table()}\n{end}{suffix}'
    if current == expected:
        print('入口任务表与运行时资源一致')
    elif args.write:
        atomic_write_text(path, expected)
        print('已同步入口任务表')
    else:
        parser.error('任务表有变更，运行 scripts/sync_entry.py --write 后检查差异')


if __name__ == '__main__':
    main()
