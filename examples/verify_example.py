"""Independently replay the illustrative integer example using only base fields and the received bit planes."""

import json
from pathlib import Path

root = Path(__file__).resolve().parent
z = json.loads((root / "example.json").read_text(encoding="utf8"))


def centered(k, b):
    u = k % 2**b
    return u if u < 2 ** (b - 1) else u - 2**b


# MSB-first digits of a six-bit word; the fields in the stream are LSB-first.
def payload(v):
    a, b, c, d, e, f = map(int, format(v % 64, "06b"))
    return [[f, e, d, c], [b, a, d, c], [b ^ f, a ^ e, b, d, c]]


assert [z["h"], z["a"], z["m"]] == [6, 2, 10]
frames = z["frames"]
assert len(frames) == 8
assert all(len(p) == 3 and all(len(s) == 8 for s in p) for p in frames)
# Serialize only the granted prefix. Bit j in each byte belongs to channel j.
base = []
tx = []
full_hex = []
for i, n in enumerate([4, 4, 3]):
    entries = []
    plane = [0] * (4 + (i == 2))
    for j, channel in enumerate(frames):
        samples = channel[i]
        inc = [centered(t - s, 16) for s, t in zip(samples, samples[1:])]
        residue = samples[0] % 1024
        q = (
            0
            if i == 0
            else (centered(samples[0] - channel[i - 1][-1], 16) + 512) // 1024
        )
        entries.append((residue, q, inc))
        v = (samples[0] % 65536) // 1024
        for k, val in enumerate(payload(v)[i]):
            plane[k] |= val << j
    base.append(entries)
    tx.append(plane[:n])
    full_hex.append([format(b, "02X") for b in plane])
assert full_hex == z["prepared_hex"]
assert [len(x) for x in tx] == z["bytes_kept"] == [4, 4, 3]
assert [format(b, "02X") for b in tx[2]] == ["B3", "B2", "A9"]
assert full_hex[2][3:] == ["FA", "D0"]
assert format(tx[2][2], "08b") == "10101001"
assert format(tx[2][2], "08b") == "".join(
    str((c[2][0] >> 14) & 1) for c in reversed(frames)
)
assert tx[2][2] == sum(b << i for i, b in enumerate(z["parity_byte_bits_by_channel"]))
rx = [None, tx[1], tx[2]]


def decode(base, rx):
    assert rx[0] is None
    out = []
    counts = []
    for j in range(8):
        shift = [0]
        for i in range(1, 3):
            prev, _, inc = base[i - 1][j]
            res, q, _ = base[i][j]
            w = sum(inc)
            boundary = 1024 * q + centered(res - prev - w, 10)
            shift.append((shift[-1] + (w + prev + boundary) // 1024) % 64)
        stream = [v >> j & 1 for part in rx[1:] for v in part]
        possible = list(range(64))
        lengths = [64]
        for k, obs in enumerate(stream):
            i = 1 if k < 4 else 2
            possible = [v for v in possible if payload(v + shift[i])[i][k % 4] == obs]
            if k == 5 and j == 0:
                assert possible == [11, 14]
            lengths.append(len(possible))
        assert len(possible) == 1
        if j == 0:
            assert shift == [0, 1, 2] and possible == [14]
            assert stream == [0, 0, 1, 1, 1, 0, 1]
            assert lengths == [64, 32, 16, 8, 4, 3, 2, 1]
        ch = []
        for i in range(3):
            low, q, inc = base[i][j]
            values = [centered((possible[0] + shift[i]) * 1024 + low, 16)]
            for delta in inc:
                values.append(centered(values[-1] + delta, 16))
            ch.append(values)
        out.append(ch)
        counts.append(lengths)
    return out, counts


out, counts = decode(base, rx)
assert out == frames
# Read back the labels of the detail strip against the independent decoder.
checks = []
assert len(z["channel_1_base_replay"]) == 3
for i, row in enumerate(z["channel_1_base_replay"]):
    residue, q, inc = base[i][0]
    v = out[0][i]
    check = dict(
        phase="ABC"[i],
        r=residue,
        w=sum(inc),
        q=q if i else None,
        inc=inc,
        samples=v,
        offset=(v[0] // 1024 - out[0][0][0] // 1024) % 64,
    )
    assert v[-1] == centered(v[0] + sum(inc), 16)
    if i:
        prev = out[0][i - 1]
        check["boundary"] = centered(v[0] - prev[-1], 16)
        check["step"] = (v[0] // 1024 - prev[0] // 1024) % 64
    assert row == check
    checks.append(check)
print(
    json.dumps(
        dict(
            payload_bytes=[len(v) for v in tx],
            erased="A",
            candidate_counts=counts,
            prepared_hex=full_hex,
            parity_msb_first=format(tx[2][2], "08b"),
            channel_1=checks,
            restored_samples=sum(len(v) for ch in out for v in ch),
            exact=True,
            scope="Constructed example with short C",
        ),
        indent=2,
    )
)
