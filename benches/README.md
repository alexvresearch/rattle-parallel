# Rattle Parallel and Rust Rayon benchmarks

**[Version 0.2.0](0.2.0/README.md)** · [Collection and search timings](blocks.md) · [Search loop experiments](traversal.md) · [Serial search fix](serial.md)

[Search latency and filtered vector reuse](search.md) ·
[Input size and fixed buffers](sizes.md) · [Benchmark protocol](protocol.md) · [Loan portfolio forecast](workload.md) ·
[Checked vector replacement memory](filter.md) · [Mapping batches with uneven work](balance.md) ·
[Compare native and translated runs](qualify.md) (requires `docker image inspect --platform`)

Rattle had lower four-worker medians for filtering, stable sorting and
the combined pipeline on both inputs. Rayon had lower medians for map
and compute-and-sum. The map ranges overlapped on both inputs. For
compute-and-sum the ranges overlapped only on regular input. The
regular filter was fastest with two Rattle workers.

The samples cover one million unsigned 64-bit integers. Each number below is
a median in **milliseconds** over ten interleaved rounds. Lower is faster.
Worker budgets include the caller in Rattle. Serial Rust uses ordinary
iterators and the standard stable sorter.

Both distributions use [revision bdc8acc](https://github.com/alexvresearch/rattle-parallel/tree/bdc8acc4648831130b90acfa141ba81290cf8b4e)
and identical binary hashes. The [earlier measurements](https://github.com/alexvresearch/rattle-parallel/tree/66932f46ec88d2a359f69e487b805e3b36336d32/benchmarks)
precede the change that unified partitioning for ranges and slices.

## Regular input

[Raw measurements](regular.json) · The filter retained 499,999 rows.

| Workload | Rust serial | Rayon 1 | Rattle 1 | Rayon 2 | Rattle 2 | Rayon 4 | Rattle 4 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Map | 1.191 | 1.633 | 1.485 | 1.044 | 0.819 | 0.656 | 0.665 |
| Filter and project | 0.901 | 1.663 | 0.484 | 1.778 | 0.338 | 1.405 | 0.460 |
| Compute and sum | 38.392 | 38.769 | 39.671 | 19.915 | 20.013 | 11.199 | 11.989 |
| Stable sort by key | 8.482 | 51.672 | 9.175 | 26.722 | 6.382 | 15.023 | 5.505 |
| Filter, project and sort | 7.191 | 21.932 | 6.445 | 12.453 | 4.152 | 7.451 | 3.564 |

| Workload | Rattle 4, median (min–max) | Rayon 4, median (min–max) |
| --- | ---: | ---: |
| Map | 0.665 (0.603–1.363) | 0.656 (0.608–0.711) |
| Filter and project | 0.460 (0.354–0.669) | 1.405 (1.258–1.604) |
| Compute and sum | 11.989 (11.133–16.728) | 11.199 (11.157–11.366) |
| Stable sort by key | 5.505 (5.471–5.551) | 15.023 (14.853–15.540) |
| Filter, project and sort | 3.564 (3.433–3.770) | 7.451 (7.232–8.172) |

## Pseudorandom input

[Raw measurements](random.json) · The filter retained 500,579 rows.

| Workload | Rust serial | Rayon 1 | Rattle 1 | Rayon 2 | Rattle 2 | Rayon 4 | Rattle 4 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Map | 1.196 | 1.575 | 1.513 | 0.899 | 0.715 | 0.645 | 0.722 |
| Filter and project | 2.952 | 3.919 | 2.443 | 2.887 | 1.401 | 2.357 | 1.040 |
| Compute and sum | 38.309 | 38.623 | 39.491 | 19.819 | 19.961 | 11.252 | 12.073 |
| Stable sort by key | 8.591 | 55.691 | 9.275 | 28.629 | 6.454 | 16.275 | 5.560 |
| Filter, project and sort | 10.497 | 26.335 | 10.561 | 14.596 | 6.248 | 8.909 | 4.742 |

| Workload | Rattle 4, median (min–max) | Rayon 4, median (min–max) |
| --- | ---: | ---: |
| Map | 0.722 (0.604–1.638) | 0.645 (0.630–0.766) |
| Filter and project | 1.040 (0.952–1.359) | 2.357 (2.045–2.607) |
| Compute and sum | 12.073 (11.660–16.306) | 11.252 (11.187–11.467) |
| Stable sort by key | 5.560 (5.459–5.918) | 16.275 (16.113–16.339) |
| Filter, project and sort | 4.742 (4.618–5.018) | 8.909 (8.488–9.269) |

## What the results cover

- Apple M4 Pro with Colima and Rosetta, x86-64 Linux in Docker. Each
  engine used guest CPUs 4–7. Translation can affect the two compilers
  differently. These results do not establish native x86 performance.
- Rattle at [3237c14](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56)
  with `-O3 --unproved`. Rust 1.100.1, [Rayon 1.12.0](rayon/Cargo.lock),
  release profile, thin LTO and x86-64-v3. Docker image digests and binary
  hashes are in the raw results.
- Each round uses a fresh process per configuration. One warmup precedes
  each timed operation. The clock includes dispatch and materializing
  the result. It excludes process startup, constructing the pool, preparing
  input, copying the mutable sort input, and validation.
- The Python reference checks the result count and a position-weighted
  checksum after each invocation. Across both runs, 700 timed outputs,
  700 warmups and 420 profiling outputs passed. These checks can miss
  collisions. The [sort suite](../tests/sort.rt) also compares full records.
- CPU time divided by wall time in a separate four-worker profile was
  2.406 for Rattle's regular compute-and-sum and
  1.539 for its key sort. The profile includes setup and validation.
  The [sort](../src/sort.rt) finishes by splitting one merge between two
  tasks. Additional workers cannot speed up that stage.
- Rattle's lead on the regular key sort was largest with one worker.
  Rayon took 5.6 times as long at one worker (51.672 ms versus 9.175 ms)
  and 2.7 times as long at four. Going from one to four workers gave
  Rattle a 1.7× speedup and Rayon a 3.4× speedup. Compared with serial
  Rust (8.482 ms), four-worker Rattle (5.505 ms) achieved a 1.5× speedup.

## Reproduce

Use the [tested revision](https://github.com/alexvresearch/rattle-parallel/tree/bdc8acc4648831130b90acfa141ba81290cf8b4e)
for the original binaries. With Docker available, run these commands at
the repository root to select the same five workloads. The Rust
build downloads the locked dependencies. The timing container has no network.

```sh
./run benchmark --smoke
./run benchmark --cases map filter reduce sort pipeline > regular.json
./run benchmark --input random --cases map filter reduce sort pipeline > random.json
```

See the [workload definitions and flags](protocol.md), [Rattle worker](query.rt),
[Rust worker](rayon/src/main.rs) and [comparison driver](compare.py).
