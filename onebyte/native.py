"""Native replay of internally generated packets. No external packet parser."""

import ctypes as ct
import os
import platform
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
EXT = ".dll" if os.name == "nt" else ".dylib" if sys.platform == "darwin" else ".so"
LIB = ROOT / "build" / ("onebyte" + EXT)
POLICIES = ("R", "S", "Rfit", "U", "V", "L", "P", "K", "J")
PACKET = np.dtype([("b", "u1", 320), ("e", "u1", 32), ("nb", "i4"), ("ne", "i4")])


def build(compiler=None):
    """Pass an executable name or path. Zig is invoked as zig cc."""
    cc = compiler or os.environ.get("CC", "cc")
    cmd = [cc]
    if Path(cc).stem.lower() == "zig":
        cmd += ["cc"]
    cmd += ["-std=c11", "-O2", "-dynamiclib" if sys.platform == "darwin" else "-shared"]
    if os.name != "nt":
        cmd.append("-fPIC")
    LIB.parent.mkdir(exist_ok=True)
    subprocess.run(
        cmd + [str(ROOT / "native/codec.c"), "-o", str(LIB)], cwd=LIB.parent, check=True
    )
    print("Built", LIB.name, "for", platform.system())


def library():
    if not LIB.is_file():
        raise FileNotFoundError("First run python run.py build --cc <compiler>")
    lib = ct.CDLL(str(LIB))
    i, p = ct.c_int, ct.c_void_p
    lib.make.argtypes = [p] + [i] * 6 + [p] * 3
    lib.receive.argtypes = [p, i, i, i, p]
    lib.allcases.argtypes = [p, p, i, i, i, i, p]
    lib.fifo.argtypes = [p, p, i, ct.c_double, p, p]
    lib.score.argtypes = [i] + [p] * 8 + [i, p, p]
    lib.fifo.restype = lib.score.restype = None
    return lib


def ptr(a):
    if not a.flags.c_contiguous:
        raise ValueError("Noncontiguous native input")
    return a.ctypes.data


def pack(lib, frames, b, m, B, mode, short):
    """Return only locally generated, harness-compatible packet structs."""
    n = len(frames)
    if frames.shape != (n, 8, 8) or frames.dtype != np.int32 or not 3 <= n <= 1000000:
        raise ValueError("Use 3 to 1,000,000 signed int32 frames of shape (8, 8)")
    if not (5 <= b <= 24 and 1 <= m <= b - 4 and 7 <= B <= 320 and 0 <= short <= 3):
        raise ValueError("Invalid word width, budget or phase")
    if frames.min() < -(1 << (b - 1)) or frames.max() >= (1 << (b - 1)):
        raise ValueError("Signed sample outside declared width")
    flags = np.ascontiguousarray(np.arange(n) % 3 == short, dtype="u1")
    packets = np.zeros(n, PACKET)
    need = np.empty(n, "i4")
    err = lib.make(
        ptr(frames),
        0,
        n,
        b,
        m,
        B,
        POLICIES.index(mode),
        ptr(flags),
        ptr(packets),
        ptr(need),
    )
    if err:
        raise RuntimeError(f"Packet encoder returned {err}")
    return packets, need


def decisions(lib, frames, b, m, B, mode, short):
    """Test all four erasures at each start, checking every returned sample."""
    p, need = pack(lib, frames, b, m, B, mode, short)
    result = np.zeros((len(frames) - 2, 4), "u1")
    err = lib.allcases(
        ptr(p), ptr(frames), len(p), b, B, POLICIES.index(mode), ptr(result)
    )
    if err or (result > 1).any():
        raise RuntimeError(f"Incorrect decode ({mode}, {short}, {err})")
    return result, p, need
