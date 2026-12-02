"""Run the Yoshii bilateral clap timing analysis from the original ZIP files."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys


PACKAGE = Path(__file__).resolve().parent
DATES = ('20250708', '20250709', '20250715', '20250731', '20250806', '20250807')


def run_stage(name, command, **options):
    print(f'\n{name}', flush=True)
    try:
        subprocess.run(command, check=True, **options)
    except subprocess.CalledProcessError as error:
        raise SystemExit(f'{name} failed (exit code {error.returncode}). See the output above.') from error


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input-dir', required=True, type=Path, help='Directory containing the 12 original ZIP files')
    parser.add_argument('--output-dir', required=True, type=Path, help='New directory or existing empty directory')
    parser.add_argument('--matlab', default='matlab', help='MATLAB executable or its full path')
    parser.add_argument('--settings', type=Path, default=PACKAGE / 'review_settings.json')
    args = parser.parse_args()
    input_dir, output_dir, settings = (p.resolve() for p in (args.input_dir, args.output_dir, args.settings))
    missing = [f'{date}_{hand}.zip' for date in DATES for hand in ('l', 'r')
               if not (input_dir / f'{date}_{hand}.zip').is_file()]
    if missing:
        parser.error('Missing input ZIPs: ' + ', '.join(missing))
    if not settings.is_file():
        parser.error(f'Settings file does not exist: {settings}')
    matlab = shutil.which(args.matlab)
    if matlab is None:
        parser.error('MATLAB executable not found. Use --matlab with the full path.')
    try:
        import numpy  # noqa: F401
    except ImportError:
        parser.error('NumPy is required. Install it with python -m pip install -r requirements.txt.')
    if output_dir.exists() and (not output_dir.is_dir() or any(output_dir.iterdir())):
        parser.error(f'Output directory must be empty: {output_dir}')
    output_dir.mkdir(parents=True, exist_ok=True)
    detection = output_dir / 'detection'
    review = output_dir / 'review'
    per_trial = output_dir / '拍手時刻'
    settings_copy = output_dir / 'review_settings.json'
    shutil.copy2(settings, settings_copy)

    def python_stage(name, script, *paths):
        run_stage(name, [sys.executable, str(PACKAGE / script), *map(str, paths)])

    python_stage('1/6 Inventory input ZIPs', 'inventory.py', input_dir, detection)
    python_stage('2/6 Prepare paired trial records', 'prepare.py', input_dir, detection)
    matlab_env = dict(os.environ, YOSHII_DETECTION_DIRECTORY=str(detection), YOSHII_CODE_DIRECTORY=str(PACKAGE))
    run_stage('3/6 Detect peaks with MATLAB', [matlab, '-batch',
              "addpath(getenv('YOSHII_CODE_DIRECTORY')); assert(~isempty(which('findpeaks')), 'Signal Processing Toolbox is required'); detect_bilateral(getenv('YOSHII_DETECTION_DIRECTORY'))"],
              env=matlab_env, cwd=PACKAGE)
    python_stage('4/6 Build the review and final time tables', 'review_analysis.py', detection, review, settings_copy)
    python_stage('5/6 Export inspection figures', 'create_review_closeups.py', detection, review)
    python_stage('5/6 Export additional inspection figures', 'create_review_closeups.py', detection, review, '--additional')
    python_stage('6/6 Export per-trial CSVs', 'export_yoshii_trial_times.py', review / '02_拍手時刻_左右平均.csv', per_trial)
    print(f'\nCompleted: {output_dir}', flush=True)


if __name__ == '__main__':
    main()
