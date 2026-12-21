# Rattle Parallel and Rust Rayon benchmarks

In this Linux Docker run, Rattle had lower four-worker medians for filtering,
stable sorting and the combined pipeline on both inputs. Rayon had a lower
four-worker map median. The map and compute-and-sum ranges overlapped between
engines. The regular filter was fastest with two Rattle workers.

The samples cover one million unsigned 64-bit integers. Each number below is
a median in **milliseconds** over ten interleaved rounds. Lower is faster.
Worker budgets include the caller in Rattle. Serial Rust uses ordinary
iterators and the standard stable sorter.

## Regular input

[Raw measurements](regular.json) · [Tested revision b1bcf01](https://github.com/alexvresearch/rattle-parallel/tree/b1bcf01e1eb9f3382bdaeff7c2accbe2f384e9b5)

| Workload | Rust serial | Rayon 1 | Rattle 1 | Rayon 2 | Rattle 2 | Rayon 4 | Rattle 4 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Map | 1.318 | 1.501 | 1.591 | 0.964 | 0.906 | 0.599 | 0.826 |
| Filter and project | 0.909 | 1.659 | 0.528 | 1.587 | 0.343 | 1.522 | 0.481 |
| Compute and sum | 39.355 | 39.468 | 40.497 | 20.284 | 20.812 | 11.176 | 11.270 |
| Stable sort by key | 9.271 | 59.238 | 9.669 | 29.647 | 7.428 | 14.961 | 6.203 |
| Filter, project and sort | 7.533 | 23.999 | 6.710 | 13.559 | 4.179 | 7.567 | 3.514 |

The filter retained 499,999 rows. The four-worker ranges show the spread
across all ten rounds.

| Workload | Rattle 4, median (min–max) | Rayon 4, median (min–max) |
| --- | ---: | ---: |
| Map | 0.826 (0.722–1.018) | 0.599 (0.470–0.849) |
| Filter and project | 0.481 (0.448–0.843) | 1.522 (1.197–1.824) |
| Compute and sum | 11.270 (10.396–11.435) | 11.176 (10.182–11.827) |
| Stable sort by key | 6.203 (6.028–8.947) | 14.961 (14.812–15.738) |
| Filter, project and sort | 3.514 (3.285–3.855) | 7.567 (7.139–8.111) |

## Pseudorandom input

[Raw measurements](random.json) · [Tested revision c832b01](https://github.com/alexvresearch/rattle-parallel/tree/c832b015564b542444960769bb4cf2349ed98e7e)

| Workload | Rust serial | Rayon 1 | Rattle 1 | Rayon 2 | Rattle 2 | Rayon 4 | Rattle 4 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Map | 1.451 | 1.786 | 1.634 | 0.986 | 0.792 | 0.714 | 0.857 |
| Filter and project | 3.353 | 4.605 | 2.751 | 3.324 | 1.606 | 2.417 | 1.182 |
| Compute and sum | 44.037 | 43.618 | 45.048 | 21.620 | 21.946 | 11.304 | 12.252 |
| Stable sort by key | 9.509 | 64.879 | 9.711 | 32.037 | 6.981 | 16.708 | 6.093 |
| Filter, project and sort | 11.776 | 30.636 | 11.603 | 16.388 | 6.747 | 9.258 | 4.897 |

The filter retained 500,579 rows. This run changed the key sequence and the
pattern of accepted rows. The library source was identical across both
revisions. Another single-core job was active in the VM during part of
this run. Compare each pair within its run.

| Workload | Rattle 4, median (min–max) | Rayon 4, median (min–max) |
| --- | ---: | ---: |
| Map | 0.857 (0.791–1.330) | 0.714 (0.652–1.175) |
| Filter and project | 1.182 (1.026–1.413) | 2.417 (2.123–3.165) |
| Compute and sum | 12.252 (11.158–16.462) | 11.304 (11.210–11.665) |
| Stable sort by key | 6.093 (5.940–8.454) | 16.708 (16.348–36.968) |
| Filter, project and sort | 4.897 (4.721–5.835) | 9.258 (9.036–11.365) |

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
  2.602 for Rattle's regular compute-and-sum and
  1.448 for its key sort. The profile includes setup and validation.
  The [sort](../src/sort.rt) finishes by splitting one merge between two
  tasks. Additional workers cannot speed up that stage.

## Reproduce

With Docker available, run these commands at the repository root. The Rust
build downloads the locked dependencies. The timing container has no network.

```sh
./run benchmark --smoke
./run benchmark > regular.json
./run benchmark --input random > random.json
```

See the [workload definitions and flags](protocol.md), [Rattle worker](query.rt),
[Rust worker](rayon/src/main.rs) and [comparison driver](compare.py).
