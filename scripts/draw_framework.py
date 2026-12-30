"""Editable, standalone SVG figure. Uses Python 3, fontTools and Matplotlib.
Run with --export for vector PDF and high-resolution PNG via Inkscape.
No manuscript files are read or written. Coordinates are in design units."""

import argparse
import json
import math
import os
import shutil
import subprocess
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from xml.sax.saxutils import escape

from fonts import FAMILY
from fontTools.ttLib import TTFont
from matplotlib import font_manager as fm

root = Path(__file__).resolve().parents[1] / "outputs" / "framework"
root.mkdir(exist_ok=True, parents=True)
fig = root / "Fig1_framework"
article_fig = root.parent / "figures" / "framework.pdf"
W, H = 1240, 744
face = {
    k: TTFont(
        fm.findfont(
            fm.FontProperties(
                family=FAMILY,
                style="italic" if "i" in k else "normal",
                weight="bold" if "b" in k else "normal",
            ),
            fallback_to_default=False,
        )
    )
    for k in ["r", "i", "b", "bi"]
}
black = "#101010"
gray = "#757575"
light = "#fafafa"
white = "#ffffff"
powder = "#d6deee"
sky = "#bfd7ee"
gain = "#d9e9f6"
ash = "#e6e6e4"
green = ["#d2e8c2", "#a6d183", "#71af48"]
yellow = ["#fff0c4", "#ffde84", "#ffc331"]
orange = "#ffd5a1"
amber = "#ed841c"
ch = [
    "#8faede",
    "#a6bcd9",
    "#8196b0",
    "#adbbcd",
    "#d2dbe8",
    "#9db0cd",
    "#bdccdc",
    "#e0e6ed",
]
pale = ["#d4d0d0", "#dde5f3", "#e6edde"]
o = []
add = o.append


def num(x):
    return f"{x:.3f}".rstrip("0").rstrip(".")


def xy(x, y):
    return f"{num(x)},{num(y)}"


def rect(x, y, w, h, fill="none", lw=1.6, stroke=black, r=0, dash=""):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    add(
        f'<rect x="{num(x)}" y="{num(y)}" width="{num(w)}" height="{num(h)}" rx="{num(r)}" fill="{fill}" stroke="{stroke if lw else "none"}" stroke-width="{num(lw)}"{d}/>'
    )


def circle(x, y, r, fc="none", lw=1.5, ec=black):
    add(
        f'<circle cx="{num(x)}" cy="{num(y)}" r="{num(r)}" fill="{fc}" stroke="{ec if lw else "none"}" stroke-width="{num(lw)}"/>'
    )


def path(cmd, fc="none", lw=1.6, ec=black, dash=""):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    add(
        f'<path d="{cmd}" fill="{fc}" stroke="{ec if lw else "none"}" stroke-width="{num(lw)}"{d}/>'
    )


def poly(pts, fc="none", lw=1.6, ec=black, closed=False, dash=""):
    path(
        "M" + " L".join(xy(*p) for p in pts) + (" Z" if closed else ""),
        fc,
        lw,
        ec,
        dash,
    )


def line(x, y, u, v, lw=1.8, ec=black, dash=""):
    poly([(x, y), (u, v)], lw=lw, ec=ec, dash=dash)


def tri(a, b, size=8, c=black):
    u, v = b
    dx = u - a[0]
    dy = v - a[1]
    m = size / math.hypot(dx, dy)
    x, y = m * dx, m * dy
    poly(
        [b, (u - x + y * 0.49, v - y - x * 0.49), (u - x - y * 0.49, v - y + x * 0.49)],
        c,
        0,
        closed=True,
    )


def arrow(*pts, w=2.1, size=8.6, c=black, dash=""):
    a, b = pts[-2:]
    u, v = b
    dx = u - a[0]
    dy = v - a[1]
    m = (size - 0.45) / math.hypot(dx, dy)
    poly(list(pts[:-1]) + [(u - dx * m, v - dy * m)], lw=w, ec=c, dash=dash)
    tri(a, b, size, c)


@contextmanager
def group(name, layer=False):
    attr = ' inkscape:groupmode="layer"' if layer else ""
    add('<g inkscape:label="' + escape(name) + '"' + attr + ">")
    yield
    add("</g>")


@lru_cache(None)
def width(txt, size, style="r"):
    font = face[style]
    cmap = font.getBestCmap()
    assert all(ord(c) in cmap for c in txt), txt
    return (
        sum(font["hmtx"][cmap[ord(c)]][0] for c in txt) * size / font["head"].unitsPerEm
    )


