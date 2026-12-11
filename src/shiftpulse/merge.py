"""Merge repeated exports into one file, keeping the latest row for each key.

Carrier and order systems usually export a snapshot: the same tracking code
shows up again in the next export with a newer status. ``merge_exports`` reads
the exports from oldest to newest and keeps, for every key (tracking number,
order id...), the row from the most recent export.

The age of an export comes from a timestamp in its file name
(``export_2026-03-02_18-00-00.csv``); without one, the file's modification time
is used.
"""

from __future__ import annotations

import re
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from .tables import ShiftPulseError, decode, normalize_name, parse_rows

KEY_ALIASES = (
    "trackingnumber",
    "trackingcode",
    "trackingid",
    "tracking",
    "codigoderastreio",
    "codigorastreio",
    "rastreio",
    "orderid",
    "ordernumber",
    "pedido",
    "order",
)
TIMESTAMP = re.compile(r"(\d{4}-\d{2}-\d{2})[_ T](\d{2})[-:h]?(\d{2})[-:m]?(\d{2})")


@dataclass
class Export:
    name: str
    timestamp: str
    text: str


@dataclass
class FileReport:
    name: str
    timestamp: str
    rows: int = 0
    new: int = 0
    updated: int = 0
    error: str | None = None


@dataclass
class MergeResult:
    header: list[str]
    rows: list[list[str]]
    rows_read: int
    files: list[FileReport] = field(default_factory=list)
    key: str | None = None

    @property
    def unique(self) -> int:
        return len(self.rows)


def timestamp_from_name(name: str) -> str | None:
    """Find a ``YYYY-MM-DD_HH-MM-SS`` timestamp in a file name.

    >>> timestamp_from_name("export_2026-03-02_18-05-00.csv")
    '2026-03-02_18-05-00'
    """
    match = TIMESTAMP.search(name)
    if not match:
        return None
    day, hour, minute, second = match.groups()
    return f"{day}_{hour}-{minute}-{second}"


def _format_time(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%d_%H-%M-%S")


def load_exports(paths: list[str | Path]) -> list[Export]:
    """Read CSV exports and ZIP files that contain CSV exports."""
    exports: list[Export] = []
    for raw in paths:
        path = Path(raw)
        if not path.exists():
            raise ShiftPulseError(f"File not found: {path}")
        modified = _format_time(datetime.fromtimestamp(path.stat().st_mtime))
        if path.suffix.lower() == ".zip":
            with zipfile.ZipFile(path) as archive:
                for info in archive.infolist():
                    if info.is_dir() or not info.filename.lower().endswith((".csv", ".txt")):
                        continue
                    stamp = (
                        timestamp_from_name(Path(info.filename).name)
                        or timestamp_from_name(path.name)
                        or _format_time(datetime(*info.date_time))
                    )
                    text = decode(archive.read(info))
                    exports.append(Export(f"{path.name}/{info.filename}", stamp, text))
        else:
            stamp = timestamp_from_name(path.name) or modified
            exports.append(Export(path.name, stamp, decode(path.read_bytes())))
    return exports


def find_key(header: list[str], key: str | None = None) -> int | None:
    """Index of the key column: ``key`` if given, else the first known alias."""
    names = [normalize_name(cell) for cell in header]
    wanted = (normalize_name(key),) if key else KEY_ALIASES
    for alias in wanted:
        if alias in names:
            return names.index(alias)
    return None


def merge_exports(exports: list[Export], key: str | None = None) -> MergeResult:
    """Merge exports oldest first; the newest row wins for each key.

    The output columns are the union of the columns of every export that has a
    key column, in order of first appearance. Exports are aligned by column
    name, and a row gets an empty value for a column its export doesn't have.
    """
    ordered = sorted(exports, key=lambda e: (e.timestamp, e.name))
    header: list[str] = []
    latest: dict[str, list[str]] = {}
    reports: list[FileReport] = []
    rows_read = 0
    key_name: str | None = None
    for export in ordered:
        report = FileReport(export.name, export.timestamp)
        reports.append(report)
        rows = parse_rows(export.text)
        if not rows:
            report.error = "empty file"
            continue
        file_header = rows[0]
        key_index = find_key(file_header, key)
        if key_index is None:
            report.error = "no key column"
            continue
        if not header:
            header = list(file_header)
            key_name = file_header[key_index]
        else:
            header.extend(name for name in dict.fromkeys(file_header) if name not in header)
        positions = {name: i for i, name in reversed(list(enumerate(file_header)))}
        mapping = [positions.get(name) for name in header]
        for row in rows[1:]:
            code = row[key_index].strip() if key_index < len(row) else ""
            if not code:
                continue
            report.rows += 1
            rows_read += 1
            if code in latest:
                report.updated += 1
            else:
                report.new += 1
            latest[code] = [row[i] if i is not None and i < len(row) else "" for i in mapping]
    if not header:
        looked_for = key or ", ".join(KEY_ALIASES)
        raise ShiftPulseError(f"No file has a key column (looked for: {looked_for}).")
    # Columns added by later exports make the header longer than the rows kept from earlier ones.
    rows = [row + [""] * (len(header) - len(row)) for row in latest.values()]
    return MergeResult(header, rows, rows_read, reports, key_name)
