"""Check every warmup and measured batch before reporting per-call nanoseconds."""

import csv
import hashlib
import itertools
import os
import platform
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


def ordered(times, permutation):
    # Map the six rotations/directions back to map, map_into, map_reduce.
    stride = 1 if permutation < 3 else 2
    return [times[((op - permutation) * stride) % 3] for op in range(3)]


def sample(binary, layout, workers, first, steps=None):
    costs = steps is not None
    if not costs:
        steps = 0 if layout == "light" else 1024
    factor, total = reference(steps)
    args = [binary, str(workers), str(ROWS), str(steps), str(factor), str(first), layout]
    if costs:
        args.append("--costs")
    result = subprocess.run(args, check=True, text=True, stdout=subprocess.PIPE, timeout=60)
    values = list(map(int, result.stdout.split()))
    width = ROWS if workers == 1 else ROWS // (8 * workers)
    busiest = (ROWS if layout == "clustered" else width) // 32 if steps else 0
    if values[:3] != [width, busiest, total]:
        raise ValueError((args, values))
    times = values[3:]
    if costs:
        # Reservation and tiny calls may fall below the clock resolution.
        warmup, full, tiny = times[:7], times[7:14], times[14:]
        if len(tiny) != 6 or min(times) < 0 or min(warmup[1:] + full[1:]) == 0:
            raise ValueError((args, times))
        return (width, busiest, total, *full[:4], *ordered(full[4:], first),
                *ordered(tiny[3:], first))
    if len(times) != 10 or min(times) <= 0:
        raise ValueError((args, times))
    return width, busiest, total, *times[5:7], *ordered(times[7:], first)


def costs_profile(binary, writer):
    quota = Path("/sys/fs/cgroup/cpu.max")
    print("guest", platform.machine(), platform.release(),
          "cpu.max", quota.read_text().strip() if quota.is_file() else "unknown", file=sys.stderr)
    writer.writerow(("round", "layout", "workers", "steps", "first", "stride", "block_rows",
                     "max_heavy", "sum", "reserve_ns", "fill_ns", "direct_ns", "dispatch_ns",
                     "map_ns", "into_ns", "reduce_ns", "tiny_map_ns", "tiny_into_ns", "tiny_reduce_ns"))
    cases = list(itertools.product(("uniform", "clustered"), (1, 2, 4), (0, 1024)))
    for index in range(6):
        for layout, workers, steps in cases if index % 2 == 0 else reversed(cases):
            writer.writerow((index + 1, layout, workers, steps, index % 3, 1 + index // 3,
                             *sample(binary, layout, workers, index, steps)))
    print("72 checked samples, load", os.getloadavg(), file=sys.stderr)


def profile(binary, costs=False):
    print("binary sha256", hashlib.sha256(Path(binary).read_bytes()).hexdigest(), file=sys.stderr)
    cpus = sorted(os.sched_getaffinity(0))
    print("affinity", cpus, "load", os.getloadavg(), file=sys.stderr)
    if len(cpus) != 4:
        raise RuntimeError("expected four available CPUs")
    writer = csv.writer(sys.stdout, lineterminator="\n")
    if costs:
        return costs_profile(binary, writer)
    writer.writerow(("round", "layout", "workers", "first", "block_rows", "max_heavy", "sum",
                     "dispatch_ns", "init_ns", "map_ns", "into_ns", "reduce_ns"))
    for index in range(5):
        for layout, workers in CASES if index % 2 == 0 else reversed(CASES):
            first = index % 3
            writer.writerow((index + 1, layout, workers, first, *sample(binary, layout, workers, first)))
    print("45 checked samples, load", os.getloadavg(), file=sys.stderr)


if __name__ == "__main__":
    profile(sys.argv[1], sys.argv[2:] == ["--costs"])
