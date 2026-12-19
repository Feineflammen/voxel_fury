"""Summarize repeated paired routes without hiding tail regressions."""
import argparse
import csv
import json
from pathlib import Path
import statistics


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('directory', type=Path)
    args = parser.parse_args()
    rows = json.loads((args.directory/'summary.json').read_text(encoding='utf-8'))
    output = []
    metrics = ('generation_ms', 'build_mean_ms', 'mean_ms', 'p95_ms', 'p99_ms', 'max_ms',
               'fps_mean', 'fps_1_percent_low', 'fps_point1_percent_low', 'spike_total_ms')
    for scenario in dict.fromkeys(row['scenario'] for row in rows):
        versions = {version: [r for r in rows if r['scenario'] == scenario and r['version'] == version]
                    for version in ('baseline', 'optimized')}
        if not versions['baseline'] or len(versions['baseline']) != len(versions['optimized']):
            raise ValueError(f'Incomplete paired scenario: {scenario}')
        for metric in metrics:
            baseline, optimized = (statistics.median(r[metric] for r in versions[v]) for v in ('baseline', 'optimized'))
            output.append(dict(scenario=scenario, metric=metric, repeats=len(versions['baseline']),
                               baseline=baseline, optimized=optimized,
                               change_percent=(optimized/baseline-1)*100 if baseline else None))
    (args.directory/'comparison.json').write_text(json.dumps(output, indent=2)+'\n', encoding='utf-8')
    with (args.directory/'comparison.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=output[0].keys())
        writer.writeheader()
        writer.writerows(output)
    for row in output:
        if row['metric'] in ('mean_ms', 'p95_ms', 'fps_1_percent_low'):
            print(f"{row['scenario']:7} {row['metric']:20} {row['baseline']:8.2f} -> {row['optimized']:8.2f} ({row['change_percent']:+.1f}%)")


if __name__ == '__main__':
    main()
