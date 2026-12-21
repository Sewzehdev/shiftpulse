"""Command line interface: ``shiftpulse <command> ...``."""

from __future__ import annotations

import argparse
import glob
import json
import math
import sys
from dataclasses import asdict
from pathlib import Path

from . import __version__, messages
from .clean import SOURCE_COLUMN, CleanOptions, clean_file, combine_files
from .demo import write_examples
from .merge import load_exports, merge_exports
from .scorecard import (
    DEFAULT_SHIFTS,
    Thresholds,
    find_alerts,
    hourly_from_rows,
    parse_shifts,
    summarize,
    summary_message,
)
from .tables import ShiftPulseError, read_table, write_table

TABLE_SUFFIXES = (".csv", ".tsv", ".txt", ".xlsx", ".xlsm")


def expand_paths(items: list[str], suffixes: tuple[str, ...] = TABLE_SUFFIXES) -> list[Path]:
    """Expand folders and wildcards (Windows shells do not expand ``*.csv``)."""
    paths: list[Path] = []
    for item in items:
        if any(ch in item for ch in "*?["):
            matches = sorted(Path(p) for p in glob.glob(item))
            if not matches:
                raise ShiftPulseError(f"No file matches {item}")
            paths += matches
        elif Path(item).is_dir():
            paths += sorted(p for p in Path(item).iterdir() if p.suffix.lower() in suffixes)
        else:
            paths.append(Path(item))
    if not paths:
        raise ShiftPulseError("No input files.")
    return paths


def _fraction(value: str) -> float:
    """Read a limit given as a percentage (``95``, ``95%``) or a fraction (``0.95``)."""
    try:
        number = float(value.replace(",", ".").rstrip("%"))
    except ValueError:
        raise ShiftPulseError(f"Invalid limit '{value}'. Use a percentage like 95.") from None
    return number / 100 if number > 1 else number


