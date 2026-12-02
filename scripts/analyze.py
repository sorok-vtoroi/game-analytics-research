"""Анализ событий Unity из ЛР3–4. Используется только стандартная библиотека."""
from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT / "data" / "raw" / "simulation_log_1795012796.csv"
FIELDS = [
    "player_id", "session_id", "timestamp", "event_type", "object_id",
    "x_position", "y_position", "reaction_time", "score"
]


def analyze(csv_path: Path) -> tuple[dict, list[dict]]:
    with csv_path.open("r", encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        if reader.fieldnames != FIELDS:
            raise ValueError("Unexpected CSV schema: " + str(reader.fieldnames))
        rows = list(reader)

    if not rows:
        raise ValueError("Empty event log")
    for line_number, row in enumerate(rows, start=2):
        if None in row or any(value is None for value in row.values()):
            raise ValueError(f"CSV line {line_number}: incomplete or extra columns")
        if not row["player_id"] or not row["session_id"] or not row["timestamp"]:
            raise ValueError(f"CSV line {line_number}: missing required identifier or timestamp")
        event_type = row["event_type"]
        if event_type not in {"hit", "miss", "move"}:
            raise ValueError(f"CSV line {line_number}: unexpected event_type {event_type!r}")
        value = row["reaction_time"]
        if event_type != "hit":
            if value:
                raise ValueError(f"CSV line {line_number}: reaction_time must be empty for {event_type}")
            continue
        if not value:
            raise ValueError(f"CSV line {line_number}: missing reaction_time for hit")
        try:
            reaction_time = float(value)
        except (TypeError, ValueError):
            raise ValueError(f"CSV line {line_number}: reaction_time must be numeric") from None
        if not math.isfinite(reaction_time) or reaction_time <= 0:
            raise ValueError(f"CSV line {line_number}: reaction_time must be finite and positive")

    counts = Counter(row["event_type"] for row in rows)
    hit_rows = [row for row in rows if row["event_type"] == "hit"]
    values = [float(row["reaction_time"]) for row in hit_rows]
    q1, _, q3 = statistics.quantiles(values, n=4, method="inclusive")
    iqr = q3 - q1
    lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    outliers = [row for row in hit_rows
                if float(row["reaction_time"]) < lower or float(row["reaction_time"]) > upper]
    clicks = counts["hit"] + counts["miss"]

    result = {
        "source": csv_path.name,
        "source_type": "real single-session Unity log",
        "players": len({row["player_id"] for row in rows}),
        "sessions": len({row["session_id"] for row in rows}),
        "events_total": len(rows),
        "hits": counts["hit"],
        "misses": counts["miss"],
        "moves": counts["move"],
        "click_accuracy_percent": round(100 * counts["hit"] / clicks, 3) if clicks else None,
        "reaction_time_unit": "seconds",
        "reaction_samples": len(values),
        "mean_seconds": round(statistics.mean(values), 3),
        "median_seconds": round(statistics.median(values), 3),
        "std_seconds_sample": round(statistics.stdev(values), 3),
        "q1_seconds": round(q1, 5),
        "q3_seconds": round(q3, 5),
        "iqr_upper_seconds": round(upper, 5),
        "outlier_count": len(outliers),
        "outlier_rule": "Tukey 1.5 * IQR, inclusive quartiles",
    }
    return result, outliers


def main() -> None:
    parser = argparse.ArgumentParser(description="Reproduce analysis of one Unity session")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    args = parser.parse_args()
    result, outliers = analyze(args.input)

    (ROOT / "results").mkdir(exist_ok=True)
    processed = ROOT / "data" / "processed"
    processed.mkdir(parents=True, exist_ok=True)
    (ROOT / "results" / "summary.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    with (processed / "outliers.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(outliers)
    with (processed / "event_counts.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["event_type", "count"])
        for typ in ("hit", "miss", "move"):
            writer.writerow([typ, result[{"hit": "hits", "miss": "misses", "move": "moves"}[typ]]])
    with (processed / "player_statistics.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["player_id", "hits", "mean_seconds", "median_seconds"])
        # This sample contains one player, per the source log.
        writer.writerow(["1", result["hits"], result["mean_seconds"], result["median_seconds"]])
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
