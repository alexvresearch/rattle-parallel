"""Profile one checked replacement per Linux process, including exact output checks."""

import csv
import hashlib
import itertools
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROWS = 2_560_000
BINARY = sys.argv[1]
CASES = list(itertools.product((0, 1, 50, 100), ("cold", "reuse"), (1, 4)))


def invoke(percent, destination, workers, operation):
    args = [BINARY, str(workers), str(ROWS), str(percent), destination, operation]
    with tempfile.TemporaryFile() as out:
        with subprocess.Popen(args, stdout=out) as child:
            _, status, usage = os.wait4(child.pid, 0)
            child.returncode = os.waitstatus_to_exitcode(status)
            if child.returncode:
                raise subprocess.CalledProcessError(child.returncode, args)
        out.seek(0)
        return tuple(map(int, out.read().split())), usage


def profile():
    print("binary sha256", hashlib.sha256(Path(BINARY).read_bytes()).hexdigest(), file=sys.stderr)
    print("affinity", sorted(os.sched_getaffinity(0)), "load", os.getloadavg(), file=sys.stderr)
    capacities = {}
    for percent, destination, workers in CASES:
        case = percent, destination, workers
        if destination == "cold":
            (block, capacity), _ = invoke(*case, "capacity")
            if block * (1 if workers == 1 else 32) != ROWS or capacity < block * percent // 100:
                raise ValueError(("unexpected partition or capacity", case, block, capacity))
            capacities[percent, workers] = capacity * (ROWS // block)
        (_, length, before, after), _ = invoke(*case, "error")
        if length != (ROWS if destination == "reuse" else 0) or before != after:
            raise ValueError(("late error changed output", case))
    print("16 late error checks passed", file=sys.stderr)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(("round", "percent", "destination", "workers", "kept", "before_bytes",
                     "after_bytes", "estimated_block_bytes", "peak_kib", "call_ns", "process_cpu_us"))
    for sample in range(1, 6):
        for case in CASES if sample % 2 else reversed(CASES):
            percent, destination, workers = case
            (ns, kept, before, after), usage = invoke(*case, "success")
            blocks = capacities[percent, workers]
            if kept != ROWS * percent // 100 or after < kept or ns <= 0 or usage.ru_maxrss <= 0:
                raise ValueError(("invalid sample", case))
            if destination == "reuse":
                if after != before or before < ROWS:
                    raise ValueError(("reuse failed", case))
            elif before or (workers == 1 and after != blocks):
                raise ValueError(("unexpected cold capacity", case))
            cpu = round((usage.ru_utime + usage.ru_stime) * 1e6)
            writer.writerow((sample, *case, kept, before * 8, after * 8, blocks * 8,
                             usage.ru_maxrss, ns, cpu))
    print("80 successful replacements checked, load", os.getloadavg(), file=sys.stderr)


if __name__ == "__main__":
    profile()