def text(x, y, txt, size=17, style="r", align="middle", fill=black, rot=0):
    # Tuples give font style, text, optional size ratio and baseline shift.
    segments = [(style, txt)] if isinstance(txt, str) else txt
    fs = [
        (
            s[0],
            s[1],
            size * (s[2] if len(s) > 2 else 1),
            size * (s[3] if len(s) > 3 else 0),
        )
        for s in segments
    ]
    total = sum(width(t, z, k) for k, t, z, dy in fs)
    x0 = x - total * {"middle": 0.5, "start": 0, "end": 1}[align]
    tr = f' transform="rotate({rot} {num(x)} {num(y)})"' if rot else ""
    toks = [
        f'<text xml:space="preserve" fill="{fill}" font-family="{FAMILY}" font-size="{num(size)}"{tr}>'
    ]
    for k, t, z, dy in fs:
        a = ' font-style="italic"' if "i" in k else ""
        a += ' font-weight="bold"' if "b" in k else ""
        toks.append(
            f'<tspan x="{num(x0)}" y="{num(y + 0.32 * size + dy)}" font-size="{num(z)}"{a}>{escape(t)}</tspan>'
        )
        x0 += width(t, z, k)
    add("".join(toks) + "</text>")
    return total


def italic(t):
    return ("i", t)


def R(t):
    return ("r", t)


def sub(t, sty="i"):
    return (sty, t, 0.73, 0.23)


def sup(t, sty="i"):
    return (sty, t, 0.72, -0.40)


def op(x, y, r=7.4, lw=1.45):
    circle(x, y, r, white, lw)
    line(x - r, y, x + r, y, lw)
    line(x, y - r, x, y + r, lw)


def circXOR(x, y, size=17, gap=12):
    text(x - gap - 3, y, "U", size, "i")
    op(x, y, size * 0.38, 1.28)
    text(x + gap + 3, y, "L", size, "i")


def dashbox(x, y, w, h):
    rect(x, y, w, h, light, 2.2, gray, 16, "9 6.5")


def cell(x, y, w, h, color, label=None, fs=16, sty="r", lw=1.65):
    if color == "stripe":
        # Clip each hatch at the cell edges geometrically. Vector PDF viewers
        # then have no pattern tiles to anti-alias along internal seams.
        rect(x, y, w, h, "#ffdfb6", 0)
        t = 4.0
        while t < w + h:
            ax = max(0.0, t - h)
            bx = min(w, t)
            line(x + ax, y + t - ax, x + bx, y + t - bx, 2.22, "#f39a42")
            t += 8.0
        rect(x, y, w, h, "none", lw)
    else:
        rect(x, y, w, h, color, lw)
    if label is not None:
        text(x + w / 2, y + h / 2, label, fs, sty)


def strip(x, y, colors, w=21, h=20, vals=None, fs=15, lw=1.6):
    for i, col in enumerate(colors):
        cell(x + i * w, y, w, h, col, None if vals is None else str(vals[i]), fs, lw=lw)


def cross(x, y, r, c="#bd3323", w=2.8):
    line(x - r, y - r, x + r, y + r, w, c)
    line(x - r, y + r, x + r, y - r, w, c)


def stack(x, y, w, h, dx=7, dy=6):
    for i, c in enumerate([powder, gain, sky]):
        strip(x + dx * i, y + dy * i, [c, "#ecf3fb", c, c, c], w=w / 5, h=h, lw=1.5)


# Worked example in the paper, h=6, a=2, m=10. Other rows are constructed
# for illustration. Each 16-bit sample is represented exactly, not recorded.
def fields(x):
    return x // 16, (x // 4) % 4, x % 4


def bits(v, n=2):
    return [(v >> j) & 1 for j in range(n)]


def labels(x, i):
    u, v, low = fields(x)
    return [bits(low) + bits(v), bits(u) + bits(v), bits(u ^ low) + [u % 2] + bits(v)][
        i
    ]


hi_c = [16, 7, 34, 21, 45, 52, 12, 30]
hi = [[x - 2, x - 1, x] for x in hi_c]


# A display trace is the eight within-frame samples centered at the first one.
def wave(j, i):
    vals = [
        math.sin(0.92 * sample + 0.73 * j + 0.5 * i)
        + 0.73 * math.cos(1.82 * sample - 0.69 * j + 0.6 * i)
        + 0.32 * math.sin(2.7 * sample + 1.7 * j)
        for sample in range(8)
    ]
    return [round(60 * (v - vals[0])) for v in vals]


def signed(v):
    return ((v + 32768) % 65536) - 32768


X = [
    [[signed((hi[j][i] << 10) + v) for v in wave(j, i)] for i in range(3)]
    for j in range(8)
]


