"""Rebuild paired estimates and figures from anonymous per-person counts."""

import json

import numpy as np
import plots


def ci(v):
    v = np.asarray(v, dtype=float)
    n = v.size
    draws = np.random.default_rng(28032).integers(0, n, (20000, n))
    return v.mean(), *np.percentile(v[draws].mean(axis=1), [2.5, 97.5])


def render(D, macro, table, write):
    z = json.loads((D / "reception.json").read_text(encoding="utf8"))
    old = json.loads((D / "evidence.json").read_text(encoding="utf8"))
    R, S, U, V = range(4)
    reps = z["repeats"]
    cases = z["matched"]
    e = {k: np.asarray(v) for k, v in z["external"].items()}
    m = []
    rows = []
    ic = {}
    rates = {}

    def emit(k, v):
        m.append(macro(k, v))

    def num(k, x):
        emit(k, f"{int(x):,}")

    def interval(x, d=3):
        v, lo, h = ci(x)
        return f"{v:.{d}f} [{lo:.{d}f}, {h:.{d}f}]"

    totals = sum(r["tight"] for r in old["rescue"].values())
    assert sum(cases.values()) == totals
    assert old["matrix"]["trunc"][1][0] == cases["Uonly"] + cases["both"]
    assert old["matrix"]["strip"][1][0] == cases["Vonly"] + cases["both"]
    for key, k in [
        ("Uonly", "onlyU"),
        ("Vonly", "onlyV"),
        ("both", "crossBoth"),
        ("neither", "crossNeither"),
    ]:
        num(k, cases[key])
    table(
        "crossover",
        [
            [r"U unique", f"{cases['both']:,}", f"{cases['Uonly']:,}"],
            [r"U ambiguous", f"{cases['Vonly']:,}", f"{cases['neither']:,}"],
        ],
    )
    # Exhaust every high word for the channel-level counterexample.
    s = np.arange(1024)
    b = s[s // 64 == 0]
    c = (b - 3) % 1024
    x = (c % 16) ^ (c // 64)
    mid = (c // 16) % 4
    orig = x + 16 * ((c // 64) % 2) + 32 * (mid % 2)
    alt = x + 16 * mid
    assert list(b[orig == orig[0]]) == [0] and list(b[alt == alt[0]]) == [0, 53]
    for key in "TAO":
        p = z["primary"][key]
        N = np.array(p["N"])
        gap = np.mean(100 * np.array(p["full"]) / N)
        assert abs(gap - old["rescue"][key]["gap"]) < 1e-10
        rates[key] = {
            n: 100 * np.array(q) / (N[:, None] * reps) for n, q in p["success"].items()
        }
        assert all(
            np.array_equal(t[:, U], t[:, V])
            for n, t in rates[key].items()
            if n.endswith("/C")
        )
    rates["E"] = {
        "iid/A": 100
        * np.stack([e["received" + k] for k in "RSUV"], axis=1)
        / (reps * e["N"][:, None])
    }
    for key in "TAOE":
        y = rates[key]["iid/A"]
        assert np.array_equal(y[:, R], y[:, V]) and np.all(y[:, U] >= y[:, S])
        u, v, w = y[:, U] - y[:, S], y[:, V] - y[:, U], y[:, V] - y[:, S]
        ic[key] = [ci(u), ci(v)]
        g = (
            (100 * e["tight"] / e["N"]).mean()
            if key == "E"
            else old["rescue"][key]["gap"]
        )
        pred = g * 0.98**3 * 0.1 * 0.9**2
        rows.append(
            [
                key,
                *[f"{x:.3f}" for x in y.mean(axis=0)[1:]],
                interval(u),
                interval(v),
                interval(w),
                f"{pred:.4f}",
                f"{v.mean() - pred:+.4f}",
            ]
        )
        emit("share" + key, f"{100 * u.mean() / w.mean():.1f}")
        emit("layout" + key, f"{v.mean():.4f}")
        if key != "E":
            emit(
                "burst" + key,
                f"{(rates[key]['burst8/A'][:, V] - rates[key]['burst8/A'][:, U]).mean():.4f}",
            )
            full = np.asarray(z["primary"][key]["full"])
            ix = full > 0
            num("nonempty" + key, ix.sum())
            for i, k in [(U, "U"), (V, "V")]:
                received = np.array(z["primary"][key]["success"]["iid/A"])
                conditional = (received[ix, i] - received[ix, S]) / (reps * full[ix])
                emit("cond" + key + k, f"{100 * conditional.mean():.2f}")
    table("paired", rows)
    names = [
        "iid",
        "burst2",
        "burst4",
        "burst8",
        "joint0",
        "joint1",
        "joint2",
        "reorder",
        "pairs",
        "fifo1.15",
        "fifo0.98",
        "combined",
    ]
    tags = [
        "Independent",
        "Burst 2",
        "Burst 4",
        "Burst 8",
        r"Joint 0\%",
        r"Joint 1\%",
        r"Joint 2\%",
        "Jitter",
        "Paired shorts",
        "FIFO 1.15",
        "FIFO 0.98",
        "Combined",
    ]
    trace = []
    for name, tag in zip(names, tags):
        line = [tag]
        for d in "TAO":
            key = name + ("/pair" if name in ["pairs", "combined"] else "/A")
            v = rates[d][key].mean(axis=0)
            for i, mode in enumerate("RS"):
                oldval = next(
                    x["on_time_eligible"]
                    for x in old["network"]
                    if x["mode"] == mode and x["name"] == name and x["ds"] == d
                )
                assert abs(v[i] - 100 * oldval) < 1e-9
            line.extend(f"{x:.3f}" for x in v)
            if name == "fifo0.98":
                emit("busy" + d, f"{v[V]:.3f}")
        trace.append(line)
    table("network", trace)
    # The condition labels and short positions form a separate matched comparison.
    grant = []
    for sh, lab in zip(
        ["A", "B", "C", "sA", "sB", "sC", "random"],
        ["A", "B", "C", "A", "B", "C", "Random"],
    ):
        line = ["1/3" if len(sh) == 1 else "1/4", lab]
        for d in "TAO":
            y = rates[d]["iid/" + sh]
            diff = y[:, V] - y[:, U]
            line.append(f"{diff.mean():.4f}")
            if d == "O" and sh == "B":
                assert sum(diff < 0) == 1
        grant.append(line)
    table("phases", grant)
    n = e["N"]
    r = 100 * e["R"] / n
    s = 100 * e["S"] / n
    g = r - s
    assert (e["cert"] <= e["actual"]).all() and (e["actual"] <= e["tight"]).all()
    assert np.array_equal(e["V16"], e["S"] + e["actual"]) and np.array_equal(
        e["R"] - e["S"], e["tight"]
    )
    worst = np.argmin(s)
    for k, x in [
        ("extRecords", z["files"]),
        ("extN", len(n)),
        ("extStarts", sum(n)),
        ("extEach", n[0]),
        ("extFull", sum(e["tight"])),
        ("extAll", sum(e["actual"])),
        ("extCert", sum(e["cert"])),
        ("extNinety", sum(s < 90)),
        ("extHalf", sum(s < 50)),
        ("extWorstAll", e["V16"][worst]),
        ("extWorstS", e["S"][worst]),
        ("extWorstR", e["R"][worst]),
        ("extCap", e["cap"][worst]),
        ("extFrames", e["full"][worst]),
        ("primCases", z["primary_cases"]),
        ("extCases", z["external_cases"]),
        ("primRefused", z["primary_refused"]),
        ("extRefused", z["external_refused"]),
    ]:
        num(k, x)
    assert e["full"][worst] == n[worst] + 2 and e["S"][worst] == 0
    emit("extGapMean", f"{g.mean():.2f}")
    for key, x in [
        ("extRes", r),
        ("extShared", s),
        ("extGap", g),
        ("extRobust", 100 * e["V16"] / n),
    ]:
        emit(key, interval(x, 2))
    for key, x in [
        ("extMedian", np.median(s)),
        ("extMedGap", np.median(g)),
        ("extMin", min(s)),
        ("extMaxRun", max(e["worstS"])),
        ("extMeanRun", np.mean(e["worstS"])),
        ("extSD", np.std(g, ddof=1)),
        ("extHW", (ci(g)[2] - ci(g)[1]) / 2),
    ]:
        emit(key, f"{x:.2f}")
    write("reception", "\n".join(m))
    plots.increments(ic, z, rates)
    plots.external(r, s)
