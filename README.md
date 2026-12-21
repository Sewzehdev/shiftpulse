# ShiftPulse

[![CI](https://github.com/Sewzehdev/shiftpulse/actions/workflows/ci.yml/badge.svg)](https://github.com/Sewzehdev/shiftpulse/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)

**Turn operations exports into a shift scorecard**: attainment against target,
end-of-shift projection, units per hour (UPH), alerts, and a short message
ready to paste in the team chat.

[Leia em português](README.pt-BR.md)

```
clean  ->  combine / merge  ->  scorecard  ->  message for the team chat
```

Warehouses, distribution centers, factories and back offices often run the
shift from spreadsheets: someone downloads an export every hour, fixes the
columns, pastes it into a workbook and types a status update in WhatsApp,
Slack or Teams. ShiftPulse does those steps from the command line, with no
dependencies besides Python (Excel support is optional).

> Status: early (0.1). The commands below work and are tested; the interface may
> still change. Ideas and pull requests are welcome, see [Contributing](#contributing).

## Install

```bash
pip install "shiftpulse[excel] @ git+https://github.com/Sewzehdev/shiftpulse"
```

Without `[excel]` it reads and writes CSV only.

## Quick start

After installing, write the example files (all data is fictitious) to a new
folder and see the commands to try:

```bash
shiftpulse demo try-shiftpulse
```

Or clone the repository, which has the same files in `examples/`:

```bash
git clone https://github.com/Sewzehdev/shiftpulse
cd shiftpulse
pip install -e ".[excel]"
shiftpulse scorecard examples/hourly.csv
```

```
Shift A · 2026-03-03 · in progress (5 of 8 h)

Area       Actual  Target  Attain.  Projection  Proj. %   UPH  Status
Receiving   4,989   5,000    99.8%       7,967    99.6%  81.8  green
Putaway     3,322   3,750    88.6%       5,274    87.9%  66.4  yellow
Picking     7,256   7,500    96.7%      11,518    96.0%  80.6  green
Packing     6,034   6,500    92.8%       9,235    88.8%  74.5  yellow
Shipping    4,842   6,000    80.7%       7,764    80.9%  70.2  red
TOTAL      26,443  28,750    92.0%      41,757    90.8%  75.3  yellow

Alerts
  [critical] Shipping is at 80.7% of target so far.
             4,842 of 6,000 units so far.
  [critical] Shipping is on track to close the shift at 80.9% of target.
             Projected 7,764 against a shift target of 9,600, at the pace of the last 2 hours.
  ...
  [warning] Packing dropped 29.8% in the last hour.
            901 units against an average of 1,283 in the previous hours of the shift.
```

`--format message` prints only the text for the team chat (`*bold*` works in
WhatsApp, Slack and Teams):

```
*ShiftPulse · A · 2026-03-03*
Updated through 10:59 (5 of 8 h)

🟡 *Total:* 26,443 / 28,750 (92%)
Projected close: 41,757 of 46,000 (91%)

🟢 Receiving: 4,989 / 5,000 (100%)
🟡 Putaway: 3,322 / 3,750 (89%)
🟢 Picking: 7,256 / 7,500 (97%)
🟡 Packing: 6,034 / 6,500 (93%)
🔴 Shipping: 4,842 / 6,000 (81%)

*Watch points*
• Shipping is at 80.7% of target so far.
• Shipping is on track to close the shift at 80.9% of target.
• Putaway is at 88.6% of target so far.
• Putaway is on track to close the shift at 87.9% of target.
```

## Commands

### `scorecard`: the hourly scorecard of a shift

```bash
shiftpulse scorecard hourly.xlsx                       # latest shift with data
shiftpulse scorecard hourly.csv --date 2026-03-02 --shift C
shiftpulse scorecard hourly.csv --lang pt-BR --format message
shiftpulse scorecard hourly.csv --format json          # for other tools
shiftpulse scorecard hourly.csv --green 97 --yellow 90
shiftpulse scorecard hourly.csv --shifts "Day=07-19,Night=19-07"
```

The input has **one row per area and per hour**:

| Column | Required | Also recognized as |
|---|---|---|
| `date` | yes | data, dia, day, datetime, timestamp |
| `hour` | no, if the date has the hour | hora, horario, faixa horária, time |
| `area` | yes | setor, processo, etapa, process, stage, step, department, team |
| `volume` | yes | realizado, qtd, quantidade, actual, units, qty, output |
| `target` | yes | meta, objetivo, planejado, goal, plan, planned |
| `headcount` | no, enables UPH | hc, pessoas, colaboradores, people, operators, staff |

Column names are matched without accents, case or symbols (`Faixa Horária`
works). Files can use `,`, `;` or tab; dates as `2026-03-02` or `02/03/2026`
(day first); hours as `14`, `14:00` or `14h`; numbers as `1,234.5`, `1.234,5`
or `1.234`.

**Shifts** default to A 06–14, B 14–22, C 22–06. Hours after midnight belong
to the night shift of the day it *started*: 02:00 on March 3rd is shift C of
March 2nd.

**How the numbers are calculated**, per area:

- *Attainment* = actual / target of the hours with data.
- *Shift target* = target so far + average hourly target × hours left.
- *Projection* = actual + average of the last 2 hours × hours left.
- *UPH* = actual / sum of headcount over the hours (person-hours).
- *Status*: green from 95% attainment, yellow from 85%, red below.
- *Alerts*: area below green; projection below green (only while the shift is
  running); last hour 15% or more below the average of the previous hours.

### `merge`: one file from repeated exports, newest row wins

```bash
shiftpulse merge exports/ -o tracking.csv          # folder with .csv and .zip files
shiftpulse merge "exports/*.csv" -o orders.xlsx --key order_id
```

Carrier and order systems export snapshots: the same tracking code comes back
in the next export with a newer status. `merge` reads the exports from oldest
to newest (by the `YYYY-MM-DD_HH-MM-SS` timestamp in the file name, or the
file date) and keeps one row per key with the latest values. The key defaults
to the first column named like *tracking number*, *tracking*, *rastreio* or
*order id*.

Exports are aligned by column name, and the output has the union of all their
columns, in order of first appearance. A column that only shows up in a later
export (for example `delivery_attempts`) is kept, and rows from earlier exports
that don't have it get an empty value.

### `clean`: standardize text in CSV and Excel files

```bash
shiftpulse clean data/ --strip-accents --strip-symbols --upper
shiftpulse clean products.xlsx --columns "product name,city" --upper
```

Always trims and collapses spaces. Accents, symbols and case are opt-in. Cells
without letters (numbers, dates) are only trimmed. Excel workbooks keep their
sheets and formatting. Output goes to a `cleaned/` folder next to each file.

### `combine`: stack many files into one

```bash
shiftpulse combine "reports/*.xlsx" -o all.xlsx
```

Columns are matched by name, and a `source_file` column says where each row
came from.

## Use it from Python

```python
from shiftpulse import load_hourly, summarize, find_alerts, summary_message

data = load_hourly(open("hourly.csv", encoding="utf-8").read())
summary = summarize(data)  # or summarize(data, op_date="2026-03-02", shift="C")
alerts = find_alerts(summary)
print(summary_message(summary, alerts, lang="en"))
```

## Roadmap

Planned, and open for contributions (see the
[issues](https://github.com/Sewzehdev/shiftpulse/issues)):

- More languages for the messages (Spanish first).
- Send the message to Slack/Teams through an incoming webhook.
- Read legacy `.xls` files.
- Keep columns that only appear in later exports when merging.
- A small desktop or web interface for people who don't use the terminal.

## Contributing

Contributions of any size are welcome, including documentation, examples and
translations. Start with [CONTRIBUTING.md](CONTRIBUTING.md) and the issues
labeled [`good first issue`](https://github.com/Sewzehdev/shiftpulse/labels/good%20first%20issue).
Issues and pull requests can be written in English or Portuguese.

This project follows the [Contributor Covenant](CODE_OF_CONDUCT.md).

## Origin

ShiftPulse started as a set of small browser demos and is now a Python package
open to collaboration. All sample data in this repository is fictitious.

Made by [Sewzeh](https://sewzehdev.github.io) (Aline Rocha) · [MIT License](LICENSE)
