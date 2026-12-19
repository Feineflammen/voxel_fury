"""Run identical routes against a committed reference and the current engine."""
import argparse
import json
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--reference', default='1d1371e')
    parser.add_argument('--seconds', type=float, default=10)
    parser.add_argument('--repeats', type=int, default=2)
    parser.add_argument('--output', type=Path, default=Path('benchmarks/suite'))
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    args.output.mkdir(parents=True, exist_ok=True)
    summaries = []
    for scenario in ('idle', 'walk', 'flight', 'fast', 'turns', 'lod', 'edits'):
        for repeat in range(args.repeats):
            for label, reference in (('baseline', args.reference), ('optimized', None)):
                output = args.output/f'{scenario}_{repeat}_{label}.json'
                cmd = [sys.executable, str(root/'tests/performance_probe.py'), '--scenario', scenario,
                       '--seconds', str(args.seconds), '--output', str(output.resolve())]
                if reference:
                    cmd.extend(('--reference', reference))
                result = subprocess.run(cmd, cwd=root, capture_output=True, text=True)
                output.with_suffix('.log').write_text(result.stdout+'\n'+result.stderr, encoding='utf-8')
                if result.returncode:
                    raise RuntimeError(f'{output}: benchmark failed; see {output.with_suffix(".log")}')
                data = json.loads(output.read_text(encoding='utf-8'))
                row = dict(repeat=repeat, version=label,
                           generation_ms=data['generation_ms'], build_mean_ms=data['build_mean_ms'],
                           **data['route'])
                summaries.append(row)
                print(json.dumps(row), flush=True)
                (args.output/'summary.json').write_text(json.dumps(summaries, indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    main()
