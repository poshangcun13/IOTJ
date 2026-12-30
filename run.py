"""Public command line. All outputs are local. Invoke without arguments for Figure 1."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def script(relative, *args):
    subprocess.run(
        [sys.executable, "-B", str(ROOT / relative), *args], cwd=ROOT, check=True
    )


def test():
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"))
    if not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful():
        raise SystemExit(1)


def verify():
    from onebyte import bounded, core, selection

    test()
    for label, func in (("Scalar", core.verify), ("Selection", selection.verify)):
        n = func()
        assert n["exhaustive"] == 2149632 and n["random"] == 2064384
        print(label, n, flush=True)
    checks = [
        bounded.check(h, a) for h in range(4, 10) for a in range(1, (h - 2) // 2 + 1)
    ]
    print("Bounded construction checks:", sum(x["n"] for x in checks), flush=True)
    script("scripts/radius.py")


def figures(export):
    outputs = ROOT / "outputs"
    os.environ.setdefault("MPLBACKEND", "Agg")
    for step in ["generate", "mcd", "schedule_stats"]:
        script("scripts/" + step + ".py")
    script("scripts/draw_framework.py", *(["--export"] if export else []))
    assert json.loads(
        (outputs / "framework/example.json").read_text(encoding="utf8")
    ) == json.loads((ROOT / "examples/example.json").read_text(encoding="utf8"))
    expected = json.loads((ROOT / "data/table_hashes.json").read_text(encoding="utf8"))
    for name, digest in expected.items():
        data = (outputs / "tables" / name).read_text(encoding="utf8")
        if hashlib.sha256(data.encode("utf8")).hexdigest() != digest:
            raise RuntimeError(f"Table differs from paper: {name}")
    names = "timeline gainlaw scalp ambiguity people external calibration certificate increments outcomes mcd allowance".split()
    targets = [outputs / "figures" / (n + ".pdf") for n in names] + [
        outputs / "framework/Fig1_framework.svg"
    ]
    if export:
        targets.append(outputs / "figures/framework.pdf")
    if not all(p.stat().st_size > 0 for p in targets):
        raise RuntimeError("Empty figure")
    print(f"13 figures generated. {len(expected)} table and macro fragments matched.")


def main():
    if not __debug__:
        raise SystemExit("Run without -O. These checks use Python assertions.")
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="command")
    for key, helptext in {
        "demo": "Replay the Figure 1 example using only the Python standard library",
        "test": "Run unit tests and optional C checks if already built",
        "verify": "Test scalar and selection codes and rerun both radius searches",
        "simulate": "Run 72 network settings on synthetic data using the native codec",
    }.items():
        commands.add_parser(key, help=helptext)
    plot = commands.add_parser(
        "figures", help="Recompute plots and table fragments from summary data"
    )
    plot.add_argument(
        "--pdf", action="store_true", help="Also export the Figure 1 SVG using Inkscape"
    )
    build = commands.add_parser("build", help="Build the optional C11 replay library")
    build.add_argument("--cc", help="One executable, e.g. gcc, clang or zig")
    for cmd, arg, helptext in [
        ("physionet", "directory", "Verify all R04 recordings against the reference"),
        ("primary", "manifest", "Verify the primary cohort using a private local CSV"),
        ("array", "path", "Replay one signed integer NumPy array"),
        ("mcd", "path", "Replay one supported Curry file in microvolts"),
    ]:
        sub = commands.add_parser(cmd, help=helptext)
        sub.add_argument(arg, type=Path)
        if cmd in ("array", "mcd"):
            sub.add_argument(
                "--index",
                type=int,
                default=0,
                help="Zero-based protocol index used for simulation seeds",
            )
        if cmd == "array":
            sub.add_argument("--bits", type=int, required=True)
            sub.add_argument("--fs", type=int, required=True)
            sub.add_argument(
                "--full", action="store_true", help="Include the full schedule sweep"
            )
    args = cli.parse_args()
    cmd = args.command
    if cmd in (None, "demo"):
        return script("examples/verify_example.py")
    if cmd == "verify":
        return verify()
    if cmd == "test":
        return test()
    if cmd == "figures":
        return figures(args.pdf)
    if cmd == "build":
        from onebyte.native import build

        return build(args.cc)
    from onebyte import studies

    if getattr(args, "index", 0) < 0:
        cli.error("Use a nonnegative protocol index")
    if cmd == "simulate":
        result = studies.synthetic()
    elif cmd == "primary":
        result = studies.primary(args.manifest)
    elif cmd == "physionet":
        result = studies.physionet(args.directory)
    elif cmd == "mcd":
        result = studies.mcd(args.path, args.index)
    else:
        result = studies.array(args.path, args.bits, args.fs, args.index, args.full)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
