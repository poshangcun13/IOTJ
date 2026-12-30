"""Grant-aware independent scalar coding vs nested projections.
For a short/high pair only low a bits and h-a high bits are sent per channel.
Long/long uses parity to determine the one possible carry."""

import itertools

import numpy as np

from .core import mask


def code(x, h, a, i, short):
    low = x & mask(a)
    return low if short else ((x >> a) + 2 * i * low) & mask(h - a)


def decode(z, d, h, a, i, j, short):
    # Keys are PHASE ids independent of arrival order. d is relative to first state of window.
    if short in (i, j):
        t = i if j == short else j
        low = (z[short] + d[t] - d[short]) & mask(a)
        u = (z[t] - 2 * t * low) & mask(h - a)
        return ((u << a) + low - d[t]) & mask(h)
    shift = d[j] - d[i]
    base = shift >> a
    carry = (z[j] - z[i] - base) & 1
    diff = (z[j] - z[i] - base - carry) & mask(h - a)
    if j - i == 2:  # (0,2); divide by 4
        low = ((diff >> 2) - shift) & mask(a)
    else:
        low = ((diff >> 1) - j * shift) & mask(a)
    high = (z[i] - 2 * i * low) & mask(h - a)
    return ((high << a) + low - d[i]) & mask(h)


def verify():
    n = 0
    large = 0
    rg = np.random.default_rng(1273)
    for h in range(4, 25):
        for a in range(1, (h - 2) // 2 + 1):
            if h <= 8:
                x, off = [v.ravel().astype("i8") for v in np.indices((1 << h,) * 2)]
            else:
                x, off = rg.integers(0, 1 << h, size=(2, 2048))
            for s in range(3):
                for i, j in itertools.combinations(range(3), 2):
                    d = {i: 0, j: off}
                    z = {
                        phase: code((x + d[phase]) & mask(h), h, a, phase, phase == s)
                        for phase in d
                    }
                    assert np.array_equal(decode(z, d, h, a, i, j, s), x)
                    if h <= 8:
                        n += len(x)
                    else:
                        large += len(x)
    # Non-nested example: same h=4, a=1, phase0 long code sees only 3 MSBs.
    # With two long phase-0 prefixes, x=0 and 1 give equal first bit but different short labels.
    return dict(exhaustive=n, random=large, seed=1273)
