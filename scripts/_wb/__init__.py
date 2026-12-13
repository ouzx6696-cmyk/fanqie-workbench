"""Modular deterministic toolkit internals for fanqie-workbench (stdlib only)."""
from .common import RESIDUE, ROOT, SCHEMA_VERSION, VERSION, WorkbenchError
from .inspect import (
    check_chapter,
    compute_library_health,
    compute_voice_baseline,
    format_library_health,
    format_voice_baseline,
    inspect_hygiene,
)
from .io_ops import parse_raw_txt_chapters
from .rules import (
    AI_COLLAPSED_NAMES,
    AI_TONE_PATTERNS,
    ALL_DIAGNOSTIC_CODES,
    BOOK_CONFIG_KEYS,
    FIRST_ORDER_CLICHES,
    FIRST_ORDER_PATTERNS,
    FOURTH_WALL_RE,
    HYGIENE_CODES,
    SECOND_ORDER_CLICHES,
    SYMMETRIC_CLICHE_RE,
    VITALITY_CODES,
)

__all__ = [
    'AI_COLLAPSED_NAMES',
    'AI_TONE_PATTERNS',
    'ALL_DIAGNOSTIC_CODES',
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
    'compute_library_health',
    'compute_voice_baseline',
    'format_library_health',
    'format_voice_baseline',
    'inspect_hygiene',
    'parse_raw_txt_chapters',
]
