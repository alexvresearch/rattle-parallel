"""Run one warmup per process, alternate engines, and validate every output."""

import argparse
import hashlib
import json
import os
import platform
import resource
import statistics
import subprocess
import sys
import time
import tomllib
from pathlib import Path

SEARCHES = ("first_early", "first_middle", "first_late", "first_miss",
            "last_early", "last_miss", "any_early", "any_miss")
CASES = ("map", "map_into", "filter", "filter_into", "reduce", "sort", "pipeline") + SEARCHES
SEARCH = ".work/bench/search"
BEFORE = ".work/bench/before"
RUST = ".work/rayon/rayon-bench"
RATTLE = ".work/bench/query"


def digest(rows):
    return len(rows), sum(i * x for i, x in enumerate(rows, 1)) % (1 << 64)


def search_answer(case, size):
    if case.startswith("any_"):
        return int(case == "any_early")
    if case.endswith("_miss"):
        return size
    if case == "first_early":
        return 0
    if case == "first_middle":
        return size // 2
    return size - 1


def checked_visits(stdout, rounds, case, size):
    lines = stdout.splitlines()
    if len(lines) != rounds:
        raise ValueError("wrong number of counted searches")
    answer = search_answer(case, size)
    minimum = size if case.endswith("_miss") else 1
    if case.startswith("first_") and answer < size:
        minimum = answer + 1
    calls = []
    for line in lines:
        count, value, visits = map(int, line.split())
        if (count, value) != (1, answer) or not minimum <= visits <= size:
            raise ValueError(f"invalid counted search for {case}: {line}")
        calls.append(visits)
    return calls


def expected(case, data):
    if case in SEARCHES:
        return 1, search_answer(case, len(data))
    if case == "reduce":
        # Repeating multiplication mod p is multiplication by the 32nd power mod p.
        p = 2_147_483_647
        factor = pow(48_271, 32, p)
        return 1, sum(x * factor % p for x in data)
    if case == "sort":
        return digest(sorted(data, key=lambda x: x % 4096))
    if case in ("map", "map_into"):
        return digest([3 * x + 7 for x in data])
    rows = [3 * x + 7 for x in data if x < 500_000]
    if case == "pipeline":
        rows.sort()
    return digest(rows)


def checked(stdout, rounds, reference):
    lines = stdout.splitlines()
    if len(lines) != rounds + 1:
        raise ValueError(f"expected warmup and {rounds} samples, got {len(lines)} lines")
    times = []
    for i, line in enumerate(lines):
        ns, count, checksum = map(int, line.split())
        if (count, checksum) != reference:
            raise ValueError(f"sample {i} gave {(count, checksum)}, expected {reference}")
        if (i == 0 and ns != 0) or (i > 0 and ns <= 0):
            raise ValueError(f"sample {i} has invalid elapsed nanoseconds {ns}")
        if i > 0:
            times.append(ns)
    return times


def invoke(engine, workers, case, args, reference, rounds=1, *, counted=False):
    program = RUST
    if engine == "rattle":
        program = SEARCH if case in SEARCHES else RATTLE
    elif engine == "before":
        program = BEFORE
    worker_case = "rev_" + case if engine == "rayon_rev" else case
    command = [program, str(workers), str(args.size), str(rounds), worker_case, str(args.seed), args.input]
    if counted:
        command.append("visits")
    out = subprocess.run(command, text=True, capture_output=True, timeout=180)
    if out.returncode:
        raise RuntimeError(f"{command} failed ({out.returncode}): {out.stderr}")
    try:
        if counted:
            return checked_visits(out.stdout, rounds, case, args.size)
        return checked(out.stdout, rounds, reference)
    except ValueError as exc:
        raise RuntimeError(f"{command}: {exc}") from exc


def cpu_seconds():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return usage.ru_utime + usage.ru_stime


def timing_range(samples):
    low, high = min(samples), max(samples)
    scale, unit = (1_000, "µs") if low < 1_000_000 else (1_000_000, "ms")
    median = statistics.median(samples)
    return f"{median/scale:.3f} {unit} ({low/scale:.3f}–{high/scale:.3f})"


