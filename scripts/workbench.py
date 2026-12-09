#!/usr/bin/env python3
"""Optional, read-only-on-prose deterministic CLI toolkit for fanqie-workbench v4.1 (Python 3.10+, stdlib only)."""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from _wb import (
    AI_COLLAPSED_NAMES,
    FIRST_ORDER_CLICHES,
    FOURTH_WALL_RE,
    RESIDUE,
    ROOT,
    SECOND_ORDER_CLICHES,
    SYMMETRIC_CLICHE_RE,
    VERSION,
    WorkbenchError,
    check_chapter,
    inspect_hygiene,
    parse_raw_txt_chapters,
)
from _wb.context import cmd_pack, cmd_ref
from _wb.inspect import cmd_check, cmd_stats
from _wb.io_ops import cmd_export, cmd_init, cmd_split

__all__ = [
    'AI_COLLAPSED_NAMES',
    'FIRST_ORDER_CLICHES',
    'FOURTH_WALL_RE',
    'RESIDUE',
    'ROOT',
    'SECOND_ORDER_CLICHES',
    'SYMMETRIC_CLICHE_RE',
    'VERSION',
    'WorkbenchError',
    'check_chapter',
    'inspect_hygiene',
    'main',
    'parse_raw_txt_chapters',
]


def _ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconf = getattr(stream, 'reconfigure', None)
        if callable(reconf) and 'utf' not in (getattr(stream, 'encoding', None) or '').lower():
            try:
                reconf(encoding='utf-8', errors='replace')
            except Exception:
                pass


def _chapter_index(value: str) -> int:
    m = re.fullmatch(r'C?(\d{1,5})', value.strip(), re.I)
    if not m:
        raise argparse.ArgumentTypeError('请输入非负章号（如 0 或 C010）')
    return int(m[1])


def _positive_int(value: str) -> int:
    s = value.strip()
    if not re.fullmatch(r'\d{1,9}', s) or int(s) <= 0:
        raise argparse.ArgumentTypeError('请输入大于 0 的纯数字整数')
    return int(s)


