import pytest

from shiftpulse.clean import CleanOptions, clean_file, clean_rows, clean_text, combine_files
from shiftpulse.tables import ShiftPulseError, read_table, write_table

ALL = CleanOptions(strip_accents=True, strip_symbols=True, upper=True)


@pytest.mark.parametrize(
    ("value", "options", "expected"),
    [
        ("  a   b ", CleanOptions(), "a b"),
        ("São Paulo", CleanOptions(strip_accents=True), "Sao Paulo"),
        ("Esponja dupla-face!", CleanOptions(strip_symbols=True), "Esponja duplaface"),
        ("café", CleanOptions(upper=True), "CAFÉ"),
        ("Açúcar (1kg)", ALL, "ACUCAR 1KG"),
        ("1.234,50", ALL, "1.234,50"),
        ("2026-03-02", ALL, "2026-03-02"),
    ],
)
def test_clean_text(value, options, expected):
    assert clean_text(value, options) == expected


def test_clean_rows_only_touches_chosen_columns():
    rows = [["Name", "City"], [" josé ", " são paulo "]]
    cleaned = clean_rows(rows, ALL, columns=["city"])
    assert cleaned == [["NAME", "CITY"], [" josé ", "SAO PAULO"]]


def test_unknown_column():
    with pytest.raises(ShiftPulseError, match="Columns not found: nope"):
        clean_rows([["a"], ["b"]], ALL, columns=["nope"])


def test_clean_csv_file(tmp_path, examples):
    target = clean_file(examples / "messy_products.csv", ALL, out_dir=tmp_path)
    assert target == tmp_path / "messy_products_clean.csv"
    rows = read_table(target)
    assert rows[0] == ["SKU", "PRODUCT NAME", "CATEGORY", "CITY", "QTY"]
    assert rows[1] == ["A001", "CAFE TORRADO 500G", "MERCEARIA", "SAO PAULO", "1.200"]


def test_clean_excel_keeps_numbers(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    source = tmp_path / "in.xlsx"
    workbook = openpyxl.Workbook()
    workbook.active.append(["Cidade", "Qtd"])
    workbook.active.append([" são  paulo ", 12])
    workbook.save(source)
    target = clean_file(source, ALL)
    assert target == tmp_path / "cleaned" / "in_clean.xlsx"
    sheet = openpyxl.load_workbook(target).active
    assert [c.value for c in sheet[2]] == ["SAO PAULO", 12]


def test_combine_files_unions_columns(tmp_path):
    write_table([["a", "b"], ["1", "2"]], tmp_path / "one.csv")
    write_table([["b", "c"], ["3", "4"]], tmp_path / "two.csv")
    rows = combine_files([tmp_path / "one.csv", tmp_path / "two.csv"])
    assert rows == [
        ["a", "b", "c", "source_file"],
        ["1", "2", "", "one.csv"],
        ["", "3", "4", "two.csv"],
    ]
