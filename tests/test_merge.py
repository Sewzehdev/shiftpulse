import zipfile

import pytest

from shiftpulse.merge import Export, load_exports, merge_exports, timestamp_from_name
from shiftpulse.tables import ShiftPulseError


def test_newest_export_wins_regardless_of_input_order():
    old = Export("a.csv", "2026-03-01_18-00-00", "tracking_number,status\nT1,created\nT2,created\n")
    new = Export(
        "b.csv", "2026-03-02_18-00-00", "tracking_number,status\nT1,delivered\nT3,created\n"
    )
    result = merge_exports([new, old])
    assert result.header == ["tracking_number", "status"]
    assert result.rows == [["T1", "delivered"], ["T2", "created"], ["T3", "created"]]
    assert result.rows_read == 4
    assert [(f.name, f.new, f.updated) for f in result.files] == [("a.csv", 2, 0), ("b.csv", 1, 1)]


def test_columns_are_aligned_by_name():
    first = Export("a.csv", "1", "Tracking Number,status,city\nT1,created,X\n")
    second = Export("b.csv", "2", "status;Tracking Number\ndelivered;T1\n")
    result = merge_exports([first, second])
    assert result.rows == [["T1", "delivered", ""]]


def test_tracking_number_is_preferred_over_order_id():
    export = Export("a.csv", "1", "order_id,tracking_number\nO1,T1\nO1,T2\n")
    assert merge_exports([export]).key == "tracking_number"


def test_explicit_key():
    export = Export("a.csv", "1", "sku,qty\nA,1\nA,2\n")
    result = merge_exports([export], key="SKU")
    assert result.rows == [["A", "2"]]


def test_files_without_key_are_reported():
    good = Export("good.csv", "1", "tracking,status\nT1,ok\n")
    bad = Export("bad.csv", "2", "foo,bar\n1,2\n")
    empty = Export("empty.csv", "3", "")
    result = merge_exports([good, bad, empty])
    assert {f.name: f.error for f in result.files} == {
        "good.csv": None,
        "bad.csv": "no key column",
        "empty.csv": "empty file",
    }
    with pytest.raises(ShiftPulseError, match="No file has a key column"):
        merge_exports([bad])


def test_timestamp_from_name():
    assert timestamp_from_name("export_2026-03-02_18-05-09.csv") == "2026-03-02_18-05-09"
    assert timestamp_from_name("orders 2026-03-02 18:05:09.csv") == "2026-03-02_18-05-09"
    assert timestamp_from_name("orders.csv") is None


def test_load_exports_reads_zip_and_csv(tmp_path, examples):
    archive = tmp_path / "exports.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        for path in sorted((examples / "tracking").glob("*.csv"))[:2]:
            zf.write(path, path.name)
    last = sorted((examples / "tracking").glob("*.csv"))[-1]
    exports = load_exports([archive, last])
    assert len(exports) == 3
    assert exports[0].name == "exports.zip/export_2026-03-01_18-00-00.csv"
    result = merge_exports(exports)
    assert result.unique == 12
    assert result.rows_read == 24
