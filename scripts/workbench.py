#!/usr/bin/env python3
"""Optional deterministic CLI toolkit for fanqie-workbench (Python 3.10+, stdlib only)."""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
import functools
import json
import re
from pathlib import Path

from _wb import (
    AI_COLLAPSED_NAMES,
    FIRST_ORDER_CLICHES,
    FOURTH_WALL_RE,
    RESIDUE,
    ROOT,
    SCHEMA_VERSION,
    SECOND_ORDER_CLICHES,
    SYMMETRIC_CLICHE_RE,
    VERSION,
    WorkbenchEngine,
    WorkbenchError,
    check_chapter,
    inspect_book_status,
    inspect_hygiene,
    parse_raw_txt_chapters,
)
from _wb.adopt import cmd_adopt
from _wb.common import normalize_digits
from _wb.engine import cmd_status
from _wb.metrics import cmd_check, cmd_stats
from _wb.pack import cmd_pack
from _wb.project import cmd_export, cmd_init
from _wb.routes import INTENTS
from _wb.split import cmd_split

__all__ = [
    'AI_COLLAPSED_NAMES',
    'FIRST_ORDER_CLICHES',
    'FOURTH_WALL_RE',
    'RESIDUE',
    'ROOT',
    'SCHEMA_VERSION',
    'SECOND_ORDER_CLICHES',
    'SYMMETRIC_CLICHE_RE',
    'VERSION',
    'WorkbenchEngine',
    'WorkbenchError',
    'check_chapter',
    'inspect_book_status',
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
    m = re.fullmatch(r'C?([0-9]{1,5})', normalize_digits(value.strip()), re.I)
    if not m:
        raise argparse.ArgumentTypeError('请输入非负章号（如 0 或 C010）')
    return int(m[1])


def _positive_int(value: str) -> int:
    s = normalize_digits(value.strip())
    if not re.fullmatch(r'[0-9]{1,9}', s) or int(s) <= 0:
        raise argparse.ArgumentTypeError('请输入大于 0 的纯数字整数')
    return int(s)


def _non_negative_int(value: str) -> int:
    s = normalize_digits(value.strip())
    if not re.fullmatch(r'[0-9]{1,9}', s):
        raise argparse.ArgumentTypeError('请输入非负纯数字整数')
    return int(s)


class _JsonAwareParser(argparse.ArgumentParser):
    """ArgumentParser emitting structured JSON errors when --json is present."""

    def __init__(self, *args, want_json: bool = False, **kwargs) -> None:
        self._want_json = want_json
        super().__init__(*args, **kwargs)

    def error(self, message: str) -> None:
        if self._want_json:
            print(json.dumps({
                'ok': False,
                'schema_version': SCHEMA_VERSION,
                'error': {'code': 'invalid_args', 'message': message},
                'exit': 2,
            }, ensure_ascii=False, indent=2))
            self.exit(2)
        super().error(message)


def build_parser(want_json: bool = False) -> argparse.ArgumentParser:
    epilog = (
        '退出码约定：\n'
        '  0  成功（check 仍可能输出排版或生命力复核提示）\n'
        '  1  数据类问题：缺章、空稿、单目录或合库重号冲突、施工乱码残留、--strict 或 adopt 轨 1 硬红线命中、切分缺号/空章/重号拦截\n'
        '  2  参数或路径非法、编码/文件错误、已发章锁或覆写防护拦截\n\n'
        '契约：status/check/stats/pack 对已有正文与生肉只读（无隐藏缓存）；init/adopt/split/export 显式安全写盘；全命令支持 --json。'
    )
    p = _JsonAwareParser(
        want_json=want_json,
        description=f'番茄工作台 · 精炼确定性辅助工具箱（v{VERSION}）',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=epilog,
    )
    p.add_argument('-C', default='.', metavar='作品目录')
    sub = p.add_subparsers(
        dest='command',
        required=True,
        parser_class=functools.partial(_JsonAwareParser, want_json=want_json),
    )

    s_status = sub.add_parser('status', help='按任务查看作品阶段、前置缺口、必读材料和停止点')
    s_status.set_defaults(func=cmd_status, _allow_uninitialized=True)
    s_status.add_argument('--target', type=_chapter_index, default=None, help='可选指定评估目标章号（如 C004）')
    s_status.add_argument('--dir', '--chapters-dir', dest='dir', default=None, help='书内稿件目录（默认读 book.yaml 或 正文）')
    s_status.add_argument('--no-config', action='store_true', help='忽略 book.yaml 默认配置')
    s_status.add_argument('--json', action='store_true', help='输出结构化 JSON')

    s_init = sub.add_parser('init', help='渐进初始化作品骨架（严格非覆写，保留已有文件）')
    s_init.set_defaults(func=cmd_init, _create_book=True)
    s_init.add_argument('--stage', choices=['seed', 'serial'], default='seed', help='seed（立项骨架）或 serial（完整连载态）')
    s_init.add_argument('--dry-run', action='store_true', help='仅预演将新建的目录与文件，不写入')
    s_init.add_argument('--json', action='store_true', help='输出结构化 JSON')

    s_pack = sub.add_parser('pack', help='编译写前上下文（严格单调 5 层 L0–L4 前缀 + 声线基准卡/L0 体检 + 逾期伏笔与悬空引用 Lint）')
    s_pack.set_defaults(func=cmd_pack)
    for parser in (s_status, s_pack):
        parser.add_argument('--cross-act', action='store_true', help='本次请求已明确授权跨幕，仍须完成前幕结算')
        parser.add_argument('--intent', choices=INTENTS, default='write',
                            help='续写准备 write、试读 draft、获准采用 adopt、诊断 review、排纲 plan、管理 library、结算 settle。只影响建议，不写正文')
    s_pack.add_argument('chapter', type=_chapter_index, help='目标章号（如 C037）')
    s_pack.add_argument('--act-start', type=_chapter_index, default=None, help='本幕起始章号（默认从大纲精确解析）')
    s_pack.add_argument('--outline', default=None, help='指定大纲相对路径（默认自动扫描 大纲/*.md）')
    s_pack.add_argument('--dir', '--chapters-dir', dest='dir', default=None, help='书内稿件目录')
    s_pack.add_argument('--max-act-han', type=_positive_int, default=40000, help='单幕正文汉字预算上限（超限从幕首逐章渐进降级，默认 40000）')
    s_pack.add_argument('--prose-window', type=_non_negative_int, default=3, help='L2 默认保留近 N 章完整正文（更早本幕章自动压缩为首尾锚点；默认 3，0 表示不限章数）')
    s_pack.add_argument('--include-act-contract', action='store_true', help='显式保留幕初→幕末状态变更合同（默认仅在幕末 2 章放行，防早期写手剧透）')
    s_pack.add_argument('--budget-tokens', type=_positive_int, default=None, help='可选总 token 预算上限（按字符估算，超限从幕首逐章渐进降级）')
    s_pack.add_argument('--no-prose', action='store_true', help='仅输出结构切片包与正文路径清单（永不截断 stdout）')
    s_pack.add_argument('--delta', action='store_true', help='确认同一写手已读上包且上下文仍在，折叠未变材料。新会话、换人、审改后请省略此项。回写及跨幕自动全量')
    s_pack.add_argument('--against', default=None, help='配合 --delta：显式指定对照的上一版 pack 相对路径（默认自动查 草稿/pack_Cprev.md）')
    s_pack.add_argument('--out', default=None, help='将完整装包无损写入 草稿/ 下暂存文件，再由 read_file 读取（防终端截断）')
    s_pack.add_argument('--json', action='store_true', help='输出结构化 JSON')
    s_pack.add_argument('--no-config', action='store_true', help='忽略 book.yaml 默认配置')

    for name, func, help_text in [
        ('stats', cmd_stats, '章数、缺章与空章检测、双口径计字、单章字数带、存稿天数推演与近章声线基准（满 4 章激活）'),
        ('check', cmd_check, '机械硬伤快检、--seams 接缝、--hygiene 双轨审计与 --merge-dirs 合库预检'),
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
            s.add_argument('--summary-only', action='store_true', help='仅输出汇总与漂移趋势，不展开逐章明细（适合百万字全检）')
            s.add_argument('--codes', default=None, help='逗号分隔的诊断码过滤（如 first_order_cliche,ai_tone_density）')
            s.add_argument('--limit', type=_positive_int, default=None, help='最多展开前 N 个章节明细')
            s.add_argument('--seams', action='store_true', help='抽取相邻章节去章题直连首尾 2 段（附连章起收同质提示）')
            s.add_argument('--hygiene', action='store_true', help='双轨审计：轨 1 卫生硬红线 + 轨 2 生命力与窗口漂移雷达（输出标准诊断码）')
            s.add_argument('--strict', action='store_true', help='必须配合 --hygiene：命中轨 1 硬红线时返回退出码 1（轨 2 生命力提示仍不阻断）')
            s.add_argument('--strict-flavor', action='store_true', help='必须配合 --hygiene：命中本书风味契约破味词（flavor_clash）时一并阻断返回退出码 1')
            s.add_argument('--strict-single', action='store_true', help='必须配合 --hygiene：逐行列出单处一阶套话、纯 AI 腔与章中 *** 分隔符（不改变默认拦截门槛）')
            s.add_argument('--ignore-names', default=None, help='逗号分隔的允许姓名白名单（与 book.yaml ignore_names 合并）')
            s.add_argument('--merge-dirs', nargs='+', default=None, help='多幕并行合库前跨目录联合预检')
            s.add_argument('--titles', action='store_true', help='专项审核卷内与跨卷章题重名及高度撞词（单卷范围会自动比对全书同库其余章）')
            s.add_argument('--title-ref', nargs='+', default=None, metavar='目录或TXT', help='额外指定前卷分章目录或合集 TXT（只读），用于分卷分目录写作时的跨卷章题查重')
            s.add_argument('--json', action='store_true', help='输出结构化 JSON')
        elif name == 'export':
            s.add_argument('--out', default='导出/成稿.txt')
            s.add_argument('--preview', action='store_true', help='仅打印成稿到标准输出，不写文件（不可与 --json 同用）')
            s.add_argument('--dry-run', action='store_true', help='仅预演导出校验，不写文件（支持与 --json 同用）')
            s.add_argument('--include-extras', action='store_true', help='一并导出 楔子.md / 番外*.md / 附录*.md')
            s.add_argument('--overwrite', action='store_true', help='仅允许覆盖作品目录 导出/ 下的同名旧导出文件')
            s.add_argument('--allow-outside', action='store_true', help='允许导出至作品目录之外的独立路径')
            s.add_argument('--number-format', choices=['chinese', 'arabic'], default='chinese')
            s.add_argument('--ignore-suffix', action='store_true', help='忽略同目录后缀副章（如 C002b.md），仍仅导出标准章号正文')
            s.add_argument('--json', action='store_true', help='输出结构化 JSON（不可与 --preview 同用）')

    s_adopt = sub.add_parser('adopt', help='验证候选稿（首行章号、published_chapter 锁、轨 1 卫生红线）并按 SHA-256 原子写入正式章目录')
    s_adopt.set_defaults(func=cmd_adopt)
    s_adopt.add_argument('chapter', type=_chapter_index, help='目标章号（如 C037）')
    s_adopt.add_argument('--from', dest='source', required=True, help='书内候选稿相对路径（如 草稿/候选/C037.md）')
    s_adopt.add_argument('--dir', '--chapters-dir', dest='dir', default=None, help='书内目标正文目录（默认读 book.yaml 或 正文）')
    s_adopt.add_argument('--strict-single', action='store_true', help='回执一并检出单处终审提示（不改变轨 1 阻断门槛）')
    s_adopt.add_argument('--strict-flavor', action='store_true', help='命中本书风味契约破味词（flavor_clash）时一并阻断采用')
    s_adopt.add_argument('--backup-existing', action='store_true', help='若目标章已存在，先备份至 正文/旧版/ 再替换（默认拒绝覆写）')
    s_adopt.add_argument('--receipt', default=None, help='可选将验证与采用 SHA-256 回执写入 草稿/ 下 JSON 文件')
    s_adopt.add_argument('--dry-run', action='store_true', help='仅预演候选验证与 SHA-256 计算，不写入正式章与回执')
    s_adopt.add_argument('--ignore-names', default=None, help='逗号分隔的允许姓名白名单（与 book.yaml ignore_names 合并）')
    s_adopt.add_argument('--no-config', action='store_true', help='忽略 book.yaml 默认配置')
    s_adopt.add_argument('--json', action='store_true', help='输出结构化 JSON')

    s_split = sub.add_parser('split', help='无损切分单文件生肉 TXT 至书内章节目录（原件零修改）')
    s_split.set_defaults(func=cmd_split)
    s_split.add_argument('source', help='原始生肉 TXT 路径（只读不动，可位于作品目录外）')
    s_split.add_argument('--out', default=None, help='书内目标章节目录（默认读 book.yaml 或 正文）')
    s_split.add_argument('--dry-run', action='store_true', help='仅预演编码、章数、卷标与缺重号，不写文件')
    s_split.add_argument('--on-duplicate', choices=['refuse', 'sequential', 'suffix'], default='refuse', help='重号处理策略：refuse 拦截（默认）| sequential 顺序重编 | suffix 后缀保留')
    s_split.add_argument('--preface', choices=['file', 'merge-into-first', 'drop'], default='file', help='file 独立保存序言、第0章与各卷卷首语（默认）| merge-into-first 仅将序言和第0章并入首章，不保存各卷卷首语 | drop 全部丢弃')
    s_split.add_argument('--allow-empty', action='store_true', help='允许写出正文为空的章节')
    s_split.add_argument('--allow-gaps', action='store_true', help='允许在存在缺章时仍写入（明确接管残本）')
    s_split.add_argument('--keep-dup-headings', action='store_true', help='保留连续空重复章题（默认自动折叠仅多打一行标题的假重号）')
    s_split.add_argument('--strip-notes', action='store_true', help='可选剥离章末纯分隔线与作者求票/加更话（默认关闭，严格保真）')
    s_split.add_argument('--overwrite', action='store_true', help='仅允许覆盖 草稿/ 下的同名暂存目录')
    s_split.add_argument('--no-config', action='store_true', help='忽略 book.yaml 默认配置')
    s_split.add_argument('--json', action='store_true', help='输出结构化 JSON')

    return p


def main(argv=None) -> int:
    _ensure_utf8_stdio()
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    want_json_hint = '--json' in raw_argv
    args = build_parser(want_json=want_json_hint).parse_args(raw_argv)
    want_json = bool(getattr(args, 'json', False)) or want_json_hint
    try:
        if getattr(args, 'strict', False) and not getattr(args, 'hygiene', False):
            raise WorkbenchError('--strict 必须配合 --hygiene 使用', code='invalid_args', exit_code=2)
        if args.command == 'check' and getattr(args, 'strict_flavor', False) and not getattr(args, 'hygiene', False):
            raise WorkbenchError('--strict-flavor 必须配合 --hygiene 使用', code='invalid_args', exit_code=2)
        if args.command == 'check' and getattr(args, 'strict_single', False) and not getattr(args, 'hygiene', False):
            raise WorkbenchError('--strict-single 必须配合 --hygiene 使用', code='invalid_args', exit_code=2)
        if args.command == 'pack' and getattr(args, 'against', None) and not getattr(args, 'delta', False):
            raise WorkbenchError('--against 必须配合 --delta 使用', code='invalid_args', exit_code=2)
        book = Path(args.C).expanduser().resolve()
        if book.is_relative_to(ROOT):
            raise WorkbenchError('请选择 Skill 目录之外的实际作品目录', code='path_in_skill', exit_code=2)
        if getattr(args, '_create_book', False):
            if book.exists() and not book.is_dir():
                raise WorkbenchError(f'目标路径不是目录：{args.C}', code='path_conflict', exit_code=2)
            if not book.exists() and not getattr(args, 'dry_run', False):
                book.mkdir(parents=True, exist_ok=True)
        elif getattr(args, '_allow_uninitialized', False):
            if book.exists() and not book.is_dir():
                raise WorkbenchError(f'目标路径不是目录：{args.C}', code='path_conflict', exit_code=2)
        elif not book.is_dir():
            if not book.exists():
                raise WorkbenchError(f'作品目录不存在：{args.C}（请先运行 init 建档）', code='book_not_found', exit_code=2)
            raise WorkbenchError(f'目标路径不是目录：{args.C}', code='path_conflict', exit_code=2)
        return args.func(book, args)
    except WorkbenchError as exc:
        if want_json:
            print(json.dumps({
                'ok': False,
                'schema_version': SCHEMA_VERSION,
                'error': {'code': exc.code, 'message': str(exc)},
                'exit': exc.exit_code,
            }, ensure_ascii=False, indent=2))
        else:
            print(f'错误：{exc}', file=sys.stderr)
        return exc.exit_code
    except OSError as exc:
        if want_json:
            print(json.dumps({
                'ok': False,
                'schema_version': SCHEMA_VERSION,
                'error': {'code': 'os_error', 'message': str(exc)},
                'exit': 2,
            }, ensure_ascii=False, indent=2))
        else:
            print(f'错误：{exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
