# Changelog

[Installation](docs/install.md) · [User guide](docs/README.md) · [Roadmap](ROADMAP.md) · [Project history](docs/history.md)

## Unreleased

- Move the benchmark programs from `benchmarks/` to `benches/`. The library is
  unchanged.

## 0.1.0

First versioned release of Rattle Parallel. Depend on
`@rattle_parallel//:parallel` and import `parallel`.

### Working with a pool

- Reuse a `Pool` across operations. Set the thread budget, including the
  caller, and the minimum partition size. Use `join` for nested work.
- Process slices, owned vectors, integer ranges, fixed chunks and sliding
  windows. Fuse filters and maps with `par_iter` and collect in input order.
- Combine results with reductions, inclusive prefix scans and partitioning.
  Search with `find_first`, `find_last`, `any` and `all`. A single partition
  searches from the requested end and stops at the first decisive result.
- Write into initialized slices with `map_into` and `zip_map_into`, or reuse
  vector capacity with `filter_into`, `filter_map_into` and `collect_into_vec`.
  Sort stably by value, comparator or key.

### Verification and limits

Run `./run check` for tests, examples and [AnTT proofs](CONTRIBUTING.md#proof-coverage).
The proofs cover partition bounds, search block endpoints, reverse indices
and the ordered concatenation of worker vectors. The public `parallel`
target sets `proved = False`. Scheduling, callbacks, shared search cutoffs
and sorting have runtime tests.

- `flat_map` collects eagerly and processes each inner iterator locally.
  Parallel filters still allocate worker vectors.
- A failure in `try_map` stops work in its partition. Other partitions
  may continue. Floating-point sums can regroup at partition boundaries.
- The [Bazel example](docs/install.md#import-the-bazel-library) needs
  the upstream Rattle tests package for the compiler pool. The pinned
  Linux x86-64 Docker image can run the examples directly with `./run`.
