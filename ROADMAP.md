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

1. [Reusable pools and ordered maps](https://github.com/alexvresearch/rattle-parallel/commit/242a049fab14173e6da3e096a4dd36fba7e6195c) introduced the slice API.
2. [Balanced partition bounds](https://github.com/alexvresearch/rattle-parallel/commit/ad5e06a78d9f608d2f009467193aec2ae8aefc33) and [ordered concatenation](https://github.com/alexvresearch/rattle-parallel/commit/61f06f5b522fb06ae68749f38df88a67a505ca93) added the first two proof targets.
3. [Parallel final merging](https://github.com/alexvresearch/rattle-parallel/commit/c75533ce840c1939cf59ac587db2022adad08092), [fused iterators](https://github.com/alexvresearch/rattle-parallel/commit/7daf353eb001cdaf0b2661b0f76c386e99aa9857) and [nested joins](https://github.com/alexvresearch/rattle-parallel/commit/0d469227c0e999f7571e28866809ea4c4149c7b9) expanded the execution model.
4. [Indexed failures](https://github.com/alexvresearch/rattle-parallel/commit/ef715f7542504d3ec0bc36c71261058a89a55c5b), [zip and search](https://github.com/alexvresearch/rattle-parallel/commit/8a0ab67bef48a1c8e523c668808662949797deef) and [prefix scans](https://github.com/alexvresearch/rattle-parallel/commit/b1bcf01e1eb9f3382bdaeff7c2accbe2f384e9b5) added ordered operations.
5. [Integer ranges](https://github.com/alexvresearch/rattle-parallel/commit/4ecd3b913e4c6c0df269720d638c997fda83e51c) and [owned maps and expansion](https://github.com/alexvresearch/rattle-parallel/commit/bdc8acc4648831130b90acfa141ba81290cf8b4e) added new input and output shapes.
6. [The Rayon comparison](https://github.com/alexvresearch/rattle-parallel/commit/19b506e439aba1ff73f316bc6e9504000ff70780) measured two input distributions at one, two and four workers.

See the [full commit history](https://github.com/alexvresearch/rattle-parallel/commits/main/).
