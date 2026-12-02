"""Reading and writing tables the way operations exports actually look.

Exports from warehouse and carrier systems arrive with a byte-order mark, with
``;`` instead of ``,`` (Excel in pt-BR and most of Europe), sometimes in
Latin-1, and with column names that change from one system to the next. This
module hides those differences from the rest of the package.

CSV support uses only the standard library. Excel files (``.xlsx``/``.xlsm``)
need the optional ``openpyxl`` dependency: ``pip install "shiftpulse[excel]"``.
"""

from __future__ import annotations

import csv
import io
import re
import unicodedata
from datetime import date, datetime, time
from pathlib import Path

DELIMITERS = (";", "\t", ",")
EXCEL_SUFFIXES = (".xlsx", ".xlsm")


class ShiftPulseError(Exception):
    """An error caused by the input data, with a message meant for the user."""


def normalize_name(name: str) -> str:
    """Normalize a column name: no accents, lowercase, only letters and digits.

    >>> normalize_name("  Área / Setor ")
    'areasetor'
    """
    text = unicodedata.normalize("NFD", str(name))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]", "", text.lower())


def decode(data: bytes) -> str:
    """Decode bytes as UTF-8 (with or without BOM), falling back to Latin-1."""
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("latin-1")


def read_text(path: str | Path) -> str:
    return decode(Path(path).read_bytes())


def sniff_delimiter(header_line: str) -> str:
    """Pick the delimiter that splits the header into the most columns.

    >>> sniff_delimiter("data;hora;area")
    ';'
    """
    return max(DELIMITERS, key=lambda sep: len(header_line.split(sep)))


def parse_rows(text: str) -> list[list[str]]:
    """Parse delimited text into rows of stripped strings, skipping blank lines."""
    text = text.lstrip("﻿")
    first_line = next((line for line in text.splitlines() if line.strip()), "")
    if not first_line:
        return []
    reader = csv.reader(io.StringIO(text), delimiter=sniff_delimiter(first_line))
    return [[cell.strip() for cell in row] for row in reader if any(cell.strip() for cell in row)]


def find_columns(header: list[str], aliases: dict[str, tuple[str, ...]]) -> dict[str, int]:
    """Map each field to the index of the first header cell that matches one of its aliases."""
    found: dict[str, int] = {}
    for index, name in enumerate(header):
        key = normalize_name(name)
        for field, names in aliases.items():
            if field not in found and key in names:
                found[field] = index
    return found


THOUSANDS_ONLY = re.compile(r"[-+]?[1-9]\d{0,2}([.,])\d{3}(?:\1\d{3})*")


def parse_number(value: object) -> float:
    """Parse numbers in Brazilian/European or English style.

    When both ``.`` and ``,`` appear, the last one is the decimal separator.
    A single kind of separator followed by groups of exactly three digits
    (``1.359``, ``12,000``) is read as a thousands separator, which is what
    operations exports mean by it. Otherwise ``,`` is a decimal comma.
    Returns ``nan`` when the value is empty or not a number.

    >>> parse_number("1.234,5"), parse_number("1,234.5")
    (1234.5, 1234.5)
    >>> parse_number("1.359"), parse_number("12,000"), parse_number("12,5"), parse_number("0.950")
    (1359.0, 12000.0, 12.5, 0.95)
    """
    if value is None:
        return float("nan")
    text = re.sub(r"\s", "", str(value))
    if not text:
        return float("nan")
    if "," in text and "." in text:
        decimal = "," if text.rfind(",") > text.rfind(".") else "."
        thousands = "." if decimal == "," else ","
        text = text.replace(thousands, "").replace(decimal, ".")
    elif THOUSANDS_ONLY.fullmatch(text):
        text = re.sub(r"[.,]", "", text)
    elif "," in text:
        text = text.replace(",", ".")
    try:
        return float(text)
    except ValueError:
        return float("nan")


def cell_to_text(value: object) -> str:
    """Turn a spreadsheet cell value into the text a CSV export would have."""
    if value is None:
        return ""
    if isinstance(value, datetime):
        if value.time() == time(0, 0):
            return value.date().isoformat()
        return value.isoformat(sep=" ", timespec="minutes")
    if isinstance(value, (date, time)):
        return value.isoformat()
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def require_openpyxl():
    try:
        import openpyxl
    except ImportError as exc:  # pragma: no cover - depends on the environment
        raise ShiftPulseError(
            'Excel files need the optional openpyxl package: pip install "shiftpulse[excel]"'
        ) from exc
    return openpyxl


def is_excel(path: str | Path) -> bool:
    return Path(path).suffix.lower() in EXCEL_SUFFIXES


def read_table(path: str | Path) -> list[list[str]]:
    """Read a CSV/TSV file, or the first sheet of an Excel file, as rows of text."""
    path = Path(path)
    if not path.exists():
        raise ShiftPulseError(f"File not found: {path}")
    if is_excel(path):
        openpyxl = require_openpyxl()
        workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
        try:
            sheet = workbook.worksheets[0]
            rows = [
                [cell_to_text(value) for value in row] for row in sheet.iter_rows(values_only=True)
            ]
        finally:
            workbook.close()
        return [row for row in rows if any(row)]
    return parse_rows(read_text(path))


def write_table(rows: list[list[str]], path: str | Path) -> None:
    """Write rows to ``.xlsx`` (needs openpyxl) or to CSV for any other extension.

    CSV is written as comma-separated UTF-8 with BOM, which Excel opens correctly.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if is_excel(path):
        openpyxl = require_openpyxl()
        workbook = openpyxl.Workbook()
        sheet = workbook.active
        for row in rows:
            sheet.append(row)
        workbook.save(path)
        return
    with open(path, "w", encoding="utf-8-sig", newline="") as handle:
        csv.writer(handle).writerows(rows)
