"""Matplotlib plots for the three-frame gateway. No external graphic edits."""

from pathlib import Path

import matplotlib as mpl
import numpy as np
from figure4 import read
from fonts import FAMILY
from matplotlib import font_manager
from matplotlib import pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import NullLocator

BLUE = "#1f77b4"
RED = "#c74725"
GREEN = "#26814b"
names = ["THINGS-EEG2", "Alljoined", "ORHA"]
cols = ["(a) THINGS-EEG2", "(b) Alljoined", "(c) ORHA"]


def setup():
    # Refuse silent substitution if the font is missing on the build machine.
    for style in ["normal", "italic"]:
        for weight in ["normal", "bold"]:
            prop = font_manager.FontProperties(
                family=FAMILY, style=style, weight=weight
            )
            face = font_manager.findfont(prop, fallback_to_default=False)
            assert font_manager.get_font(face).family_name == FAMILY
    mpl.rcParams.update(
        {
            "font.family": FAMILY,
            "font.size": 8.6,
            "axes.titlesize": 9.1,
            "axes.titleweight": "normal",
            "axes.titlepad": 3,
            "axes.labelsize": 8.9,
            "axes.labelpad": 2,
            "axes.linewidth": 0.65,
            "axes.edgecolor": "black",
            "axes.facecolor": "white",
            "figure.facecolor": "white",
            "axes.axisbelow": True,
            "xtick.labelsize": 8.1,
            "ytick.labelsize": 8.1,
            "xtick.major.pad": 2,
            "ytick.major.pad": 2,
            "xtick.direction": "in",
            "ytick.direction": "in",
            "xtick.major.size": 3,
            "ytick.major.size": 3,
            "xtick.major.width": 0.6,
            "ytick.major.width": 0.6,
            "ytick.right": True,
            "xtick.top": True,
            "grid.linewidth": 0.4,
            "grid.linestyle": ":",
            "grid.color": "0.74",
            "legend.frameon": False,
            "legend.fontsize": 8.15,
            "legend.handletextpad": 0.38,
            "legend.handlelength": 1.65,
            "legend.columnspacing": 1.1,
            "legend.borderaxespad": 0.25,
            "legend.borderpad": 0.18,
            "legend.labelspacing": 0.24,
            "lines.linewidth": 1.05,
            "lines.markersize": 4.2,
            "mathtext.fontset": "custom",
            "mathtext.rm": FAMILY,
            "mathtext.it": FAMILY + ":italic",
            "mathtext.bf": FAMILY + ":bold",
            "mathtext.cal": FAMILY,
            "mathtext.sf": FAMILY,
            "mathtext.tt": FAMILY,
            "mathtext.fallback": None,
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "pdf.use14corefonts": False,
            "savefig.bbox": "tight",
            "savefig.pad_inches": 0.023,
        }
    )


def save(fig, name):
    root = Path(__file__).resolve().parents[1]
    fig.savefig(
        root / "outputs/figures" / (name + ".pdf"),
        dpi=600,
        bbox_inches="tight",
        pad_inches=0.023,
        metadata={"Creator": "Matplotlib", "CreationDate": None, "ModDate": None},
    )
    plt.close(fig)


