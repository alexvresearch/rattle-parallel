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
| Scheduling | Reusable pools, grain control, partitions and nested `join` | The pool controls scheduling. Closures must tolerate serial execution. |
| Ordering | Indexed transforms, exact zip, stable partition, sort, prefix scans and earliest error | Search and failure can stop a partition. Other partitions can still run. |
| Verification | Proofs for partition bounds and ordered concatenation | The public pool and sort rely on runtime tests. |
| Performance | [Five workloads](benchmarks/README.md) against serial Rust and Rayon | Current results use Linux x86-64 translation on Apple silicon. |

## Next

- Support writes into reusable output buffers. Check exact sizes, empty inputs
  and repeated calls, then measure allocation cost separately from dispatch.
- Let ordered search skip work after an earlier match. Check the lowest
  matching index under uneven workloads and nested calls.
- Measure native x86-64 performance, peak memory, skewed task sizes and
  different filter selectivities. Investigate the four-worker map and
  compute-and-sum results.

## Later

- Broaden [parallel iterator](https://docs.rs/rayon/1.12.0/rayon/iter/trait.ParallelIterator.html)
  support to include lazy expansion, more source types and collection targets.
- Explore scoped tasks beyond binary joins. Define what happens when a
  nested task fails before exposing a spawning API.
- Extend the proof boundary from partition layout and gathering to the
  relationship between indexed inputs and collected results.

## Project history

See the [milestones and commit history](docs/history.md).