def build_parser() -> argparse.ArgumentParser:
    epilog = (
        '退出码约定：\n'
        '  0  成功（check 仍可能输出排版或卫生复核提示）\n'
        '  1  缺章、空稿、施工乱码残留、合库重号冲突、切分缺号预警（照常切出）或重号拦截（零写入）\n'
        '  2  参数或路径非法、文件错误或覆写防护拦截\n\n'
        '契约：对已有正文与原始生肉只读（无隐藏缓存副作用）；全命令支持结构化 JSON 输出。'
    )
    p = argparse.ArgumentParser(
        description=f'番茄工作台 · 精炼确定性辅助工具箱（v{VERSION}）',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=epilog,
    )
    p.add_argument('-C', default='.', metavar='作品目录')
    sub = p.add_subparsers(dest='command', required=True)

    s_init = sub.add_parser('init', help='渐进初始化作品骨架（严格非覆写，保留已有文件）')
    s_init.set_defaults(func=cmd_init, _create_book=True)
    s_init.add_argument('--stage', choices=['seed', 'serial'], default='seed', help='seed（立项三件套）或 serial（完整连载态）')
    s_init.add_argument('--dry-run', action='store_true', help='仅预演将新建的目录与文件，不写入')
    s_init.add_argument('--json', action='store_true', help='输出结构化 JSON')

    s_pack = sub.add_parser('pack', help='按本场召唤清单一次装配写前四件套（KV-Cache 单调前缀 + 悬空引用 Lint）')
    s_pack.set_defaults(func=cmd_pack)
    s_pack.add_argument('chapter', type=_chapter_index, help='目标章号（如 C037）')
    s_pack.add_argument('--act-start', type=_chapter_index, default=None, help='本幕起始章号（默认从大纲精确解析）')
    s_pack.add_argument('--outline', default=None, help='指定大纲相对路径（默认自动扫描 大纲/*.md）')
    s_pack.add_argument('--dir', '--chapters-dir', dest='dir', default=None, help='书内稿件目录')
    s_pack.add_argument('--max-act-han', type=_positive_int, default=40000, help='极长幕降级阈值（默认 40000 汉字）')
    s_pack.add_argument('--no-prose', action='store_true', help='仅输出 L0/L3/L4/L5 结构切片包与正文路径清单（永不截断 stdout）')
    s_pack.add_argument('--out', default=None, help='将完整装包无损写入 草稿/ 下暂存文件，再由 read_file 读取（防终端截断）')
    s_pack.add_argument('--format', choices=['prompt', 'json'], default='prompt', help='输出格式')
    s_pack.add_argument('--json', action='store_true', help='输出结构化 JSON（等同 --format json）')
    s_pack.add_argument('--no-config', action='store_true', help='忽略 book.yaml 默认配置')

    s_ref = sub.add_parser('ref', help='零噪声切片查询 Skill 微型体感库、题材库、技法库与拆书样稿索引')
    s_ref.set_defaults(func=cmd_ref, _no_book=True)
    s_ref.add_argument('kind', choices=['anchor', 'genre', 'tech', 'example'], help='anchor（冷启动微型体感片）/ genre（题材）/ tech（技法症状）/ example（拆书样稿参考）')
    s_ref.add_argument('query', nargs='?', default='', help='题材、症状、技法或赛道关键词')
    s_ref.add_argument('--list', action='store_true', help='列出全部可选项')
    s_ref.add_argument('--json', action='store_true', help='输出结构化 JSON')

    for name, func, help_text in [
        ('stats', cmd_stats, '章数、缺章检测、双口径计字与存稿天数推演'),
        ('check', cmd_check, '机械硬伤快检、--seams 接缝、--hygiene 零容忍卫生与 --merge-dirs 合库预检'),
        ('export', cmd_export, '流式无损合并纯净 TXT 成稿'),
    ]:
        s = sub.add_parser(name, help=help_text)
        s.set_defaults(func=func)
        s.add_argument('chapters', nargs='?', help='C001 或 C001-C010；默认全范围')
        s.add_argument('--dir', '--chapters-dir', dest='dir', default=None, help='书内稿件目录（默认读 book.yaml 或 正文）')
        s.add_argument('--no-config', action='store_true', help='忽略 book.yaml 默认配置')
        if name == 'stats':
            s.add_argument('--published', type=_chapter_index, help='已发布至章号（0 表示尚未发布）')
            s.add_argument('--daily', type=_positive_int, help='日更字数（正整数）')
            s.add_argument('--per-chapter', action='store_true', help='逐章列出汉字数与番茄口径字数')
            s.add_argument('--json', action='store_true', help='输出结构化 JSON')
        elif name == 'check':
            s.add_argument('--brief', action='store_true', help='仅显示存在提示的章节')
            s.add_argument('--seams', action='store_true', help='抽取相邻章节去章题直连首尾 2 段')
            s.add_argument('--hygiene', action='store_true', help='附加零容忍套话/对称句/坍缩名/第四面墙与段落呼吸统计')
            s.add_argument('--ignore-names', default=None, help='逗号分隔的允许姓名白名单（与 book.yaml ignore_names 合并）')
            s.add_argument('--merge-dirs', nargs='+', default=None, help='多幕并行合库前跨目录联合预检')
            s.add_argument('--json', action='store_true', help='输出结构化 JSON')
        elif name == 'export':
            s.add_argument('--out', default='导出/成稿.txt')
            s.add_argument('--preview', action='store_true', help='仅打印到标准输出，不写文件')
            s.add_argument('--overwrite', action='store_true', help='仅允许覆盖 导出/ 目录下的同名旧导出文件')
            s.add_argument('--allow-outside', action='store_true', help='允许导出至作品目录之外的独立路径')
            s.add_argument('--number-format', choices=['chinese', 'arabic'], default='chinese')
            s.add_argument('--json', action='store_true', help='输出结构化 JSON（不可与 --preview 同用）')

    s_split = sub.add_parser('split', help='无损切分单文件生肉 TXT 至书内章节目录（原件零修改）')
    s_split.set_defaults(func=cmd_split)
    s_split.add_argument('source', help='原始生肉 TXT 路径（只读不动，可位于作品目录外）')
    s_split.add_argument('--out', default=None, help='书内目标章节目录（默认读 book.yaml 或 正文）')
    s_split.add_argument('--dry-run', action='store_true', help='仅预演编码、章数、卷标与缺重号，不写文件')
    s_split.add_argument('--overwrite', action='store_true', help='仅允许覆盖 草稿/ 下的同名暂存目录')
    s_split.add_argument('--no-config', action='store_true', help='忽略 book.yaml 默认配置')
    s_split.add_argument('--json', action='store_true', help='输出结构化 JSON')

    return p


def main(argv=None) -> int:
    _ensure_utf8_stdio()
    args = build_parser().parse_args(argv)
    try:
        if getattr(args, '_no_book', False):
            return args.func(args)
        book = Path(args.C).expanduser().resolve()
        if book.is_relative_to(ROOT):
            raise WorkbenchError('请选择 Skill 目录之外的实际作品目录')
        if getattr(args, '_create_book', False):
            if book.exists() and not book.is_dir():
                raise WorkbenchError(f'目标路径不是目录：{args.C}')
            if not book.exists() and not getattr(args, 'dry_run', False):
                book.mkdir(parents=True, exist_ok=True)
        elif not book.is_dir():
            raise WorkbenchError('请选择 Skill 目录之外的实际作品目录')
        return args.func(book, args)
    except (WorkbenchError, OSError) as exc:
        print(f'错误：{exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
