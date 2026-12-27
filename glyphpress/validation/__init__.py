"""Validation of document specifications and edit instructions."""

from .blocks import BLOCK_ALIASES, BLOCKS
from .schema import check, check_value, compact, json_schema, parse_params

__all__ = ["BLOCKS", "BLOCK_ALIASES", "check", "check_value", "compact", "json_schema", "parse_params"]
