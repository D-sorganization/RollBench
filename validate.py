"""Compare independent measurements against a RollBench JSON export."""

import argparse
import csv
import json
import math
import statistics as stats
from pathlib import Path


def summarize(rows):
    errors = {"direction (deg)": [], "face (deg)": [], "gate speed (%)": []}
    for r in rows:
        if r["known_direction_deg"].strip():
            errors["direction (deg)"].append(
                float(r["hla"]) - float(r["known_direction_deg"])
            )
        if r["known_face_deg"].strip() and r["face"]:
            errors["face (deg)"].append(float(r["face"]) - float(r["known_face_deg"]))
        if r["independent_gate_ms"].strip() and r["gates_mps"]:
            ms = float(r["independent_gate_ms"])
            if not ms > 0:
                raise ValueError("Gate interval must be positive")
            errors["gate speed (%)"].append(
                100 * (float(r["gates_mps"]) * ms / 240 - 1)
            )
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "data",
        type=Path,
        help="Session JSON to prepare, or completed check CSV to score",
    )
    args = parser.parse_args()
    path = args.data
    if path.suffix.lower() == ".json":
        shots = json.loads(path.read_text(encoding="utf-8-sig"))
        dest = path.with_suffix(".checks.csv")
        with dest.open("x", newline="", encoding="utf-8-sig") as file:
            w = csv.DictWriter(
                file,
                fieldnames=[
                    "idx",
                    "hla",
                    "face",
                    "gates_mps",
                    "known_direction_deg",
                    "known_face_deg",
                    "independent_gate_ms",
                ],
                extrasaction="ignore",
            )
            w.writeheader()
            for shot in shots:
                if shot["source"] != "demo":
                    w.writerow(shot)
        print("Fill the last three columns as available, then run on", dest)
    else:
        with path.open(encoding="utf-8-sig", newline="") as file:
            values = summarize(csv.DictReader(file))
        for name, e in values.items():
            if e:
                sd = f"{stats.stdev(e):.3f}" if len(e) > 1 else "n/a"
                rms = math.sqrt(stats.mean(x * x for x in e))
                print(
                    f"{name:<19} n={len(e):3d}  bias={stats.mean(e):+.3f}  SD={sd}  RMSE={rms:.3f}  max absolute={max(map(abs, e)):.3f}"
                )
            else:
                print(name, "- no paired data")


if __name__ == "__main__":
    main()
