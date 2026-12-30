# Data inventory

[Home](../README.md) · [Reproduction guide](../docs/reproduction.md)

The files in this directory are the inputs for the paper figures, tables and regression checks. No recorded waveform, participant key or local recording path is included. The [worked example](../examples/example.json) uses constructed integer values.

## Recording sources

| Code | Dataset | Input selected in the study |
| --- | --- | --- |
| T | [THINGS-EEG2, NEMAR v1.1.1](https://doi.org/10.82901/nemar.nm000232) | Eight recordings, session 1, training run 1, 24-bit BDF, 1 kHz, seconds [450, 600) |
| A | [Alljoined-1.6M, NEMAR v1.0.2](https://doi.org/10.82901/nemar.nm000134) | Eight recordings, session 2, run 4, 16-bit EDF, 256 Hz, seconds [0, 150) |
| O | [Object Recognition in Healthy Aging, OpenNeuro v1.0.0](https://doi.org/10.18112/openneuro.ds005363.v1.0.0) | 35 recordings, multiplexed 16-bit BrainVision, 1 kHz, seconds [1500, 1650) |
| E | [EEG Motor Movement/Imagery Dataset, PhysioNet v1.0.0](https://doi.org/10.13026/C28G6P) | 109 R04 files screened, 106 eligible 16-bit EDF files at 160 Hz, seconds [0, 120) |
| MCD-EEG | [MCD-EEG on Hugging Face](https://huggingface.co/datasets/anonymous-588/MCD-EEG/tree/main) | 45 continuous recordings, 1 kHz, floating-point microvolts, seconds [0, 150) |

G. Schalk's EEG Motor Movement/Imagery Dataset is distributed by PhysioNet under the [Open Data Commons Attribution License v1.0](https://opendatacommons.org/licenses/by/1-0/). Cite each dataset used and follow the terms of its provider. The external links point to the datasets. The replay readers require the specific input formats above.

## Files and scope

| Files | Content |
| --- | --- |
| `reception.json` | Matched per-record counts for T, A, O and E, including refusals, receiver/layout comparisons and simulated delivery |
| `comparisons.json`, `results.json` | Primary calibration, method comparisons and verification summaries |
| `points.csv`, `posthoc.csv` | Per-record effects in percentage points and supplementary comparison counts for the public benchmarks |
| `arrival.json`, `schedule.csv` | Delivery estimates and schedule comparisons |
| `examples.csv` | Illustrative base lengths, budgets and phase positions |
| `test_counts.json`, `evidence.json` | Outcome counts, packet checks, control experiments, network and host summaries |
| `udp.csv` | Run-level timing and traffic summaries from the original local loopback experiment |
| `radius.json` | Finite radius-one witness and expected search counts |
| `scalp.json` | PhysioNet group-level centered RMS percentiles, electrode labels and template coordinates used for Figure 4 |
| `mcd.json` | MCD-EEG group-level quantization errors, saturation, byte use, delivery, signal-feature associations and interval estimates |
| `table_hashes.json` | Expected SHA-256 values for the 24 generated LaTeX fragments |

For the public benchmarks, paired count vectors preserve comparisons within recordings. Positions in different files are not participant identifiers. In `reception.json`, `N` is the number of three-frame starts and success vectors for each primary network setting follow R, S, U, V. A start can share two frames with the next start. The analysis uses recordings as the resampling unit.

[reception.py](../scripts/reception.py) recomputes paired summaries from released counts, including percentile intervals with 20,000 resamples. [schedule_stats.py](../scripts/schedule_stats.py) generates the schedule tables. [mcd.py](../scripts/mcd.py) renders previously calculated group estimates. Running the figure command does not repeat the original host timing measurements or refit MCD-EEG group estimates from participant records.
