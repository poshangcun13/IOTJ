# OneByte

**The One-Byte Cost of Prefix Truncation for Late-Joining Sensor Gateways**

Menghao Fang, Yuanyuan Wang, Shuqin Zhang, Junyao Chen, Zhaojie Lin, Xiangyu Yan, Haojun Fan, and Lulu

[中文说明](README.zh-CN.md) · [Reproduction guide](docs/reproduction.md) · [Data sources](data/README.md) · [MCD-EEG](https://huggingface.co/datasets/anonymous-588/MCD-EEG/tree/main) · [Citation](CITATION.cff)

A gateway that joins a sensor stream midway may receive every difference and still lack the first sample. This repository implements the encoder and decoder, tests when exact recovery is possible, and reproduces the paper's figures and numerical tables.

## Try the example

From the repository root, run the following with Python 3.10. The example needs only the standard library.

~~~sh
python run.py demo
~~~

In this three-frame example the scheduler shortens C and the network drops enhancement A. The 4, 4 and 3 bytes are enhancement payloads before loss, excluding headers. The decoder recovers all **192 integers** from the three bases and the two surviving enhancements. Look for `"restored_samples": 192` and `"exact": true`. The input is constructed, so the demo works offline without EEG files.

![Three-frame encoding, prefix truncation, and reconstruction of a sensor stream](docs/framework.svg)

## What costs one byte?

Each of eight channels maps its current high word to a fixed string before the grant is known. The scheduler can transmit only a prefix. For three consecutive frames, suppose all three bases arrive, at most one enhancement is erased, and at most one grant is short. With arbitrary integer translations and whole-byte increases, **one extra application byte per triple** is necessary and sufficient. Phase C packs one parity bit per channel into that byte.

The interface matters. Selecting between prepared descriptions or coding channels in pairs can eliminate the increment. The tests also include a case in which changing the layout makes a previously recoverable window ambiguous.

## Reproduce the results

Use a fresh Python environment. The [guide](docs/reproduction.md) includes Windows and Unix setup instructions.

~~~sh
python -m pip install -r requirements.txt
python run.py test
python run.py verify
python run.py figures
~~~

| Command | What it does | Additional tools |
| --- | --- | --- |
| `python run.py verify` | Runs the tests, finite code checks and displacement searches | None beyond the Python dependencies |
| `python run.py figures` | Generates Figure 1 as SVG, Figures 2–13 as PDFs, and checks 24 table and macro files | Add `--pdf` with Inkscape for Figure 1 as PDF |
| `python run.py build --cc gcc` | Builds the optional packet replay library | GCC, Clang or Zig |
| `python run.py simulate` | Evaluates 72 combinations of schedules and simulated network conditions on synthetic integers | Built library |
| `node examples/check.js` | Checks the browser example across 32 configurations | Node.js |

With the library built, run `python run.py test` again to include the native checks. The [recording guide](docs/reproduction.md#local-recordings) explains `array`, `primary`, `physionet` and `mcd`.

## Repository map

- [onebyte/](onebyte/) contains the reference algorithms, readers, calibration, simulated network and replay code.
- [native/](native/) implements serialization and recovery in C11.
- [examples/](examples/) contains matching Python and JavaScript examples.
- [tests/](tests/) covers recovery, ambiguity, saturation and packet handling.
- [scripts/](scripts/) generates the paper figures, statistics and LaTeX fragments.
- [data/](data/README.md) documents the released counts, aggregate statistics and dataset citations.

No recordings or participant lookup tables are bundled. The scripts read files locally and never download datasets. The MCD-EEG plots use group summaries. Exact recovery refers to the transmitted integers, including any quantization or clipping already applied. Network results are simulations. Recorded host timings are supplied as measurements from the original experiment.

## Citation

Please cite the [software](CITATION.cff) and the [original datasets](data/README.md#recording-sources) you use. The manuscript title and author order appear above. The dataset providers specify their own terms of use.
