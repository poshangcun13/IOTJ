"""Create the MCD-EEG tables, numeric macros and vector figure from aggregate data."""

import json
from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
from fonts import FAMILY

root = Path(__file__).resolve().parents[1]
D = json.loads((root / "data/mcd.json").read_text(encoding="utf-8"))


def out(k, s):
    (root / "outputs/tables" / (k + ".tex")).write_text(s + "\n", encoding="utf-8")


def val(t, k, n=3, field="mean"):
    return f"{D[t][k][field]:,.{n}f}"


def ci(t, k, n=3):
    return (
        val(t, k, n)
        + " ["
        + ", ".join([val(t, k, n, x) for x in ["ci_lo", "ci_hi"]])
        + "]"
    )


def table(n, rows):
    out(n, "\n".join([" & ".join(r) + r" \\" for r in rows])[:-3])


def paired():
    rows = []
    for t, label in [("Q24_A", "M"), ("Wide_A", "W")]:
        rows.append(
            [
                label,
                *[val(t, k) for k in "SUV"],
                *[ci(t, k) for k in ["gainU", "gainV", "gainTotal"]],
                val(t, "layout_expected", 4),
                val(t, "residual", 4),
            ]
        )
    table("paired_mcd", rows)


def budgets():
    rows = []
    errors = []
    for t, label, rule in [
        ("Q16_cal", "Q16", "Own"),
        ("Q20_cal", "Q20", "Own"),
        ("Q24_cal", "Q24", "Both"),
        ("Q16_fixed", "Q16", "Common"),
        ("Q20_fixed", "Q20", "Common"),
        ("Wide_cal", "W", "Own"),
    ]:
        r = D[t]
        rows.append(
            [
                label,
                rule,
                val(t, "B", 2),
                val(t, "nominal"),
                val(t, "sent"),
                val(t, "unused"),
                *[val(t, k) for k in "RSUV"],
                val(t, "gap", 4),
                val(t, "gainU", 4),
                val(t, "gainV", 4),
            ]
        )
        if rule != "Common":
            errors.append(
                [
                    label,
                    {"Q16": "2", "Q20": "1/8", "Q24": "1/128", "W": "1"}[label],
                    f"{r['sum_sat']:,}",
                    val(t, "satRate", 5),
                    val(t, "rmse", 3),
                    val(t, "mae", 3),
                    val(t, "maximum", 3),
                    val(t, "clean_rmse", 6),
                    f"{r['step']['mean'] / 2:.8f}".rstrip("0").rstrip("."),
                ]
            )
    table("mcd_rates", rows)
    table("mcd_errors", errors)


def ranks():
    rows = []
    for x, k in [
        ("rms", "Amplitude"),
        ("mad1", "Temporal variation"),
        ("entropy", "Difference entropy"),
        ("corr", "Channel correlation"),
        ("flip", "High-word changes"),
    ]:
        row = [k]
        for y in ["gap", "gainU", "gainV", "p99"]:
            t = D["rank"]["Q24"][x + "_" + y]
            v = f"{t['rho']:.3f}"
            row.append(
                r"$\mathbf{" + v + "}$"
                if x + "_" + y in ["entropy_p99", "flip_gainV"]
                else "$" + v + "$"
            )
        rows.append(row)
    table("mcd_ranks", rows)


def macros():
    m = {}
    for key, col in [
        ("Starts", "n"),
        ("Frames", "frames"),
        ("Over", "overflow"),
        ("Mass", "tight"),
        ("Admit", "R0"),
        ("Shared", "S0"),
        ("Actual", "Atight"),
        ("Cert", "certTight"),
        ("Sat", "sat"),
        ("Total", "N"),
        ("SatP", "satPO3"),
        ("Trials", "starts"),
    ]:
        m[key] = D["Q24"]["sum_" + col]
    m.update(
        All=m["Actual"] + m["Shared"],
        Guaranteed=m["Cert"] + m["Shared"],
        Missing=m["Mass"] - m["Actual"],
        MissB=D["Q24"]["missB"],
        MissC=D["Q24"]["missC"],
        OtherSat=D["Q24"]["po8"],
        MinBudget=D["Q24_cal"]["support_min"],
        BelowLow=D["Q16_cal"]["support_below"],
        BelowWide=D["Wide_cal"]["support_below"],
        FlipLow=D["Q16_fixed"]["reversal"],
        FlipMid=D["Q20_fixed"]["reversal"],
    )
    for md, data in D["delivery"].items():
        m["Ok" + md] = data["correct"]
        assert data["wrong"] == 0 and data["starts"] == m["Trials"]
    m["Ref"] = D["delivery"]["U"]["refused"]
    m["Loss"] = D["delivery"]["V"]["loss"]
    m["Cap"] = D["delivery"]["V"]["capacity"]
    for k, tag, col, n in [
        ("Gap", "Q24", "gap", 4),
        ("GapW", "Wide", "gap", 4),
        ("A", "Q24_A", "gainV", 5),
        ("B", "Q24_B", "gainV", 5),
        ("Resid", "Q24_A", "residual", 5),
        ("RateLow", "Q16_cal minus Q24", "V", 3),
        ("RateMid", "Q20_cal minus Q24", "V", 3),
        ("RateFix", "Q16_fixed minus Q24", "V", 3),
    ]:
        m[k] = ci(tag, col, n)
    m["Pred"] = val("Q24_A", "layout_expected", 5)
    m["Worst"] = val("Q24_A", "V", 2, "low")
    m["CostLow"] = val("Q16_cal minus Q24", "sent", 2)
    m["CostMid"] = val("Q20_cal minus Q24", "sent", 2)
    m["PaidLow"] = val("Q16_fixed minus Q24", "sent", 3)
    m["PaidMid"] = val("Q20_fixed minus Q24", "sent", 3)
    m["MaxError"] = val("Q24_cal", "maximum", 2, "high")
    m["GainShare"] = (
        f"{100 * D['Q24_A']['gainU']['mean'] / D['Q24_A']['gainTotal']['mean']:.1f}"
    )
    for fld, k in [
        ("Entropy", "entropy_p99"),
        ("Flip", "flip_gainV"),
        ("Shift", "m_gap"),
    ]:
        r = D["rank"]["Q24"][k]
        a = D["rank"]["Wide"][k]
        m[fld] = f"{r['rho']:.3f}\\ [{r['lo']:.3f}, {r['hi']:.3f}]"
        m[fld + "LOO"] = f"[{r['loo_min']:.3f}, {r['loo_max']:.3f}]"
        m[fld + "W"] = f"{a['rho']:.3f}"
        m[fld + "Ties"] = int(round(r["tie_y"] * r["n"]))
        m[fld + "Reverse"] = r["discordant"]
        m[fld + "Tail"] = r["hiXloY"]
    out(
        "mcd_numbers",
        "\n".join(
            r"\newcommand{\mcd"
            + k
            + "}{"
            + (f"{v:,}" if isinstance(v, int) else v)
            + "}"
            for k, v in m.items()
        ),
    )


