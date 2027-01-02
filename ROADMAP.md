# Roadmap

Rattle Parallel focuses on CPU work over local data. The
[Rayon API](https://docs.rs/rayon/1.12.0/rayon/) is a useful reference for
what to support. Rattle Parallel uses the Rattle compiler's worker pool
and exposes its own API. There is no drop-in compatibility guarantee.

## Available on main

| Area | Supported today | Limits |
| --- | --- | --- |
| Fixed-size outputs | [One-to-one indexed pipelines](examples/calibrate.rt) write to initialized slices. | A length mismatch skips every callback and write. Use vector collection after filtering. |
| Data sources | Borrowed slices, owned vectors, integer ranges, windows, chunks from either end (with [exact forms and remainders](tests/exact_chunks.rt)) and [UTF-8 lines](tests/lines.rt) | Mutable chunks can also be [visited from either end](tests/exact_chunks.rt). From the right, the short chunk runs after the full ones. `par_lines` returns a vector of borrowed strings. Lazy chains start from borrowed slices, [owned vectors](examples/dispatch_labels.rt), [indexed records](examples/reorder.rt), [equal-length pairs](examples/misclassified.rt), [integer ranges](examples/range_alerts.rt) and [chunks and windows](examples/rolling_load.rt). Owned, indexed and range pipelines end with `collect`, [`collect_into_vec`](examples/low_stock.rt) or [`unzip_into_vecs`](examples/training_batch.rt). |
| [Option and Result sources](API.md#option-and-result-sources-main) | Move, borrow or mutate the payload of `Some` or `Ok`. | `None` and `Err` yield no items. Moving an error drops it at construction. |
| [Indexed zips](API.md#indexed-slice-pipelines) | Check two lengths or stop at the shortest of two or three borrowed slices. [Write paired results](tests/zip_modes.rt) into an initialized slice with either length policy. | The destination counts toward the shortest length. Any extra slots stay unchanged. |
| [Generated sources](API.md#generated-sources-main) | Typed empty pipelines, a single owned item and finite or unbounded repeats | Repeats clone the seed on demand. Bound an unbounded repeat with a count or a borrowed slice before collection. |
| Indexed combinations | [Chain, interleave, stop on the first missing turn or insert separators](API.md#combine-indexed-pipelines-main) | These count source positions, including holes from filters. For copyable items, [`collect_intersperse`](API.md#separate-retained-items-main) separates just the survivors of a range or borrowed slice pipeline. |
| Pipelines | Lazy map, filter, filter-map and [expansion](examples/pick_list.rt), ordered collection, reductions and search | Each inner iterator runs locally. [Maps, filters, reductions and first-match search after expansion](examples/expedite.rt) stage the expanded items. [Ordered reduction](examples/shipment.rt) keeps partition totals. |
| Validation | [Borrowed pipelines](examples/validated_readings.rt) support repeated fallible filters and ordered collection into a new or existing vector. | A chain uses one error type. [Batched collection](examples/inventory_import.rt) skips later batches after a failure and stages retained values until the whole input succeeds. |
| Custom consumers | [Reusable folders](API.md#custom-consumers-main) on borrowed slices have explicit split lengths, early completion and an ordered left merge. | Only indexed slices. Fullness stops a local folder. Other jobs continue. |
| Checked left folds | [`try_map_fold`](examples/ledger_balance.rt) reports the earliest failed map or balance update. A [shipping ledger](examples/dispatch/README.md) checks capacity in order. | [`try_map_fold_batched`](examples/check_batch.rt) limits staging to one batch. The caller folds serially. Work in the failing batch finishes. |
| Fallible reductions | [`try_map_reduce`](examples/byte_total.rt) and [`try_filter_map_reduce`](examples/optional_readings.rt) keep one result per block and report the earliest input error. | In these two methods only the map can fail. Both need associativity. Only `try_map_reduce` needs a caller-supplied identity. |
| Checked merges | [`try_reduce_with`](tests/try_map_reduce.rt) accepts a combine operation that can fail inside or between partitions. | It clones inputs and requires associativity including errors for a grouping-independent answer. Other partitions can continue after failure. |
| Output buffers | [Fixed-size transforms](examples/buffers.rt) overwrite slices. [Filtered collections](examples/filtered_batches.rt) replace a vector's contents and can reuse its capacity. [Fallible batches](examples/reading_batches.rt) preserve the last result on error. | Fixed-size transforms require one initialized slot per input. Parallel filters use temporary vectors. Fallible batches need temporary space even on one thread. |
| Scheduling | Reusable pools, grain control, balanced partitions, [fixed chunk planning](examples/block_peaks.rt), nested `join` and [`try_join`](examples/try_join.rt) | Closures must tolerate serial execution. `try_join` waits for both jobs and gives the left error priority. |
| Ordering | Indexed transforms, exact zip, stable partition, sort, prefix scans and earliest error even [after skipping inputs](examples/optional_readings.rt) | Serial search scans directly. Parallel search checks the shared cutoff between blocks of up to 64 items. Batched fallible transforms finish the current batch before returning an error. |
| Verification | [AnTT proofs](CONTRIBUTING.md#proof-coverage) for the whole library, with contracts for the result of every operation | How often callbacks run and retained capacity have runtime tests. |
| Performance | [Checked replacement memory](benches/filter.md) on main. [Collection workloads](benches/README.md), [input sizes](benches/sizes.md) and [search and filter timings](benches/search.md) against serial Rust and Rayon. See the [serial](benches/serial.md) and [parallel](benches/traversal.md) search experiments. | Current results use Linux x86-64 translation on Apple silicon. |

## Next

- Repeat the [map, map into and compute-and-sum measurements](benches/balance.md)
  on native x86-64. The current uniform and clustered results use translation.
- Check the [optional shared-worker paths](benches/pooled.md) on native
  Linux. Investigate single-worker sums and larger batches before changing
  any defaults.

## Later

- Broaden [parallel iterator](https://docs.rs/rayon/1.12.0/rayon/iter/trait.ParallelIterator.html)
  support to reduce after expansion without staging or cloning survivors,
  and add more source types and collection targets.
- The [Threads example](examples/scoped/README.md) on main handles a fixed
  batch of borrowed jobs. Before exposing a spawning API, prove result
  order and borrow confinement for dynamically submitted children and
  measure the cost of draining them.

## Project history

See the [milestones and commit history](docs/history.md).
