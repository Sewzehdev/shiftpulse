import math
from string import Formatter

import pytest

from shiftpulse.messages import LANGUAGES, MESSAGES
from shiftpulse.scorecard import (
    Shift,
    ShiftPulseError,
    Thresholds,
    find_alerts,
    load_hourly,
    parse_date,
    parse_shifts,
    summarize,
    summary_message,
)


def make_csv(rows, header="date,hour,area,volume,target,headcount"):
    return header + "\n" + "\n".join(",".join(str(v) for v in row) for row in rows) + "\n"


def test_parse_date_formats():
    assert parse_date("2026-03-02") == ("2026-03-02", None)
    assert parse_date("2026-03-02T07:30") == ("2026-03-02", 7)
    assert parse_date("2/3/2026 14") == ("2026-03-02", 14)
    assert parse_date("2026-02-30") is None
    assert parse_date("yesterday") is None


def test_night_hours_belong_to_the_day_the_shift_started():
    data = load_hourly(
        make_csv(
            [
                ("2026-03-02", 22, "Picking", 100, 100, 5),
                ("2026-03-03", 3, "Picking", 100, 100, 5),
                ("2026-03-03", 6, "Picking", 100, 100, 5),
            ]
        )
    )
    op = [(r.op_date, r.shift, r.position) for r in data.rows]
    assert op == [("2026-03-02", "C", 0), ("2026-03-02", "C", 5), ("2026-03-03", "A", 0)]


def test_hour_can_come_inside_the_date_column():
    text = "datetime,area,volume,target\n2026-03-02 07:00,Packing,90,100\n"
    data = load_hourly(text)
    assert data.rows[0].hour == 7
    assert data.has_headcount is False


def test_portuguese_headers_and_numbers():
    text = "Data;Hora;Setor;Realizado;Meta\n02/03/2026;06:00;Separação;1.200;1.000\n"
    row = load_hourly(text).rows[0]
    assert (row.area, row.volume, row.target, row.hour) == ("Separação", 1200, 1000, 6)


def test_invalid_rows_are_skipped():
    data = load_hourly(
        make_csv(
            [
                ("2026-03-02", 6, "Picking", 100, 100, 5),
                ("2026-03-02", 25, "Picking", 100, 100, 5),
                ("2026-03-02", 7, "", 100, 100, 5),
                ("not a date", 7, "Picking", 100, 100, 5),
                ("2026-03-02", 8, "Picking", "n/a", 100, 5),
            ]
        )
    )
    assert len(data.rows) == 1
    assert data.skipped == 4


def test_missing_columns_message():
    with pytest.raises(ShiftPulseError, match="Missing columns: target"):
        load_hourly("date,hour,area,volume\n2026-03-02,6,A,1\n")


def test_empty_file():
    with pytest.raises(ShiftPulseError, match="empty"):
        load_hourly("date,hour,area,volume,target\n")


def test_summary_math():
    rows = [
        ("2026-03-02", 6, "Picking", 90, 100, 2),
        ("2026-03-02", 7, "Picking", 100, 100, 2),
        ("2026-03-02", 8, "Picking", 110, 100, 3),
    ]
    summary = summarize(load_hourly(make_csv(rows)))
    area = summary.areas[0]
    assert summary.shift.name == "A"
    assert summary.in_progress
    assert summary.hours_with_data == 3
    assert area.actual == 300
    assert area.target_so_far == 300
    assert area.shift_target == 800
    assert area.pace == 105  # average of the last 2 hours
    assert area.projection == 300 + 105 * 5
    assert area.attainment == 1
    assert area.uph == pytest.approx(300 / 7)
    assert area.status == "green"
    assert summary.total.actual == 300


def test_status_thresholds():
    th = Thresholds(green=0.95, yellow=0.85)
    assert th.status(0.95) == "green"
    assert th.status(0.94) == "yellow"
    assert th.status(0.85) == "yellow"
    assert th.status(0.84) == "red"
    assert th.status(math.nan) == "yellow"
    with pytest.raises(ShiftPulseError):
        Thresholds(green=0.8, yellow=0.9)


