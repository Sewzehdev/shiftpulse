"""Standardize text in spreadsheets and combine many files into one.

``clean_text`` always trims and collapses repeated spaces. Removing accents,
removing symbols and converting to upper case are opt-in. Cells without any
letter (numbers, dates, times) are only trimmed, so ``1.234,50`` and
``2026-03-02`` survive ``strip_symbols``.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from .tables import (
    ShiftPulseError,
    is_excel,
    normalize_name,
    read_table,
    require_openpyxl,
    write_table,
)

SOURCE_COLUMN = "source_file"


@dataclass(frozen=True)
class CleanOptions:
    strip_accents: bool = False
    strip_symbols: bool = False
    upper: bool = False


def clean_text(value: str, options: CleanOptions = CleanOptions()) -> str:
    """Standardize one text value.

    >>> everything = CleanOptions(strip_accents=True, strip_symbols=True, upper=True)
    >>> clean_text("  São   Paulo - SP ", everything)
    'SAO PAULO SP'
    >>> clean_text("1.234,50", CleanOptions(strip_symbols=True))
    '1.234,50'
    """
    text = str(value)
    if any(ch.isalpha() for ch in text):
        if options.strip_accents:
            text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
        if options.strip_symbols:
            text = re.sub(r"[^\w\s]", "", text)
        if options.upper:
            text = text.upper()
    return re.sub(r"\s+", " ", text).strip()


def _selected(header: list[str], columns: list[str] | None) -> set[int]:
    if not columns:
        return set(range(len(header)))
    wanted = {normalize_name(c) for c in columns}
    chosen = {i for i, name in enumerate(header) if normalize_name(name) in wanted}
    unknown = wanted - {normalize_name(header[i]) for i in chosen}
    if unknown:
        raise ShiftPulseError(
            f"Columns not found: {', '.join(sorted(unknown))}. Columns: {', '.join(header)}."
        )
    return chosen


def clean_rows(
    rows: list[list[str]], options: CleanOptions = CleanOptions(), columns: list[str] | None = None
) -> list[list[str]]:
    """Clean the header and the chosen columns (all columns when ``columns`` is empty)."""
    if not rows:
        return []
    chosen = _selected(rows[0], columns)
    header = [clean_text(name, options) for name in rows[0]]
    body = [
        [clean_text(cell, options) if i in chosen else cell for i, cell in enumerate(row)]
        for row in rows[1:]
    ]
    return [header, *body]


def output_path(path: Path, out_dir: Path | None, suffix: str = "_clean") -> Path:
    folder = out_dir if out_dir is not None else path.parent / "cleaned"
    extension = ".xlsx" if is_excel(path) else ".csv"
    return folder / f"{path.stem}{suffix}{extension}"


def clean_file(
    path: str | Path,
    options: CleanOptions = CleanOptions(),
    columns: list[str] | None = None,
    out_dir: str | Path | None = None,
) -> Path:
    """Write a cleaned copy of ``path`` and return where it was saved.

    Excel workbooks keep their sheets and formatting: only text cells change.
    """
    path = Path(path)
    target = output_path(path, Path(out_dir) if out_dir else None)
    target.parent.mkdir(parents=True, exist_ok=True)
    if not is_excel(path):
        write_table(clean_rows(read_table(path), options, columns), target)
        return target
    openpyxl = require_openpyxl()
    workbook = openpyxl.load_workbook(path)
    for sheet in workbook.worksheets:
        header = [str(c.value) if c.value is not None else "" for c in sheet[1]]
        chosen = _selected(header, columns)
        for row in sheet.iter_rows():
            for cell in row:
                is_header = cell.row == 1
                if cell.data_type == "s" and (is_header or cell.column - 1 in chosen):
                    cell.value = clean_text(cell.value, options)
    workbook.save(target)
    return target


def combine_files(paths: list[str | Path], source_column: str = SOURCE_COLUMN) -> list[list[str]]:
    """Stack many tables into one, adding a column with the file each row came from.

    Columns are matched by name; a column missing from a file stays empty there.
    """
    header: list[str] = []
    tables: list[tuple[str, list[str], list[list[str]]]] = []
    for raw in paths:
        path = Path(raw)
        rows = read_table(path)
        if not rows:
            continue
        for name in rows[0]:
            if name not in header:
                header.append(name)
        tables.append((path.name, rows[0], rows[1:]))
    if not tables:
        raise ShiftPulseError("No rows to combine.")
    combined = [[*header, source_column]]
    for name, file_header, body in tables:
        positions = {column: i for i, column in reversed(list(enumerate(file_header)))}
        for row in body:
            values = [
                row[positions[c]] if c in positions and positions[c] < len(row) else ""
                for c in header
            ]
            combined.append([*values, name])
    return combined
