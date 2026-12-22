# Roadmap

Rattle Parallel focuses on CPU work over local data. The
[Rayon API](https://docs.rs/rayon/1.12.0/rayon/) is a useful reference for
what to support. Rattle Parallel uses the Rattle compiler's worker pool
and exposes its own API. There is no drop-in compatibility guarantee.

## Available on main

| Area | Supported today | Limits |
| --- | --- | --- |
| Data sources | Borrowed slices, owned vectors, integer ranges, windows and chunks | Lazy chains start from borrowed slices. |
| Pipelines | Lazy map, filter and filter-map, ordered collection, reductions and search | `flat_map` collects eagerly. Each inner iterator runs locally. |
| Output buffers | [Fixed-size transforms](examples/buffers.rt) overwrite slices. [Filtered collections](examples/filtered_batches.rt) replace a vector's contents and can reuse its capacity. | Fixed-size transforms require one initialized slot per input. Parallel filters still allocate temporary vectors. |
| Scheduling | Reusable pools, grain control, partitions and nested `join` | The pool controls scheduling. Closures must tolerate serial execution. |
| Ordering | Indexed transforms, exact zip, stable partition, sort, prefix scans and earliest error | Serial search scans directly. Parallel search can skip blocks once a better result is known. Fallible transforms stop only within a failing partition. |
| Verification | [AnTT proofs](CONTRIBUTING.md#proof-coverage) for partition bounds, search block endpoints, reverse indexing and ordered vector replacement | Sharing the cutoff, evaluating callbacks and retaining capacity have runtime tests. |
| Performance | [Five workloads](benchmarks/README.md), a [six-size comparison](benchmarks/sizes.md), [search and filter timings](benchmarks/search.md) and a [serial search comparison](benchmarks/serial.md) against serial Rust and Rayon | Current results use Linux x86-64 translation on Apple silicon. |

## Next

- Investigate [reverse misses with two or four workers](benchmarks/serial.md#one-million-items-with-no-match).
  Check whether scanning each block directly can reduce the cost of
  reverse indexing while preserving early exits.
- Measure peak memory for filtered batches with different match rates.
  Account for both worker vectors and the final destination.
- Measure native x86-64 performance and skewed task sizes. Investigate the
  four-worker map and compute-and-sum results.

## Later

- Broaden [parallel iterator](https://docs.rs/rayon/1.12.0/rayon/iter/trait.ParallelIterator.html)
  support to include lazy expansion, more source types and collection targets.
- Explore scoped tasks beyond binary joins. Define what happens when a
  nested task fails before exposing a spawning API.
- Prove how the items in each partition relate to the original input,
  so the ordered gather proof can cover the final sequence of mapped results.

## Project history

See the [milestones and commit history](docs/history.md).
