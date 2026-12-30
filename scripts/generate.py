"""Regenerate all numerical macros, table bodies and figures offline."""

import csv
import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import evidence
import figure4
import plots
import reception
import schedule_stats

P = Path(__file__).resolve().parents[1]
T = P / "outputs/tables"
F = P / "outputs/figures"
D = P / "data"
for p in T, F:
    p.mkdir(parents=True, exist_ok=True)


def rows(key):
    with (D / (key + ".csv")).open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


data = json.loads((D / "results.json").read_text(encoding="utf8"))
C = data["cohorts"]
K = data["checks"]
post = json.loads((D / "test_counts.json").read_text(encoding="utf8"))
K.update(
    maps=post["maps"],
    post=post["cases"],
    accepted=sum(v for k, v in post["outcomes"].items() if k.endswith("_ok")),
    declined=sum(v for k, v in post["outcomes"].items() if k.endswith("_refusal")),
)
names = dict(T="THINGS-EEG2", A="Alljoined", O="ORHA")


def num(n):
    return f"{int(n):,}"


def pct(v, d=2):
    return f"{100 * v:.{d}f}"


def write(name, body):
    (T / (name + ".tex")).write_text(body + "\n", encoding="ascii")


def macro(k, x):
    return "\\newcommand{\\" + k + "}{" + str(x) + "}"


def table(name, lines):
    write(name, " \\\\\n".join(" & ".join(line) for line in lines))


m = [macro("ct" + k, num(v)) for k, v in K.items()]
ex = {v["condition"]: v for v in rows("examples")}
assert ex["tight"]["Coffset"] == "2" and ex["tight"]["len2"] == ex["tight"]["cap"]
assert ex["overflow"]["cap"] == ex["tight"]["cap"] and int(
    ex["overflow"]["len2"]
) > int(ex["tight"]["cap"])
m.append(macro("exampleCap", ex["tight"]["cap"]))
for key, val in ex.items():
    m.append(
        macro(
            "example" + key, val["len0"] + ", " + val["len1"] + ", and " + val["len2"]
        )
    )
summary = []
windows = []
perf = []
bound = []
udp = []
sd = []
dots = rows("points")
for k, label in names.items():
    v = C[k]
    y = [float(u["pp"]) for u in dots if u["set"] == k]
    assert len(y) == v["n"] and math.isclose(sum(y) / len(y), 100 * v["mean"])
    assert (
        sum(v[f] for f in ("both", "reserved_only", "shared_only", "neither"))
        == v["windows"]
    )
    assert v["shared_only"] == 0
    for key, n in [
        ("mean", 3),
        ("full", 2),
        ("pooled", 2),
        ("minPool", 2),
        ("maximum", 3),
        ("netS", 2),
        ("conditional", 3),
        ("late_bounded", 2),
        ("late_pooled", 2),
        ("phaseMax", 3),
    ]:
        m.append(macro("v" + k + key.replace("_", ""), pct(v[key], n)))
    m.append(macro("v" + k + "slack", int(v["slack"])))
    m.append(
        macro(
            "v" + k + "holm",
            format(v["holm"], ".7f").rstrip("0")
            if v["holm"] > 0.001
            else (r"%.2f\times10^{%s}" % (v["holm"] * 1e11, -11)),
        )
    )
    summary.append(
        [
            label,
            num(v["n"]),
            num(v["windows"]),
            pct(v["full"]),
            pct(v["pooled"]),
            pct(v["mean"], 3),
            "[" + pct(v["lo"], 3) + ", " + pct(v["hi"], 3) + "]",
            pct(v["median"], 3),
            pct(v["maximum"], 3),
            pct(v["minPool"]),
        ]
    )
    windows.append(
        [label]
        + [num(v[f]) for f in ("both", "reserved_only", "shared_only", "neither")]
    )
    perf.append(
        [label]
        + [str(v[f + "min"]) + "--" + str(v[f + "max"]) for f in ("h", "a", "B")]
        + [f"{v[c] / 8:.2f}" for c in ("reservedBits", "sentBits", "poolSentBits")]
        + [pct(v["netR"]), pct(v["netS"]), pct(v["netSd"], 3)]
    )
    ctrl = next(r for r in rows("posthoc") if r["set"] == k)
    assert int(ctrl["starts"]) == v["windows"] and int(ctrl["shared"]) == v["both"]
    bound.append(
        [label]
        + [pct(int(ctrl[f]) / v["windows"]) for f in ("unguarded", "bounded", "shared")]
        + [pct(v["late_" + f]) for f in ("still", "bounded", "pooled", "paid")]
    )
for row in rows("udp"):
    if row["run"] == "1":
        udp.append(
            [
                {"guard": "Protected", "paired": "Paired", "select": "Selection"}[
                    row["mode"]
                ]
            ]
            + [
                format(float(row[k]), "." + str(d) + "f")
                for k, d in [("sent", 3), ("cache", 2), ("p50", 1), ("p99", 1)]
            ]
            + [format(float(row["worst"]) / 1000, ".3f")]
        )
    if row["mode"] == "guard":
        m.append(
            macro(
                "peak" + ("One" if row["run"] == "1" else "Two"),
                format(float(row["worst"]) / 1000, ".3f"),
            )
        )
sched = rows("schedule")
for s, suffix in zip([sched[0], sched[-1]], ["Lo", "Hi"]):
    for k in ("pairs", "permuted"):
        m.append(macro("trace" + suffix + k, pct(float(s[k]))))
m.append(macro("widegap", pct(max(v["gap90"] for v in C.values()), 2)))
m.append(macro("phaseWorst", pct(max(v["phaseMax"] for v in C.values()), 3)))
for k, lines in [
    ("coverage", summary),
    ("membership", windows),
    ("resource", perf),
    ("bounded", bound),
    ("udp", udp),
]:
    table(k, lines)
write("numbers", "\n".join(m))
plots.setup()
plots.timeline()
plots.curve()
figure4.scalp(D, plots.save)
plots.people(C, dots)
plots.calibration(C)
evidence.render(D, macro, table, write)
reception.render(D, macro, table, write)
plots.certificate(D)
plots.outcomes(D)

schedule_stats.render()
