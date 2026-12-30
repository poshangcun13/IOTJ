"""Standalone scalar prefix functions extracted from the project implementation.
Run with Python 3 and NumPy to verify relative shifts and prefix decodability.
"""

import itertools


def mask(n):
    return (1 << n) - 1


SEED = 13013


def prefix(x, h, a, i):
    """Return the prepared, least-significant-bit-first word for phase i."""
    if i not in (0, 1, 2) or a < 1 or 2 * a > h - 2:
        raise ValueError("Require phase 0,1,2 and 1 <= a <= (h-2)//2")
    # Bit 0 goes first. For phase 1 high a bits first, then the middle.
    # Phase 0 low h-a bits; phase 2 first a+1 bits then middle.
    hi = x >> (h - a)
    middle = (x >> a) & mask(h - 2 * a)
    if i == 0:
        return x & mask(h - a)
    if i == 1:
        return hi | (middle << a)
    return ((x & mask(a)) ^ hi) | ((hi & 1) << a) | (middle << (a + 1))


def size(h, a, i, short):
    return (a if short else h - a) + int(i == 2)


def solve_pair(z, d, h, a, s):
    """Recover the origin using only two protected prefixes and their offsets.

    Keys of z and d are phases 0, 1, 2. Values may also be NumPy arrays.
    s is the short phase or 3 for none. The caller masks each prefix first.
    """
    if (
        len(z) != 2
        or not set(z) <= {0, 1, 2}
        or not set(z) <= set(d)
        or s not in range(4)
    ):
        raise ValueError(
            "Expected two distinct phases, offsets, and a valid short position"
        )
    if a < 1 or 2 * a > h - 2:
        raise ValueError("Incompatible label widths")
    if 2 not in z:
        # A and B. A contributes its low prefix shifted to B, B its high.
        low = (z[0] + d[1] - d[0]) & mask(a if s == 0 else h - a)
        hi = z[1] & mask(a)
        if s == 0:
            low |= (z[1] >> a) << a
        return ((hi << (h - a)) + low - d[1]) & mask(h)
    check = z[2] & mask(a)
    if 0 in z:
        lo = (z[0] + d[2] - d[0]) & mask(a)
        hi = lo ^ check
        mid = (
            (z[2] >> (a + 1))
            if s != 2
            else (((z[0] + d[2] - d[0]) >> a) & mask(h - 2 * a))
        )
    else:
        # Known high a at phase B plus phase shift. Only the carry is unknown.
        v = (((z[1] & mask(a)) << (h - a)) + d[2] - d[1]) & mask(h)
        g = v >> (h - a)
        hi = (g + ((g ^ (z[2] >> a)) & 1)) & mask(a)
        lo = hi ^ check
        if s == 2:
            lo1 = (lo + d[1] - d[2]) & mask(a)
            return (
                ((z[1] & mask(a)) << (h - a)) + ((z[1] >> a) << a) + lo1 - d[1]
            ) & mask(h)
        mid = z[2] >> (a + 1)
    return ((hi << (h - a)) + (mid << a) + lo - d[2]) & mask(h)


def verify():
    import numpy as np

    rng = np.random.default_rng(SEED)
    n = [0, 0]
    for h in range(4, 25):
        for a in range(1, (h - 2) // 2 + 1):
            if h <= 8:
                x, o = [v.ravel().astype("i8") for v in np.indices((1 << h,) * 2)]
            else:
                x, o = rng.integers(0, 1 << h, (2, 2048))
            for s in range(3):
                for i, j in itertools.combinations(range(3), 2):
                    d = {i: 0, j: o}
                    z = {
                        t: prefix((x + d[t]) & mask(h), h, a, t)
                        & mask(size(h, a, t, t == s))
                        for t in d
                    }
                    assert (solve_pair(z, d, h, a, s) == x).all()
                    n[int(h > 8)] += len(x)
    return dict(exhaustive=n[0], random=n[1])


if __name__ == "__main__":
    print(verify())
