"""Read only the eight selected channels of explicitly supplied local records."""

import re
from pathlib import Path

import numpy as np

keys = "O1 OZ O2 PO7 PO3 POZ PO4 PO8".split()


def _curry_header(p):
    hdr = Path(str(p) + ".dpo").read_text(encoding="utf-8-sig")

    def param(k):
        v = re.findall(r"(?m)^[ \t]*" + k + r"[ \t]*=[ \t]*(\S+)", hdr)
        if not v or len(set(v)) != 1:
            raise ValueError(f"Invalid Curry parameter: {k}")
        return v[0]

    labs = [
        s.strip().rstrip(".").upper()
        for s in hdr.split("LABELS START_LIST")[1]
        .split("LABELS END_LIST")[0]
        .splitlines()[1:]
        if s.strip()
    ]
    for k, v in dict(
        DataByteOrder="INTEL",
        DataSampOrder="SAMP",
        DataFormat="6",
        NumTrials="1",
        NumSessions="1",
        CommonScale="1",
        CommonOffset="0",
        DataUnit="uV",
        SampleFreqHz="1000",
        SampleTimeUsec="1000",
    ).items():
        if param(k) != v:
            raise ValueError(f"Incompatible Curry parameter: {k}")
    n = int(param("NumSamples"))
    c = int(param("NumChannels"))
    if len(labs) != c - 1 or not all(labs.count(k) == 1 for k in keys):
        raise ValueError("Invalid channel layout")
    idx = [labs.index(k) for k in keys]
    if n < 150000 or n * c * 4 != p.stat().st_size:
        raise ValueError("Short or inconsistent recording")
    return n, c, idx


def curry(path):
    """Read 150 s of the tested 1 kHz, little-endian multiplexed Curry layout."""
    path = Path(path)
    n, c, idx = _curry_header(path)
    x = np.memmap(path, mode="r", dtype="<f4", shape=(n, c))
    out = np.ascontiguousarray(x[:150000, idx])
    if not np.isfinite(out).all():
        raise ValueError("Nonfinite measurement")
    return out


class OtherRate(ValueError):
    """R04 records at a different sampling frequency are ineligible."""


def digital_edf(path, fs=160, seconds=120, offset=0, bits=16):
    """Unscaled EDF/BDF digital counts in one-second contiguous records.

    Fail on an ambiguous montage, discontinuous recording or short input.
    Only the record layout used here is supported, not general EDF conversion.
    """
    path = Path(path)
    if bits not in (16, 24) or fs <= 0 or offset < 0 or seconds < 1:
        raise ValueError("Invalid EDF options")
    width = bits // 8
    with path.open("rb") as f:
        h = f.read(256)
        if len(h) != 256 or not h[192:236].startswith(
            b"EDF+C" if width == 2 else b"BDF+C"
        ):
            raise ValueError("Expected continuous EDF+ or BDF+")
        n = int(h[252:256])
        length = int(h[184:192])
        records = int(h[236:244])
        if (
            not 8 <= n <= 512
            or length != 256 * (1 + n)
            or float(h[244:252]) != 1
            or records < offset + seconds
        ):
            raise ValueError("Unexpected record size or duration")
        t = f.read(n * 256)
    labels = [
        t[i * 16 : i * 16 + 16].decode("ascii").strip().rstrip(".").upper()
        for i in range(n)
    ]
    if not all(labels.count(k) == 1 for k in keys):
        raise ValueError("Missing or duplicate electrode")
    ix = [labels.index(k) for k in keys]
    lengths = [int(t[n * 216 + 8 * i : n * 216 + 8 * i + 8]) for i in range(n)]
    if any(
        v <= 0 for v in lengths
    ) or path.stat().st_size != length + width * records * sum(lengths):
        raise ValueError("Data length does not match header")
    if any(lengths[i] != fs for i in ix):
        raise OtherRate("Different sample rate")
    raw = np.memmap(
        path, dtype="u1", mode="r", offset=length, shape=(records, sum(lengths), width)
    )
    starts = np.cumsum([0] + lengths)
    channels = np.stack(
        [raw[offset : offset + seconds, starts[i] : starts[i] + fs, :] for i in ix],
        axis=2,
    )
    x = channels.reshape(-1, 8, width).astype("i4")
    counts = x[:, :, 0] + (x[:, :, 1] << 8)
    if width == 3:
        counts += x[:, :, 2] << 16
    counts[counts >= 1 << (bits - 1)] -= 1 << bits
    return np.ascontiguousarray(counts)


def integer_array(path):
    """A user-prepared single continuous recording, ordered as documented."""
    a = np.load(path, allow_pickle=False)
    if (
        not isinstance(a, np.ndarray)
        or a.dtype.kind != "i"
        or a.ndim != 2
        or a.shape[1] != 8
    ):
        raise ValueError("Expected signed integer .npy of shape (samples, 8)")
    return a


def brainvision(path, seconds=150, offset=1500):
    """Multiplexed 64-channel signed 16-bit ORHA digital stream at 1 kHz."""
    path = Path(path)
    header = path.with_suffix(".vhdr").read_text("utf-8-sig")
    if not all(
        k in header.splitlines()
        for k in [
            "BinaryFormat=INT_16",
            "SamplingInterval=1000",
            "DataOrientation=MULTIPLEXED",
        ]
    ):
        raise ValueError("Unexpected BrainVision header")
    lab = re.findall(r"^Ch(\d+)=([^,]+),", header, flags=re.M)
    if len(lab) != 64 or sorted(int(i) for i, n in lab) != list(range(1, 65)):
        raise ValueError("Expected 64 channels")
    labels = [n.strip().upper() for i, n in sorted(lab, key=lambda pair: int(pair[0]))]
    if any(labels.count(k) != 1 for k in keys):
        raise ValueError("Electrodes missing or duplicated")
    size = path.stat().st_size
    if size % 128 or size < (offset + seconds) * 1000 * 128:
        raise ValueError("Incomplete input")
    a = np.memmap(path, dtype="<i2", mode="r").reshape(-1, 64)
    return np.ascontiguousarray(
        a[offset * 1000 : (offset + seconds) * 1000, [labels.index(k) for k in keys]],
        dtype="i4",
    )