def _json_safe(value):
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {k: _json_safe(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_json_safe(v) for v in value]
    return value


def _render_table(rows: list[list[str]], numeric_from: int = 1) -> str:
    widths = [max(len(row[i]) for row in rows) for i in range(len(rows[0]))]
    lines = []
    for row in rows:
        cells = [
            cell.ljust(widths[i])
            if i < numeric_from or i == len(row) - 1
            else cell.rjust(widths[i])
            for i, cell in enumerate(row)
        ]
        lines.append("  ".join(cells).rstrip())
    return "\n".join(lines)


def cmd_scorecard(args: argparse.Namespace) -> int:
    shifts = parse_shifts(args.shifts) if args.shifts else DEFAULT_SHIFTS
    thresholds = Thresholds(green=_fraction(args.green), yellow=_fraction(args.yellow))
    data = hourly_from_rows(read_table(args.file), shifts)
    summary = summarize(data, args.date, args.shift, thresholds)
    alerts = find_alerts(summary, thresholds)
    lang = args.lang
    message = summary_message(summary, alerts, lang)

    if args.format == "json":
        payload = {
            "summary": asdict(summary),
            "alerts": [
                {**asdict(a), "text": a.render(lang)[0], "detail": a.render(lang)[1]}
                for a in alerts
            ],
            "message": message,
            "skipped_rows": data.skipped,
        }
        print(json.dumps(_json_safe(payload), ensure_ascii=False, indent=2))
        return 0
    if args.format == "message":
        print(message)
        return 0

    t = lambda key, **kw: messages.text(lang, key, **kw)  # noqa: E731
    n = lambda v: messages.format_int(v, lang)  # noqa: E731
    pct = lambda v: messages.format_pct(v, lang)  # noqa: E731
    uph = lambda v: messages.format_float(v, lang)  # noqa: E731
    hours = {"hours": summary.hours_with_data, "total_hours": summary.shift.hours}
    state = t("report.in_progress" if summary.in_progress else "report.closed", **hours)
    date = messages.format_date(summary.op_date, lang)
    print(t("report.heading", shift=summary.shift.name, date=date, state=state))
    print()
    keys = ("area", "actual", "target", "attainment", "projection", "projected", "uph", "status")
    table = [[t(f"column.{key}") for key in keys]]
    for a in [*summary.areas, summary.total]:
        table.append(
            [
                getattr(a, "area", t("total")),
                n(a.actual),
                n(a.target_so_far),
                pct(a.attainment),
                n(a.projection),
                pct(a.projected_attainment),
                uph(a.uph),
                t(f"status.{a.status}"),
            ]
        )
    print(_render_table(table))
    print()
    print(t("report.alerts"))
    for alert in alerts:
        headline, detail = alert.render(lang)
        print(f"  [{alert.severity}] {headline}")
        if detail:
            print(f"  {' ' * (len(alert.severity) + 2)} {detail}")
    print()
    print(t("report.message"))
    print("-" * 40)
    print(message)
    if data.skipped:
        print(t("report.skipped", count=data.skipped), file=sys.stderr)
    return 0


def cmd_merge(args: argparse.Namespace) -> int:
    paths = expand_paths(args.files, (".csv", ".txt", ".zip"))
    result = merge_exports(load_exports(paths), key=args.key)
    write_table([result.header, *result.rows], args.output)
    table = [["file", "timestamp", "rows", "new", "updated", "note"]]
    for f in result.files:
        table.append([f.name, f.timestamp, str(f.rows), str(f.new), str(f.updated), f.error or ""])
    print(_render_table(table, numeric_from=2))
    print()
    print(
        f"{result.rows_read} rows read, {result.unique} unique by '{result.key}'. "
        f"Saved to {args.output}"
    )
    return 0


def cmd_clean(args: argparse.Namespace) -> int:
    options = CleanOptions(args.strip_accents, args.strip_symbols, args.upper)
    columns = [c.strip() for c in args.columns.split(",")] if args.columns else None
    for path in expand_paths(args.files):
        target = clean_file(path, options, columns, args.out_dir)
        print(f"{path} -> {target}")
    return 0


def cmd_combine(args: argparse.Namespace) -> int:
    paths = expand_paths(args.files)
    rows = combine_files(paths, args.source_column)
    write_table(rows, args.output)
    print(f"{len(paths)} files, {len(rows) - 1} rows. Saved to {args.output}")
    return 0


def cmd_demo(args: argparse.Namespace) -> int:
    folder = Path(args.folder)
    if folder.exists() and (not folder.is_dir() or any(folder.iterdir())):
        raise ShiftPulseError(f"{folder} already exists and is not an empty folder.")
    write_examples(folder)
    print(f"Example files (fictitious data) written to {folder}. Try:")
    print()
    for command, name, options in (
        ("scorecard", "hourly.csv", ""),
        ("scorecard", "hourly_pt-BR.csv", " --lang pt-BR --format message"),
        ("merge", "tracking", f' -o "{folder.joinpath("tracking.csv")}"'),
        ("clean", "messy_products.csv", " --upper"),
    ):
        print(f'  shiftpulse {command} "{folder / name}"{options}')
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="shiftpulse",
        description="Turn operations exports into a shift scorecard: "
        "clean -> combine/merge -> hourly scorecard -> message for the team chat.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    sc = sub.add_parser("scorecard", help="hourly scorecard of one shift (CSV or Excel)")
    sc.add_argument("file", help="table with date, hour, area, volume, target [, headcount]")
    sc.add_argument("--date", help="operational date YYYY-MM-DD (default: latest)")
    sc.add_argument("--shift", help="shift name (default: latest shift with data)")
    sc.add_argument(
        "--shifts",
        help='shift definitions, default "A=06-14,B=14-22,C=22-06"',
    )
    sc.add_argument("--green", default="95", help="green from this %% of target (default 95)")
    sc.add_argument("--yellow", default="85", help="yellow from this %% of target (default 85)")
    sc.add_argument("--lang", choices=messages.LANGUAGES, default="en")
    sc.add_argument("--format", choices=("text", "message", "json"), default="text")
    sc.set_defaults(func=cmd_scorecard)

    mg = sub.add_parser("merge", help="merge repeated exports; the newest row wins per key")
    mg.add_argument("files", nargs="+", help="CSV/ZIP files, folders or wildcards")
    mg.add_argument("-o", "--output", required=True, help="output .csv or .xlsx")
    mg.add_argument("--key", help="key column (default: tracking number / order id aliases)")
    mg.set_defaults(func=cmd_merge)

    cl = sub.add_parser("clean", help="standardize text in CSV/Excel files")
    cl.add_argument("files", nargs="+", help="files, folders or wildcards")
    cl.add_argument("--out-dir", help='output folder (default: "cleaned" next to each file)')
    cl.add_argument("--columns", help="comma-separated columns to clean (default: all)")
    cl.add_argument("--strip-accents", action="store_true", help="São -> Sao")
    cl.add_argument("--strip-symbols", action="store_true", help="remove punctuation from text")
    cl.add_argument("--upper", action="store_true", help="convert text to upper case")
    cl.set_defaults(func=cmd_clean)

    cb = sub.add_parser("combine", help="stack many files into one, with a source column")
    cb.add_argument("files", nargs="+", help="files, folders or wildcards")
    cb.add_argument("-o", "--output", required=True, help="output .csv or .xlsx")
    cb.add_argument("--source-column", default=SOURCE_COLUMN)
    cb.set_defaults(func=cmd_combine)

    dm = sub.add_parser("demo", help="write example files to try the other commands")
    dm.add_argument("folder", help="new or empty folder, e.g. try-shiftpulse")
    dm.set_defaults(func=cmd_demo)
    return parser


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):  # pragma: no cover
            pass
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except ShiftPulseError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
