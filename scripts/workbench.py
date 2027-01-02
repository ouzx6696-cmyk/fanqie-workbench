#!/usr/bin/env python3
"""Minimal offline CLI for 番茄工作台 V1.0 Pro (7 commands, Python 3.10+ stdlib only)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True

from _wb import (
    SCHEMA_VERSION, VERSION, WorkbenchError,
    cmd_blueprint, cmd_capacity, cmd_check, cmd_export, cmd_init, cmd_pack, cmd_split,
)
from _wb.common import assert_book_outside_skill, normalize_digits


def _ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconf = getattr(stream, 'reconfigure', None)
        if callable(reconf) and 'utf' not in (getattr(stream, 'encoding', None) or '').lower():
            try:
                reconf(encoding='utf-8', errors='replace')
            except Exception:
                pass


def _chapter_num(val: str) -> int:
    m = re.fullmatch(r'C?(\d{1,5})', normalize_digits(val.strip()), re.I)
    if not m or int(m.group(1)) < 1:
        raise argparse.ArgumentTypeError('请输入正整数章号（如 C004 或 4）')
    return int(m.group(1))


def _chapter_spec(val: str) -> str:
    s = normalize_digits(val.strip())
    if re.fullmatch(r'C?\d{1,5}(?:\s*[-–~～]\s*C?\d{1,5})?', s, re.I):
        return s
    raise argparse.ArgumentTypeError('请输入章号或幕/半幕区间（如 C001-C008 或 C004）')


def _target(val: str) -> int:
    s = normalize_digits(val.strip())
    if not re.fullmatch(r'[1-9][0-9]{0,11}', s):
        raise argparse.ArgumentTypeError('目标汉字数须为正整数')
    return int(s)


class _JsonParser(argparse.ArgumentParser):
    def __init__(self, *args, want_json: bool = False, **kwargs) -> None:
        self._want_json = want_json
        super().__init__(*args, **kwargs)

    def error(self, message: str) -> None:
        if self._want_json:
            print(json.dumps({'ok': False, 'error': {'code': 'invalid_args', 'message': message}}, ensure_ascii=False))
            self.exit(2)
        super().error(message)


def build_parser(want_json: bool = False) -> argparse.ArgumentParser:
    p = _JsonParser(
        prog='workbench.py',
        description=f'番茄工作台 V1.0 Pro（v{VERSION}）离线工具箱：init / capacity / blueprint / pack / check / split / export',
        want_json=want_json,
    )
    p.add_argument('-C', '--book', default=None, help='作品目录路径（必须在技能目录之外，支持放在子命令前后）')

    sub_common = argparse.ArgumentParser(add_help=False)
    sub_common.add_argument('-C', '--book', default=argparse.SUPPRESS, help='作品目录路径（必须在技能目录之外）')

    sub = p.add_subparsers(dest='command', required=True)

    s_init = sub.add_parser('init', parents=[sub_common], want_json=want_json, help='初始化作品骨架（非覆写）')
    s_init.add_argument('--title', help='可选：初始化时直接写入 book.yaml 的书名')
    s_init.add_argument('--genre', help='可选：初始化时直接写入 book.yaml 的题材方向')
    s_init.add_argument('--dry-run', action='store_true', help='仅预演，不写盘')
    s_init.add_argument('--json', action='store_true')

    s_cap = sub.add_parser('capacity', parents=[sub_common], want_json=want_json, help='按独立主戏复算紧凑与展开两种篇幅')
    s_cap.add_argument('--target', type=_target, help='计划汉字数')
    s_cap.add_argument('--json', action='store_true')

    s_bp = sub.add_parser('blueprint', parents=[sub_common], want_json=want_json, help='只读核对卷幕章覆盖、前置引用与线索路径')
    s_bp.add_argument('end', type=_chapter_num, help='计划终章（如 C180；滚动排纲可先填已排幕末章如 C008）')
    s_bp.add_argument('--start', type=_chapter_num, default=1, help='起始章（默认 C001；早于起始章的既有卷幕章自动略过）')
    s_bp.add_argument('--partial', action='store_true', help='滚动前缀模式：忽略起止区间之后的卷幕章，并按截止章截断未完线索路径')
    query = s_bp.add_mutually_exclusive_group()
    query.add_argument('--trace', type=_chapter_num, help='从本章反查明确标注的前置章')
    query.add_argument('--impact', type=_chapter_num, help='列出明确依赖本章的后续章')
    s_bp.add_argument('--threads', action='store_true', help='核对 草稿/构盘/线索.md 的章号、前置路径与结项')
    s_bp.add_argument('--json', action='store_true')

    s_pack = sub.add_parser('pack', parents=[sub_common], want_json=want_json, help='编译幕/半幕（或单章）5 层防泄底上下文包')
    s_pack.add_argument('chapter', nargs='?', type=_chapter_spec, help='目标章区或章号（推荐幕/半幕区间如 C001-C008；单章精修/试读用 C004）')
    s_pack.add_argument('--act', type=_chapter_num, help='可选：按幕号自动解析本幕区间（如 --act 1，与章区参数二选一）')
    s_pack.add_argument('--mode', choices=('write', 'review'), default='write', help='write 主笔写作 / review 审改诊断')
    s_pack.add_argument('--window', type=int, default=None, help='L2 全文滑窗章数（幕/半幕模式默认 2 章接缝；单章模式默认 3 章）')
    s_pack.add_argument('--max-chars', type=int, help='字符预算，较早章节可降为首尾锚点，保留最近一章全文后仍可能超出')
    s_pack.add_argument('--no-prose', action='store_true', help='L2 仅输出前文文件路径清单')
    s_pack.add_argument('--out', help='写出到 草稿/ 下的指定路径')
    s_pack.add_argument('--json', action='store_true')

    s_chk = sub.add_parser('check', parents=[sub_common], want_json=want_json, help='机械检查、双轨 20 码卫生、接缝与跨卷章题查重')
    s_chk.add_argument('range', nargs='?', help='章号范围（如 C001-C008 或 C004，省略为全部）')
    s_chk.add_argument('--dir', help='检查指定目录（如 草稿/候选）')
    s_chk.add_argument('--hygiene', action='store_true', help='启用双轨 20 码卫生与风味检测')
    s_chk.add_argument('--strict', action='store_true', help='轨 1 硬红线命中时返回退出码 1')
    s_chk.add_argument('--strict-flavor', action='store_true', help='硬破味词命中时返回退出码 1')
    s_chk.add_argument('--seams', action='store_true', help='输出相邻章节首尾接缝')
    s_chk.add_argument('--titles', action='store_true', help='启用章题撞名与高度撞词检查')
    s_chk.add_argument('--title-ref', action='append', default=[], help='只读外部卷/合集章题参照路径（可多次指定）')
    s_chk.add_argument('--brief', action='store_true', help='紧凑输出，省略逐章节奏明细')
    s_chk.add_argument('--json', action='store_true')

    s_sp = sub.add_parser('split', parents=[sub_common], want_json=want_json, help='按章切分旧稿 TXT（原件只读，规范章题与换行）')
    s_sp.add_argument('source', help='生肉 TXT 文件路径')
    s_sp.add_argument('--out-dir', default='正文', help='输出子目录（默认 正文）')
    s_sp.add_argument('--on-duplicate', choices=('refuse', 'suffix', 'sequential'), default='refuse')
    s_sp.add_argument('--preface', choices=('file', 'skip'), default='file', help='卷首楔子/序言处理方式（默认 file 写 楔子.md）')
    s_sp.add_argument('--allow-gaps', action='store_true')
    s_sp.add_argument('--allow-empty', action='store_true')
    s_sp.add_argument('--overwrite', action='store_true')
    s_sp.add_argument('--dry-run', action='store_true')
    s_sp.add_argument('--json', action='store_true')

    s_ex = sub.add_parser('export', parents=[sub_common], want_json=want_json, help='导出纯净 TXT 并读回核验')
    s_ex.add_argument('range', nargs='?', help='章号范围（省略为全部）')
    s_ex.add_argument('--out', default='导出/成稿.txt', help='导出目标路径')
    s_ex.add_argument('--overwrite', action='store_true', help='允许覆盖 导出/ 下已有文件')
    s_ex.add_argument('--dry-run', action='store_true')
    s_ex.add_argument('--json', action='store_true')

    return p


def main(argv: list[str] | None = None) -> int:
    _ensure_utf8_stdio()
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    want_json = '--json' in raw_argv
    parser = build_parser(want_json=want_json)
    args = parser.parse_args(raw_argv)
    if not getattr(args, 'book', None):
        parser.error('必须通过 -C/--book 指定作品目录路径')
    try:
        book = assert_book_outside_skill(Path(args.book))
        dispatch = {
            'init': cmd_init,
            'capacity': cmd_capacity,
            'blueprint': cmd_blueprint,
            'pack': cmd_pack,
            'check': cmd_check,
            'split': cmd_split,
            'export': cmd_export,
        }
        return dispatch[args.command](book, args)
    except WorkbenchError as exc:
        if want_json:
            print(json.dumps({
                'ok': False, 'version': VERSION, 'schema_version': SCHEMA_VERSION,
                'error': {'code': exc.code, 'message': str(exc)},
            }, ensure_ascii=False))
        else:
            print(f'错误 [{exc.code}]：{exc}', file=sys.stderr)
        return exc.exit_code


if __name__ == '__main__':
    raise SystemExit(main())
