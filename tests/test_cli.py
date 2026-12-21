import json
import shlex

import pytest

from shiftpulse.cli import expand_paths, main
from shiftpulse.tables import ShiftPulseError, read_table


def test_scorecard_text(examples, capsys):
    assert main(["scorecard", str(examples / "hourly.csv")]) == 0
    out = capsys.readouterr().out
    assert "Shift A · 2026-03-03 · in progress (5 of 8 h)" in out
    assert "[critical] Shipping is at 80.7% of target so far." in out


def test_scorecard_message_pt_br(examples, capsys):
    args = [
        "scorecard",
        str(examples / "hourly_pt-BR.csv"),
        "--lang",
        "pt-BR",
        "--format",
        "message",
    ]
    assert main(args) == 0
    assert capsys.readouterr().out.startswith("*ShiftPulse · A · 09/03/2026*\nTurno fechado")


def test_scorecard_json(examples, capsys):
    args = ["scorecard", str(examples / "hourly.csv"), "--format", "json", "--green", "0.9"]
    assert main(args) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["summary"]["shift"]["name"] == "A"
    assert payload["alerts"][0]["severity"] == "critical"
    assert payload["message"].startswith("*ShiftPulse")


def test_scorecard_from_excel(tmp_path, examples, capsys):
    pytest.importorskip("openpyxl")
    from shiftpulse.tables import write_table

    xlsx = tmp_path / "hourly.xlsx"
    write_table(read_table(examples / "hourly.csv"), xlsx)
    assert main(["scorecard", str(xlsx), "--format", "message"]) == 0
    assert "Updated through 10:59" in capsys.readouterr().out


def test_merge_command(tmp_path, examples, capsys):
    out = tmp_path / "merged.csv"
    assert main(["merge", str(examples / "tracking"), "-o", str(out)]) == 0
    assert len(read_table(out)) == 13
    assert "24 rows read, 12 unique" in capsys.readouterr().out


def test_clean_and_combine_commands(tmp_path, examples):
    assert (
        main(["clean", str(examples / "messy_products.csv"), "--upper", "--out-dir", str(tmp_path)])
        == 0
    )
    assert (tmp_path / "messy_products_clean.csv").exists()
    out = tmp_path / "all.csv"
    pattern = str(examples / "tracking" / "*.csv")
    assert main(["combine", pattern, "-o", str(out)]) == 0
    assert read_table(out)[0][-1] == "source_file"


def test_errors_exit_with_code_2(tmp_path, capsys):
    assert main(["scorecard", str(tmp_path / "missing.csv")]) == 2
    assert "error: File not found" in capsys.readouterr().err


def test_invalid_limit(examples, capsys):
    assert main(["scorecard", str(examples / "hourly.csv"), "--green", "abc"]) == 2
    assert "Invalid limit 'abc'" in capsys.readouterr().err


def test_expand_paths_without_matches(tmp_path):
    with pytest.raises(ShiftPulseError, match="No file matches"):
        expand_paths([str(tmp_path / "*.csv")])


def test_demo_command(tmp_path, examples, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert main(["demo", "try it"]) == 0
    printed = [x.strip() for x in capsys.readouterr().out.splitlines() if "  shiftpulse " in x]
    # every suggested command runs as printed
    for line in printed:
        assert main(shlex.split(line.replace("\\", "/"))[1:]) == 0
    assert len(printed) == 4
    for file in examples.rglob("*.csv"):
        copy = tmp_path / "try it" / file.relative_to(examples)
        assert read_table(copy) == read_table(file)


def test_demo_does_not_overwrite(tmp_path, capsys):
    mine = tmp_path / "hourly.csv"
    mine.write_text("mine")
    assert main(["demo", str(tmp_path)]) == 2
    assert main(["demo", str(mine)]) == 2
    assert mine.read_text() == "mine"
    assert "not an empty folder" in capsys.readouterr().err
