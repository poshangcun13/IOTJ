"""Spherical spline maps of the four EEG intervals."""

import json

import matplotlib as mpl
import numpy as np

mpl.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, LogNorm
from matplotlib.lines import Line2D
from matplotlib.patches import Circle
from matplotlib.ticker import NullLocator

# RGB anchors adapted from the blue, cream and apricot areas of the example.
# One common logarithmic transfer function for the four intervals and seven percentiles.
ink = "#1d3649"
ring = "#cd650b"
palette = [
    "#477d9f",
    "#5086a5",
    "#679eb6",
    "#83b4c6",
    "#9bc3cd",
    "#b7d4d5",
    "#c9ddd3",
    "#d8e2ce",
    "#e7e8c9",
    "#f4eac3",
    "#f7e4b6",
    "#f8dca7",
    "#f9cd8d",
    "#f5b777",
    "#eb965f",
    "#de7c4f",
    "#d16c46",
]


def read(d, k):
    return json.loads((d / (k + ".json")).read_text(encoding="utf8"))


def spline_map(u, values):
    # Azimuthal equidistant projection. Fit a constant plus the degree-50
    # truncation of the m=4 Perrin kernel, with weights summing to zero.
    theta = np.arccos(u[:, 2])
    scale = theta.max() / 0.942
    phi = np.arctan2(u[:, 1], u[:, 0])
    xy = np.c_[np.cos(phi), np.sin(phi)] * (theta / scale)[:, None]
    n = np.arange(1.0, 51.0)
    coeff = np.r_[0.0, (2 * n + 1) / (4 * np.pi * (n * (n + 1)) ** 4)]
    t = np.linspace(-1, 1, 65537)
    kernel = np.polynomial.legendre.legval(t, coeff)

    def G(x):
        return np.interp(x, t, kernel)

    h = np.ones((65, 65))
    h[-1, -1] = 0
    h[:64, :64] = G(u @ u.T) + 1e-5 * np.eye(64)
    w = np.linalg.solve(
        h, np.vstack([values.reshape(-1, 64).T, np.zeros((1, values.size // 64))])
    )
    assert np.max(abs(w[:-1].sum(axis=0))) < 1e-5
    a = np.linspace(-1, 1, 385)
    x, y = np.meshgrid(a, a)
    r = np.hypot(x, y)
    q = np.arctan2(y, x)
    z = np.stack(
        [
            np.sin(scale * r) * np.cos(q),
            np.sin(scale * r) * np.sin(q),
            np.cos(scale * r),
        ],
        axis=-1,
    ).reshape(-1, 3)
    field = np.concatenate(
        [G(block @ u.T) @ w[:-1] + w[-1] for block in np.array_split(z, 24)]
    )
    field = field.reshape(*r.shape, -1)
    assert field[r <= 1].min() >= 4 and field[r <= 1].max() <= 270
    print("Interpolated range (microvolts)", field[r <= 1].min(), field[r <= 1].max())
    return xy, field


def scalp(d, save):
    s = read(d, "scalp")
    v = np.array(s["rms_uv"])
    mask = np.isin(s["names"], s["coded"])
    uv = np.array(s["unit_xyz"])
    assert (
        v.shape == (7, 4, 64)
        and s["n"] == 106
        and mask.sum() == 8
        and np.all(np.diff(v, axis=0) >= 0)
    )
    xy, field = spline_map(uv, v)
    assert xy[s["names"].index("Fpz"), 1] > 0 and xy[mask, 1].max() < 0
    assert s["percentiles"] == [5, 10, 25, 50, 75, 90, 95]
    assert s["edges_s"] == [0, 30, 60, 90, 120]
    fig, axes = plt.subplots(4, 7, figsize=(7.14, 4.24))
    fig.subplots_adjust(
        left=0.085, right=0.999, bottom=0.117, top=0.946, wspace=0.025, hspace=0.03
    )
    colors = LinearSegmentedColormap.from_list("scalp", palette, N=1024)
    norm = LogNorm(4, 270)
    for i, axrow in enumerate(axes):
        for j, ax in enumerate(axrow):
            ax.set(xlim=(-1.109, 1.109), ylim=(-1.025, 1.102), aspect="equal")
            ax.set_xticks([])
            ax.set_yticks([])
            ax.spines[:].set_visible(False)
            if i == 0:
                ax.set_title("P" + str(s["percentiles"][j]), pad=2.25, fontsize=9.35)
            if j == 0:
                sub = ["Calibration", "Test 1", "Test 2", "Test 3"][i]
                ax.set_ylabel(
                    sub + f"\n{i * 30}–{(i + 1) * 30} s",
                    rotation=0,
                    ha="center",
                    va="center",
                    labelpad=21,
                    fontsize=8.6,
                    linespacing=1.15,
                )
            head = Circle((0, 0), 1, fc="none", ec=ink, lw=0.71, zorder=3)
            ax.add_patch(head)
            im = ax.imshow(
                field[:, :, 4 * j + i],
                origin="lower",
                extent=(-1.0026, 1.0026, -1.0026, 1.0026),
                interpolation="bicubic",
                cmap=colors,
                norm=norm,
            )
            im.set_clip_path(head)
            ax.plot([-0.093, 0, 0.093], [0.994, 1.079, 0.994], color=ink, lw=0.68)
            for side in [-1, 1]:
                alpha = np.linspace(-1.68, 1.68, 45)
                ax.plot(
                    side * (0.995 + 0.094 * np.cos(alpha)),
                    0.157 * np.sin(alpha),
                    color=ink,
                    lw=0.64,
                )
            ax.scatter(*xy[~mask].T, s=1.05, facecolor=ink, edgecolor="none", zorder=4)
            for ec, lw, z in [("white", 1.07, 5), (ring, 0.52, 6)]:
                ax.scatter(
                    *xy[mask].T,
                    s=5.7,
                    facecolors="none",
                    edgecolors=ec,
                    lw=lw,
                    zorder=z,
                )
    cb = fig.colorbar(
        im, cax=fig.add_axes([0.408, 0.034, 0.577, 0.024]), orientation="horizontal"
    )
    tick = [4, 8, 16, 32, 64, 128, 270]
    cb.set_ticks(tick, labels=list(map(str, tick)))
    cb.ax.xaxis.set_minor_locator(NullLocator())
    cb.ax.tick_params(
        direction="out", length=2, width=0.5, pad=1.45, labelsize=8.2, top=False
    )
    cb.outline.set_linewidth(0.35)
    fig.text(
        0.695,
        0.067,
        "Centered RMS (µV, logarithmic scale)",
        va="bottom",
        ha="center",
        size=8.6,
    )
    art = [
        Line2D([], [], ls="", marker="o", ms=4.3, mew=0.85, mec=ring, mfc="none"),
        Line2D([], [], ls="", marker="o", ms=2.5, mew=0, mfc=ink),
    ]
    fig.legend(
        art,
        ["Encoded (8)", "Context (56)"],
        loc="center",
        bbox_to_anchor=(0.195, 0.046),
        handlelength=0.9,
        ncol=2,
        columnspacing=0.9,
        handletextpad=0.23,
        fontsize=8.4,
    )
    save(fig, "scalp")
