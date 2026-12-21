# Parallel collections for Rattle

**rattle-parallel** brings Rayon-style data parallelism to
[Rattle](https://github.com/anthropics/rattle). Use one thread pool to
map slices, filter records, sort by key and reduce results across CPU
cores. Chain parallel iterators to avoid storing intermediate vectors.

[Guide](docs/README.md) · [Install with Bazel](docs/install.md) ·
[API](API.md) · [Examples](examples) · [Benchmarks](benchmarks/README.md) ·
[Roadmap](ROADMAP.md)

## Quick start

Run the [example](examples/quickstart.rt) with Docker and a Linux x86-64
environment that supports AVX2.

```sh
git clone https://github.com/alexvresearch/rattle-parallel.git
cd rattle-parallel
./run
```

```rust
#![dialect(Rust)]

use parallel::Pool;

fn main() {
    let pool = Pool::new(4);
    let values: Vec<i64> = (0..100_000).collect();
    let squares = pool.map(&values, |x| x * x);
    println!("{:?}", &squares[..5]);
}
```

```text
[0, 1, 4, 9, 16]
```

The calling thread counts toward the budget of four. Workers can finish
in any order. The output keeps the order of the input slice.

## What you can build

| Task | Example |
| --- | --- |
| Filter and sum values in one pass per partition | [Iterator pipeline](examples/pipeline.rt) |
| Expand lines into words and sort equal keys stably | [Word index](examples/index.rt) |
| Edit disjoint batches and calculate running totals | [Chunks and scans](examples/batches.rt) |
| Report the earliest failed parse by input position | [Fallible maps](examples/parse.rt) |
| Run two independent computations on one pool | [Nested joins](examples/fork_join.rt) |

The [API reference](API.md) also covers integer ranges, owned inputs,
indexed maps, strict zip, sliding windows, partitioning and ordered search.

## Performance and verification

The [local Docker comparison](benchmarks/README.md) measures five workloads
against serial Rust and [Rayon](https://docs.rs/rayon/1.12.0/rayon/) with
one, two and four workers. It includes timings, raw samples, result checks
and reproduction commands.

Run `./run check` for all tests, examples and AnTT proofs. The proofs cover
balanced partition boundaries and ordered concatenation. The public
pool uses Rattle's upstream scheduler and runs in unproved mode.
See [proof coverage and contributing](CONTRIBUTING.md) and
[project history](ROADMAP.md#project-history).

## License

Copyright 2026 [alexvresearch](https://github.com/alexvresearch). Licensed under the [Apache License 2.0](LICENSE).