def compare(case, args, data):
    ref = expected(case, data)
    runs = [("serial", 0)]
    for workers in args.threads:
        runs.extend([("rayon", workers), ("rattle", workers)])
        if case.startswith("last_"):
            runs.append(("rayon_rev", workers))
        if args.baseline and case in SEARCHES:
            runs.append(("before", workers))
    batch = 64 if case.endswith("_early") else 1
    raw = {run: [] for run in runs}
    for i in range(args.rounds):
        for run in runs if i % 2 == 0 else reversed(runs):
            elapsed, = invoke(*run, case, args, ref)
            raw[run].append(elapsed / batch if batch > 1 else elapsed)

    summary = []
    for (engine, workers), times in raw.items():
        item = {
            "engine": engine,
            "workers": workers or 1,
            "ns": times,
            "median_ns": statistics.median(times),
            "min_ns": min(times),
            "max_ns": max(times),
        }
        if not args.smoke:
            # A separate process profile, including setup, warmup and validation.
            cpu = cpu_seconds()
            start = time.monotonic()
            invoke(engine, workers, case, args, ref, rounds=5)
            elapsed = time.monotonic() - start
            item["profile_cpu_per_wall"] = round((cpu_seconds() - cpu) / elapsed, 3)
        if case in SEARCHES:
            item["predicate_calls"] = invoke(engine, workers, case, args, ref,
                                              rounds=1 if args.smoke else 5, counted=True)
        summary.append(item)
        if not args.smoke:
            print(f"{case:8} {engine:7} {workers or 1}  "
                  f"{timing_range(times)}", file=sys.stderr)
    return {"case": case, "count": ref[0], "digest": str(ref[1]),
            "batch_size": batch, "runs": summary}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--size", type=int, nargs="+", default=[1_000_000],
                        help="one or more input lengths, measured in order")
    parser.add_argument("--input", choices=["regular", "random"], default="regular")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--rounds", type=int, default=10)
    parser.add_argument("--threads", type=int, nargs="+", default=[1, 2, 4])
    parser.add_argument("--cases", choices=CASES, nargs="+", default=CASES)
    parser.add_argument("--baseline", action="store_true",
                        help="compare search with a historical Rattle build (see RATTLE_SEARCH_BASELINE)")
    parser.add_argument("--smoke", action="store_true", help="parity check on 8,193 rows")
    args = parser.parse_args()
    if args.baseline and not os.environ.get("BASELINE"):
        parser.error("--baseline needs the benchmark runner")
    if args.smoke:
        args.size, args.rounds = [8193], 1
    if not all(1 <= n <= 10_000_000 for n in args.size) or not 0 <= args.seed <= 1_000_000:
        parser.error("use 1..10000000 items and a seed in 0..1000000")
    if not args.smoke and args.rounds < 5:
        parser.error("use at least five rounds or --smoke")
    cpus = sorted(os.sched_getaffinity(0))
    if len(set(args.threads)) != len(args.threads) or any(
        not 1 <= n <= len(cpus) for n in args.threads
    ):
        parser.error(f"select distinct thread counts in 1..{len(cpus)}")
    os.sched_setaffinity(0, cpus[-max(args.threads):])
    reports = []
    for size in args.size:
        options = argparse.Namespace(**vars(args))
        options.size = size
        if not args.smoke:
            print(f"Input size {size}", file=sys.stderr)
        reports.append(measure(options))
    if args.smoke:
        report = reports[0]
        print(f"{report['validated']} outputs matched the Python reference, "
              f"{report['counted']} predicate counts checked")
    else:
        print(json.dumps(reports[0] if len(reports) == 1 else reports, indent=2))


def measure(args):
    lock = tomllib.loads(Path("benches/rayon/Cargo.lock").read_text())
    quota = Path("/sys/fs/cgroup/cpu.max")
    programs = [("rattle", RATTLE), ("rust", RUST), ("search", SEARCH)]
    if args.baseline:
        programs.append(("before", BEFORE))
    report = {
        "baseline_revision": os.environ.get("BASELINE") if args.baseline else None,
        "revision": os.environ["REVISION"],
        "host": os.environ["HOST_CPU"],
        "guest": f"{platform.machine()} Linux {platform.release()}",
        "cpus": sorted(os.sched_getaffinity(0)),
        "cpu_max": quota.read_text().strip() if quota.is_file() else None,
        "load_before": os.getloadavg(),
        "rattle_image": os.environ["RATTLE_IMAGE"] or None,
        "rust_image": os.environ["RUST_IMAGE"],
        "python_image": os.environ["PYTHON_IMAGE"],
        "rayon": next(p["version"] for p in lock["package"] if p["name"] == "rayon"),
        "sha256": {name: hashlib.sha256(Path(path).read_bytes()).hexdigest()
                   for name, path in programs},
        **vars(args),
    }
    if compiler := os.environ.get("RATTLE_COMPILER_SHA256"):
        report["sha256"]["rattle_compiler"] = compiler
    if args.baseline:
        report["baseline_rattle_image"] = os.environ["BASELINE_RATTLE_IMAGE"]
    if args.input == "regular":
        data = [(i + args.seed) * 2_654_435_761 % 1_000_003 for i in range(args.size)]
    else:
        state = args.seed + 1
        data = []
        for _ in range(args.size):
            state = state * 48_271 % 2_147_483_647
            data.append(state % 1_000_003)
    report["results"] = [compare(case, args, data) for case in args.cases]
    report["load_after"] = os.getloadavg()
    runs = [run for result in report["results"] for run in result["runs"]]
    report["validated"] = len(runs) * (2 * args.rounds + (0 if args.smoke else 6))
    report["counted"] = sum(len(run.get("predicate_calls", [])) for run in runs)
    return report


if __name__ == "__main__":
    main()
