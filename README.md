<p align="center">
  <img src="assets/parallel.svg" width="96" alt="">
</p>
<h1 align="center">Parallel collections for Rattle</h1>
<p align="center">Filter, transform and search collections across CPU cores.</p>
<p align="center">
  <a href="https://github.com/alexvresearch/rattle-parallel/releases/latest"><img src="https://img.shields.io/github/v/release/alexvresearch/rattle-parallel" alt="Latest release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/alexvresearch/rattle-parallel" alt="Apache License 2.0"></a>
</p>
<p align="center">
  <strong><a href="#quick-start">Quick start</a></strong> ·
  <a href="docs/README.md">Documentation</a> ·
  <a href="API.md">API reference</a> ·
  <a href="#examples">Examples</a> ·
  <a href="#benchmarks">Benchmarks</a> ·
  <a href="#contributing">Get help</a>
</p>

**rattle-parallel** brings [Rayon](https://docs.rs/rayon/1.12.0/rayon/)-style
iterators to [Rattle](https://github.com/anthropics/rattle). Reuse a `Pool`
across batches and chain `filter` and `map` without allocating a vector
between steps. Collected results keep their input order even when workers
finish out of order.

[Version 0.4.0](CHANGELOG.md) includes the features marked as available on main.

## Installation

[Add the library to a Rattle project](docs/install.md#import-the-bazel-library)
with Bazel or try the example with Docker. The pinned Linux x86-64
toolchain requires AVX2. It runs under translation on Apple silicon.
The community macOS port is untested.
You can also [use a compiler that you built](docs/install.md#use-a-compiler-that-you-built)
from Anthropic's source, without Docker.

```sh
git clone --branch v0.4.0 https://github.com/alexvresearch/rattle-parallel.git
cd rattle-parallel
./run
```

Omit `--branch v0.4.0` to try `main`. The example runs with `--unproved`.
The library is written in plain Rattle. You can import it from plain
Rattle and from files that use the Rust dialect. Run `./run prove` to check its
[AnTT contracts](CONTRIBUTING.md#proof-coverage), which cover the result of
every operation.

## Quick start

The [example](examples/quickstart.rt) adds up the bytes sent in successful
HTTP responses. Each pair contains a status code and a byte count.

```rust
use parallel::Pool;

fn main() {
    let pool = Pool::with_min_len(3, 1);
    let responses = [
        (200, 1200u64), (404, 350), (201, 640),
        (503, 250),    (204, 0),   (200, 208),
    ];

    let bytes = pool.par_iter(&responses)
        .filter(|row| (200..300).contains(&row.0))
        .map(|row| row.1)
        .sum();

    println!("{bytes} bytes");
}
```

```text
2048 bytes
```

The example sets the minimum partition size to one so that even six rows
can be split among workers. For larger inputs, start with `Pool::new(3)`.
The budget of three includes the calling thread.

## Examples

| Task | Example | Guide |
| --- | --- | --- |
| Find the first and last valid sensor alerts | [Sensor readings](examples/search.rt) | [Ordered search](docs/README.md#keep-results-in-order) |
| Reuse a vector across batches of HTTP requests | [Failed requests](examples/filtered_batches.rt) | [Buffer reuse](docs/README.md#reuse-a-vector-when-the-result-length-changes) |
| Sort records with equal keys in input order | [Word index](examples/index.rt) | [Stable sorting](API.md#mutable-slices-windows-and-sorting) |
| Find the largest file and list every byte range in an archive (main) | [File extents](examples/file_extents.rt) | [Reusing workers](API.md#reuse-workers-main) |
| Expand released orders into items in packing order (main) | [Pick list](examples/pick_list.rt) | [Lazy expansion](API.md#expand-retained-items-main) |
| Total package weights without collecting items (main) | [Shipment](examples/shipment.rt) | [Ordered reduction](API.md#expand-retained-items-main) |
| Skip blanks and report the first malformed reading (main) | [Optional readings](examples/optional_readings.rt) | [Fallible transforms](API.md#transforming-slices) |
| Sum byte counts or report the first invalid field (main) | [Byte total](examples/byte_total.rt) | [Reductions](API.md#reductions-scans-and-search) |
| Keep the last good batch if parsing fails (main) | [Reading batches](examples/reading_batches.rt) | [Buffer reuse](docs/README.md#reuse-a-vector-when-the-result-length-changes) |
| Run two computations on the same pool | [Nested joins](examples/fork_join.rt) | [Thread budgets](docs/README.md#set-a-thread-budget) |

Run `./run examples/search.rt` to try the sensor example or browse
[all examples](examples/).

## Benchmarks

The table compares serial Rust with four workers in Rayon and Rattle.
Each operation processes **one million pseudorandom integers**. Times
are medians in **milliseconds** over ten rounds. Lower is faster.

| Workload | Serial Rust | Rayon (4 workers) | Rattle (4 workers) |
| --- | ---: | ---: | ---: |
| Map | 1.161 | 0.549 | 0.725 |
| Map into a buffer | 0.270 | 0.215 | 0.160 |
| Filter and map | 2.838 | 2.070 | 0.982 |
| Filter and map into a buffer | 2.475 | 1.464 | 0.979 |
| Compute and sum | 38.851 | 11.437 | 11.051 |
| Stable sort by key | 8.362 | 16.289 | 6.243 |
| Filter, map and sort | 9.952 | 8.580 | 4.645 |

The filter, map and sort pipeline took **4.645 ms** in Rattle and
**8.580 ms** in Rayon. Rattle also had lower medians for both filters
and stable sorting. Rayon had the lower median for the plain map. The
ranges overlapped for the map into a buffer and for compute and sum.

These runs used [version 0.2.0](https://github.com/alexvresearch/rattle-parallel/tree/805abfff16b3b63f0b2fc34092eca5eedbef1677),
Rust 1.100.1 and Rayon 1.12.0 in Linux x86-64 Docker under Rosetta on an
Apple M4 Pro. Translation can affect each implementation differently.
The timers exclude pool setup and input generation.

<details>
<summary>Reverse search with one, two and four workers</summary>

### Searching from the end

When a value is absent, `position_last` checks the entire slice. The table
uses the same million values. Times are medians in **microseconds** over
20 rounds.

| Workers | Rattle | Rayon |
| --- | ---: | ---: |
| 1 | 311.000 | 505.937 |
| 2 | 193.979 | 294.729 |
| 4 | 165.750 | 236.354 |

With one worker this search was faster [before 0.2.0](benches/blocks.md),
at a median of 203 µs. With two and four workers it is now faster than it was.

</details>

[Samples and ranges](benches/0.2.0/README.md) · [Run the benchmarks](benches/0.2.0/README.md#reproduce) · [More workloads](benches/README.md)

## Documentation

Learn [how to pass data](docs/README.md#choose-how-to-pass-data),
[combine iterators](API.md#iterators) or
[group reductions](docs/README.md#choose-the-grouping-for-a-reduction).
The [machine learning example](https://github.com/alexvresearch/rattle-machine-learning/blob/main/examples/integrations/train.rt)
uses `Pool::map_range` to train the trees in a random forest in parallel.

[Changelog](CHANGELOG.md) · [Roadmap](ROADMAP.md) · [Project history](docs/history.md)

## Contributing

Ask [usage questions](https://github.com/alexvresearch/rattle-parallel/discussions),
[report a bug](https://github.com/alexvresearch/rattle-parallel/issues) or
read the [contribution guide](CONTRIBUTING.md) for local tests and proof checks.

## License

Copyright 2026 [alexvresearch](https://github.com/alexvresearch). Licensed under the [Apache License 2.0](LICENSE).
