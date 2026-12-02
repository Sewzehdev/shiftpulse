"""Hourly shift scorecard: attainment, end-of-shift projection, UPH and alerts.

The input is a table with one row per area and per hour::

    date,hour,area,volume,target,headcount
    2026-03-02,6,Picking,1480,1500,12

Hours that belong to a shift that crosses midnight are counted on the day the
shift *started*: with the default shifts, 02:00 on March 3rd belongs to shift C
of March 2nd.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from datetime import date, timedelta

from . import messages
from .tables import ShiftPulseError, find_columns, parse_number, parse_rows

ALIASES: dict[str, tuple[str, ...]] = {
    "date": ("date", "data", "dia", "day", "dataoperacao", "datahora", "datetime", "timestamp"),
    "hour": ("hour", "hora", "horario", "faixa", "faixahoraria", "time", "timeslot"),
    "area": (
        "area", "setor", "processo", "etapa", "operacao",
        "process", "stage", "step", "department", "team",
    ),
    "volume": (
        "volume", "realizado", "qtd", "quantidade", "produzido", "unidades",
        "actual", "units", "qty", "quantity", "output",
    ),
    "target": ("target", "meta", "objetivo", "planejado", "goal", "plan", "planned"),
    "headcount": (
        "headcount", "hc", "pessoas", "colaboradores", "operadores",
        "people", "operators", "staff", "workers",
    ),
}  # fmt: skip
REQUIRED = ("date", "area", "volume", "target")

SEVERITY_ORDER = {"critical": 0, "warning": 1, "info": 2}
STATUS_ICON = {"green": "🟢", "yellow": "🟡", "red": "🔴"}


@dataclass(frozen=True)
class Shift:
    """A work shift: ``start`` is the clock hour it begins, ``hours`` its length."""

    name: str
    start: int
    hours: int

    @property
    def crosses_midnight(self) -> bool:
        return self.start + self.hours > 24

    def position(self, hour: int) -> int | None:
        """Index of ``hour`` inside the shift (0 = first hour), or None if outside."""
        pos = (hour - self.start) % 24
        return pos if pos < self.hours else None

    def clock_hour(self, position: int) -> int:
        return (self.start + position) % 24


DEFAULT_SHIFTS = (Shift("A", 6, 8), Shift("B", 14, 8), Shift("C", 22, 8))


def parse_shifts(spec: str) -> tuple[Shift, ...]:
    """Parse a shift list such as ``"A=06-14,B=14-22,C=22-06"``.

    >>> parse_shifts("Day=07-19,Night=19-07")
    (Shift(name='Day', start=7, hours=12), Shift(name='Night', start=19, hours=12))
    """
    shifts: list[Shift] = []
    taken: dict[int, str] = {}
    for part in spec.split(","):
        match = re.fullmatch(
            r"\s*([^=\s]+)\s*=\s*(\d{1,2})(?::00)?\s*-\s*(\d{1,2})(?::00)?\s*", part
        )
        if not match:
            raise ShiftPulseError(
                f"Invalid shift '{part.strip()}'. Use NAME=START-END, e.g. A=06-14."
            )
        name, start, end = match[1], int(match[2]), int(match[3])
        if start > 23 or end > 24:
            raise ShiftPulseError(f"Invalid hours in shift '{part.strip()}'.")
        shift = Shift(name, start, (end - start) % 24 or 24)
        for pos in range(shift.hours):
            hour = shift.clock_hour(pos)
            if hour in taken:
                raise ShiftPulseError(f"Shifts {taken[hour]} and {name} overlap at {hour:02d}:00.")
            taken[hour] = name
        shifts.append(shift)
    return tuple(shifts)


@dataclass(frozen=True)
class Thresholds:
    """Status limits as fractions of the target so far.

    ``green``: at or above it the area is green. ``yellow``: at or above it the
    area is yellow, below it red. ``drop``: a last hour this much below the
    average of the previous hours raises an alert.
    """

    green: float = 0.95
    yellow: float = 0.85
    drop: float = 0.15

    def __post_init__(self) -> None:
        if not self.green > self.yellow:
            raise ShiftPulseError("The green limit must be higher than the yellow limit.")

    def status(self, attainment: float) -> str:
        if not math.isfinite(attainment):
            return "yellow"
        if attainment >= self.green:
            return "green"
        return "yellow" if attainment >= self.yellow else "red"


@dataclass(frozen=True)
class HourlyRow:
    calendar_date: str
    op_date: str
    hour: int
    shift: str
    position: int
    area: str
    volume: float
    target: float
    headcount: float | None


@dataclass
class HourlyData:
    rows: list[HourlyRow]
    skipped: int
    has_headcount: bool
    shifts: tuple[Shift, ...] = DEFAULT_SHIFTS

    def shift(self, name: str) -> Shift:
        for shift in self.shifts:
            if shift.name.lower() == name.lower():
                return shift
        names = ", ".join(s.name for s in self.shifts)
        raise ShiftPulseError(f"Unknown shift '{name}'. Shifts: {names}.")

    def available(self) -> list[tuple[str, str]]:
        """(operational date, shift name) pairs that have data, oldest first."""
        order = {s.name: i for i, s in enumerate(self.shifts)}
        pairs = {(r.op_date, r.shift) for r in self.rows}
        return sorted(pairs, key=lambda p: (p[0], order[p[1]]))


def parse_date(value: str) -> tuple[str, int | None] | None:
    """Read ``2026-03-02``, ``2026/03/02``, ``02/03/2026``, ``02.03.2026`` or
    ``02-03-2026`` (day first), each optionally followed by an hour.

    Returns the ISO date and the hour when the value carries one.

    >>> parse_date("02/03/2026 14:00")
    ('2026-03-02', 14)
    """
    text = str(value).strip()
    match = re.match(r"^(\d{1,4})([/.\-])(\d{1,2})\2(\d{1,4})(?:[T ]+(\d{1,2}))?", text)
    if not match:
        return None
    first, _sep, second, third, hour = match.groups()
    if len(first) == 4:
        year, month, day = first, second, third
    else:
        day, month, year = first, second, third
    try:
        iso = date(int(year), int(month), int(day)).isoformat()
    except ValueError:
        return None
    return iso, int(hour) if hour is not None else None


def _leading_int(value: str) -> int | None:
    match = re.match(r"\s*(\d{1,2})(?!\d)", value)
    return int(match[1]) if match else None


def _previous_day(iso: str) -> str:
    return (date.fromisoformat(iso) - timedelta(days=1)).isoformat()


def load_hourly(text: str, shifts: tuple[Shift, ...] = DEFAULT_SHIFTS) -> HourlyData:
    """Parse the hourly CSV text and assign each row to its shift and operational date."""
    return hourly_from_rows(parse_rows(text), shifts)


def hourly_from_rows(
    rows: list[list[str]], shifts: tuple[Shift, ...] = DEFAULT_SHIFTS
) -> HourlyData:
    """Same as :func:`load_hourly` for rows already read (for example from Excel)."""
    if len(rows) < 2:
        raise ShiftPulseError("The file is empty or has only the header.")
    header = rows[0]
    columns = find_columns(header, ALIASES)
    missing = [name for name in REQUIRED if name not in columns]
    if missing:
        raise ShiftPulseError(
            f"Missing columns: {', '.join(missing)}. Columns found: {', '.join(header)}."
        )

    def cell(row: list[str], name: str) -> str:
        index = columns.get(name)
        return row[index] if index is not None and index < len(row) else ""

    parsed: list[HourlyRow] = []
    skipped = 0
    for row in rows[1:]:
        when = parse_date(cell(row, "date"))
        hour = _leading_int(cell(row, "hour")) if "hour" in columns else when and when[1]
        area = cell(row, "area").strip()
        volume = parse_number(cell(row, "volume"))
        target = parse_number(cell(row, "target"))
        headcount = parse_number(cell(row, "headcount")) if "headcount" in columns else math.nan
        if (
            not when
            or hour is None
            or not 0 <= hour <= 23
            or not area
            or not math.isfinite(volume)
            or not math.isfinite(target)
        ):
            skipped += 1
            continue
        found = next(((s, s.position(hour)) for s in shifts if s.position(hour) is not None), None)
        if found is None:
            skipped += 1
            continue
        shift, position = found
        calendar_date = when[0]
        op_date = calendar_date
        if shift.crosses_midnight and hour < shift.start:
            op_date = _previous_day(calendar_date)
        parsed.append(
            HourlyRow(
                calendar_date=calendar_date,
                op_date=op_date,
                hour=hour,
                shift=shift.name,
                position=position,
                area=area,
                volume=volume,
                target=target,
                headcount=headcount if math.isfinite(headcount) else None,
            )
        )
    if not parsed:
        raise ShiftPulseError("No valid rows. Check the dates, hours and numbers.")
    return HourlyData(parsed, skipped, "headcount" in columns, shifts)


@dataclass
class HourSlot:
    volume: float = 0.0
    target: float = 0.0
    headcount: float = 0.0
    has_headcount: bool = False


@dataclass
class AreaResult:
    area: str
    hourly: list[HourSlot | None]
    hours_with_data: int
    actual: float
    target_so_far: float
    shift_target: float
    pace: float
    projection: float
    attainment: float
    projected_attainment: float
    person_hours: float
    uph: float | None
    status: str
    last_hour: float
    previous_average: float


@dataclass
class Totals:
    actual: float
    target_so_far: float
    shift_target: float
    projection: float
    attainment: float
    projected_attainment: float
    uph: float | None
    status: str


@dataclass
class ShiftSummary:
    op_date: str
    shift: Shift
    hours_with_data: int
    last_position: int
    in_progress: bool
    areas: list[AreaResult]
    total: Totals


def _ratio(numerator: float, denominator: float) -> float:
    return numerator / denominator if denominator else math.nan


def summarize(
    data: HourlyData,
    op_date: str | None = None,
    shift: str | None = None,
    thresholds: Thresholds = Thresholds(),
) -> ShiftSummary:
    """Compute the scorecard of one shift. Defaults to the latest shift with data."""
    available = data.available()
    if op_date is None and shift is None:
        op_date, shift = available[-1]
    elif op_date is None:
        name = data.shift(shift).name
        candidates = [p for p in available if p[1] == name]
        if not candidates:
            raise ShiftPulseError(f"No data for shift {name}.")
        op_date, shift = candidates[-1]
    elif shift is None:
        candidates = [p for p in available if p[0] == op_date]
        if not candidates:
            raise ShiftPulseError(f"No data for {op_date}.")
        shift = candidates[-1][1]
    definition = data.shift(shift)

    rows = [r for r in data.rows if r.op_date == op_date and r.shift == definition.name]
    if not rows:
        raise ShiftPulseError(f"No data for shift {definition.name} on {op_date}.")

    by_area: dict[str, list[HourlyRow]] = {}
    for row in rows:
        by_area.setdefault(row.area, []).append(row)
    positions = {r.position for r in rows}

    areas: list[AreaResult] = []
    for area, area_rows in by_area.items():
        hourly: list[HourSlot | None] = [None] * definition.hours
        for row in area_rows:
            slot = hourly[row.position] or HourSlot()
            slot.volume += row.volume
            slot.target += row.target
            if row.headcount is not None:
                slot.headcount += row.headcount
                slot.has_headcount = True
            hourly[row.position] = slot
        present = [h for h in hourly if h is not None]
        count = len(present)
        actual = sum(h.volume for h in present)
        target_so_far = sum(h.target for h in present)
        person_hours = sum(h.headcount for h in present if h.has_headcount)
        shift_target = target_so_far + (target_so_far / count) * (definition.hours - count)
        recent = present[-2:]
        pace = sum(h.volume for h in recent) / len(recent)
        projection = actual + pace * (definition.hours - count)
        attainment = _ratio(actual, target_so_far)
        previous = present[:-1]
        areas.append(
            AreaResult(
                area=area,
                hourly=hourly,
                hours_with_data=count,
                actual=actual,
                target_so_far=target_so_far,
                shift_target=shift_target,
                pace=pace,
                projection=projection,
                attainment=attainment,
                projected_attainment=_ratio(projection, shift_target),
                person_hours=person_hours,
                uph=actual / person_hours if person_hours else None,
                status=thresholds.status(attainment),
                last_hour=present[-1].volume,
                previous_average=(
                    sum(h.volume for h in previous) / len(previous) if previous else math.nan
                ),
            )
        )

    actual = sum(a.actual for a in areas)
    target_so_far = sum(a.target_so_far for a in areas)
    shift_target = sum(a.shift_target for a in areas)
    projection = sum(a.projection for a in areas)
    person_hours = sum(a.person_hours for a in areas)
    staffed_actual = sum(a.actual for a in areas if a.person_hours)
    attainment = _ratio(actual, target_so_far)
    total = Totals(
        actual=actual,
        target_so_far=target_so_far,
        shift_target=shift_target,
        projection=projection,
        attainment=attainment,
        projected_attainment=_ratio(projection, shift_target),
        uph=staffed_actual / person_hours if person_hours else None,
        status=thresholds.status(attainment),
    )
    count = len(positions)
    return ShiftSummary(
        op_date=op_date,
        shift=definition,
        hours_with_data=count,
        last_position=max(positions),
        in_progress=0 < count < definition.hours,
        areas=areas,
        total=total,
    )


@dataclass
class Alert:
    """One alert. ``kind`` and ``values`` are stable; the text is rendered per language."""

    severity: str
    kind: str
    area: str | None = None
    values: dict[str, float] = field(default_factory=dict)

    def render(self, lang: str = "en") -> tuple[str, str]:
        """Return (headline, detail) in ``lang``."""
        n = {k: messages.format_int(v, lang) for k, v in self.values.items()}
        pct = {k: messages.format_pct(v, lang) for k, v in self.values.items()}
        if self.kind == "below_target":
            headline = messages.text(
                lang, "alert.below_target", area=self.area, attainment=pct["attainment"]
            )
            detail_key = "alert.below_target." + self.severity
            detail = messages.text(
                lang, detail_key, actual=n["actual"], target=n["target"], gap=n["gap"]
            )
        elif self.kind == "projection":
            headline = messages.text(
                lang, "alert.projection", area=self.area, projected=pct["projected"]
            )
            detail = messages.text(
                lang, "alert.projection.detail",
                projection=n["projection"], shift_target=n["shift_target"],
            )  # fmt: skip
        elif self.kind == "drop":
            headline = messages.text(lang, "alert.drop", area=self.area, drop=pct["drop"])
            detail = messages.text(
                lang, "alert.drop.detail", last_hour=n["last_hour"], average=n["average"]
            )
        else:
            headline, detail = messages.text(lang, "alert.all_clear"), ""
        return headline, detail


def find_alerts(summary: ShiftSummary, thresholds: Thresholds = Thresholds()) -> list[Alert]:
    """List the alerts of a shift, most severe first."""
    found: list[Alert] = []
    for a in summary.areas:
        if a.status in ("red", "yellow"):
            found.append(
                Alert(
                    "critical" if a.status == "red" else "warning",
                    "below_target",
                    a.area,
                    {
                        "attainment": a.attainment,
                        "actual": a.actual,
                        "target": a.target_so_far,
                        "gap": a.target_so_far - a.actual,
                    },
                )
            )
        if summary.in_progress and a.projected_attainment < thresholds.green:
            severity = "critical" if a.projected_attainment < thresholds.yellow else "warning"
            found.append(
                Alert(
                    severity,
                    "projection",
                    a.area,
                    {
                        "projected": a.projected_attainment,
                        "projection": a.projection,
                        "shift_target": a.shift_target,
                    },
                )
            )
        average = a.previous_average
        if (
            a.hours_with_data >= 3
            and math.isfinite(average)
            and average > 0
            and a.last_hour < average * (1 - thresholds.drop)
        ):
            found.append(
                Alert(
                    "warning",
                    "drop",
                    a.area,
                    {
                        "drop": 1 - a.last_hour / average,
                        "last_hour": a.last_hour,
                        "average": average,
                    },
                )
            )
    found.sort(key=lambda alert: SEVERITY_ORDER[alert.severity])
    if not found and summary.areas:
        found.append(Alert("info", "all_clear"))
    return found


def summary_message(summary: ShiftSummary, alerts: list[Alert], lang: str = "en") -> str:
    """Short text to paste in the team chat (WhatsApp, Slack and Teams render *bold*)."""

    def n(value: float) -> str:
        return messages.format_int(value, lang)

    def pct(value: float) -> str:
        return messages.format_pct(value, lang, 0)

    total, shift = summary.total, summary.shift
    hours = {"hours": summary.hours_with_data, "total_hours": shift.hours}
    lines = [
        messages.text(
            lang,
            "summary.title",
            shift=shift.name,
            date=messages.format_date(summary.op_date, lang),
        )
    ]
    if summary.in_progress:
        time = messages.text(lang, "time", hour=shift.clock_hour(summary.last_position))
        lines.append(messages.text(lang, "summary.in_progress", time=time, **hours))
    else:
        lines.append(messages.text(lang, "summary.closed", **hours))
    lines += [
        "",
        f"{STATUS_ICON[total.status]} {messages.text(lang, 'summary.total')} "
        f"{n(total.actual)} / {n(total.target_so_far)} ({pct(total.attainment)})",
    ]
    if summary.in_progress:
        lines.append(
            messages.text(
                lang,
                "summary.projection",
                projection=n(total.projection),
                shift_target=n(total.shift_target),
                projected=pct(total.projected_attainment),
            )
        )
    lines.append("")
    lines += [
        f"{STATUS_ICON[a.status]} {a.area}: "
        f"{n(a.actual)} / {n(a.target_so_far)} ({pct(a.attainment)})"
        for a in summary.areas
    ]
    relevant = [alert for alert in alerts if alert.severity != "info"][:4]
    if relevant:
        lines += ["", messages.text(lang, "summary.watch")]
        lines += [f"• {alert.render(lang)[0]}" for alert in relevant]
    return "\n".join(lines)
