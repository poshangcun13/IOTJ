"""Exhaust both radii in the four-bit example. Run with assertions enabled."""

import hashlib
import json
from collections import Counter
from itertools import combinations, permutations, product
from pathlib import Path

import numpy as np


def direct(L):
    assert len(L) == 3 and all(set(t) == set(range(8)) for t in L)
    n = m = 0
    for i, j in permutations(range(3), 2):
        for d in (-1, 0, 1):
            assert len({(L[i][x], L[j][(x + d) % 16] % 2) for x in range(16)}) == 16
            n += 16
    for a, b in product(range(16), repeat=2):
        if any(u % 16 not in (0, 1, 15) for u in (a, b, a - b)):
            continue
        for sh, er in product(range(4), repeat=2):
            received = set()
            for x in range(16):
                received.add(
                    tuple(
                        L[i][(x + t) % 16] % (2 if sh == i else 8)
                        for i, t in enumerate((0, a, b))
                        if i != er
                    )
                )
                m += 1
            assert len(received) == 16
    return n, m


def masks():
    return sorted(sum(1 << x for x in s) for s in combinations(range(1, 16), 8))


def graph_info(edges):
    digest = hashlib.sha256()
    adj = {}
    for i, j in sorted(edges):
        digest.update(i.to_bytes(2, "little") + j.to_bytes(2, "little"))
        adj.setdefault(i, set()).add(j)
    triangles = [
        (i, j, k)
        for i, row in adj.items()
        for j in row
        for k in row & adj.get(j, set())
    ]
    return digest.hexdigest(), triangles


def buckets():
    # A five-bit slice starts at x-2. Its low bit belongs to x-2.
    ws = masks()
    slices = {
        w: [((w | (w << 16)) >> ((x - 2) % 16)) & 31 for x in range(16)] for w in ws
    }

    def feasible(i, *others):
        c = Counter(
            ((i >> x) & 1, tuple(slices[j][x] for j in others)) for x in range(16)
        )
        return all(n == c[(b, tuple(31 - s for s in sig))] for (b, sig), n in c.items())

    count = np.array([v.bit_count() for v in range(65536)], dtype=np.int8)
    words = np.array(ws, dtype=np.uint32)
    passed = 0
    edges = set()
    for k, i in enumerate(ws):
        cand = words[k + 1 :]
        for r in (0, 1, 2, 14, 15):
            cand = cand[count[cand & ((i | (i << 16)) >> r)] == 4]
        passed += len(cand)
        for j in cand.tolist():
            if feasible(i, j) and feasible(j, i):
                edges.add((i, j))
    sha, tris = graph_info(edges)
    solutions = [
        (i, j, k)
        for i, j, k in tris
        if feasible(i, j, k) and feasible(j, k, i) and feasible(k, i, j)
    ]
    return dict(
        masks=len(ws),
        pairs=len(ws) * (len(ws) - 1) // 2,
        correlated=passed,
        edges=len(edges),
        sha=sha,
        triangles=len(tris),
        solutions=len(solutions),
    ), edges


def matching():
    # Enumerate Boolean strings independently. No rotation or correlation pruning.
    same = {}
    opposite = {}
    for tail in product((0, 1), repeat=15):
        if sum(tail) != 8:
            continue
        bits = (0,) + tail
        s = [tuple(bits[(x + d) % 16] for d in range(-2, 3)) for x in range(16)]
        comp = [tuple(1 - b for b in row) for row in s]
        if sorted(comp) != sorted(s):
            continue
        i = sum(b << x for x, b in enumerate(bits))
        same[i] = [
            set(y for y in range(16) if bits[x] == bits[y] and x != y)
            for x in range(16)
        ]
        opposite[i] = [set(y for y in range(16) if s[x] == comp[y]) for x in range(16)]

    def ok(i, *rest):
        mates = [
            same[i][x].intersection(*(opposite[j][x] for j in rest)) for x in range(16)
        ]
        if not all(mates):
            return False

        def visit(todo):
            if not todo:
                return True
            x = min(todo)
            return any(visit(todo - {x, y}) for y in mates[x] & todo)

        return visit(set(range(16)))

    edges = {(i, j) for i, j in combinations(sorted(same), 2) if ok(i, j) and ok(j, i)}
    sha, tris = graph_info(edges)
    solutions = sum(ok(i, j, k) and ok(j, k, i) and ok(k, i, j) for i, j, k in tris)
    return dict(
        masks=len(same),
        edges=len(edges),
        sha=sha,
        triangles=len(tris),
        solutions=solutions,
    ), edges


def verify(labels):
    n, m = direct(labels)
    first, g = buckets()
    second, h = matching()
    assert g == h and first["solutions"] == second["solutions"] == 0
    return dict(pair_inputs=n, triple_inputs=m, primary=first, independent=second)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable Python assertions")
    spec = json.loads(
        (Path(__file__).resolve().parents[1] / "data/radius.json").read_text()
    )
    result = verify(spec["labels"])
    print(json.dumps(result, indent=2))
    assert result == spec["counts"]