def simulate():
    rec = []
    traces = []
    for j, frames in enumerate(X):
        # Derive shifts from base fields without access to the high words.
        sh = [0]
        for k in (0, 1):
            s, e = frames[k][0], frames[k][-1]
            r = s % 1024
            rn = frames[k + 1][0] % 1024
            w = signed(e - s)
            q = (signed(frames[k + 1][0] - e) + 512) // 1024
            d = (rn - r - w + 512) % 1024 - 512 + 1024 * q
            sh.append((sh[-1] + (r + w + d) // 1024) % 64)
        B = labels(hi[j][1], 1)
        C = labels(hi[j][2], 2)[:3]
        choices = []
        for n in [2, 3]:
            choices.append(
                [
                    v
                    for v in range(64)
                    if labels((v + sh[1]) % 64, 1) == B
                    and labels((v + sh[2]) % 64, 2)[:n] == C[:n]
                ]
            )
        assert choices[1] == [hi[j][0]]
        if j == 0:
            assert choices == [[11, 14], [14]] and sh == [0, 1, 2]
            assert (B, C) == ([0, 0, 1, 1], [1, 0, 1])
        recon = []
        for i in range(3):
            samp = frames[i]
            row = [signed((choices[1][0] + sh[i]) * 1024 + samp[0] % 1024)]
            for u, v in zip(samp, samp[1:]):
                row.append(signed(row[-1] + signed(v - u)))
            recon.append(row)
        rec.append(recon)
        traces.append(dict(shifts=sh, B=B, C=C, candidates=choices))
    assert rec == X and len([s for chn in rec for frame in chn for s in frame]) == 192
    return rec, traces


recovered, trace = simulate()
planes = list(zip(*(labels(v, 2) for v in hi_c)))
parity = planes[2]
assert parity == tuple(v // 16 % 2 for v in hi_c)

# The illustrative 8-channel values determine every plane and hex byte.
prepared = [list(zip(*(labels(row[i], i) for row in hi))) for i in range(3)]
kept = [4, 4, 3]
octets = [
    [sum(int(v) << j for j, v in enumerate(plane)) for plane in table]
    for table in prepared
]
assert prepared[2] == planes
assert [len(a) for a in prepared] == [4, 4, 5]
assert octets[2][2] == int("".join(str(k) for k in reversed(parity)), 2)
assert all(((hi_c[j] >> 4) & 1) == parity[j] for j in range(8))


def gateway_example():
    # Decode each base separately. This example starts at A, so its
    # predecessor and first boundary quotient are not needed at the gateway.
    rows = []
    for i, seq in enumerate(X[0]):
        inc = [signed(v - u) for u, v in zip(seq, seq[1:])]
        q = (signed(seq[0] - X[0][i - 1][-1]) + 512) // 1024 if i else None
        row = dict(r=seq[0] % 1024, q=q, w=sum(inc), inc=inc)
        if i:
            last = rows[i - 1]
            d = (row["r"] - last["r"] - last["w"] + 512) % 1024 - 512 + 1024 * q
            drift = last["r"] + last["w"] + d
            row.update(
                boundary=d,
                step=(drift // 1024) % 64,
                offset=(last["offset"] + drift // 1024) % 64,
            )
        else:
            row.update(offset=0)
        rows.append(row)
    assert [r["offset"] for r in rows] == trace[0]["shifts"]
    (origin,) = trace[0]["candidates"][-1]
    for i, row in enumerate(rows):
        first = signed((origin + row["offset"]) * 1024 + row["r"])
        seq = [first]
        for v in row["inc"]:
            seq.append(signed(seq[-1] + v))
        assert seq == recovered[0][i]
        row.update(phase="ABC"[i], samples=seq)
    return rows


worked = gateway_example()


def eeg(x, y, w, h, source, dx=11, dy=10):
    # Frame cards with the same channel order on the two sides of the link.
    for i in range(3):
        xx = x + dx * i
        yy = y + dy * i
        rect(xx, yy, w, h, white, 1.7, black, 2)
        for j in range(8):
            cy = yy + 4 + (j + 0.5) * (h - 8) / 8
            row = source[j][i]
            mid = 0.5 * (max(row) + min(row))
            amp = (h - 8) / 8 * 0.40 / max(max(row) - mid, 1)
            v = [
                (xx + 4 + k * (w - 8) / 7, cy - (s - mid) * amp)
                for k, s in enumerate(row)
            ]
            poly(v, lw=1.18, ec=["#22577e", "#263847", "#8b4538", "#386d62"][j % 4])


def start():
    add(f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" width="182mm" height="109.2mm" viewBox="0 0 {W} {H}" stroke-linejoin="miter">
<title>One extra byte for exact three-frame recovery</title>
<desc>Worked example for the protected scalar prefix. The A enhancement is erased. The short C prefix retains a parity bit from each channel. Traces illustrate a constructed input.</desc>
""")
    rect(0, 0, W, H, white, 0)


def layout():
    with group("Three-slot example", True):
        for k, (x, r) in enumerate([(11, 422), (422, 831), (831, 1228)]):
            mid = (x + r) / 2
            tag = ["", " + 1", " + 2"][k]
            s = [("b", "Frame "), ("bi", "t")] + ([("b", tag)] if k else [])
            if not k:
                s += [("r", "  (join)")]
            if k == 2:
                s += [("r", "  (deadline)")]
            length = text(mid, 15, s, 16.5)
            arrow((mid - length / 2 - 15, 16), (x + 1, 16), w=3.25, size=10.3)
            arrow((mid + length / 2 + 15, 16), (r - 1, 16), w=3.25, size=10.3)
            line(x, 5, x, 27, 3.4)
        line(1228, 5, 1228, 27, 3.4)
        for i, (x, r) in enumerate([(10, 422), (422, 831), (831, 1229)]):
            path(
                f"M{x},27 H{r} V59 H{x} C{x - 8},59 {x - 8},27 {x},27 Z", pale[i], 1.58
            )
            text(
                (x + r) / 2,
                43,
                [
                    ("b", "Phase " + "ABC"[i]),
                    R("   ·   " + ("Short grant" if i == 2 else "Long grant")),
                ],
                17.6,
            )
        add(
            '<ellipse cx="1229" cy="43" rx="5.6" ry="16" fill="#f0f4ed" stroke="#111111" stroke-width="1.5"/>'
        )
        line(422, 59, 8, 79, 2.1)
        line(831, 59, 1229, 79, 2.1)
    with group("Sensor and gateway", True):
        rect(62, 79, 1166, 355, white, 1.65)
        rect(62, 444, 1166, 293, white, 1.65)
        poly(
            [(29, 79), (49, 79), (49, 716), (59, 716), (39, 738), (19, 716), (29, 716)],
            "#dee5f3",
            1.65,
            closed=True,
        )
        for y in [80, 439, 716]:
            line(5, y, 50, y, 2.35)
        for y0, y1, tag in [(80, 439, "Sensor"), (439, 716, "Gateway")]:
            m = (y0 + y1) / 2
            ll = text(16, m, tag, 17.7, "b", rot=-90)
            arrow((16, m - ll / 2 - 11), (16, y0 + 1), w=3.15, size=10)
            arrow((16, m + ll / 2 + 11), (16, y1 - 1), w=3.15, size=10)
        text(69, 95, "(a)  Scalar encoding and prefix truncation", 19.6, "b", "start")
        for i in range(8):
            circle(472 + 15.5 * i, 95, 6.35, ch[i], 1.4)
        text(593, 95, "Channels", 17, "r", "start")
        for x, c, lab in [
            (685, sky, "Base"),
            (784, green[1], "Prefix"),
            (901, yellow[1], "Suffix"),
            (1023, "stripe", "Parity byte"),
        ]:
            strip(x, 86, [c] * 3, 13, 17, lw=1.5)
            text(x + 47, 95, lab, 17, "r", "start")
        dashbox(72, 112, 409, 315)
        dashbox(493, 112, 724, 315)
        text(
            70, 460, "(b)  Exact recovery at a late-joining gateway", 19.5, "b", "start"
        )
        op(594, 460, 7.2)
        text(609, 460, "Bitwise XOR", 16.7, "r", "start")
        rect(735, 452, 33, 16, "none", 1.6, gray, 0, "4 3")
        text(775, 460, "Omitted suffix", 16.7, "r", "start")
        cross(923, 460, 7)
        text(938, 460, "Erasure", 16.7, "r", "start")
        cell(1037, 452, 32, 16, "stripe")
        text(1077, 460, "Parity bit", 16.7, "r", "start")
        dashbox(269, 477, 944, 119)
        dashbox(269, 605, 944, 124)


def sensor():
    with group("Frame decomposition", True):
        text(84, 127, "EEG frame decomposition", 18.4, "b", "start")
        text(
            386,
            127,
            [
                R("["),
                italic("s"),
                R("]"),
                sub("b"),
                R(" = 2"),
                sup("m"),
                italic("x"),
                R(" + "),
                italic("r"),
            ],
            18.5,
        )
        eeg(86, 158, 105, 96, X, 11, 11)
        text(150, 293, "8 × 8 samples", 17.3)
        arrow((213, 218), (238, 218))
        rect(239, 159, 56, 118, powder, 2)
        text(267, 218, "Split", 18.7)
        arrow((295, 218), (330, 218))
        text(312, 200, "x", 18, "i")
        x0 = 346
        y0 = 164
        for j, k in enumerate("UVL"):
            text(x0 + 18 * (1 + 2 * j), 151, k, 17.8, "i")
        for i, q in enumerate(hi_c):
            circle(334, y0 + 7 + 14 * i, 5.6, ch[i], 1.2)
            for j, b in enumerate(f"{q:06b}"):
                rect(
                    x0 + j * 18,
                    y0 + i * 14,
                    18,
                    14,
                    "#929292" if b == "1" else "#f6f6f6",
                    1.22,
                )
                if i == 0:
                    text(x0 + 9 + j * 18, y0 + 7, b, 14.1, "b")
        for j in [0, 2, 4, 6]:
            line(x0 + 18 * j, y0, x0 + 18 * j, y0 + 112, 1.92)
        rect(x0, y0, 108, 112, "none", 1.78)
        text(395, 293, "High words at C", 17)
        arrow((267, 277), (267, 312))
        rect(85, 313, 382, 78, "#f2f2f2", 1.83, black, 9.5)
        text(157, 332, "Residue", 16.4)
        text(256, 332, "Quotient", 16.4)
        text(381, 332, [R("Increments (sum "), italic("w"), R(")")], 16.2)
        cell(112, 346, 90, 29, sky, "r", 18.5, "i")
        cell(224, 346, 64, 29, sky, "q", 18.5, "i")
        strip(307, 346, [sky] * 7, 21, 29)
        for j in range(7):
            text(317.5 + 21 * j, 360.5, [italic("Δ"), sub(str(j + 1), "r")], 15.95)
        text(277, 409, "Base fields per channel", 17.6, "b")
    with group("Ordered prefixes and scheduling", True):
        text(505, 127, "Protected code", 18.35, "b", "start")
        text(
            680, 127, [R("("), italic("h"), R(" = 6, "), italic("a"), R(" = 2)")], 16.4
        )
        text(569, 151, "Prefix", 16.4)
        text(634, 151, "Suffix", 16.4)
        text(789, 127, "Bit planes", 18.25, "b")
        text(911, 127, "Grant", 18.25, "b")
        text(1090, 127, "Enhancement payloads (hex)", 17.9, "b")
        for j, colour in enumerate(ch):
            circle(741 + 13.7 * j, 151, 5.6, colour, 1.27)
        text(911, 151, "Bytes kept", 16.1)
        # Every row of the middle matrix packs to one byte. The left edge
        # corresponds to channel 1 and hence to bit 0 of the printed hex byte.
        xsend = 986
        bw = 38
        for i in range(5):
            text(xsend + (i + 0.5) * bw, 151, str(i + 1), 15.6)
        for i, tag in enumerate("ABC"):
            mid = 181.5 + 41 * i
            y = mid - 11
            text(516, mid, tag, 18.4, "b")
            x = 536
            unit = 31.8
            palette = (
                [green[i], green[i]]
                + (["stripe"] if i == 2 else [])
                + [yellow[i], yellow[i]]
            )
            with group("Phase " + tag + " prepared fields"):
                # Show multiple independent scalar labels as a short stack.
                length = len(palette) * unit
                for off in [6, 3]:
                    for k, c in enumerate(
                        [green[0], yellow[0]]
                        if i < 2
                        else [green[0], orange, yellow[0]]
                    ):
                        start = 0 if not k else (2 if k == 1 else 3)
                        rect(
                            x + off + start * unit,
                            y - off,
                            (1 if i == 2 and k == 1 else 2) * unit,
                            24,
                            c,
                            1.1,
                        )
                cell(x, y, 2 * unit, 24, green[i])
                if i < 2:
                    text(x + unit, y + 12, "LU"[i], 18.5, "i")
                else:
                    circXOR(x + unit, y + 12, 17.5, 12.5)
                    cell(x + 2 * unit, y, unit, 24, "stripe", "p", 17.8, "i")
                cell(x + length - 2 * unit, y, 2 * unit, 24, yellow[i], "V", 18.3, "i")
                arrow((x + length + 6, mid), (733, mid), w=1.8, size=8.0)
            with group("Phase " + tag + " bit planes"):
                pitch = 13.7
                dy = 7.05
                top = mid - dy * len(palette) / 2
                for k, plane in enumerate(prepared[i]):
                    for j, bit in enumerate(plane):
                        if k < 2:
                            c = ["#edf6e6", "#639f42"][bit]
                        elif k == 2 and i == 2:
                            c = ["#fff1dc", "#ed8b24"][bit]
                        else:
                            c = ["#fff5d5", "#f5b41a"][bit]
                        rect(734.15 + pitch * j, top + k * dy, pitch, dy, c, 1.0)
                rect(734.15, top, 8 * pitch, dy * len(palette), "none", 1.5)
                arrow((843.75, mid), (871, mid), w=1.9, size=7.9)
            with group("Phase " + tag + " grant and payload"):
                rect(871, mid - 14, 80, 28, powder, 1.7)
                text(911, mid, f"{kept[i]} of {len(palette)}", 17.8)
                arrow((951, mid), (xsend, mid), w=2.0, size=8.3)
                for k, (byte, shade) in enumerate(zip(octets[i], palette)):
                    xx = xsend + bw * k
                    if k < kept[i]:
                        cell(
                            xx,
                            mid - 14,
                            bw,
                            28,
                            shade,
                            f"{byte:02X}",
                            17.2,
                            "b" if (k == 2 and i == 2) else "r",
                            1.75,
                        )
                    else:
                        rect(xx, mid - 14, bw, 28, "#f1f1f1", 1.45, gray, 0, "5 3")
                        text(xx + bw / 2, mid, f"{byte:02X}", 16.5, fill="#666666")
        # Use the high words at C as the worked example.
        arrow((454, 263.5), (505, 263.5), w=1.97)
        line(536, 276.5, 562.5, 296, 1.45, gray)
        line(695, 276.5, 714.5, 296, 1.45, gray)
        for j, col in enumerate(ch):
            circle(572 + 19 * j, 305, 6.15, col, 1.28)
        for i, row in enumerate(planes):
            for j, bit in enumerate(row):
                fill = [
                    green[int(bit)],
                    green[1 + int(bit)],
                    "stripe",
                    yellow[int(bit)],
                    yellow[1 + int(bit)],
                ][i]
                cell(
                    562.5 + 19 * j,
                    316 + i * 15.3,
                    19,
                    15.3,
                    fill,
                    str(bit),
                    14.35,
                    lw=1.35,
                )
        circXOR(531, 331, 15, 10.3)
        text(531, 354, "p", 16.5, "i")
        text(531, 377, "V", 16.5, "i")
        text(637.5, 409, "Bit planes at C", 17.4)
        arrow((714.5, 354), (758, 354))
        rect(758, 320, 137, 68, sky, 1.66)
        text(
            826.5,
            341,
            [italic("p"), R("("), italic("U"), R(") = "), italic("U"), R(" mod 2")],
            17,
        )
        text(826.5, 367, "1 bit per channel", 16.5)
        # Expand the third octet in the order used to read a hexadecimal
        # number. Channel 1 contributes bit 0 at the right end of the byte.
        with group("Packing the parity byte", True):
            mid = xsend + 2.5 * bw
            dx = 30.1
            left = mid - 4 * dx
            arrow((895, 354), (left - 26, 354), w=1.9, size=8)
            line(mid - 14, 277.5, mid - 59, 294.5, 1.55, black)
            line(mid + 14, 277.5, mid + 59, 294.5, 1.55, black)
            for i, (label, nib) in enumerate(
                [("High", octets[2][2] >> 4), ("Low", octets[2][2] & 15)]
            ):
                c = left + (2 + 4 * i) * dx
                text(c, 303, [R(label + " nibble  "), ("b", f"{nib:X}")], 16.35)
                poly(
                    [
                        (c - 2 * dx + 2, 318),
                        (c - 2 * dx + 2, 314),
                        (c + 2 * dx - 2, 314),
                        (c + 2 * dx - 2, 318),
                    ],
                    lw=1.5,
                )
            text(left - 15, 333, [italic("p"), sub("j")], 17.3)
            text(left - 15, 373, [italic("U"), sub("j")], 17.3)
            for i in range(8):
                j = 7 - i
                cx = left + (i + 0.5) * dx
                cell(cx - dx / 2, 322, dx, 22, "stripe", str(parity[j]), 17.4, "b", 1.5)
                arrow((cx, 362), (cx, 344.2), w=1.43, size=6.55)
                cell(
                    cx - dx / 2,
                    362,
                    dx,
                    21,
                    "#eef0f3",
                    f"{hi_c[j] // 16:02b}",
                    16.2,
                    "r",
                    1.4,
                )
                circle(cx, 394, 8, ch[j], 1.21)
                text(cx, 394, str(j + 1), 13.65)
            line(mid, 321.6, mid, 344.4, 2.4)
            text(mid, 412.7, "One extra byte per three frames", 16.9, "b")


def gateway():
    with group("Three received bases and surviving enhancements", True):
        text(164, 491, "Received bases", 17.9, "b")
        for i in range(3):
            y = 511 + i * 24
            text(93, y + 8, "ABC"[i], 16.4, "b")
            strip(113, y, [sky, gain] + [sky] * 7, 13.5, 16, lw=1.36)
        arrow((235, 543), (286, 543))
        text(163, 611, "Enhancement bits", 17.7, "b")
        for i, vals in enumerate([list("    "), trace[0]["B"], trace[0]["C"]]):
            y = 633 + i * 28
            text(93, y + 10, "ABC"[i], 17, "b")
            colors = [green[i], green[i]] + (
                [yellow[i], yellow[i]] if i < 2 else ["stripe"]
            )
            strip(113, y, colors, 28, 20, vals, 16.7)
            if i == 0:
                line(109, y - 2, 229, y + 22, 2.95, "#be382c")
                line(109, y + 22, 229, y - 2, 2.95, "#be382c")
        arrow((225, 671), (285, 671))
        arrow((197, 699), (252, 699), (252, 695), (285, 695))
        arrow(
            (183, 709),
            (183, 720),
            (860, 720),
            (860, 706),
            w=1.83,
            size=7.6,
            dash="6 3.5",
        )
    with group("Relative shifts and reconstruction", True):
        text(281, 490.8, "Base fields (ch. 1)", 17.8, "b", "start")
        text(513, 490.8, [("b", "Steps modulo 2"), sup("h", "bi")], 17.8)
        text(678, 490.8, "Relative shifts", 17.8, "b")
        text(
            925,
            490.8,
            [("b", "Sample reconstruction  "), R("("), italic("m"), R(" = 10)")],
            17.9,
        )
        # Residue and individual increments pass straight to reconstruction.
        arrow(
            (405, 528),
            (416, 528),
            (416, 504),
            (778, 504),
            (778, 559),
            (801, 559),
            w=1.7,
            size=7.5,
        )
        with group("Decoded base quantities"):
            widths = [24, 26, 37, 32]
            for k, lab in enumerate("irwq"):
                x = 286 + sum(widths[:k]) + widths[k] / 2
                text(
                    x,
                    513,
                    italic(lab)[1] if k == 0 else [italic(lab), sub("i")],
                    16.9,
                    "i",
                )
            for i, row in enumerate(worked):
                y = 524 + i * 20
                vals = [
                    row["phase"],
                    str(row["r"]),
                    str(row["w"]).replace("-", "−"),
                    str(row["q"]) if i else "–",
                ]
                for k, v in enumerate(vals):
                    cell(
                        286 + sum(widths[:k]),
                        y,
                        widths[k],
                        20,
                        [pale[i], gain, sky, gain][k],
                        v,
                        16.3,
                        "r" if k else "b",
                        1.45,
                    )
            arrow((405, 554), (427, 554), size=7.6, w=1.87)
        with group("Two transitions from the received bases"):
            rect(427, 513, 172, 71, sky, 1.55)
            # Brackets enclose the high-word shift before modulo reduction.
            text(
                513,
                526,
                [
                    R("("),
                    italic("r"),
                    sub("i"),
                    R(" + "),
                    italic("w"),
                    sub("i"),
                    R(" + "),
                    italic("d"),
                    sub("i"),
                    sub("+1", "r"),
                    R(") / 2"),
                    sup("m"),
                ],
                16.25,
            )
            poly([(444, 517), (444, 536), (450, 536)], lw=1.45)
            poly([(582, 517), (582, 536), (576, 536)], lw=1.45)
            for j in (0, 1):
                yy = 540 + 21 * j
                cell(
                    431,
                    yy,
                    52,
                    20,
                    pale[j + 1],
                    ["A → B", "B → C"][j],
                    15.25,
                    "r",
                    1.17,
                )
                val = worked[j]["r"] + worked[j]["w"]
                val2 = worked[j + 1]["boundary"]
                cell(483, yy, 112, 20, white, f"({val} + {val2})/1024", 14.8, "r", 1.17)
            arrow((599, 554), (620, 554), w=1.84, size=7.6)
        with group("Accumulate successive shifts"):
            for i, row in enumerate(worked):
                cx = 635 + 50 * i
                cell(cx - 15, 542, 30, 24, pale[i], str(row["offset"]), 17.8, "b", 1.55)
                text(cx, 578, [italic("δ"), sub(row["phase"], "r")], 16.8)
                if i:
                    text(cx - 25, 517, "+" + str(row["step"]), 16.1)
                    poly(
                        [(cx - 44, 542), (cx - 44, 530), (cx - 6, 530), (cx - 6, 535)],
                        lw=1.65,
                    )
                    tri((cx - 6, 529), (cx - 6, 542), 7.1)
            arrow((750, 554), (763, 554), (763, 654), (741, 654), w=1.9)
        with group("First samples and seven cumulative increments"):
            text(
                843,
                521.5,
                [
                    R("["),
                    italic("s"),
                    sub("i"),
                    R("]"),
                    sub("b"),
                    R(" = 2"),
                    sup("m"),
                    italic("x"),
                    sub("i"),
                    R(" + "),
                    italic("r"),
                    sub("i"),
                ],
                16.25,
            )
            text(
                944,
                521.5,
                [italic("Δ"), sub("1", "r"), R(" … "), italic("Δ"), sub("7", "r")],
                16.1,
            )
            text(1030, 521.5, [italic("e"), sub("i")], 16.4)
            # All three rows use the same amplitude gain. Each is placed
            # relative to its own first sample, with fixed sample spacing.
            for j, row in enumerate(worked):
                y = 533 + j * 17.1
                seq = row["samples"]
                cell(801, y, 23, 17.1, pale[j], row["phase"], 14.5, "b", 1.25)
                cell(824, y, 61, 17.1, gain, str(seq[0]), 15.1, "r", 1.25)
                rect(885, y, 116, 17.1, white, 1.25)
                cell(1001, y, 58, 17.1, gain, str(seq[-1]), 15.1, "r", 1.25)
                dots = [
                    (891.5 + 14.7 * k, y + 4.9 - (v - seq[0]) * 0.052)
                    for k, v in enumerate(seq)
                ]
                poly(dots, lw=1.4, ec="#204f78")
                for xx, yy in dots:
                    circle(xx, yy, 1.62, "#204f78", 0)
            arrow((1059, 560), (1081, 560), w=1.9, size=7.6)
        eeg(1082, 493, 95, 62, recovered, 9, 7.2)
        text(1136, 582, "192 samples", 16.8, "b")
    with group("One-channel carry example", True):
        text(281, 620, "Carry resolution for channel 1", 18.3, "b", "start")
        rect(285, 640, 174, 69, white, 1.67, black, 7)
        text(
            372,
            660,
            [
                R("("),
                italic("U"),
                sub("B", "r"),
                R(", "),
                italic("V"),
                sub("B", "r"),
                R(") = (0, 3)"),
            ],
            17.8,
        )
        text(321, 690, [italic("U"), sub("C", "r")], 17.8)
        op(347, 690, 6.7)
        text(384, 690, [italic("L"), sub("C", "r"), R(" = 1")], 17.8)
        arrow((459, 677), (511.5, 677))
        text(489, 657, "Test", 16.8)
        text(636, 620, "Candidates", 17.8, "b")
        rect(511.5, 630, 229, 81, white, 1.48, black, 6.5)
        for j, label_value in enumerate("ABC"):
            text(541 + 45 * j, 641, [italic("x"), sub(label_value, "r")], 16)
        text(685, 641, [italic("p"), R("("), italic("U"), sub("C", "r"), R(")")], 15.6)
        for j, orig in enumerate(trace[0]["candidates"][0]):
            yy = 651 + j * 30
            strip(518.5, yy, pale, 45, 24, [orig + n for n in range(3)], 17.5)
            cell(661, yy, 48, 24, "stripe", str(fields(orig + 2)[0] % 2), 17.3)
            if j == 0:
                line(717, yy + 12, 731, yy + 12, 2.65, "#7a7a7a")
            else:
                poly(
                    [(717, yy + 11), (722, yy + 16), (731, yy + 6)],
                    lw=2.7,
                    ec="#337435",
                )
        arrow((740.5, 693), (791, 693))
        rect(791, 639, 138, 67, powder, 1.7)
        text(860, 655, "Check parity", 17.3)
        cell(816, 669, 88, 26, orange)
        text(
            860,
            682,
            [italic("p"), R("("), italic("U"), sub("C", "r"), R(") = 1")],
            17.7,
        )
        arrow((929, 674), (975, 674))
        text(1096, 622, "Recovered high words", 17.7, "b")
        for j, label_value in enumerate("ABC"):
            text(1009 + 67 * j, 650, [italic("x"), sub(label_value, "r")], 17.8)
        strip(975.5, 664, pale, 67, 28, hi[0], 19, 1.8)
        text(1076, 711, "Decode all 8 channels", 16.6)
        arrow((986, 664), (986, 590.5), (852, 590.5), (852, 585.5), w=2.05, size=5.0)
    add("</svg>")


def generate():
    start()
    layout()
    sensor()
    gateway()
    fig.with_suffix(".svg").write_text("\n".join(o), encoding="utf8")
    (root / "example.json").write_text(
        json.dumps(
            dict(
                description="Constructed explanatory input only. No measured signal.",
                h=6,
                a=2,
                m=10,
                frames=X,
                high_words=hi,
                per_channel=trace,
                phase_C_planes=planes,
                parity_byte_bits_by_channel=parity,
                prepared_hex=[[f"{v:02X}" for v in row] for row in octets],
                bytes_kept=kept,
                channel_1_base_replay=worked,
                all_samples_exact=recovered == X,
            ),
            indent=2,
        ),
        encoding="utf8",
    )


def export():
    inkscape = (
        os.environ.get("INKSCAPE")
        or shutil.which("inkscape")
        or str(Path(os.environ.get("ProgramFiles", "")) / "Inkscape/bin/inkscape.com")
    )
    for ext, opt in [("pdf", []), ("png", ["--export-width=4960"])]:
        subprocess.run(
            [
                inkscape,
                str(fig.with_suffix(".svg")),
                f"--export-filename={fig.with_suffix('.' + ext)}",
            ]
            + opt,
            check=True,
        )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--export", action="store_true")
    args = ap.parse_args()
    generate()
    if args.export:
        export()
        article_fig.parent.mkdir(exist_ok=True)
        shutil.copyfile(fig.with_suffix(".pdf"), article_fig)
