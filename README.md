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

## Installation

[Add the library to a Rattle project](docs/install.md#import-the-bazel-library)
with Bazel or try the example with Docker. The pinned Linux x86-64
toolchain requires AVX2. It runs under translation on Apple silicon.
The community macOS port is untested.

```sh
git clone --branch v0.2.0 https://github.com/alexvresearch/rattle-parallel.git
cd rattle-parallel
./run
```

Omit `--branch v0.2.0` to try `main`. The example runs with `--unproved`.
The library is written in plain Rattle. Run `./run prove` to check its
[AnTT contracts](CONTRIBUTING.md#proof-coverage), which cover the results
of maps, filters, searches, scans, reductions and stable sorting.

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
| Run two computations on the same pool | [Nested joins](examples/fork_join.rt) | [Thread budgets](docs/README.md#set-a-thread-budget) |

Run `./run examples/search.rt` to try the sensor example or browse
[all examples](examples/).

## Benchmarks

The table compares serial Rust with four workers in Rayon and Rattle.
Each operation processes **one million pseudorandom integers**. Times
are medians in **milliseconds** over ten rounds. Lower is faster.

| Workload | Serial Rust | Rayon (4 workers) | Rattle (4 workers) |
| --- | ---: | ---: | ---: |
| Map | 1.327 | 0.555 | 0.736 |
| Map into a buffer | 0.286 | 0.178 | 0.238 |
| Filter and map | 3.231 | 2.305 | 1.029 |
| Filter and map into a buffer | 2.749 | 1.558 | 1.104 |
| Compute and sum | 41.176 | 11.181 | 12.539 |
| Stable sort by key | 9.038 | 16.512 | 5.956 |
| Filter, map and sort | 11.249 | 8.839 | 4.641 |

The filter, map and sort pipeline took **4.641 ms** in Rattle and
**8.839 ms** in Rayon. Rattle also had lower medians for both filters
and stable sorting. Rayon had lower medians for both maps and for
compute and sum.

The collection and reverse search benchmarks used
[Rattle Parallel at 1a5846e](https://github.com/alexvresearch/rattle-parallel/tree/1a5846e7da2bd1399fe7a1394e394d43a33a997c),
Rust 1.100.1 and Rayon 1.12.0 in Linux x86-64 Docker under Rosetta on an
Apple M4 Pro. Translation can affect each implementation differently.
The timers exclude pool setup and input generation.

<details>
<summary>Reverse search with one, two and four workers</summary>

### Searching from the end

When a value is absent, `position_last` checks the entire slice. The
[updated search](benches/traversal.md) walks each block backward.
The table compares it with [the previous version](https://github.com/alexvresearch/rattle-parallel/tree/1f0f36ff6a7c851273d90dc133fca589513c9065)
on the same million values. Times are medians in **microseconds** over
20 rounds.

| Workers | Rattle before | Rattle now | Rayon |
| --- | ---: | ---: | ---: |
| 1 | 206.167 | 202.896 | 557.753 |
| 2 | 372.751 | 273.668 | 333.897 |
| 4 | 312.335 | 267.188 | 269.147 |

Rattle took less time than Rayon in 18 of 20 rounds with two workers.
With four, the medians were within 1% and the timing ranges overlapped.
For this equality check, one Rattle worker had the lowest median.

</details>

[Samples and ranges](benches/blocks.md) · [Run the benchmarks](benches/blocks.md#reproduce) · [More workloads](benches/README.md)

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
