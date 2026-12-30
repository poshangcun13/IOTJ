"""Grant schedules, correlated erasures, delay and scoring in slot units."""

import numpy as np

from .native import POLICIES, ptr
from .replay import lens


def roll(y):
    return np.lib.stride_tricks.sliding_window_view(y, 3)


def ge(u, v, p, k):
    change = u < 1 / (k * (1 - p))
    change[0] = True
    return v[np.maximum.accumulate(np.where(change, np.arange(len(u)), 0))] < p


def joint(u, p, q, c):
    assert max(0, p + q - 1) <= c <= min(p, q)
    return u < p, (u < c) | ((u >= p) & (u < p + q - c))


def times(y, rep):
    n = y.n
    p = 0.02
    q = 0.1
    rng = np.random.default_rng(13013 + y.i * 100 + rep)
    bl = rng.random(n) < p
    el = rng.random(n) < q
    x, u, xx, uu, c, z1, z2 = np.random.default_rng(24027 + y.i * 100 + rep).random(
        (7, n)
    )
    delays = [
        np.where(a < 0.06, 1.25, np.where(a < 0.08, 2.25, 0.25)) for a in [z1, z2]
    ]
    arms = {
        "iid": (bl, el, None),
        "pairs": (bl, el, None),
        "reorder": (bl, el, "jitter"),
    }
    for k in (2, 4, 8):
        arms["burst" + str(k)] = (ge(x, u, p, k), ge(xx, uu, q, k), None)
    for mass in (0, 0.01, 0.02):
        arms["joint" + str(int(100 * mass))] = (*joint(c, p, q, mass), None)
    for fac in (1.15, 0.98):
        arms["fifo" + str(fac)] = (bl, el, fac)
    arms["combined"] = (*arms["burst4"][:2], 0.98)
    if rep == 0:
        arms["clean"] = (np.zeros(n, bool), np.zeros(n, bool), None)
    return arms, delays


def schedules(y):
    if y.n % 12:
        raise ValueError("The schedule sweep uses complete 12-slot blocks.")
    t = y.t
    u = {"A": t % 3 == 0, "B": t % 3 == 1, "C": t % 3 == 2}
    z = np.random.default_rng(28000 + y.i).integers(0, 3, size=y.n // 12)
    for i, name in enumerate("ABC"):
        u["s" + name] = (t % 3 == i) & (t % 12 < 9)
    u["random"] = (t % 3 == z[t // 12]) & (t % 12 < 9)
    for name, flags in u.items():
        assert roll(flags).sum(1).max() == 1 and flags.sum() == y.n // (
            3 if len(name) == 1 else 4
        )
    u["pair"] = t % 6 < 2
    return u


def sweep(y, lib, bank):
    """Return four policy counts for every condition and valid schedule."""
    schedules_map = schedules(y)
    zero = np.zeros(y.n)
    tight = np.ascontiguousarray(y.tight, "u1")
    reference = y.B + 6 + (2 * y.h - y.a) / 3
    results = {}
    queue = {}
    for rep in range(12):
        arms, delays = times(y, rep)
        for test, (lb, le, latency) in arms.items():
            if test == "clean":
                continue
            for key, flags in schedules_map.items():
                if (key == "pair") != (test in ("pairs", "combined")):
                    continue
                row = results.setdefault(test + "/" + key, [0] * 4)
                for i, mode in enumerate("RSUV"):
                    b, e, _ = lens(y, mode, flags)
                    if latency is None:
                        db = de = zero
                    elif latency == "jitter":
                        db, de = delays
                    else:
                        k = key, mode, latency
                        if k not in queue:
                            db = np.zeros(y.n)
                            de = np.zeros(y.n)
                            lib.fifo(
                                ptr(b),
                                ptr(e),
                                y.n,
                                reference * latency,
                                ptr(db),
                                ptr(de),
                            )
                            queue[k] = db, de
                        db, de = queue[k]
                    out = np.empty(y.n - 2, "u1")
                    counts = np.zeros(9, "i4")
                    lib.score(
                        y.n,
                        *[
                            ptr(a)
                            for a in (flags, b, lb, le, db, de, bank[mode], tight)
                        ],
                        POLICIES.index(mode),
                        ptr(out),
                        ptr(counts),
                    )
                    assert counts[:7].sum() == y.n - 2 and not counts[6]
                    row[i] += int(counts[0])
    assert len(results) == 72
    return results
