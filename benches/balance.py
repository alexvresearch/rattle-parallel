"""Check every warmup and measured batch before reporting per-call nanoseconds."""

import csv
import hashlib
import itertools
import os
from pathlib import Path
import subprocess
import sys

ROWS = 262_144
MODULUS = 2_147_483_647
CASES = list(itertools.product(("light", "uniform", "clustered"), (1, 2, 4)))


def reference(steps):
    factor = pow(48_271, steps, MODULUS)
    total = 3 * ROWS * (ROWS + 1) // 2 + 7 * ROWS
    for key in range(32, ROWS + 1, 32):
        base = 3 * key + 7
        total += base * factor % MODULUS - base
    return factor, total


def sample(binary, layout, workers, first):
    steps = 0 if layout == "light" else 1024
    factor, total = reference(steps)
    args = [binary, str(workers), str(ROWS), str(steps), str(factor), str(first), layout]
    result = subprocess.run(args, check=True, text=True, stdout=subprocess.PIPE, timeout=60)
    values = list(map(int, result.stdout.split()))
    width = ROWS if workers == 1 else ROWS // (8 * workers)
    busiest = ROWS // 32 if layout == "clustered" else width // 32 if steps else 0
    if len(values) != 13 or values[:3] != [width, busiest, total] or min(values[3:]) <= 0:
        raise ValueError((args, values))
    dispatch, init, *times = values[-5:]
    ordered = [times[(op - first) % 3] for op in range(3)]
    return width, busiest, total, dispatch, init, *ordered


def profile(binary):
    print("binary sha256", hashlib.sha256(Path(binary).read_bytes()).hexdigest(), file=sys.stderr)
    cpus = sorted(os.sched_getaffinity(0))
    print("affinity", cpus, "load", os.getloadavg(), file=sys.stderr)
    if len(cpus) != 4:
        raise RuntimeError("expected four available CPUs")
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(("round", "layout", "workers", "first", "block_rows", "max_heavy", "sum",
                     "dispatch_ns", "init_ns", "map_ns", "into_ns", "reduce_ns"))
    for index in range(5):
        for layout, workers in CASES if index % 2 == 0 else reversed(CASES):
            first = index % 3
            writer.writerow((index + 1, layout, workers, first, *sample(binary, layout, workers, first)))
    print("45 checked samples, load", os.getloadavg(), file=sys.stderr)


if __name__ == "__main__":
    profile(sys.argv[1])