def test_default_selection_is_latest_shift(examples):
    data = load_hourly((examples / "hourly.csv").read_text(encoding="utf-8"))
    summary = summarize(data)
    assert (summary.op_date, summary.shift.name) == ("2026-03-03", "A")
    night = summarize(data, op_date="2026-03-02", shift="c")
    assert night.shift.name == "C"
    assert not night.in_progress
    assert night.hours_with_data == 8


def test_unknown_shift(examples):
    data = load_hourly((examples / "hourly.csv").read_text(encoding="utf-8"))
    with pytest.raises(ShiftPulseError, match="Unknown shift"):
        summarize(data, shift="Z")


def test_alerts_are_sorted_and_cover_all_kinds(examples):
    data = load_hourly((examples / "hourly.csv").read_text(encoding="utf-8"))
    alerts = find_alerts(summarize(data))
    kinds = {(a.area, a.kind) for a in alerts}
    assert ("Shipping", "below_target") in kinds
    assert ("Shipping", "projection") in kinds
    assert ("Packing", "drop") in kinds
    severities = [a.severity for a in alerts]
    assert severities == sorted(severities, key=["critical", "warning", "info"].index)


def test_all_clear_alert():
    summary = summarize(load_hourly(make_csv([("2026-03-02", 6, "Picking", 100, 100, 1)])))
    alerts = find_alerts(summary)
    assert [a.kind for a in alerts] == ["all_clear"]
    assert alerts[0].render("pt-BR")[0] == "Nenhuma área fora do limite neste turno."


def test_message_in_both_languages():
    rows = [("2026-03-02", h, "Picking", 1000, 1500, 5) for h in (6, 7)]
    summary = summarize(load_hourly(make_csv(rows)))
    alerts = find_alerts(summary)
    en = summary_message(summary, alerts, "en")
    pt = summary_message(summary, alerts, "pt-BR")
    assert en.splitlines()[:2] == [
        "*ShiftPulse · A · 2026-03-02*",
        "Updated through 07:59 (2 of 8 h)",
    ]
    assert "🔴 Picking: 2,000 / 3,000 (67%)" in en
    assert pt.splitlines()[:2] == [
        "*ShiftPulse · A · 02/03/2026*",
        "Atualizado até 07h59 (2 de 8 h)",
    ]
    assert "*Pontos de atenção*" in pt


def test_message_in_spanish():
    rows = [("2026-03-02", h, "Picking", 1000, 1500, 5) for h in (6, 7)]
    summary = summarize(load_hourly(make_csv(rows)))
    es = summary_message(summary, find_alerts(summary), "es")
    assert es.splitlines()[:2] == [
        "*ShiftPulse · A · 02/03/2026*",
        "Actualizado hasta las 07:59 (2 de 8 h)",
    ]
    assert "🔴 Picking: 2.000 / 3.000 (67%)" in es
    assert "*Puntos de atención*" in es


@pytest.mark.parametrize("lang", [lang for lang in LANGUAGES if lang != "en"])
def test_translations_keep_keys_and_placeholders(lang):
    def fields(table):
        return {key: {f[1] for f in Formatter().parse(text) if f[1]} for key, text in table.items()}

    assert fields(MESSAGES[lang]) == fields(MESSAGES["en"])


def test_custom_shifts():
    shifts = parse_shifts("Day=07-19,Night=19-07")
    assert shifts == (Shift("Day", 7, 12), Shift("Night", 19, 12))
    data = load_hourly(make_csv([("2026-03-03", 2, "Picking", 1, 1, 1)]), shifts)
    assert (data.rows[0].shift, data.rows[0].op_date) == ("Night", "2026-03-02")


@pytest.mark.parametrize("spec", ["A=06-14,B=10-18", "A=6", "A=25-03"])
def test_invalid_shift_specs(spec):
    with pytest.raises(ShiftPulseError):
        parse_shifts(spec)


def test_hours_outside_every_shift_are_skipped():
    shifts = parse_shifts("Day=08-17")
    data = load_hourly(
        make_csv([("2026-03-02", 8, "Picking", 1, 1, 1), ("2026-03-02", 20, "Picking", 1, 1, 1)]),
        shifts,
    )
    assert data.skipped == 1
