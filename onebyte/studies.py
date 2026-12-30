"""Optional checks using recordings supplied by the researcher. Return summaries only."""

import json
from collections import Counter
from pathlib import Path

import numpy as np

from .native import ROOT, library
from .network import sweep
from .readers import OtherRate, curry, digital_edf, integer_array
from .replay import bank, counts, features, independent, lens, prepare, quant, rank99


def physionet(directory):
    """Match all 14 external count fields without writing any per-record files."""
    lib = library()
    files = list(Path(directory).rglob("S???R04.edf"))
    paths = {f.name: f for f in files}
    if len(files) != 109 or len(paths) != 109:
        raise ValueError(
            "Provide exactly one copy of each of the 109 PhysioNet R04 EDF files"
        )
    expected = json.loads((ROOT / "data/reception.json").read_text(encoding="utf8"))[
        "external"
    ]
    rows = []
    skipped = 0
    for i in range(1, 110):
        name = f"S{i:03d}R04.edf"
        if name not in paths:
            raise ValueError("Unexpected R04 filename")
        try:
            x = digital_edf(paths[name])
        except OtherRate:
            skipped += 1
            continue
        y = prepare(x, 16, 160, i)
        rows.append(counts(y, bank(y, lib), 31000 + 100 * i))
    if len(rows) != 106 or skipped != 3:
        raise ValueError("Unexpected number of eligible recordings")
    cols = sorted(expected)
    # Preserve within-record pairing but do not require a published ID-to-row mapping.
    observed = Counter(tuple(row[k] for k in cols) for row in rows)
    if observed != Counter(zip(*(expected[k] for k in cols))):
        raise ValueError("Replay differs from the reference counts")
    return dict(
        records=len(rows),
        other_rate=skipped,
        fields_checked=len(cols),
        starts=sum(r["N"] for r in rows),
        delivery_errors=0,
        mean_sharing_loss_pp=float(np.mean([100 * r["tight"] / r["N"] for r in rows])),
    )


def signal(x, b, fs, index=0, full=False):
    """A local digital stream, or the deterministic smoke-test input."""
    lib = library()
    y = prepare(x, b, fs, index)
    cases = bank(y, lib)
    stats = counts(y, cases, 13013 + 100 * index)
    if full:
        profile = sweep(y, lib, cases)
        if profile["iid/A"] != [stats["received" + m] for m in "RSUV"]:
            raise RuntimeError("Independent and network scores differ")
        if np.any(
            np.array(list(profile.values()))[:, 2]
            < np.array(list(profile.values()))[:, 1]
        ):
            raise RuntimeError("U failed to retain an S success")
        stats["network_counts_RSUV"] = profile
    return stats


def synthetic():
    rng = np.random.default_rng(13013)
    a = np.clip(
        np.cumsum(rng.integers(-3, 4, (2 * 30 * 160, 8)), axis=0), -32768, 32767
    ).astype("i4")
    result = signal(a, 16, 160, full=True)
    result["network_rows"] = len(result.pop("network_counts_RSUV"))
    result["source"] = "synthetic integer walk"
    return result


