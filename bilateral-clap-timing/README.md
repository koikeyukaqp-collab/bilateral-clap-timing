# Bilateral Clap Timing

MATLAB and Python code accompanying a study of on-beat, off-beat, and subdivision clapping. The pipeline estimates individual clap times from bilateral wrist acceleration recordings and exports condition-specific trial tables.

## Published timing data

The [public dataset](../bilateral-clap-timing-data.zip) contains the derived clap timestamps. Use the trial CSVs directly to calculate interclap intervals and between-participant timing differences.

## Input format for the extraction pipeline

The extraction pipeline requires the original acceleration recordings as input. The code, settings, and reference fingerprints correspond to the study dataset.

Place the twelve input ZIP archives in a single directory. The dates are `20250708`, `20250709`, `20250715`, `20250731`, `20250806`, and `20250807`. Each date needs a left-hand (`_l.zip`) and a right-hand (`_r.zip`) archive. For example, the first pair is `20250708_l.zip` and `20250708_r.zip`. Keep the recording folders inside each archive. Sensor CSVs contain timestamps in milliseconds in column B and the three acceleration components in columns C–E.

## Tested environment

- Windows
- MATLAB R2024a with Signal Processing Toolbox
- Python 3.12.14 with NumPy 2.3.5

## Run the extraction pipeline

From PowerShell in the repository folder, run the following commands. Replace the example paths with the paths on your computer. Choose a new or empty directory for the output. You can omit `--matlab` when `matlab` is on your command search path.

```powershell
python -m pip install -r requirements.txt
python run_analysis.py --input-dir "D:/study/input-zips" --output-dir "D:/study/clap-timing-output" --matlab "C:/Program Files/MATLAB/R2024a/bin/matlab.exe"
python verify_outputs.py --output-dir "D:/study/clap-timing-output"
```

`run_analysis.py` uses the bundled `review_settings.json` by default. Use `--settings` to specify a different copy. The verifier uses the bundled fingerprints for the study outputs. A `passed` result indicates agreement with the saved reference tables, including row order and all CSV cells.

## Processing and code

| File | Purpose |
| --- | --- |
| `run_analysis.py` | Runs the processing stages with the specified input and output directories. |
| `inventory.py`, `prepare.py` | Index the inputs, apply the recording exclusions, pair left and right trial records, and extract sensor CSVs. |
| `detect_bilateral.m` | Calculates acceleration magnitude and detects candidate peaks using a per-recording height threshold and a minimum separation of 500 ms. |
| `review_settings.json` | Records trial and peak exclusions, local search settings, and the five single-hand timing decisions. |
| `review_analysis.py` | Applies the review settings, estimates a trial-wide clock offset, matches left and right peaks in order, and writes review figures and final tables. |
| `apply_single_hand.py` | Adopts the corrected measured timestamp from the specified hand for each of the five reviewed events. |
| `create_review_closeups.py` | Generates waveform views around reviewed candidate peaks and artifacts. |
| `export_yoshii_trial_times.py` | Pivots the final timing table into one CSV per trial and sorts the files into condition folders. |
| `verify_outputs.py`, `reference_outputs.json` | Check the generated CSV tables against the saved reference fingerprints. |

The final time is the mean of the matched left and right timestamps after clock correction. Five reviewed events use the timestamp from one hand. Times share a trial origin at the earliest retained left-hand peak. Clock correction uses a constant offset per trial. The pipeline applies no timestamp interpolation.

## Output files

The output includes the raw CSV copies and initial detections in `detection/`, the review figures and final timing tables in `review/`, and condition-specific trial CSVs in `拍手時刻/`. The trial CSVs contain a clap number column followed by one time column per participant (`A`, `B`, and `C` for trios). A row gives the timing of the corresponding clap. Participant labels are local to each trial. Time values are in milliseconds. The pipeline retains the original Japanese output filenames, headers, and review notes for comparison with the reference files.

## Reproduction check

An end-to-end run into an empty output directory reproduced the peak-time series for 600 sensor recordings, both final CSV tables, and 119 per-trial CSVs. Those tables contain 53,938 clap timestamps, including the five single-hand decisions. The run used eleven original ZIP archives and a reconstruction of `20250708_r.zip` from 50 archived raw CSV files. Two stored copies of each of those 50 files were byte-identical. See [the verification report](reproduction_report.json).
