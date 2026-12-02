# Bilateral Clap Timing

This repository contains MATLAB and Python code for extracting individual clap timestamps from bilateral acceleration recordings in the on-beat, off-beat, and subdivision conditions.

## Code and reproduction

See the [analysis README](bilateral-clap-timing/README.md) for software requirements, input formats, and commands. The extraction pipeline takes the original acceleration recordings as input. The public dataset below contains the derived clap timestamps, so users can compute interclap intervals and between-participant timing differences directly from those tables.

## Data

Download the [trial-level clap timing data](bilateral-clap-timing-data.zip). The archive contains 119 trial CSVs (40 on-beat, 39 off-beat, and 40 subdivision), an index, a record of the five single-hand timing decisions, and a data README. Timestamps are in milliseconds and share a common origin within each trial. Participant labels are trial-specific. The raw acceleration recordings are required to rerun peak detection and are not included in the timing archive.

## Versions

See [Releases](https://github.com/koikeyukaqp-collab/bilateral-clap-timing/releases) for versioned copies of the code and data.