def mcd_array(raw, index):
    """One Curry recording in microvolts, without exporting signal samples."""
    if raw.shape != (150000, 8) or not np.isfinite(raw).all():
        raise ValueError("Expected 150 s at 1000 Hz with eight finite channels")
    lib = library()
    rows = {}
    for name, b in [("Q24", 24), ("Q20", 20), ("Q16", 16), ("Wide", 24)]:
        x, delta = quant(raw, b, name == "Wide")
        z = prepare(x, b, 1000, index)
        if name == "Q24":
            limits = z.B + z.a, z.B + z.l
        matched = min(limits[0] - z.a, limits[1] - z.l)
        truth = raw[30000:].astype("f8")
        ideal = np.rint(truth / delta)
        clip = (ideal < -(1 << (b - 1))) | (ideal >= (1 << (b - 1)))
        err = x[30000:] * delta - truth
        if np.any(np.abs(err[~clip]) > delta / 2 + 1e-8):
            raise RuntimeError("Unclipped error exceeds half a step")
        for rule in ["own", "common"] if b < 24 else ["own"]:
            y = z if rule == "own" else prepare(x, b, 1000, index, matched)
            cases = bank(y, lib)
            result = counts(y, cases, 13013 + 100 * index)
            for phase in range(3):
                good = independent(y, cases, 13013 + 100 * index, phase)
                result["delivery_pct_" + ("ABC"[phase])] = {
                    k: 100 * v / (12 * (y.n - 2)) for k, v in good.items()
                }
            bsize, esize, cap = lens(y, "V", y.t % 3 == 0)
            result.update(
                step_uv=delta,
                clipped=int(clip.sum()),
                po3_clipped=int(clip[:, 4].sum()),
                rmse_uv=float(np.sqrt((err**2).mean())),
                mae_uv=float(abs(err).mean()),
                clean_rmse_uv=float(np.sqrt((err[~clip] ** 2).mean()))
                if (~clip).any()
                else None,
                nominal_bytes=float(cap.mean()),
                sent_bytes=float((bsize + esize).mean()),
                test_base_p99=rank99(y.bt),
                m=y.m,
            )
            if b == 24:
                feat = features(raw[:30000], x[:30000].reshape(-1, 8, 8), y)
                result["features"] = {
                    k: float(v) if np.isfinite(v) else None for k, v in feat.items()
                }
            rows[name + "/" + rule] = result
    return rows


def mcd(path, index):
    return mcd_array(curry(path), index)


def array(path, b, fs, index, full):
    return signal(integer_array(path), b, fs, index, full)


def primary_record(source, path, i):
    """Primary 150-second intervals. Caller chooses the correct session and run."""
    from .readers import brainvision

    if source == "T":
        x, b, fs = digital_edf(path, 1000, 150, 450, 24), 24, 1000
    elif source == "A":
        x, b, fs = digital_edf(path, 256, 150, 0, 16), 16, 256
    elif source == "O":
        x, b, fs = brainvision(path), 16, 1000
    else:
        raise ValueError("Source must be T, A, or O")
    return prepare(x, b, fs, i)


def benchmark(records):
    """Compare a complete locally supplied cohort, including adverse outcomes."""
    from collections import defaultdict

    reference = json.loads((ROOT / "data/reception.json").read_text(encoding="utf8"))[
        "primary"
    ]
    if "".join(s for s, _ in records) != "T" * 8 + "A" * 8 + "O" * 35:
        raise ValueError("Expected 8 T, 8 A, 35 O records, in protocol order")
    if len({Path(p).resolve() for s, p in records}) != 51:
        raise ValueError("Duplicate input file")
    lib = library()
    starts = 0
    actual = defaultdict(list)
    for i, (source, path) in enumerate(records):
        y = primary_record(source, path, i)
        cases = bank(y, lib)
        values = sweep(y, lib, cases)
        keys = sorted(reference[source]["success"])
        assert sorted(values) == keys
        actual[source].append(
            (y.n - 2, int(y.tight.sum()), *(tuple(values[k]) for k in keys))
        )
        starts += y.n - 2
    for source, ref in reference.items():
        success = ref["success"]
        goal = zip(
            ref["N"], ref["full"], *(map(tuple, success[k]) for k in sorted(success))
        )
        if Counter(goal) != Counter(actual[source]):
            raise ValueError(
                "Reference mismatch for "
                + source
                + ". Check file order and source versions."
            )
    return dict(
        records=len(records),
        starts=starts,
        matched_schedules=72,
        policies=4,
        delivery_errors=0,
    )


def primary(manifest):
    import csv

    path = Path(manifest).resolve()
    with path.open(encoding="utf-8-sig", newline="") as f:
        records = [
            (row["source"], path.parent / row["path"]) for row in csv.DictReader(f)
        ]
    return benchmark(records)
