# Changelog

[Installation](docs/install.md) · [User guide](docs/README.md) · [Roadmap](ROADMAP.md) · [Project history](docs/history.md)

## Unreleased

- [Zip borrowed slices](API.md#indexed-slice-pipelines) up to the shortest
  length with `par_zip_shortest` and `par_zip3_shortest`. Use `par_zip_eq`
  for the same length check as `par_zip`. Write just the common prefix with
  `zip_map_into_shortest`.

- Iterate [Option and Result payloads](API.md#option-and-result-sources-main)
  by value or through shared and mutable references. `None` and `Err`
  produce empty pipelines.

- Start [lazy pipelines](API.md#generated-sources-main) with `empty`, `once`,
  `repeat_n` or its alias `repeatn`. Bound `repeat` with `take` or zip it with
  a borrowed slice before collecting.

- [Drive a custom consumer](API.md#custom-consumers-main) with
  `Pool::consume`. Each borrowed partition gets its own folder, can stop
  early and produces one result for a left-to-right merge.

- [Separate retained items](API.md#separate-retained-items-main) with
  `collect_intersperse` on ranges and borrowed slice pipelines.

- [Combine indexed pipelines](API.md#combine-indexed-pipelines-main) with
  `chain`, `interleave`, `interleave_shortest` and `intersperse`. Check the
  position count with `positions()` before collecting.

- Split slices with [`par_chunks_exact`, `par_rchunks` and
  `par_rchunks_exact`](API.md#mutable-slices-windows-and-sorting). Use
  `for_each_chunk_exact_mut` to change full chunks and keep the remainder.
  Use `for_each_rchunk_mut` or `for_each_rchunk_exact_mut` to change chunks
  numbered from the right.

- Use [`try_reduce_with`](tests/try_map_reduce.rt) to report failures such as unsigned overflow when merging partial results. Empty input returns `Ok(None)`.

- [Reduce expanded values](API.md#expand-retained-items-main) after further
  maps and filters. The two new terminals collect survivors before reduction.

- Select positions in a [`ParRange`](API.md#collect-a-parrange) with `rev`,
  `skip`, `take` and `step_by`. Callbacks at skipped positions do not run.
  Proven callers can carry panic freedom from `par_range` through these
  adapters.

- Reuse workers for grouped folds with `ParIter::sum_with` and ordered
  expansion with `Pool::flat_map_pooled`. Both require panic-free work.
  The [archive example](examples/file_extents.rt) runs two proved callers.
  See the [comparison](benches/pooled.md) before switching.

- Plan [large groups of items](examples/split_orders.rt) with
  [`Pool::split_slices`](API.md#when-one-group-contains-most-of-the-work).
  Check the combined length before splitting, then dispatch borrowed
  pieces on the same pool. Lazy `flat_map` keeps inner iterators local.

- Check [owned batches](examples/dispatch_labels.rt) with
  `try_collect_owned`. Keep present values in order or recover the first
  rejected record and its staged index without cloning.

- Stop unbatched fallible collection early when another worker reports a
  lower error index. [Validation pipelines](examples/validated_readings.rt)
  still return the first bad row and keep the previous output on failure.

- Recover the source range of any fixed-width chunk with
  [`block_bounds`](examples/block_peaks.rt), including a short final chunk.

- Chain `map` and `filter` after `flat_map` and search for the
  [first matching line](examples/expedite.rt) in outer and inner order.

- Bound speculative validation with `collect_batched` and
  [`collect_into_vec_batched`](examples/inventory_import.rt). A failed batch
  stops later work and leaves the destination unchanged.

- Fill initialized slices with [indexed transforms](examples/calibrate.rt)
  using `map_indexed_into` or a lazy `ParExact` chain. A mismatch leaves
  the destination untouched and skips all callbacks.

- Collect [pairs](examples/training_batch.rt) into two reusable vectors with
  `unzip_into_vecs` on borrowed, indexed, range and owned pipelines.

- Add [`Pool::try_map_fold_batched`](examples/check_batch.rt) to limit
  staging and skip later batches after a mapping or update failure.

- Add [`Pool::try_map_fold`](examples/ledger_balance.rt) to map rows in
  parallel and check each balance update in order. An earlier failed
  update takes precedence over a later mapping error.

- Add lazy [`ParIter::try_filter_map`](examples/validated_readings.rt)
  for chained validation. A failed batch keeps the previous vector and
  reports the first failing row in the original input.

- Add [`Pool::par_owned`](examples/dispatch_labels.rt) to filter and
  transform move-only records lazily, then collect into a new or reused vector.

- Add [`ParRange::collect_into_vec`](examples/low_stock.rt) to reuse a
  destination across filtered ranges, indexed records, zips, chunks and windows.

- Add lazy [`Pool::par_chunks` and `Pool::par_windows`](examples/rolling_load.rt)
  over borrowed slices. Both return `Err(ZeroWidth)` for width zero.

- Add [`Pool::par_zip`](examples/misclassified.rt) to pair borrowed slices
  by index. It checks lengths before returning a lazy pipeline.

- Add [`Pool::par_iter_indexed`](examples/reorder.rt) for lazy transforms
  that keep each borrowed record’s original position through filtering.

- Add [`Pool::par_range`](examples/range_alerts.rt) for lazy mapping and
  filtering of half-open ranges. Collected items keep source order.

- Add a [standalone Bazel application](examples/dispatch/README.md) that
  checks stable ticket priorities, queue replacement and remaining cargo
  capacity against serial implementations.

- Expose [`Pool::block_size`](examples/block_peaks.rt) to choose a fixed
  chunk width from the available thread budget and grain.

- Add [`Pool::try_filter_map_reduce`](examples/optional_readings.rt) to
  combine optional values without collecting them. Skips preserve the
  original index of the first error.
- Add [`ParIter::flat_map`](examples/pick_list.rt) to expand retained items
  on demand and preserve both input and iterator order.
- Add [`FlatMap::reduce_with` and `FlatMap::reduce`](examples/shipment.rt)
  to combine expanded items without collecting them.
- Add [`Pool::try_map_reduce`](examples/byte_total.rt) to reduce fallible
  transforms without collecting mapped values. The first input error wins.
- Add [`Pool::try_filter_map_into`](examples/reading_batches.rt) to reuse
  a vector across batches and keep its previous contents on error.
- Add [`Pool::try_filter_map`](examples/optional_readings.rt) to skip missing
  values while keeping the original index of the first error.
- Add [`Pool::try_join`](examples/try_join.rt) for two independent fallible
  jobs. Both run, and the left error wins if both fail.
- `./run` can use a [compiler that you built](docs/install.md#use-a-compiler-that-you-built)
  from Anthropic's source. Set `RATTLE_SOURCE` to the checkout.

## 0.3.1

- Every public function now has a contract. New ones cover `Pool::new`,
  `with_min_len`, `threads` and `partitions`.
- The contract of `zip_map_into` now says which lengths its error holds.

## 0.3.0

- Every operation now has a contract for its result. New ones cover `sum`,
  `min`, `max`, `flat_map`, `try_for_each`, `for_each`, `for_each_range` and
  the adapters `map`, `filter` and `filter_map`. The
  [proof coverage](CONTRIBUTING.md#proof-coverage) lists their conditions.
- Add a [proved caller](examples/total/src/lib.rt) and say which `logic` a
  proved target needs.
- Test sorts of up to 300,000 items with many equal keys.
- `for_each_range` takes about 10% less time.

## 0.2.0

- Rewrite the library, tests, examples and benchmarks in plain Rattle. No
  file uses the Rust dialect.
- Prove the public `parallel` target. Contracts now describe the results of
  maps, filters, chunks, windows, folds, reductions, scans, searches, `join`
  and the sorts. The [proof coverage](CONTRIBUTING.md#proof-coverage) lists
  what still has runtime tests only.
- Ask for `Drop` on the types and callbacks passed to the library. Plain
  Rattle programs need `#[derive(Drop)]` on their own types.
- Single-threaded `map` is faster. `sum` and `flat_map` now start threads for
  each split call, which adds about 0.1 ms. The [benchmarks](benches/0.2.0/README.md)
  list the other calls that take longer than in 0.1.1.

## 0.1.1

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
