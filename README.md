<p align="center">
  <img src="assets/parallel.svg" width="96" alt="">
</p>
<h1 align="center">Parallel collections for Rattle</h1>
<p align="center">
  <strong><a href="docs/README.md">Documentation</a></strong> ·
  <a href="API.md">API reference</a> ·
  <a href="examples/">Examples</a> ·
  <a href="#benchmarks">Benchmarks</a> ·
  <a href="ROADMAP.md">Roadmap</a> ·
  <a href="docs/history.md">Project history</a>
</p>

**rattle-parallel** brings [Rayon](https://docs.rs/rayon/1.12.0/rayon/)-style
parallel iterators to [Rattle](https://github.com/anthropics/rattle).
Filter records, transform values, search a slice or sort by key across
CPU cores.

Create a `Pool` once and reuse it across batches. Chain `filter` and `map`
without allocating a vector between steps. When you collect the results,
you get them in input order, even if workers finish out of order.

## Installation

[Add the library to a Bazel project](docs/install.md#import-the-bazel-library)
or run the example with Docker. The pinned Linux x86-64 toolchain requires
AVX2. On Apple silicon it runs under translation. The community macOS port
is untested.

For `v0.1.0`, use the commands below. To try the latest commit on `main`,
omit `--branch v0.1.0`.

```sh
git clone --branch v0.1.0 https://github.com/alexvresearch/rattle-parallel.git
cd rattle-parallel
./run
```

`./run` builds examples with `--unproved`. Run `./run prove` to check
the [AnTT contracts](CONTRIBUTING.md#proof-coverage) for partition bounds,
search indices and ordered collection.

## Quick start

The [example](examples/quickstart.rt) adds up the bytes sent in successful
HTTP responses. Each pair contains a status code and a byte count.

```rust
#![dialect(Rust)]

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

## Benchmarks

When a value is absent, `position_last` checks the entire slice. The
[updated search](benchmarks/traversal.md) walks each block backward.
Here’s how it compares with [the previous version](https://github.com/alexvresearch/rattle-parallel/tree/1f0f36ff6a7c851273d90dc133fca589513c9065)
on one million pseudorandom integers. Times are medians in **microseconds** over
20 rounds.

| Workers | Rattle before | Rattle now | Rayon |
| --- | ---: | ---: | ---: |
| 1 | 206.167 | 202.896 | 557.753 |
| 2 | 372.751 | 273.668 | 333.897 |
| 4 | 312.335 | 267.188 | 269.147 |

Rattle took less time than Rayon in 18 of 20 rounds with two workers.
With four, the medians were within 1% and the timing ranges overlapped.
For this cheap equality check, one Rattle worker had the lowest median.

The comparison used Rust 1.100.1 and Rayon 1.12.0 in Linux x86-64 Docker
under Rosetta on an Apple M4 Pro. Translation can affect each implementation
differently. The timers exclude pool setup and input generation.

[Samples and ranges](benchmarks/blocks.md) · [Run the benchmarks](benchmarks/blocks.md#reproduce) · [More workloads](benchmarks/README.md)

## Examples and documentation

| Task | Example | Guide |
| --- | --- | --- |
| Find the first and last valid sensor alerts | [Sensor readings](examples/search.rt) | [Ordered search](docs/README.md#keep-results-in-order) |
| Reuse a vector across batches of HTTP requests | [Failed requests](examples/filtered_batches.rt) | [Buffer reuse](docs/README.md#reuse-a-vector-when-the-result-length-changes) |
| Sort records with equal keys in input order | [Word index](examples/index.rt) | [Stable sorting](API.md#mutable-slices-windows-and-sorting) |
| Run two computations on the same pool | [Nested joins](examples/fork_join.rt) | [Thread budgets](docs/README.md#set-a-thread-budget) |

See the [user guide](docs/README.md) for choosing operations, the
[API reference](API.md) for signatures and the [changelog](CHANGELOG.md)
for the features and limits of `0.1.0`.

## Contributing

See the [contribution guide](CONTRIBUTING.md) for local tests and proof checks.

## License

Copyright 2026 [alexvresearch](https://github.com/alexvresearch). Licensed under the [Apache License 2.0](LICENSE).
