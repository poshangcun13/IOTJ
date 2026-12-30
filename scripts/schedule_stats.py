"""Build both schedule tables from participant-matched counts. Standard library only."""

import csv
import json
from pathlib import Path
from statistics import mean, stdev

ROOT = Path(__file__).resolve().parents[1]
CONDITIONS = [
    ("iid", "Independent"),
    ("burst2", "Burst 2"),
    ("burst4", "Burst 4"),
    ("burst8", "Burst 8"),
    ("joint0", r"Joint 0\%"),
    ("joint1", r"Joint 1\%"),
    ("joint2", r"Joint 2\%"),
    ("reorder", "Jitter"),
    ("fifo1.15", "FIFO 1.15"),
    ("fifo0.98", "FIFO 0.98"),
]
SOURCES = {"T": 8, "A": 8, "O": 35}
METRICS = [("V", 100), ("U-S", 10000), ("V-U", 10000)]


def blocks(sparse):
    phases = ["sA", "sB", "sC", "random"] if sparse else ["A", "B", "C"]
    for name, label in CONDITIONS:
        yield name, label, phases
    if not sparse:
        yield "pairs", "Paired shorts", ["pair"]
        yield "combined", "Combined", ["pair"]


def participant_rates(data, key, n):
    counts = data["success"][key]
    assert len(counts) == len(data["N"]) == n
    rows = []
    for (r, s, u, v), starts in zip(counts, data["N"]):
        total = 12 * starts
        assert 0 <= r <= total and 0 <= s <= u <= total and 0 <= v <= total
        if key.split("/")[1] in ("C", "sC"):
            assert u == v
        # Pair the counts first. Repeats share the same start denominator.
        rows.append((100 * v / total, 10000 * (u - s) / total, 10000 * (v - u) / total))
    return list(zip(*rows))


def render():
    (ROOT / "outputs/tables").mkdir(parents=True, exist_ok=True)
    data = json.loads((ROOT / "data/reception.json").read_text(encoding="utf8"))
    assert data["repeats"] == 12
    used = set()
    records = []
    reversals = set()
    differences = []
    for section, sparse in [("third", False), ("quarter", True)]:
        lines = []
        for number, (condition, label, phases) in enumerate(blocks(sparse)):
            if number == len(CONDITIONS):
                lines.append(r"\midrule")
            elif 0 < number < len(CONDITIONS):
                lines.append(r"\addlinespace[1.65pt]")
            for j, ph in enumerate(phases):
                key = condition + "/" + ph
                assert key not in used
                used.add(key)
                first = (
                    label
                    if len(phases) == 1
                    else (
                        r"\multirow{" + str(len(phases)) + "}{*}{" + label + "}"
                        if j == 0
                        else ""
                    )
                )
                row = [first, {"random": "Random", "pair": "A+B"}.get(ph, ph[-1])]
                for d, n in SOURCES.items():
                    p = data["primary"][d]
                    measures = participant_rates(p, key, n)
                    if sparse and condition == "fifo0.98" and ph != "random":
                        ref = participant_rates(p, condition + "/" + ph[-1], n)[0]
                        differences.append(
                            mean(a - b for a, b in zip(ref, measures[0]))
                        )
                    for (metric, scale), vals in zip(METRICS, measures):
                        avg, sd = mean(vals), stdev(vals)
                        if metric == "V-U":
                            reversals.update(
                                (d, idx, key)
                                for idx, value in enumerate(vals)
                                if value < 0
                            )
                        records.append(
                            [
                                section,
                                condition,
                                ph,
                                d,
                                n,
                                metric,
                                "percent" if scale == 100 else "bp",
                                avg,
                                sd,
                                min(vals),
                                max(vals),
                                sum(x < 0 for x in vals),
                                sum(x == 0 for x in vals),
                            ]
                        )
                        row.append(f"{avg:.2f}" + r"\,$\pm$\," + f"{sd:.2f}")
                lines.append(" & ".join(row) + r" \\")
        lines[-1] = lines[-1][:-3]  # The parent tabular terminates its final row.
        (ROOT / "outputs/tables" / ("schedule_" + section + ".tex")).write_text(
            "\n".join(lines) + "\n", encoding="utf8"
        )
    assert len(used) == 72 and all(
        set(p["success"]) == used for p in data["primary"].values()
    )
    assert len(records) == 648
    assert len(reversals) == 13 and len({(d, i) for d, i, k in reversals}) == 2
    assert all(d == "O" and k.split("/")[1] in ("B", "sB") for d, i, k in reversals)
    assert len(differences) == 9 and min(differences) > 0
    assert (round(min(differences), 3), round(max(differences), 3)) == (0.021, 0.241)
    return records


if __name__ == "__main__":
    values = render()
    with (ROOT / "outputs/schedule_statistics.csv").open(
        "w", newline="", encoding="utf-8-sig"
    ) as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "table",
                "condition",
                "short_schedule",
                "source",
                "n",
                "metric",
                "unit",
                "mean",
                "sample_sd",
                "minimum",
                "maximum",
                "negative_count",
                "zero_count",
            ]
        )
        writer.writerows(values)
    print("Wrote both schedule tables and", len(values), "mean and sample SD pairs.")
