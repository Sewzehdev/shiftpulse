import math

import pytest

from shiftpulse.tables import (
    ShiftPulseError,
    decode,
    find_columns,
    parse_number,
    parse_rows,
    read_table,
    write_table,
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("1234", 1234),
        ("1.234", 1234),
        ("1.234.567", 1234567),
        ("1,234", 1234),
        ("1.234,5", 1234.5),
        ("1,234.5", 1234.5),
        ("12,5", 12.5),
        ("12.5", 12.5),
        ("0.950", 0.95),
        (" 1 200 ", 1200),
        ("-3,5", -3.5),
    ],
)
def test_parse_number(text, expected):
    assert parse_number(text) == pytest.approx(expected)


@pytest.mark.parametrize("text", ["", "   ", "abc", None, "12a"])
def test_parse_number_invalid(text):
    assert math.isnan(parse_number(text))


@pytest.mark.parametrize("sep", [",", ";", "\t"])
def test_parse_rows_sniffs_delimiter(sep):
    text = sep.join(["a", "b", "c"]) + "\n" + sep.join(["1", "2", "3"]) + "\n\n"
    assert parse_rows(text) == [["a", "b", "c"], ["1", "2", "3"]]


def test_parse_rows_handles_bom_and_quotes():
    text = '﻿name;note\n"Silva; Ana";"said ""hi"""\n'
    assert parse_rows(text) == [["name", "note"], ["Silva; Ana", 'said "hi"']]


def test_decode_falls_back_to_latin1():
    assert decode("Área".encode("latin-1")) == "Área"
    assert decode("﻿Área".encode()) == "Área"


def test_find_columns_ignores_accents_case_and_symbols():
    header = ["Data", "Faixa Horária", "SETOR", "Realizado (un)"]
    aliases = {"date": ("data",), "hour": ("faixahoraria",), "area": ("setor",), "volume": ("x",)}
    assert find_columns(header, aliases) == {"date": 0, "hour": 1, "area": 2}


def test_csv_round_trip(tmp_path):
    rows = [["a", "b"], ["São Paulo", "1,5"]]
    path = tmp_path / "out.csv"
    write_table(rows, path)
    assert path.read_bytes().startswith(b"\xef\xbb\xbf")
    assert read_table(path) == rows


def test_excel_round_trip(tmp_path):
    pytest.importorskip("openpyxl")
    rows = [["a", "b"], ["x", "1"]]
    path = tmp_path / "out.xlsx"
    write_table(rows, path)
    assert read_table(path) == rows


def test_missing_file(tmp_path):
    with pytest.raises(ShiftPulseError, match="not found"):
        read_table(tmp_path / "nope.csv")
