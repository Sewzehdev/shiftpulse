"""ShiftPulse: turn operations exports into a shift scorecard.

The pipeline is clean -> combine/merge -> hourly scorecard -> message for the team chat.
Each step is also usable on its own from Python::

    from shiftpulse import load_hourly, summarize, find_alerts, summary_message
"""

from .clean import CleanOptions, clean_file, clean_rows, clean_text, combine_files
from .merge import load_exports, merge_exports
from .scorecard import (
    DEFAULT_SHIFTS,
    Shift,
    Thresholds,
    find_alerts,
    hourly_from_rows,
    load_hourly,
    parse_shifts,
    summarize,
    summary_message,
)
from .tables import ShiftPulseError, read_table, write_table

__version__ = "0.1.0"

__all__ = [
    "DEFAULT_SHIFTS",
    "CleanOptions",
    "Shift",
    "ShiftPulseError",
    "Thresholds",
    "clean_file",
    "clean_rows",
    "clean_text",
    "combine_files",
    "find_alerts",
    "hourly_from_rows",
    "load_exports",
    "load_hourly",
    "merge_exports",
    "parse_shifts",
    "read_table",
    "summarize",
    "summary_message",
    "write_table",
]
