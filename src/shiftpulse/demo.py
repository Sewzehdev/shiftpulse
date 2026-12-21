"""Write the example files. All data is fictitious."""

from __future__ import annotations

import csv
import random
from pathlib import Path

AREAS = {  # area: (target per hour, people)
    "Receiving": (1000, 12),
    "Putaway": (750, 10),
    "Picking": (1500, 18),
    "Packing": (1300, 16),
    "Shipping": (1200, 14),
}


def hourly(out: Path) -> None:
    rnd = random.Random(42)
    rows = [["date", "hour", "area", "volume", "target", "headcount"]]

    def add(day: str, hour: int, factor: dict[str, float] | None = None) -> None:
        for area, (target, people) in AREAS.items():
            f = (factor or {}).get(area, 1.0)
            volume = round(target * f * rnd.uniform(0.94, 1.06))
            rows.append(
                [
                    day,
                    str(hour),
                    area,
                    str(volume),
                    str(target),
                    str(people + rnd.choice((-1, 0, 1))),
                ]
            )

    for hour in range(6, 22):  # shifts A and B
        add("2026-03-02", hour)
    for hour in (22, 23):  # shift C starts on March 2nd...
        add("2026-03-02", hour, {a: 0.97 for a in AREAS})
    for hour in range(0, 6):  # ...and its hours after midnight still belong to it
        add("2026-03-03", hour, {a: 0.97 for a in AREAS})
    for hour in range(6, 11):  # shift A of March 3rd, still running at 10:59
        slow = {"Putaway": 0.9, "Shipping": 0.8}
        if hour == 10:
            slow["Packing"] = 0.7
        add("2026-03-03", hour, slow)
    with open(out / "hourly.csv", "w", encoding="utf-8", newline="") as handle:
        csv.writer(handle).writerows(rows)


def hourly_pt_br(out: Path) -> None:
    rnd = random.Random(7)
    areas = {"Recebimento": 900, "Separação": 1400, "Embalagem": 1200, "Expedição": 1100}
    rows = [["Data", "Faixa horária", "Setor", "Realizado", "Meta", "Pessoas"]]
    for hour in range(6, 14):
        for area, target in areas.items():
            volume = round(target * rnd.uniform(0.9, 1.08))
            rows.append(
                ["09/03/2026", f"{hour:02d}:00", area, f"{volume:,}".replace(",", "."),
                 f"{target:,}".replace(",", "."), str(rnd.randint(10, 16))]
            )  # fmt: skip
    with open(out / "hourly_pt-BR.csv", "w", encoding="utf-8-sig", newline="") as handle:
        csv.writer(handle, delimiter=";").writerows(rows)


def tracking(out: Path) -> None:
    folder = out / "tracking"
    folder.mkdir(exist_ok=True)
    statuses = ["label_created", "in_transit", "out_for_delivery", "delivered"]
    states = ["SP", "RJ", "MG", "PR", "SC", "BA"]
    rnd = random.Random(3)
    progress = {f"TRK{100000 + i}": 0 for i in range(1, 13)}
    days = {
        "2026-03-01": list(progress)[:8],
        "2026-03-02": list(progress)[4:12],
        "2026-03-03": list(progress)[:4] + list(progress)[8:12],
    }
    columns = ["tracking_number", "order_id", "status", "state", "last_event"]
    for number, (day, codes) in enumerate(days.items()):
        header = (
            columns
            if number < 2
            else ["order_id", "tracking_number", "state", "status", "last_event"]
        )
        rows = [header]
        for code in codes:
            progress[code] = min(progress[code] + rnd.choice((0, 1, 1, 2)), len(statuses) - 1)
            record = {
                "tracking_number": code,
                "order_id": f"ORD-{code[3:]}",
                "status": statuses[progress[code]],
                "state": states[int(code[-1]) % len(states)],
                "last_event": f"{day} 17:{rnd.randint(0, 59):02d}",
            }
            rows.append([record[c] for c in header])
        with open(
            folder / f"export_{day}_18-00-00.csv", "w", encoding="utf-8", newline=""
        ) as handle:
            csv.writer(handle).writerows(rows)


def messy(out: Path) -> None:
    rows = [
        ["SKU", "Product name ", " Category", "City", "Qty"],
        [" a-001 ", "  Café   torrado 500g ", "Mercearia", " São Paulo ", "1.200"],
        ["a-002", "Açúcar  refinado (1kg)", "mercearia ", "Ribeirão Preto", "850"],
        ["b-010", " Detergente - limão", "Limpeza", "  Belo   Horizonte", "2.340"],
        ["b-011", "Esponja dupla-face!", "limpeza", "Florianópolis ", "1.015"],
    ]
    with open(out / "messy_products.csv", "w", encoding="utf-8", newline="") as handle:
        csv.writer(handle).writerows(rows)


def write_examples(folder: Path) -> None:
    """Write every example file into ``folder``, replacing files with the same name."""
    folder.mkdir(parents=True, exist_ok=True)
    for write in (hourly, hourly_pt_br, tracking, messy):
        write(folder)