def figure():
    mpl.rcParams.update(
        {
            "font.family": FAMILY,
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "font.size": 8.5,
            "xtick.labelsize": 8,
            "ytick.labelsize": 8.3,
            "axes.linewidth": 0.65,
            "axes.labelpad": 2,
            "ytick.major.size": 0,
            "xtick.major.size": 2.5,
            "xtick.major.width": 0.65,
            "legend.frameon": False,
            "legend.fontsize": 8,
        }
    )
    fig, (a, b, c) = plt.subplots(
        1, 3, figsize=(7.15, 1.86), gridspec_kw={"width_ratios": [1, 0.98, 1.07]}
    )
    navy = "#204C73"
    rust = "#B04720"
    deep = "#097469"
    violet = "#77518D"

    def interval(ax, y, row, key, col, mk, lb=None):
        md, lo, hi = [row[k] for k in key]
        ax.errorbar(
            md,
            y,
            xerr=[[md - lo], [hi - md]],
            fmt=mk,
            ms=4,
            mec=col,
            mfc="white" if mk == "s" else col,
            mew=0.95,
            ecolor=col,
            elinewidth=1.2,
            capsize=2,
            label=lb,
            zorder=3,
        )

    for ax, met, unit in [
        (a, "sent", "Change in bytes per frame"),
        (b, "V", "Change in V recovery (pp)"),
    ]:
        for i, lab in enumerate(["Q16", "Q20"]):
            for k, color, sym, label, offset in [
                ("cal", navy, "o", "Own", 0.135),
                ("fixed", rust, "s", "Common", -0.135),
            ]:
                interval(
                    ax,
                    1 - i + offset,
                    D[lab + "_" + k + " minus Q24"][met],
                    ["mean", "ci_lo", "ci_hi"],
                    color,
                    sym,
                    label if not i else None,
                )
        ax.set_yticks([0, 1], ["Q20", "Q16"])
        ax.set_ylim(-0.44, 1.45)
        ax.legend(
            loc="lower center",
            bbox_to_anchor=(0.5, 1.005),
            ncol=2,
            handletextpad=0.15,
            columnspacing=0.8,
            borderaxespad=0,
        )
        ax.set_xlabel(unit)
    a.set_xticks([-60, -40, -20, 0])
    a.set_xlim(-62, 6)
    b.set_xticks([0, 1, 2, 3])
    b.set_xlim(-0.53, 3.46)
    for j, k in enumerate(["entropy_p99", "flip_gainV", "m_gap"]):
        for tag, col, sym, label, offset in [
            ("Q24", deep, "o", "Q24", 0.16),
            ("Wide", violet, "s", "Wide", -0.16),
        ]:
            interval(
                c,
                2 - j + offset,
                D["rank"][tag][k],
                ["rho", "lo", "hi"],
                col,
                sym,
                label if j == 0 else None,
            )
    c.legend(
        loc="lower center",
        bbox_to_anchor=(0.50, 1.005),
        ncol=2,
        handletextpad=0.15,
        columnspacing=0.85,
        borderaxespad=0,
    )
    c.set_yticks([2, 1, 0], ["Entropy, p99", "Changes, V − U", "m, g"])
    c.set_xlim(-0.59, 1)
    c.set_xticks([-0.5, 0, 0.5, 1])
    c.set_ylim(-0.51, 2.51)
    c.set_xlabel("Spearman ρ")
    for i, ax in enumerate([a, b, c]):
        ax.axvline(0, ls=(0, (3, 2)), lw=0.75, color="#657381", zorder=1)
        ax.grid(axis="x", linewidth=0.4, color="#dae0e6")
        ax.set_axisbelow(True)
        ax.text(
            -0.01 if i < 2 else -0.18,
            1.09,
            "(" + chr(97 + i) + ")",
            weight="bold",
            ha="right",
            va="center",
            transform=ax.transAxes,
        )
    fig.tight_layout(pad=0.20, w_pad=0.48)
    fig.savefig(
        root / "outputs/figures/mcd.pdf",
        metadata={"CreationDate": None, "ModDate": None},
        bbox_inches="tight",
        pad_inches=0.03,
    )
    fig.savefig(
        root / "outputs/figures/mcd.png", dpi=600, bbox_inches="tight", pad_inches=0.03
    )
    plt.close(fig)


if __name__ == "__main__":
    for sub in ("tables", "figures"):
        (root / "outputs" / sub).mkdir(parents=True, exist_ok=True)
    paired()
    budgets()
    ranks()
    macros()
    figure()