def timeline():
    """Exhaust the six-bit example and all B-to-C translations."""
    x = np.arange(64)
    words = (x[:, None] + np.arange(3)) % 64
    B, C = words[:, 1], words[:, 2]
    fields = np.column_stack([B >> 4, (B >> 2) & 3, (C ^ (C >> 4)) & 3, (C >> 4) & 1])
    bits = np.column_stack(
        [(fields[:, j] >> b) & 1 for j, w in enumerate([2, 2, 2, 1]) for b in range(w)]
    )
    match = np.column_stack(
        [np.ones(64, bool), np.logical_and.accumulate(bits == bits[14], axis=1)]
    )
    counts = match.sum(axis=0)
    assert counts.tolist() == [64, 32, 16, 8, 4, 3, 2, 1]
    assert x[match[:, 4]].tolist() == [11, 12, 13, 14] and x[match[:, 6]].tolist() == [
        11,
        14,
    ]
    # Count individual words with another word in the same received class.
    # B supplies the high four bits, C its two XOR bits and optional parity.
    d, b = np.indices((64, 64))
    c = (b + d) % 64
    label = 4 * (b // 4) + ((c % 4) ^ (c // 16))
    protected = 2 * label + ((c // 16) % 2)

    def multiple(keys):
        return np.array([np.bincount(v)[v] > 1 for v in keys])

    mask = multiple(label)
    assert not multiple(protected).any()
    assert mask.sum() == 384 and np.array_equal(
        mask.sum(axis=1), 8 * (np.arange(64) % 4 != 0)
    )

    # Adjacent panels share a border. Only the two outside y axes carry
    # conventional ticks. The interior scales are labelled in the plot.
    f, axes = plt.subplots(
        1,
        4,
        figsize=(7.14, 1.96),
        gridspec_kw={
            "wspace": 0,
            "hspace": 0,
            "width_ratios": [1.13, 0.89, 1.02, 1.02],
        },
    )
    f.subplots_adjust(left=0.037, right=0.955, bottom=0.185, top=0.897)
    a, h, t, p = axes
    titles = [
        "(a) Matching origins",
        "(b) Candidate high words",
        "(c) Bits by origin",
        "(d) Ambiguity before parity",
    ]
    for i, (ax, title) in enumerate(zip(axes, titles)):
        ax.set_title(title, fontsize=8.65, pad=2.6)
        ax.tick_params(axis="x", pad=1.4, labelsize=7.85, length=2.1)
        ax.tick_params(axis="y", pad=1.4, labelsize=7.85, length=2.1)
        if i:
            ax.spines["left"].set_visible(False)
        if i < 3:
            ax.tick_params(right=False)
        ax.xaxis.set_label_coords(0.5, -0.104)
    for left, right in zip(axes[:-1], axes[1:]):
        assert np.isclose(left.get_position().x1, right.get_position().x0)
    styles = {
        14: (BLUE, "o", "-"),
        13: ("#616b73", "^", ":"),
        12: ("#737d87", "v", "-."),
        11: (RED, "s", "--"),
    }
    # One mark per compatible origin. Right-hand labels count the marks.
    xx, j = np.where(match)
    other = ~np.isin(xx, [11, 14])
    a.scatter(xx[other], j[other], s=1.47, c="#465768", lw=0)
    for i in [11, 14]:
        col, m, ls = styles[i]
        jj = np.flatnonzero(match[i])
        a.plot(
            np.full(len(jj), i),
            jj,
            ls=ls,
            marker=m,
            color=col,
            lw=0.74,
            ms=1.68,
            mew=0,
            mfc=col,
        )
    a.set(
        xlim=(-2.2, 78),
        ylim=(-0.55, 7.55),
        xticks=[0, 16, 32, 48, 63],
        yticks=np.arange(8),
        ylabel="Bytes read",
        xlabel=r"Initial high word $x_{\mathrm{A}}$",
    )
    a.yaxis.labelpad = 1.6
    for j, count in enumerate(counts):
        a.hlines(j, -2.2, 64.5, lw=0.4, color=".75", ls=":", zorder=0)
        a.text(76.7, j, "n = " + str(count), ha="right", va="center", fontsize=7.2)
    for i, off in [(11, -11.5), (14, 12)]:
        q = np.flatnonzero(match[i])[-1]
        a.annotate(
            str(i),
            xy=(i, q),
            xytext=(off, 0),
            textcoords="offset points",
            color=styles[i][0],
            ha="center",
            va="center",
            fontsize=7.6,
            arrowprops={"arrowstyle": "-", "lw": 0.57, "color": styles[i][0]},
        )

    h.hlines(16, -0.10, 2.17, colors=".4", ls=":", lw=0.75)
    for i, (col, m, ls) in styles.items():
        h.plot(
            np.arange(3),
            words[i],
            ls=ls,
            marker=m,
            mfc="white",
            mec=col,
            color=col,
            ms=3.75,
        )
    for i in range(11, 17):
        h.text(-0.147, i, str(i), ha="right", va="center", fontsize=7.9)
    h.set(
        xticks=range(3),
        xticklabels=["A", "B", "C"],
        xlim=(-0.425, 2.18),
        ylim=(10.57, 16.74),
        yticks=[],
        xlabel="Frame",
    )
    h.text(0.73, 16.1, "Carry threshold", ha="center", va="bottom", fontsize=7.7)
    h.grid(axis="x")

    for i, (col, m, ls) in styles.items():
        row = bits[i]
        offset = i - 11
        t.stairs(
            offset + 0.54 * row, np.arange(8) - 0.5, baseline=None, color=col, lw=1.1
        )
        t.text(
            -0.65, offset + 0.27, str(i), ha="right", va="center", fontsize=8, color=col
        )
        for j, v in enumerate(row):
            t.text(
                j,
                offset + 0.27,
                str(v),
                ha="center",
                va="center",
                color=col,
                fontsize=7.8,
            )
        if i != 14:
            j = np.flatnonzero(row != bits[14])[0]
            t.plot(j, offset + 0.54 * row[j], marker="x", mew=1.05, ms=4.1, c="k")
    t.set(
        xticks=np.arange(7),
        xticklabels=["B1", "B2", "B3", "B4", "C1", "C2", "C3"],
        xlim=(-1.375, 6.62),
        ylim=(-0.23, 3.81),
        yticks=[],
        xlabel="Received byte",
    )
    for j in [3.5, 5.5]:
        t.axvline(j, lw=0.62, color=".3", ls=":")

    p.scatter(b[mask], d[mask], s=1.36, color="#3b607a", lw=0, marker="o")
    for i in [11, 14]:
        col, m, ls = styles[i]
        p.plot(i + 1, 1, m, mfc=col, mec="white", mew=0.35, ms=3.48)
    p.set(
        xticks=[0, 16, 32, 48, 63],
        yticks=[0, 16, 32, 48, 63],
        xlim=(-2.65, 65),
        ylim=(-2.4, 65.2),
        xlabel=r"High word $x_{\mathrm{B}}$",
        ylabel=r"B to C shift $\Delta$",
    )
    p.yaxis.set_label_position("right")
    p.yaxis.tick_right()
    p.yaxis.labelpad = 2.1
    p.grid()
    save(f, "timeline")


def curve():
    # Conditional gains per otherwise admissible full-base start with all bases.
    p = np.linspace(0.0, 1.0, 1201)
    change = p * (1 - p) ** 2
    joint = (1 - p) ** 2 * (1 + 2 * p)
    receiver = joint - change
    share = p / (1 + 2 * p)
    assert np.allclose(receiver, (1 + p) * (1 - p) ** 2)
    assert np.isclose(change.max(), 4 / 27) and np.isclose(share[120], 1 / 12)
    f, (a, b) = plt.subplots(2, 1, sharex=True, figsize=(3.50, 3.19))
    f.subplots_adjust(left=0.156, right=0.976, top=0.957, bottom=0.14, hspace=0.16)
    a.plot(p, joint, color=BLUE, label="Joint (V − S)")
    a.plot(p, receiver, "--", color=RED, label="Receiver (U − S)")
    a.set(
        ylim=(-0.043, 1.047), yticks=[0, 0.25, 0.5, 0.75, 1], ylabel="Conditional gain"
    )
    a.legend(loc="upper right", fontsize=8.05)
    b.plot(p, change, color=BLUE, label="Layout (V − U)")
    b.plot(p[:-1], share[:-1], color=RED, ls="--", label="Share of joint gain")
    b.plot(1, 1 / 3, marker="o", mfc="white", mec=RED, ms=4)
    b.plot(1 / 3, 4 / 27, marker="o", mfc="white", mec=BLUE)
    b.annotate(
        "4/27",
        (1 / 3, 4 / 27),
        xytext=(2, -12),
        textcoords="offset points",
        ha="center",
        fontsize=8,
    )
    b.set(
        xlim=(-0.012, 1.017),
        ylim=(-0.018, 0.363),
        yticks=[0, 0.1, 0.2, 0.3],
        xticks=np.arange(6) / 5,
        ylabel="Gain or share",
        xlabel=r"Enhancement erasure probability $p_e$",
    )
    b.legend(loc="upper left", fontsize=8.05)
    for ax, top in [(a, 1.03), (b, 0.223)]:
        ax.vlines(0.1, 0, top, color=".42", lw=0.68, ls=":", zorder=0)
        ax.grid(axis="y")
    a.plot(0.1, joint[120], "o", mfc="white", mec=BLUE, ms=3.9)
    a.plot(0.1, receiver[120], "s", mfc="white", mec=RED, ms=3.5)
    a.text(0.11, 0.10, "0.10", fontsize=7.8)
    save(f, "gainlaw")


def matrix(z, n):
    """All sixteen reception patterns plus within-person discordances."""
    base = Path(__file__).resolve().parents[1] / "data"
    counts = read(base, "comparisons")["counts"]
    a0, b0 = [np.asarray(z["matrix"][k]) for k in ["trunc", "strip"]]
    special = list(zip(*np.where((a0 != n) | (b0 != n))))
    assert special == [(0, 1), (1, 0), (2, 0)] and n == 3938
    f, (a, b) = plt.subplots(
        2, 1, figsize=(3.51, 3.47), gridspec_kw={"height_ratios": [1, 1.24]}
    )
    f.subplots_adjust(left=0.176, right=0.981, top=0.935, bottom=0.121, hspace=0.41)
    y = np.arange(4)[::-1]
    u, v = [np.array([m[i, j] for i, j in special] + [n]) for m in (a0, b0)]
    a.hlines(y, u, v, lw=0.9, colors=".35")
    a.plot(u, y, "o", ms=5.7, mfc="white", mew=1.05, mec=BLUE, label="U")
    a.plot(v, y, "x", ms=4, mew=1.03, c=RED, label="V")
    a.set(
        yticks=y,
        yticklabels=["A / B", "B / A", "C / A", "Other 13"],
        xlim=(-125, 4110),
        ylim=(-0.53, 3.53),
        xticks=[0, 1000, 2000, 3000, 3938],
        xlabel="Unique starts per pattern",
    )
    a.set_title("(a) Short / erased phase", loc="left", pad=4)
    a.legend(
        loc="lower right",
        bbox_to_anchor=(1.03, 1.004),
        ncol=2,
        handlelength=0.85,
        columnspacing=0.7,
    )
    a.grid(axis="x")
    off = np.array([0, 1, 3, 10, 30, 100, 180])
    # The plotted scale displays true zero counts as well as the largest gain.
    b.set_yscale("function", functions=(np.log1p, np.expm1))
    b.set(
        ylim=(-0.24, 240),
        xlim=(-0.95, 22.1),
        xticks=[0, 4, 8, 12, 16, 20],
        ylabel="V only",
        xlabel="U only",
    )
    b.set_yticks(off, [str(k) for k in off])
    xx = np.linspace(0, 22.1, 300)
    b.plot(xx, xx, color=".3", ls="--", lw=0.8)
    p = 0
    for d, col, m in zip("TAO", [BLUE, GREEN, RED], ["o", "s", "^"]):
        x1, y1 = np.array(counts[d])[:, 3:].T
        points, rep = np.unique(np.c_[x1, y1], axis=0, return_counts=True)
        b.scatter(
            *points.T,
            facecolor="none",
            edgecolor=col,
            marker=m,
            s=15 + 8 * (rep - 1),
            lw=0.85,
            label=d,
        )
        p += int((x1 > y1).sum())
    assert p == 1
    b.set_title("(b) Short B, erased A", loc="left", pad=4)
    b.legend(
        loc="lower right",
        bbox_to_anchor=(1.025, 1.004),
        ncol=3,
        columnspacing=0.65,
        handletextpad=0.1,
        fontsize=7.9,
        handlelength=1.2,
    )
    b.annotate(
        "(21, 13)",
        (21, 13),
        xytext=(-4, -10),
        ha="right",
        textcoords="offset points",
        fontsize=7.9,
    )
    b.grid(axis="y")
    save(f, "ambiguity")


def people(C, dots):
    # Stagger only vertically, preserving all measured x positions.
    f, ax = plt.subplots(figsize=(3.48, 2.14))
    f.subplots_adjust(left=0.24, right=0.98, bottom=0.20, top=0.97)
    group = []
    levels = [2, 1, 0]
    for d, y in zip("TAO", levels):
        a = np.array([float(v["pp"]) for v in dots if v["set"] == d])
        group.append(a)
        pts = []
        for x in a:
            for dy in [0, 0.106, 0.212, 0.318]:
                if all(abs(x - xx) > 0.031 or abs(dy - yy) > 0.10 for xx, yy in pts):
                    break
            else:
                raise ValueError("Point overlap")
            pts.append((x, dy))
        ax.scatter(
            a,
            [y + 0.164 + j for x, j in pts],
            s=9.7,
            facecolor="white",
            edgecolor=BLUE,
            lw=0.78,
            zorder=4,
        )
        v = C[d]
        ax.errorbar(
            100 * v["mean"],
            y - 0.26,
            xerr=[[100 * (v["mean"] - v["lo"])], [100 * (v["hi"] - v["mean"])]],
            fmt="D",
            ms=3.45,
            capsize=2.1,
            color=RED,
            zorder=5,
        )
    ax.boxplot(
        group,
        positions=levels,
        widths=0.16,
        orientation="horizontal",
        manage_ticks=False,
        whis=1.5,
        showfliers=False,
        medianprops=dict(color="k", lw=0.85),
        zorder=2,
        whiskerprops=dict(lw=0.62),
        capprops=dict(lw=0.62),
        boxprops=dict(lw=0.68),
    )
    ax.set(
        yticks=levels,
        yticklabels=[f"{nm}\n(n = {len(g)})" for nm, g in zip(names, group)],
        xticks=np.arange(0, 1.7, 0.4),
        xlim=(-0.05, 1.67),
        ylim=(-0.5, 2.59),
        xlabel="Paired coverage loss (pp)",
    )
    ax.grid(axis="x")
    ax.axvline(0, lw=0.55, c=".5", ls="--")
    save(f, "people")


def external(r, s):
    f, (top, bot) = plt.subplots(
        2,
        1,
        figsize=(3.49, 2.55),
        sharex=True,
        gridspec_kw={"height_ratios": [1.65, 1]},
    )
    f.subplots_adjust(left=0.16, right=0.974, bottom=0.16, top=0.967, hspace=0.12)
    order = np.argsort(s, kind="stable")
    t = np.arange(1, len(s) + 1)
    top.vlines(t, s[order], r[order], color=".5", lw=0.62)
    top.plot(t, r[order], "o", ms=2.8, mfc="white", mec=BLUE, mew=0.7, label="Reserved")
    top.plot(t, s[order], "x", ms=3.4, color=RED, mew=0.72, label="Shared")
    top.set(ylabel="Coverage (%)", ylim=(-5, 106), yticks=[0, 25, 50, 75, 100])
    top.legend(loc="lower right", ncol=2, handlelength=1)
    bot.bar(t, (r - s)[order], width=0.86, color=BLUE)
    bot.set(
        xlim=(-1.2, len(s) + 2),
        xticks=[1, 20, 40, 60, 80, 100],
        ylim=(0, 105),
        yticks=[0, 50, 100],
        ylabel="Loss (pp)",
        xlabel="Rank by shared coverage",
    )
    for ax in (top, bot):
        ax.grid(axis="y")
    save(f, "external")


def calibration(C):
    """At each rank use the very same people and the same input windows."""
    base = Path(__file__).resolve().parents[1] / "data"
    values = read(base, "comparisons")["calibration"]
    f, axes = plt.subplots(
        3,
        3,
        figsize=(7.17, 3.74),
        sharex="col",
        gridspec_kw={"height_ratios": [1.07, 1.07, 0.90]},
    )
    f.subplots_adjust(
        left=0.078, right=0.996, top=0.915, bottom=0.108, wspace=0.21, hspace=0.13
    )
    for i, (k, title) in enumerate(zip("TAO", cols)):
        a, b, c = axes[:, i]
        a.set_title(title)
        ticks = ["90", "95", "99", "100"]
        x = np.arange(4)
        cap, r, s, n = np.array(values[k]).transpose(2, 0, 1)
        for j, rank in enumerate(ticks):
            assert np.allclose(
                [cap[:, j].mean(), (r / n)[:, j].mean(), (s / n)[:, j].mean()],
                [C[k][v + rank] for v in ["B", "r", "s"]],
            )
        for ax, data, co, marker in [
            (a, 100 * s / n, RED, "s"),
            (b, 100 * (r - s) / n, GREEN, "^"),
            (c, cap, "#69418f", "D"),
        ]:
            ax.plot(
                x,
                data.T,
                lw=0.47,
                c=".71",
                marker=".",
                ms=1.85,
                mew=0.28,
                alpha=0.83,
                zorder=1,
            )
            ax.plot(
                x,
                data.mean(axis=0),
                color=co,
                marker=marker,
                lw=1.14,
                mew=0.8,
                ms=3.6,
                label="Shared" if ax == a else "Mean",
                zorder=4,
            )
            ax.grid(axis="y")
            ax.set_xlim(-0.136, 3.136)
            ax.set_xticks(x, ticks)
        a.plot(
            x,
            100 * (r / n).mean(axis=0),
            color=BLUE,
            ls="--",
            marker="o",
            mfc="white",
            ms=4.5,
            mew=0.95,
            lw=1.06,
            label="Reserved",
            zorder=3,
        )
        a.set(ylim=(39, 103), yticks=[40, 60, 80, 100])
        b.set(ylim=(-0.45, 10.1), yticks=[0, 2, 4, 6, 8, 10])
        c.margins(y=0.12)
        c.yaxis.set_major_locator(mpl.ticker.MaxNLocator(nbins=4, integer=True))
        if i < 2:
            a.tick_params(labelright=False)
        c.tick_params(axis="y", labelsize=7.85)
    axes[0, 0].set_ylabel("Coverage (%)")
    axes[1, 0].set_ylabel("Loss (pp)")
    axes[2, 0].set_ylabel("Base cap (bytes)")
    axes[0, 0].legend(
        loc="lower right", ncol=2, fontsize=7.75, handlelength=1.45, columnspacing=0.85
    )
    axes[2, 1].set_xlabel("Calibration percentile")
    save(f, "calibration")


def certificate(d):
    primary = read(d, "comparisons")["counts"]
    e = read(d, "reception")["external"]
    ref = read(d, "evidence")["rescue"]
    f, axes = plt.subplots(2, 2, sharex=True, sharey=True, figsize=(3.55, 2.96))
    left, right = 0.110, 0.985
    mid = (left + right) / 2
    bottom, top = 0.147, 0.879
    f.subplots_adjust(
        left=left, right=right, bottom=bottom, top=top, hspace=0.248, wspace=0.082
    )
    for i, (ax, k) in enumerate(zip(axes.flat, "TAOE")):
        if k == "E":
            q = np.asarray([e[n] for n in ("tight", "actual", "cert")]).T
        else:
            q = np.array(primary[k])[:, :3]
            assert list(q.sum(0)) == [ref[k][n] for n in ("tight", "all16", "cert")]
        z = q[q[:, 0] > 0]
        assert np.all(z[:, 2] <= z[:, 1]) and np.all(z[:, 1] <= z[:, 0])
        n, a, c = z.T
        x = 100 * a / n
        y = 100 * c / n
        ax.set_xscale("log")
        ax.vlines(n, y, x, colors=".69", lw=0.52, zorder=1)
        ax.scatter(
            n,
            x,
            facecolors="none",
            edgecolors=BLUE,
            marker="o",
            s=15,
            lw=0.83,
            label="Recorded input",
            zorder=3,
        )
        ax.scatter(
            n, y, c=RED, marker="x", s=12.3, lw=0.8, label="All origins", zorder=4
        )
        ax.axhline(100 * a.sum() / n.sum(), ls="--", color=BLUE, lw=0.88)
        ax.set(xlim=(0.67, 2860), ylim=(-7, 108), yticks=[0, 25, 50, 75, 100])
        ax.set_xticks([1, 10, 100, 1000], ["1", "10", "100", "1000"])
        ax.xaxis.set_minor_locator(NullLocator())
        ax.set_title(f"({chr(97 + i)}) {k}  (n = {len(n)})", pad=2.7)
        ax.grid(axis="x")
    f.text(
        0.03,
        (bottom + top) / 2,
        "Passing full-base starts (%)",
        ha="center",
        va="center",
        rotation=90,
        fontsize=8.8,
    )
    f.text(mid, 0.035, "Full-base starts per participant", ha="center", fontsize=8.8)
    f.legend(
        *axes[0, 0].get_legend_handles_labels(),
        loc="upper center",
        bbox_to_anchor=(mid, top + 0.108),
        ncol=2,
        handlelength=1.08,
    )
    save(f, "certificate")


def increments(ic, z, rates):
    """Participant distributions and a check of the short-A prediction."""
    keys = "TAOE"
    colors = [BLUE, RED, GREEN, "#79519d"]
    symbols = ["o", "^", "s", "D"]
    f = plt.figure(figsize=(7.14, 2.64))
    a = f.add_axes([0.070, 0.164, 0.249, 0.706])
    b = f.add_axes([0.373, 0.164, 0.249, 0.706])
    c = f.add_axes([0.724, 0.164, 0.262, 0.706])

    def scale(ax, axis, width):
        getattr(ax, "set_" + axis + "scale")(
            "function",
            functions=(
                lambda x: np.arcsinh(np.asarray(x) / width),
                lambda x: width * np.sinh(x),
            ),
        )

    def swarm(v, width, low, high, i):
        # Pack points horizontally at their observed value, in physical units.
        # The vertical coordinate is never jittered.
        pos = (np.arcsinh(v / width) - np.arcsinh(low / width)) / (
            np.arcsinh(high / width) - np.arcsinh(low / width)
        )
        yy = pos * 2.64 * 0.706 * 72
        unit = (7.14 * 0.249 * 72) / 4.0
        r = 3.38 if len(v) <= 8 else 2.6 if len(v) <= 35 else 2.15
        out = np.zeros(len(v))

        def arrange(r):
            placed = []
            for j in np.argsort(yy, kind="stable"):
                close = [
                    (x, np.sqrt(max(0, r * r - (yy[j] - y) ** 2)))
                    for x, y in placed
                    if abs(yy[j] - y) < r
                ]
                opts = [0.0] + [
                    x + s * (dx + 0.002) for x, dx in close for s in [1, -1]
                ]
                out[j] = next(
                    u
                    for u in sorted(opts, key=abs)
                    if all(abs(x - u) >= dx for x, dx in close)
                )
                placed.append((out[j], yy[j]))

        arrange(r)
        while abs(out).max() > 0.273 * unit:
            r *= 0.957
            arrange(r)
        return i - 0.105 + out / unit, r

    for j, (ax, title, width, lo, hi, ticks) in enumerate(
        [
            (
                a,
                "(a) Receiver gain (U − S)",
                0.028,
                -0.011,
                139,
                [0, 0.03, 0.1, 0.3, 1, 3, 10, 30, 100],
            ),
            (
                b,
                "(b) Layout gain (V − U)",
                0.0028,
                -0.0011,
                13.9,
                [0, 0.003, 0.01, 0.03, 0.1, 0.3, 1, 3, 10],
            ),
        ]
    ):
        scale(ax, "y", width)
        ax.set(
            xlim=(-0.5, 3.5),
            ylim=(lo, hi),
            xticks=range(4),
            xticklabels=list(keys),
            xlabel="Source",
        )
        ax.set_yticks(ticks, [f"{t:g}" for t in ticks])
        ax.grid(axis="y")
        ax.set_title(title)
        for i, k in enumerate(keys):
            y = rates[k]["iid/A"]
            v = y[:, j + 2] - y[:, j + 1]
            mean, left_value, h = ic[k][j]
            assert (v >= 0).all() and np.isclose(v.mean(), mean)
            x, r = swarm(v, width, lo, hi, i)
            ax.scatter(x, v, s=(0.91 * r) ** 2, color=colors[i], marker="o", lw=0)
            ax.errorbar(
                i + 0.291,
                mean,
                yerr=[[mean - left_value], [h - mean]],
                color="k",
                marker="D",
                ms=3.3,
                mfc="white",
                mew=0.87,
                lw=0.96,
                capsize=2.2,
                zorder=4,
            )
    a.set_ylabel("Gain (pp)")
    # Signed residuals in percentage points. Both axes include zero.
    scale(c, "x", 0.015)
    scale(c, "y", 0.012)
    c.axhline(0, c=".25", ls="--", lw=0.88)
    for i, k in enumerate(keys):
        data = z["external"] if k == "E" else z["primary"][k]
        g = np.array(data["tight" if k == "E" else "full"]) / np.array(data["N"])
        predicted = 100 * g * 0.98**3 * 0.1 * 0.9**2
        y = rates[k]["iid/A"]
        v = y[:, 3] - y[:, 2]
        assert np.all(v[g == 0] == 0)
        c.scatter(
            predicted,
            v - predicted,
            marker=symbols[i],
            s=11.6,
            fc="none",
            ec=colors[i],
            lw=0.72,
            label=k,
            zorder=5 - i,
        )
    c.set_title("(c) Layout prediction error")
    xt = [0, 0.02, 0.1, 0.5, 2, 8]
    yt = [-0.5, -0.1, -0.03, 0, 0.03, 0.1]
    c.set(
        xlim=(-0.006, 11.3),
        ylim=(-0.85, 0.185),
        xlabel="Predicted gain (pp)",
        ylabel="Replay − prediction (pp)",
    )
    c.set_xticks(xt, [f"{t:g}" for t in xt])
    c.set_yticks(yt, [f"{t:g}".replace("-", "−") for t in yt])
    c.grid()
    c.legend(
        ncol=2, loc="lower left", handlelength=0.9, columnspacing=0.9, fontsize=8.05
    )
    save(f, "increments")


def outcomes(d):
    """Condition-level outcome fractions and paired overload distributions."""
    a = read(d, "arrival")
    z = read(d, "reception")
    assert a["order"] == [
        "correct",
        "invalid",
        "capacity",
        "loss",
        "late",
        "refused",
        "wrong",
    ]
    assert a["policy"] == "V" and a["repeats"] == z["repeats"] == 12
    cases = [
        "iid/A",
        "burst2/A",
        "burst4/A",
        "burst8/A",
        "joint0/A",
        "joint1/A",
        "joint2/A",
        "reorder/A",
        "pairs/pair",
        "fifo1.15/A",
        "fifo0.98/A",
        "combined/pair",
    ]
    rows = [
        "Independent",
        "Burst 2",
        "Burst 4",
        "Burst 8",
        "Joint 0%",
        "Joint 1%",
        "Joint 2%",
        "Jitter",
        "Paired shorts",
        "FIFO 1.15",
        "FIFO 0.98",
        "Combined",
    ]
    f, axes = plt.subplots(
        2,
        3,
        sharey="row",
        figsize=(7.13, 3.78),
        gridspec_kw={"height_ratios": [1.68, 1]},
    )
    f.subplots_adjust(
        left=0.113, right=0.986, bottom=0.096, top=0.899, hspace=0.308, wspace=0.13
    )
    styles = [
        ("Exact", BLUE, "o"),
        ("Grant", "#6a4c94", "D"),
        ("Capacity", GREEN, "s"),
        ("Erasure", RED, "^"),
        ("Queue or late", "#161616", "x"),
    ]
    for j, k in enumerate("TAO"):
        ax, b = axes[:, j]
        pct = np.array([a["percent"][k][q] for q in cases])
        people = z["primary"][k]
        data = np.array(
            [
                100
                * np.array(people["success"][q])[:, 3]
                / (12 * np.array(people["N"]))
                for q in cases
            ]
        )
        assert np.allclose(pct[:, 0], data.mean(axis=1), rtol=0, atol=1e-9)
        assert (
            np.allclose(pct.sum(axis=1), 100)
            and (pct[:, -1] == 0).all()
            and pct[:, 5].max() < 0.005
        )
        assert (pct[:, :5][pct[:, :5] > 0] > 0.1).all()

        # Log odds on a 0--100 scale. Matplotlib probes x=0 during setup.
        def logodds(x):
            p = np.clip(x * 0.01, 1e-12, 1 - 1e-12)
            return np.log(p) - np.log1p(-p)

        ax.set_xscale(
            "function",
            functions=(logodds, lambda u: 100.0 * np.exp(-np.logaddexp(0.0, -u))),
        )
        y = np.arange(len(cases))[::-1]
        assert data.min() > 0.012 and data.max() < 96
        for u, row in zip(y, data):
            ax.plot(
                row,
                np.full(len(row), u),
                marker="|",
                color="#86b6d3",
                ms=5.5,
                mew=0.73,
                ls="",
                zorder=2,
            )
        for i, (lab, col, m) in enumerate(styles):
            v = pct[:, i]
            ok = v > 0
            y0 = y.astype(float).copy()
            if i in (3, 4):
                y0[7] += 0.151 if i == 3 else -0.151
            ax.plot(
                v[ok],
                y0[ok],
                marker=m,
                lw=0,
                label=lab,
                mec=col,
                mfc="white" if i in (2, 3) else col,
                ms=[3.9, 4, 3.65, 3.85, 4.1][i],
                mew=0.97,
                zorder=3,
            )
        ax.set(yticks=y, yticklabels=rows, xlim=(0.012, 96), ylim=(-0.6, 11.6))
        ax.tick_params(axis="y", length=0)
        ax.set_xticks(
            [0.02, 0.1, 1, 10, 50, 90], ["0.02", "0.1", "1", "10", "50", "90"]
        )
        ax.xaxis.set_minor_locator(NullLocator())
        ax.tick_params(axis="x", labelsize=7.7)
        ax.grid(axis="both")
        ax.set_title(cols[j], pad=3)
        b.set_xscale("log")
        b.grid()
        for i, (name, col, ls) in enumerate(
            [("FIFO 0.98", BLUE, "-"), ("Combined", RED, "--")]
        ):
            v = np.sort(data[10 + i])
            assert 0.01 < v.min() and v.max() < 10.0
            q = 100 * np.arange(1, len(v) + 1) / len(v)
            b.step(
                np.r_[0.01, v, 10],
                np.r_[0, q, 100],
                where="post",
                ls=ls,
                lw=1.15,
                color=col,
                label=name,
            )
            b.plot(
                v,
                q,
                marker="o" if i == 0 else "s",
                ls="",
                ms=2.55,
                markeredgewidth=0.64,
                color=col,
                mfc="white",
            )
        b.set(xlim=(0.009, 11.5), ylim=(-4, 105), yticks=[0, 25, 50, 75, 100])
        b.set_xticks([0.01, 0.1, 1, 10], ["0.01", "0.1", "1", "10"])
        b.xaxis.set_minor_locator(NullLocator())
    axes[1, 0].set_ylabel("Participants (%)")
    axes[0, 1].set_xlabel("Share of all starts (%)")
    axes[1, 1].set_xlabel("Exact delivery per participant (%)")
    arts, lab = axes[0, 0].get_legend_handles_labels()
    arts.insert(1, Line2D([], [], ls="", marker="|", color="#74a9ce", ms=6.2))
    lab[0] = "Exact mean"
    lab.insert(1, "Individual")
    f.legend(
        arts,
        lab,
        loc="upper center",
        bbox_to_anchor=(0.549, 0.999),
        ncol=6,
        handlelength=1.1,
        columnspacing=1.04,
    )
    axes[1, 2].legend(loc="upper left", fontsize=7.85, handlelength=1.65)
    save(f, "outcomes")


def allowance(drift):
    keys = ["fixed_fixed", "max_fixed"] + [
        f"roll{j}_{k}" for j in (1, 30) for k in ["ideal", "add1", "within"]
    ]
    labels = ["F", "M", "1a", "1b", "1c", "30a", "30b", "30c"]
    f, axes = plt.subplots(2, 3, figsize=(7.10, 2.56), sharex="col")
    f.subplots_adjust(
        left=0.083, right=0.992, bottom=0.169, top=0.817, wspace=0.197, hspace=0.122
    )
    x = np.arange(8)
    for i, (ds, lab) in enumerate(zip("TAO", cols)):
        a, b = axes[:, i]
        a.set_title(lab)
        h = np.array(
            [[drift[ds, k][s] for k in keys] for s in ["avg_B", "peak", "R", "S"]]
        )
        assert np.all(h[1] >= h[0] - 1e-8) and np.all(h[2] >= h[3])
        for ax, left_value, r, left, right, m1, m2, c1, c2 in [
            (a, h[0], h[1], "Mean", "Mean peak", "o", "s", BLUE, RED),
            (
                b,
                100 * h[3],
                100 * h[2],
                "Shared",
                "Reserved",
                "^",
                "D",
                GREEN,
                "#764298",
            ),
        ]:
            ax.plot(
                [x - 0.125, x + 0.125], [left_value, r], color=".38", lw=0.7, zorder=1
            )
            ax.plot(
                x - 0.125,
                left_value,
                m1,
                color=c1,
                mfc="white",
                ms=3.55,
                mew=0.95,
                label=left,
            )
            ax.plot(x + 0.125, r, m2, color=c2, ms=3.25, mew=0.68, label=right)
            ax.set_xticks(x, labels)
            ax.set_xlim(-0.53, 7.53)
            ax.grid(axis="y")
            ax.tick_params(labelsize=7.7)
        a.set(
            yticks=[[140, 150, 160], [90, 94, 98], [52, 56, 60, 64]][i],
            ylim=[(134, 163), (89.5, 99.1), (51, 65)][i],
        )
        b.set(
            yticks=[[92, 96, 100], [94, 96, 98], [88, 93, 98]][i],
            ylim=[(90, 101.5), (93.35, 99.45), (87, 99)][i],
        )
    axes[0, 0].set_ylabel("Bytes per slot")
    axes[1, 0].set_ylabel("Coverage (%)")
    axes[1, 1].set_xlabel("Provisioning rule")
    lines = [
        left_value
        for ax in axes[:, 0]
        for left_value in ax.get_legend_handles_labels()[0]
    ]
    f.legend(
        lines,
        [h.get_label() for h in lines],
        loc="upper center",
        bbox_to_anchor=(0.529, 0.965),
        ncol=4,
        handlelength=1.1,
    )
    save(f, "allowance")
