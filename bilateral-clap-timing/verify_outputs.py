"""Compare the reconstructed timing tables with fingerprints from the reference run."""
import argparse
import csv
import hashlib
import json
from pathlib import Path


REFERENCE = Path(__file__).resolve().with_name('reference_outputs.json')


def read_table(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.reader(stream))


def fingerprint(path):
    # Compare cell strings including headers and row order across newline conventions.
    data = json.dumps(read_table(path), ensure_ascii=False, separators=(',', ':'))
    return hashlib.sha256(data.encode('utf-8')).hexdigest()


def verify(output_dir, reference):
    summary = json.loads((output_dir / 'review' / 'verification.json').read_text(encoding='utf-8'))
    for field, value in reference['summary'].items():
        if summary[field] != value:
            raise ValueError(f'{field}: expected {value}, got {summary[field]}')
    actual = {p.relative_to(output_dir).as_posix() for p in (output_dir / '拍手時刻').rglob('*.csv')}
    expected = set(reference['per_trial_csv'])
    if actual != expected:
        raise ValueError(f'Unexpected CSV set. Missing: {sorted(expected - actual)}; extra: {sorted(actual - expected)}')
    for path, digest in {**reference['per_trial_csv'], **reference['final_tables']}.items():
        if fingerprint(output_dir / path) != digest:
            raise ValueError(f'CSV content differs from the reference: {path}')
    return dict(summary=reference['summary'], matched_trial_csv=len(expected),
                matched_final_tables=len(reference['final_tables']), status='passed')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args()
    reference = json.loads(REFERENCE.read_text(encoding='utf-8'))
    print(json.dumps(verify(args.output_dir, reference), indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
