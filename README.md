# Bilateral Clap Timing

MATLAB and Python code for estimating individual clap timestamps from bilateral wrist acceleration recordings in the on-beat, off-beat, and subdivision conditions.

## Published data

The [trial-level clap timing dataset](bilateral-clap-timing-data.zip) contains 53,938 derived timestamps from 119 trials (40 on-beat, 39 off-beat, and 40 subdivision). It includes one CSV per trial, a trial index, a list of the five single-hand timing decisions, and a data README. Times are in milliseconds relative to a common origin within each trial. Participant labels apply within each trial.

The CSVs can be used directly to calculate interclap intervals and between-participant timing differences.

## Code

The [analysis README](bilateral-clap-timing/README.md) describes the extraction pipeline, its settings, and the verification procedure. Running the extraction pipeline requires the original acceleration recordings as input.

See [Releases](https://github.com/koikeyukaqp-collab/bilateral-clap-timing/releases) for versioned packages.
