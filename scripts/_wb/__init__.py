"""Modular deterministic toolkit internals for fanqie-workbench (stdlib only)."""
from .common import RESIDUE, ROOT, VERSION, WorkbenchError
from .inspect import check_chapter, inspect_hygiene
from .io_ops import parse_raw_txt_chapters
from .rules import (
    AI_COLLAPSED_NAMES,
    ALL_DIAGNOSTIC_CODES,
    BOOK_CONFIG_KEYS,
    FIRST_ORDER_CLICHES,
    FOURTH_WALL_RE,
    HYGIENE_CODES,
    SECOND_ORDER_CLICHES,
    SYMMETRIC_CLICHE_RE,
    VITALITY_CODES,
)

__all__ = [
    'AI_COLLAPSED_NAMES',
    'ALL_DIAGNOSTIC_CODES',
    'BOOK_CONFIG_KEYS',
    'FIRST_ORDER_CLICHES',
    'FOURTH_WALL_RE',
    'HYGIENE_CODES',
    'RESIDUE',
    'ROOT',
    'SECOND_ORDER_CLICHES',
    'SYMMETRIC_CLICHE_RE',
    'VERSION',
    'VITALITY_CODES',
    'WorkbenchError',
    'check_chapter',
    'inspect_hygiene',
    'parse_raw_txt_chapters',
]
