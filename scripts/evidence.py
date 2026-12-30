"""Render the supplementary analyses using anonymous, aggregate inputs."""

import json

import plots


def render(D, macro, table, write):
    z = json.loads((D / "evidence.json").read_text(encoding="utf8"))
    proof = json.loads((D / "radius.json").read_text(encoding="utf8"))
    codes = "TAO"
    w = z["rescue"]

    def total(k):
        return sum(w[d][k] for d in codes)

    n = total("tight")

    def fmt(n):
        return f"{n:,}"

    macros = []

    def emit(k, v):
        macros.append(macro(k, fmt(v) if isinstance(v, int) else v))

    for k, v in [
        ("ntight", n),
        ("nconf", 16 * n),
        ("nall", total("all16")),
        ("ncert", total("cert")),
        ("nactual", total("all16") - total("cert")),
        ("ntraces", z["rows"]),
        ("nprobes", z["probes"]),
        ("nseconds", z["seconds"]),
        ("nlong", z["windows"]),
    ]:
        emit(k, v)
    for tag, code in [("trunc", "old"), ("strip", "alt")]:
        a = z["matrix"][tag]
        assert all(0 <= v <= n for row in a for v in row)
        s = sum(sum(row) for row in a)
        emit(code + "ok", s)
        emit(code + "amb", 16 * n - s)
        emit(code + "cell", a[1][0])
    table(
        "rescue",
        [
            [
                d,
                fmt(w[d]["tight"]),
                fmt(w[d]["all16"]),
                fmt(w[d]["cert"]),
                f"{w[d]['residual']:.3f}",
                f"[{w[d]['lo']:.3f}, {w[d]['hi']:.3f}]",
            ]
            for d in codes
        ],
    )
    labels = proof["labels"]
    table(
        "witness",
        [
            [r"$\mathsf{" + k + "}$"] + list(map(str, row))
            for k, row in zip("ABC", labels)
        ],
    )
    p = proof["counts"]
    for k, v in [
        ("wordtests", p["pair_inputs"]),
        ("tripletests", p["triple_inputs"]),
        ("candmasks", p["independent"]["masks"]),
    ]:
        emit(k, v)
    for k in ("masks", "pairs", "correlated", "edges", "triangles"):
        emit("graph" + k, p["primary"][k])
    io = z["interop"]
    for key in ("cases", "ok", "refused", "synthetic"):
        emit("io" + key, sum(g[key] for g in io.values()))
    emit("iotrace", sum(g["cases"] - g["synthetic"] for g in io.values()))
    emit("ioper", io["R"]["cases"])
    for k in "RSU":
        emit("iopass" + k, io[k]["ok"])
        emit("iofail" + k, io[k]["refused"])
    table(
        "interop",
        [
            [
                k,
                fmt(io[k]["ok"] - io[k]["synthetic_ok"]),
                fmt(io[k]["synthetic_ok"]),
                fmt(io[k]["ok"]),
                fmt(io[k]["refused"]),
            ]
            for k in "RSU"
        ],
    )
    table(
        "timing",
        [
            [k]
            + [
                f"{z['host'][k][t][metric]:.1f}"
                for t in ("first", "replay", "audit")
                for metric in ("median", "p99")
            ]
            for k in "RS"
        ],
    )
    for name, key in [("firstTail", "first"), ("auditTail", "audit")]:
        emit(name, f"{z['host']['R'][key]['p99']:.1f}")
    drift = {(r["ds"], r["mode"]): r for r in z["drift"]}
    modes = ["fixed_fixed", "max_fixed"] + [
        f"roll{s}_{k}" for s in [1, 30] for k in ["ideal", "add1", "within"]
    ]
    words = ["Fixed", "Maximum"] + [
        str(s) + " s, " + x for s in [1, 30] for x in ["free", "extra", "inside"]
    ]
    lines = []
    for mode, word in zip(modes, words):
        a = [word]
        for d in codes:
            r = drift[d, mode]
            a.extend(
                [
                    f"{r['R'] * 100:.2f}",
                    f"{r['S'] * 100:.2f}",
                    f"{r['avg_B']:.2f}",
                    f"{r['peak']:.2f}",
                    f"{r['worst_sec']:.2f}",
                ]
            )
        lines.append(a)
    table("drift", lines)
    for d in codes:
        a = z["changes"][d]
        for k in ["min", "max", "gain"]:
            emit("rolling" + d + k, f"{a[k]:.2f}")
        for k in ["better", "worse"]:
            emit("rolling" + d + k, a[k])
        for k, mode in [("fixed", "fixed_fixed"), ("moving", "roll1_add1")]:
            r = drift[d, mode]
            emit("peak" + d + k, f"{r['peak']:.2f}")
            emit("avg" + d + k, f"{r['avg_B']:.2f}")
    emit("outlierRate", f"{100 * z['control']['recheck']:.2f}")
    for k, v in [("outlierCap", "B"), ("outlierNeed", "test99")]:
        emit(k, z["control"][v])
    write("estimates", "\n".join(macros))
    plots.matrix(z, n)
    plots.allowance(drift)
