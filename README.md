<p align="center">
  <img src="assets/parallel.svg" width="96" alt="">
</p>
<h1 align="center">Parallel collections for Rattle</h1>
<p align="center">
  <strong><a href="docs/README.md">Documentation</a></strong> ·
  <a href="API.md">API reference</a> ·
  <a href="examples/">Examples</a> ·
  <a href="benchmarks/README.md">Benchmarks</a> ·
  <a href="ROADMAP.md">Roadmap</a> ·
  <a href="docs/history.md">Project history</a>
</p>

**rattle-parallel** is a data parallelism library for [Rattle](https://github.com/anthropics/rattle).
Use [Rayon](https://docs.rs/rayon/1.12.0/rayon/)-style parallel iterators
to filter records, transform values and compute totals across CPU cores.

Create a `Pool` once and reuse it across batches. Chain filters and maps
without storing intermediate vectors. When you collect results, the pool
preserves input order even if workers finish out of order.

## Installation

[Add the library to a Rattle project](docs/install.md#import-the-bazel-library)
or try the example with Docker. The container requires Linux x86-64 with AVX2.

```sh
git clone https://github.com/alexvresearch/rattle-parallel.git
cd rattle-parallel
./run
```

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

## Documentation

Start with the [user guide](docs/README.md) or go straight to
[integer ranges](API.md#integer-ranges), [parallel iterators](API.md#iterators),
[reductions and scans](API.md#reductions-scans-and-search) or
[stable sorting](API.md#mutable-slices-windows-and-sorting).
The examples include a [word index](examples/index.rt),
[searching sensor readings](examples/search.rt), [reusing a vector across filtered batches](examples/filtered_batches.rt)
and [nested joins](examples/fork_join.rt).

See [proof coverage](CONTRIBUTING.md#proof-coverage) for the AnTT guarantees
on partition boundaries, search indexing and ordered vector replacement. The
[Rayon benchmarks](benchmarks/README.md) include serial Rust, worker counts,
raw samples and reproduction commands.

## Contributing

See the [contribution guide](CONTRIBUTING.md) for local tests and proof checks.

## License

Copyright 2026 [alexvresearch](https://github.com/alexvresearch). Licensed under the [Apache License 2.0](LICENSE).
