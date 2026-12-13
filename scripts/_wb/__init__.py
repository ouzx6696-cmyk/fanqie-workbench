"""Modular deterministic toolkit internals for fanqie-workbench (stdlib only, strict DAG)."""
from .adopt import cmd_adopt
from .audit import check_chapter, inspect_chapter, inspect_hygiene
from .common import RESIDUE, ROOT, SCHEMA_VERSION, VERSION, WorkbenchError, load_book_config, parse_cn_int
from .metrics import (
    cmd_check,
    cmd_stats,
    compute_drift_trend,
    compute_library_health,
    compute_voice_baseline,
    format_library_health,
    format_voice_baseline,
)
from .pack import cmd_pack
from .project import cmd_export, cmd_init
from .rules import (
    AI_COLLAPSED_NAMES,
    AI_TONE_PATTERNS,
    ALL_DIAGNOSTIC_CODES,
    AUTHOR_NOTE_RE,
    BOOK_CONFIG_KEYS,
    FIRST_ORDER_CLICHES,
    FIRST_ORDER_PATTERNS,
    FOURTH_WALL_RE,
    HYGIENE_CODES,
    SECOND_ORDER_CLICHES,
    SYMMETRIC_CLICHE_RE,
    VITALITY_CODES,
)
from .split import cmd_split, parse_raw_txt_chapters

__all__ = [
    'AI_COLLAPSED_NAMES',
    'AI_TONE_PATTERNS',
    'ALL_DIAGNOSTIC_CODES',
    'AUTHOR_NOTE_RE',
    'BOOK_CONFIG_KEYS',
    'FIRST_ORDER_CLICHES',
    'FIRST_ORDER_PATTERNS',
    'FOURTH_WALL_RE',
    'HYGIENE_CODES',
    'RESIDUE',
    'ROOT',
    'SCHEMA_VERSION',
    'SECOND_ORDER_CLICHES',
    'SYMMETRIC_CLICHE_RE',
    'VERSION',
    'VITALITY_CODES',
    'WorkbenchError',
    'check_chapter',
    'cmd_adopt',
    'cmd_check',
    'cmd_export',
    'cmd_init',
    'cmd_pack',
    'cmd_split',
    'cmd_stats',
    'compute_drift_trend',
    'compute_library_health',
    'compute_voice_baseline',
    'format_library_health',
    'format_voice_baseline',
    'inspect_chapter',
    'inspect_hygiene',
    'load_book_config',
    'parse_cn_int',
    'parse_raw_txt_chapters',
]
