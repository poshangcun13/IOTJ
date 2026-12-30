"""Euler tour code for bounded displacements (Appendix A)."""

import itertools
from functools import lru_cache

import numpy as np

from .core import mask


@lru_cache(None)
def tour(a):
    q = 1 << a
    # Insert every column into row 0, all remaining rows into column 0.
    f = np.empty(2 * q * q, dtype=np.int32)
    n = 0

    def step(i, j, d):
        nonlocal n
        f[n] = (i * q + j) * 2 + d
        n += 1

    for x in range(q):
        for y in range(q):
            if x == 0 and y:
                for z in range(q):
                    step(z, y, 0)
            step(x, y, 1)
        step(x, 0, 0)
    inv = np.full_like(f, -1)
    inv[f] = np.arange(n)
    assert n == len(f) and (inv >= 0).all()
    u, v, d = (f // 2) // q, (f // 2) % q, f % 2
    assert np.array_equal((u + 1 - d) % q, np.roll(u, -1))
    assert np.array_equal((v + d) % q, np.roll(v, -1))
    return f, inv


def labels(x, h, a):
    q = 1 << a
    R = 1 << (h - 2 * a - 1)
    r = x % R
    edge = tour(a)[0][x // R].astype("i8")
    d = edge % 2
    late = r >= R // 2
    u = ((edge // 2) // q + late * (1 - d)) % q
    v = ((edge // 2) % q + late * d) % q
    tail = q * (r * 2 + d)
    return (u + tail, v + tail, (u + v) % q + tail)


def restore(big, small, shift, i, j, h, a):
    # shift = signed displacement short minus long. i long, j short.
    q = 1 << a
    R = 1 << (h - 2 * a - 1)
    assert np.max(np.abs(shift)) <= R // 2
    r = big // (2 * q)
    d = (big // q) % 2
    late = (r >= R // 2).astype("i8")
    step = (r + shift >= R // 2).astype("i8") - late
    z = {i: big % q, j: (small - step * ((d == j) | (j == 2))) % q}
    if 0 not in z:
        z[0] = (z[2] - z[1]) % q
    if 1 not in z:
        z[1] = (z[2] - z[0]) % q
    u = (z[0] - late * (1 - d)) % q
    v = (z[1] - late * d) % q
    ind = tour(a)[1][(u * q + v) * 2 + d].astype("i8")
    return ind * R + r


def naked(x, h, a):
    u = x >> (h - a)
    m = (x >> a) & mask(h - 2 * a)
    low = x & mask(a)
    return (x & mask(h - a), u + (m << a), (low ^ u) + (m << a))


@lru_cache(None)
def check(h, a):
    x = np.arange(1 << h, dtype="i8")
    radius = 1 << (h - 2 * a - 2)
    n = 0
    bad = []
    outside = []
    f = labels(x, h, a)
    g = naked(x, h, a)
    for delta in range(-radius - 1, radius + 2):
        y = (x + delta) & mask(h)
        s = labels(y, h, a)
        t = naked(y, h, a)
        for i, j in itertools.permutations(range(3), 2):
            if abs(delta) <= radius:
                got = restore(f[i], s[j] & mask(a), delta, i, j, h, a)
                assert np.array_equal(got, x)
                n += len(x)
                if len(np.unique((g[i] << a) + (t[j] & mask(a)))) < len(x):
                    bad.append([i, j, delta])
            else:
                k = (f[i] << a) + (s[j] & mask(a))
                w = k.argsort()
                dups = np.flatnonzero(np.diff(k[w]) == 0)
                if len(dups):
                    b = dups[0]
                    outside.append([i, j, delta, int(w[b]), int(w[b + 1])])
    assert bad and all(v[2] != 0 for v in bad) and outside
    return dict(
        h=h,
        a=a,
        D=radius,
        n=n,
        first_outside=outside[0],
        naked_bad=len(bad),
        first_naked=bad[0],
        one_table_bytes=tour(a)[0].nbytes,
    )
