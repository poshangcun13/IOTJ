"""Calibration, exact three-frame decisions, signal features and byte accounting."""

from types import SimpleNamespace as N

import numpy as np

from .native import decisions, library


def quant(x, b, unit=False):
    d = 1.0 if unit else 131072.0 / (1 << b)
    z = np.rint(x.astype("f8") / d)
    lim = 1 << (b - 1)
    return np.clip(z, -lim, lim - 1).astype("i4"), d


def sign(z, b):
    return ((z + (1 << (b - 1))) & ((1 << b) - 1)) - (1 << (b - 1))


def zig(z):
    return np.where(z < 0, -2 * z - 1, 2 * z)


def boundary(f, b):
    x = f[:, 0] - np.roll(f[:, -1], 1, axis=0)
    x[0] = 0
    return sign(x, b)


def qbits(d, m):
    q = (d + (1 << (m - 1))) >> m
    return 1 + q.any(1) * np.sum(1 + 2 * np.floor(np.log2(1 + zig(q))).astype("i4"), 1)


def need(f, b, m):
    a = (
        np.ceil(np.log2(1 + zig(sign(np.diff(f, axis=1), b)).max(axis=1)))
        .astype("i4")
        .sum(1)
    )
    return (6 + m + ((40 + 7 * a + qbits(boundary(f, b), m) + 7) // 8)).astype("i4")


def rank99(x):
    return int(np.partition(x, (99 * len(x) - 1) // 100)[(99 * len(x) - 1) // 100])


def cal(g, b):
    d = boundary(g, b)
    m = min(
        b - 4,
        min(range(1, b), key=lambda v: 8 * v * len(g) + 2 * int(qbits(d, v).sum())),
    )
    hist = need(g, b, m)
    h = b - m
    a = (h - 2) // 2
    return N(b=b, m=m, h=h, a=a, l=h - a, B=rank99(hist), hist=hist)


def channel(f, z):
    t = np.arange(len(f))
    bt = need(f, z.b, z.m)
    good = bt <= z.B
    r = good[:-2] & good[1:-1] & good[2:]
    tight = r & (bt[t[:-2] + (2 - t[:-2]) % 3] == z.B)
    k = t[:-2]

    def hi(q):
        return (f[k + (q - k) % 3, 0, :] & ((1 << z.b) - 1)) >> z.m

    cert = (((hi(2) - hi(1)) % (1 << z.a)) == 0).all(axis=1)
    return N(
        **vars(z),
        f=f,
        t=t,
        n=len(t),
        bt=bt,
        r=r,
        tight=tight,
        s=r & ~tight,
        cert=r & (~tight | cert),
    )


def streak(mask):
    a = np.flatnonzero(np.diff(np.r_[False, mask, False].astype("i1")))
    return int(np.max(a[1::2] - a[::2], initial=0))


def features(raw, f, z):
    u = raw.astype("f8")
    rms = np.mean(np.std(u, axis=0))
    mad = np.mean(np.median(abs(np.diff(u, axis=0)), axis=0))
    with np.errstate(invalid="ignore", divide="ignore"):
        corr = np.abs(np.corrcoef(u.T)[np.triu_indices(8, 1)])
    x = f.reshape(-1, 8)
    vo = sign(np.diff(x, axis=0), z.b)
    ent = []
    for a in vo.T:
        n = np.unique(a, return_counts=True)[1]
        pr = n / n.sum()
        ent.append(-np.sum(pr * np.log2(pr)))
    flips = np.diff((f[:, 0] & ((1 << z.b) - 1)) >> z.m, axis=0) != 0
    return dict(
        rms=rms,
        mad1=mad,
        corr=corr.mean(),
        defined=np.isfinite(corr).sum(),
        entropy=np.mean(ent),
        flip=flips.mean(),
    )


def lens(y, mode, flags):
    b = y.bt
    B = y.B
    c = y.c
    g = np.where(flags, y.a, y.h - y.a)
    a = 6 + g
    cap = B + a
    if mode == "R":
        bb = np.where(b <= B, B, 0)
        ee = a + c
        cap = cap + c
    elif mode == "Rfit":
        bb = np.where(b <= B - c, B - c, 0)
        ee = a + c
    elif mode in ["S", "U", "V"]:
        bb = np.where(b <= B, B - (c & (b < B)), 0)
        ee = a + (c & (b != B))
    elif mode in ["L", "P"]:
        bb = np.where(b <= B, B, 0)
        ee = a
    else:
        if mode == "K":
            cap = np.full(len(b), B)
        need = b + c * y.h
        bb = np.where(need <= cap, need, 0)
        ee = np.zeros_like(bb)
    assert (bb + ee <= cap).all()
    return bb.astype("i4"), ee.astype("i4"), cap


def prepare(x, b, fs, index=0, cap=None):
    """Split one contiguous integer stream into calibration and scoring frames."""
    x = np.asarray(x)
    ncal = 30 * fs
    if not 5 <= b <= 24 or not 0 < fs or ncal % 8 or len(x) < ncal + 24 or len(x) % 8:
        raise ValueError("Need 30 whole calibration seconds, then >=3 whole frames")
    if (
        x.shape != (len(x), 8)
        or x.dtype.kind != "i"
        or int(x.min()) < -(1 << (b - 1))
        or int(x.max()) >= 1 << (b - 1)
    ):
        raise ValueError(
            "Expected signed samples within the declared width, eight channels"
        )
    f = np.ascontiguousarray(x, dtype="i4").reshape(-1, 8, 8)
    z = cal(f[: ncal // 8], b)
    if cap is not None:
        z.B = int(cap)
    if not 7 <= z.B <= 320:
        raise ValueError("Budget outside the harness limits")
    y = channel(f[ncal // 8 :], z)
    y.i = index
    y.fs = fs
    y.c = y.t % 3 == 2
    return y


def bank(y, lib=None, modes=("R", "S", "U", "V")):
    """Cache exact vs. refused for every start, short phase and erased phase."""
    if lib is None:
        lib = library()
    cases = {}
    for mode in modes:
        cube = np.zeros((y.n - 2, 4, 4), "u1")
        for sh in range(4):
            d, p, raw = decisions(lib, y.f, y.b, y.m, y.B, mode, sh)
            b, e, cap = lens(y, mode, y.t % 3 == sh)
            if not (
                np.array_equal(raw, y.bt)
                and np.array_equal(b, p["nb"])
                and np.array_equal(e, p["ne"])
                and np.all(b + e <= cap)
            ):
                raise RuntimeError("C and Python byte counts disagree")
            cube[:, sh] = d
        cases[mode] = cube
    if set(cases) >= {"R", "S", "U", "V"}:
        assert np.all(cases["R"] == y.r[:, None, None])
        assert np.all(cases["S"] == y.s[:, None, None])
        assert np.array_equal(cases["U"].all((1, 2)), y.s)
        assert np.array_equal(cases["V"][:, 0], cases["R"][:, 0])
        assert np.array_equal(cases["U"][:, 2], cases["V"][:, 2])
        assert np.all(cases["V"].all((1, 2)) >= y.cert)
        assert np.array_equal(
            cases["V"].all((1, 2)), cases["V"][:, 1, 0] & cases["V"][:, 2, 0]
        )
    return cases


def independent(y, cases, seed, short=0, repeats=12):
    """Count exact deliveries. All policies see identical masks within each draw."""
    totals = {mode: 0 for mode in cases}
    for rep in range(repeats):
        rng = np.random.default_rng(seed + rep)
        bases = rng.random(y.n) >= 0.02
        loss = np.lib.stride_tricks.sliding_window_view(rng.random(y.n) < 0.10, 3)
        valid = bases[:-2] & bases[1:-1] & bases[2:] & (loss.sum(1) <= 1)
        rows = y.t[:-2]
        er = np.where(loss.any(1), (rows + loss.argmax(1)) % 3, 3)
        for k, v in cases.items():
            totals[k] += int((valid & (v[rows, short, er] == 1)).sum())
    return totals


def counts(y, cases, seed):
    tight = y.tight
    actual = cases["V"].all((1, 2))
    delivered = independent(y, cases, seed)
    return dict(
        N=y.n - 2,
        cap=y.B,
        full=int((y.bt == y.B).sum()),
        R=int(y.r.sum()),
        S=int(y.s.sum()),
        tight=int(tight.sum()),
        actual=int((actual & tight).sum()),
        cert=int((y.cert & tight).sum()),
        V16=int(actual.sum()),
        worstS=streak(~y.s) * 8 / y.fs,
        **{"received" + k: v for k, v in delivered.items()},
    )
