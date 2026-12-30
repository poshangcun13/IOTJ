# Reproduction guide

[Home](../README.md) · [Data inventory](../data/README.md) · [中文](../README.zh-CN.md)

## Installation

Run commands from the repository root with Python 3.10. The scripts use assertions. Leave Python optimization disabled.

~~~sh
python -m venv .venv
~~~

Activate the environment with `.\.venv\Scripts\Activate.ps1` in Windows PowerShell or `. .venv/bin/activate` in a POSIX shell. Then install the numerical and plotting dependencies.

~~~sh
python -m pip install -r requirements.txt
python run.py --help
~~~

The Python reference implementation, the searches and the figures work without a compiler. For packet-level replay use **one** of the following commands, depending on the available compiler.

~~~sh
python run.py build --cc gcc
python run.py build --cc clang
python run.py build --cc zig
~~~

The compiler argument can also be a path to a single executable. The build uses C11 and expects a 32-bit `int` and arithmetic right shifts of negative signed integers. Rebuild locally after changing platforms or updating the C source. The native library consumes packets created within the replay harness. It has no live network input.

## Verification

~~~sh
python run.py demo
python run.py test
python run.py verify
python run.py simulate
~~~

1. The demo reads [the constructed example](../examples/example.json). The matching JavaScript implementation runs with `node examples/check.js`.
2. The test suite has six Python checks plus four checks that require the compiled library. These include a counterexample with a short B and missing A. With a B-to-C shift of −3, removing parity changes the candidate set from {0} to {0, 53}.
3. `verify` includes the tests. For each of scalar truncation and local selection, it checks 2,149,632 exhaustive cases at widths 4–8 and 2,064,384 seeded cases at widths 9–24. It also tests the bounded construction and runs two independent searches at high-word width 4 and short-label width 1. The stored witness works at radius 1. Both searches find no solution at radius 2. Run `python scripts/radius.py` for just the finite search.
4. `simulate` needs the native build. It generates a seeded integer walk with 30 seconds for calibration and 30 seconds for testing at 160 Hz. Expect 598 three-frame starts and 72 network/schedule combinations. These are synthetic checks.

## Which bytes are available?

| Policy | What happens at the phase-C slot |
| --- | --- |
| R | Reserve an additional byte for parity. |
| S | Use a spare base byte if available. At a full base, refuse the window. |
| U | Use the same transmitted bytes as S and test whether the origin is unique. |
| V | At a full base, remove the parity plane, move the suffix forward and test uniqueness. |

Three consecutive bases must fit and arrive. A refused window and an erroneously decoded window count as different outcomes. The policies can refuse windows even when every delivered integer is correct.

[onebyte/replay.py](../onebyte/replay.py) handles calibration, base lengths and per-window decisions. [onebyte/network.py](../onebyte/network.py) generates packet loss, delay and grant schedules. The independent arm uses base loss 0.02, enhancement loss 0.10 and 12 replicates. Replicate `r` uses seed `13013 + 100*i + r` for zero-based protocol index `i`. The external benchmark uses `31000 + 100*i + r` with the public record number. Keep the index fixed for paired comparisons.

## Figures and tables

~~~sh
python run.py figures
~~~

| Output | Contents |
| --- | --- |
| `outputs/framework/Fig1_framework.svg` | Vector diagram generated from the worked example |
| `outputs/figures/` | Twelve PDF figures, plus the diagram PDF when requested |
| `outputs/tables/` | LaTeX table bodies and numeric macros checked against the manuscript |
| `outputs/schedule_statistics.csv` | 648 summary rows for the schedule analysis |

The figure command reads the [released inputs](../data/README.md). It compares the worked example with `examples/example.json` and checks the SHA-256 digests of 24 UTF-8 fragments with line endings normalized to LF. These fragments include macros and table components. They do not correspond one-to-one to numbered tables. No TeX installation is needed.

For the diagram PDF, install Inkscape on the executable search path or set `INKSCAPE` to its executable and run `python run.py figures --pdf`. Figures prefer Times New Roman and fall back to Liberation Serif or DejaVu Serif. Set `ONEBYTE_FONT` to an installed family to override this choice. The repository includes no font files. Fonts and renderer versions affect visual output.

## Local recordings

Build the native library first. Obtain recordings from the [data providers](../data/README.md#recording-sources) under the applicable terms. Store the recordings, local manifests and individual outputs outside this repository. Each command below reads only user-supplied files. Paths are examples.

### A digital stream

~~~sh
python run.py array /data/stream.npy --bits 16 --fs 160 --index 0 --full
~~~

Use a signed-integer NumPy array with shape `(samples, 8)`. Column order is O1, Oz, O2, PO7, PO3, POz, PO4, PO8. Declare a signed width from 5 through 24 bits. The first 30 seconds calibrate the encoder. Both calibration and test intervals must contain whole frames of eight samples per channel. At least three test frames are required. The optional `--full` sweep needs a multiple of 12 test frames. Do not concatenate unrelated trials or include padding.

The first test frame starts phase A. Each three-frame window advances by one frame. `N` counts test starts. `tight` counts starts that qualify under R and have a full phase-C base. `receivedR` through `receivedV` count successful windows over 12 independent-loss replicates. The corresponding delivery denominator is `12 * N`. Network count vectors use policy order R, S, U, V.

### PhysioNet external validation

~~~sh
python run.py physionet /data/eegmmidb
~~~

Supply exactly one copy of each R04 EDF file, `S001R04.edf` through `S109R04.edf`, anywhere under the supplied directory. The reader uses seconds [0, 120). Three recordings have a different sampling rate. The expected result is 106 eligible recordings at 160 Hz and 190,588 starts. The check compares the joint distribution of all 14 per-record count fields with the released reference while preserving the pairing of fields within each record.

### Primary benchmark

~~~sh
python run.py primary /data/local-manifest.csv
~~~

The local CSV has headers `source,path`. Paths can be absolute or relative to the manifest. Supply eight T rows, eight A rows and 35 O rows in protocol order. Use the binary `.eeg` file for O with a matching `.vhdr` alongside it. The [source table](../data/README.md#recording-sources) lists the selected intervals.

The benchmark compares 675,618 starts across 51 recordings, four policies and 72 combinations. Exact matching requires the original record selection and seed assignment. The repository omits the file-to-participant mapping. With a different selection, use `array` to evaluate each recording and `figures` to reproduce the paper summaries from the included counts.

### MCD-EEG

~~~sh
python run.py mcd /data/record.cdt --index 0
~~~

This command expects a continuous single-session Curry `.cdt` with its adjacent `.cdt.dpo` header. The supported layout is little-endian, sample-major float32 in microvolts at 1 kHz with unit gain, zero offset and the recorded channel labels. It reads seconds [0, 150). Epoched or padded arrays cannot substitute for this input.

Q16, Q20 and Q24 have step sizes of 2, 0.125 and 0.0078125 µV. The encoder rounds ties to even and clips to the signed range. The wide 24-bit control uses 1 µV steps. Results include clipping counts for all channels and PO3, reconstruction errors against the input, byte counts, and delivery under three short-grant phases. Q16 and Q20 also run under the common budget derived from Q24. The five signal features use the calibration interval for Q24 and the wide control.

The command reports a single recording locally. The public MCD-EEG figure and tables use group estimates from 45 recordings. They preserve the observed PO3 saturation, the wide-range comparison and uncertainty estimates. Re-estimating the cohort intervals from raw recordings requires separate access to the original inputs and pairing.
