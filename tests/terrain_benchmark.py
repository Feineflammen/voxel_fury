"""Compare full voxel generation/transfer, threads and Windows process workers.

No renderer or saved world is opened. Results include IPC and pool startup;
warm rounds reuse workers. Returned dictionaries match the current engine API.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import pickle
import statistics
import sys
import time
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def generate(key):
    from world.terrain import generate_chunk
    return generate_chunk(*key)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=Path('benchmarks/terrain_workers.json'))
    parser.add_argument('--workers', type=int, default=2)
    args = parser.parse_args()
    keys = [(x, z, 3) for x in range(4) for z in range(4)]
    report, reference = {}, None
    for mode, factory in (('serial', None), ('threads', ThreadPoolExecutor), ('processes', ProcessPoolExecutor)):
        pool = factory(max_workers=args.workers) if factory else None
        rounds = []
        try:
            for _ in range(3):
                started = time.perf_counter()
                data = list(pool.map(generate, keys)) if pool else [generate(k) for k in keys]
                elapsed = time.perf_counter()-started
                hashes = [hashlib.sha256(repr(sorted(d.items())).encode()).hexdigest() for d in data]
                if reference is None:
                    reference = hashes
                if hashes != reference:
                    raise AssertionError('Terrain changed across execution modes')
                rounds.append(elapsed)
            encoded = [pickle.dumps(d, protocol=pickle.HIGHEST_PROTOCOL) for d in data]
            compressed = [zlib.compress(d, 1) for d in encoded]
            report[mode] = dict(round_seconds=rounds, chunks_per_second_warm=len(keys)/statistics.mean(rounds[1:]),
                                mean_pickle_bytes=statistics.mean(map(len, encoded)),
                                mean_compressed_bytes=statistics.mean(map(len, compressed)),
                                hashes=hashes, workers=args.workers if pool else 1)
        finally:
            if pool:
                pool.shutdown(wait=True, cancel_futures=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({mode: {k: v for k, v in values.items() if k != 'hashes'} for mode, values in report.items()}, indent=2))


if __name__ == '__main__':
    main()
