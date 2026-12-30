# Guide to parallel operations

[Installation](install.md) · [API reference](../API.md) ·
[Examples](../examples) · [Benchmarks](../benches/README.md)

Create a `Pool` once and pass it by reference to the functions that need it.
Each operation returns after its work finishes. Use the table to choose
where to split the work.

| If you need to… | Start with | Run an example |
| --- | --- | --- |
| Keep original positions through filters (main) | `par_iter_indexed` | [Refill stock by bin](../examples/reorder.rt) |
| Produce one output per item | `map`, `map_indexed` or `map_owned` | [Ordered map](../tests/map.rt) |
| Filter, transform and aggregate without intermediate vectors | `par_iter` and `sum` or `reduce_with` | [Response sizes](../examples/quickstart.rt) · [Sum of squares](../examples/pipeline.rt) |
| Refill an initialized slice after indexed transforms | `par_map_indexed` and `collect_into_slice` (main) | [Calibrate sensor frames](../examples/calibrate.rt) |
| Reuse one destination across batches | `map_into` or `zip_map_into` | [Reusable buffers](../examples/buffers.rt) |
| Filter aligned records and labels by index (main) | `par_zip` | [Review predictions](../examples/misclassified.rt) |
| Combine inputs of equal length | `zip_map` | [Length checks](../tests/indexed.rt) |
| Keep feature rows and labels aligned after filtering | `unzip_into_vecs` (main) | [Training batches](../examples/training_batch.rt) |
| Collect a changing number of results | `filter_into`, `filter_map_into` or `collect_into_vec` | [Filtered batches](../examples/filtered_batches.rt) |
| Visit a range or expand a row into many records | `map_range` and `flat_map` | [Word index](../examples/index.rt) |
| Expand filtered rows in order | `par_iter`, `flat_map` and `collect` (main) | [Pick list](../examples/pick_list.rt) |
| Split data by a predicate | `filter`, `filter_map` or `partition` | [Selection](../tests/select.rt) |
| Process fixed batches or sliding windows | `map_chunks` or `map_windows` | [Window boundaries](../tests/chunks.rt) |
| Change records and compute running totals | `for_each_chunk_mut` and `scan_inclusive` | [Batches](../examples/batches.rt) |
| Keep ties in their original order | `sort_by_key`, `sort_by` or `sort` | [Equal keys](../tests/sort.rt) |
| Find the first or last match after filtering | `find_first` or `find_last` | [Sensor alerts](../examples/search.rt) |
| Stop validation at the first bad batch and keep the previous data | `collect_into_vec_batched` (main) | [Inventory import](../examples/inventory_import.rt) |
| Return the first bad field with its position | `try_map` | [Parsing](../examples/parse.rt) |
| Skip blanks and report the first malformed reading | `try_filter_map` (main) | [Optional readings](../examples/optional_readings.rt) |
| Refresh a short queue and keep priority ties in arrival order | `try_map` and `sort_by_key` | [Dispatch on v0.3.1 and main](../examples/dispatch/README.md#refresh-a-short-queue-on-either-revision) |
| Deduct shipment weights and report the first failure | `try_map_fold_batched` (main) | [Dispatch migration](../examples/dispatch/README.md) |
| Catch the first invalid amount or overdraft in a ledger | `try_map_fold` (main) | [Ledger balance](../examples/ledger_balance.rt) |
| Validate a file in batches and stop after the first bad batch | `try_map_fold_batched` (main) | [Validate records](../examples/check_batch.rt) |
| Sum parsed values or report the first invalid field | `try_map_reduce` (main) | [Byte total](../examples/byte_total.rt) |
| Find the largest reading while skipping blanks | `try_filter_map_reduce` (main) | [Optional readings](../examples/optional_readings.rt) |
| Keep the last good batch if parsing fails | `try_filter_map_into` (main) | [Reading batches](../examples/reading_batches.rt) |
| Divide a task recursively or compute two results | `join` | [Fork and join](../examples/fork_join.rt) |
| Parse two columns and report one error | `try_join` (main) | [Column parsing](../examples/try_join.rt) |

Pass any linked program to the runner, for example `./run examples/index.rt`.

## Choose how to pass data

- Borrow a slice to reuse the input. A pipeline can even collect references
  into it. The references can outlive the pool if the original slice lives
  long enough.
- Pass a vector to `map_owned` if a callback takes ownership of each record.
  This lets it move out fields such as strings without copying them.
- On main, move a Rayon `rows.into_par_iter()` chain to `pool.par_owned(rows)`
  to combine filters and transforms over owned records. The [shipment
  example](../examples/dispatch_labels.rt) drops held shipments and moves
  nonempty labels into a dispatch list in manifest order.
- Reuse an initialized output slice for repeated transforms of equal size.
  `pool.map_into(&input, &mut output, f)` overwrites the destination in place.
  `zip_map_into` does the same for paired inputs. Each method checks lengths
  before any writes, so an error leaves the last batch intact.
- Use `map_range(100..200, f)` to generate results from indices. For a
  summary, `fold_range` keeps an accumulator for each partition.
- For a Rayon `rows.par_iter().enumerate()` pipeline on main, start with
  `pool.par_iter_indexed(&rows)`. Enumerating before filtering preserves
  the original row numbers.
- On main, move a Rayon `(start..end).into_par_iter()` chain to
  `pool.par_range(start..end)` for lazy `filter`, `map`, `filter_map` and
  ordered `collect`. [Check new readings](../examples/range_alerts.rt)
  without renumbering them or collecting the input indices.
- To compare [rolling request totals with fixed periods](../examples/rolling_load.rt)
  on main, use `par_windows` for overlapping intervals and `par_chunks`
  for separate periods. Check the width error before chaining callbacks.
- Use `for_each_mut` or `for_each_chunk_mut` for exclusive access. Neighboring
  windows can share elements, so `map_windows` supplies immutable slices.

## Write several orders into one price sheet

On main, the [price sheet](../examples/price_sheet.rt) updates a flat
array of prices from a list of orders. One order contains 8,192 parcels.
A worker can take part of that order, and each price still lands at its
original position. The example charges 300 cents plus two cents per gram.
It widens the weight from `u32` to `u64` before multiplying.

```sh
./run examples/price_sheet.rt
```

The program prints `8195 parcel prices checked` twice, for requested
budgets of one and four workers. It checks every price against a serial
loop, then uses the same buffer for another order.

1. Pass the number of initialized prices as the limit to
   [`split_slices`](../API.md#when-one-group-contains-most-of-the-work).
   The [planner](../examples/total/src/lib.rt) also counts the items in
   the returned pieces. Too many parcels or too many slots means
   `refresh` returns `false` before writing. An empty sheet fits zero parcels.
2. For each piece, use `split_at_mut` to take that many slots from the front
   of the remaining destination. Keep these mutable slices in plan order.
3. Call `for_each_chunk_mut` with width one on the list of mutable slices.
   Job `i` pairs its destination with input piece `i`. Jobs may finish in
   any order and must also work serially.

Use this approach when every input produces one result. It avoids the
per-piece result vectors and final append in the
[collecting version](../examples/split_orders.rt). The destination must
already hold initialized values. Both the input plan and the list of output
slices cost one descriptor per piece, so many tiny orders can make planning
expensive. For a single flat input, use `map_into`.

`./run prove` includes the planner's exact length, rejection and order
contracts in `//examples/total:total`. The driver checks the complete
write and buffer reuse at runtime. Size checks happen before workers
start writing. There is no rollback for a callback that panics.

## Reuse a vector when the result length changes

In the [response batches](../examples/filtered_batches.rt), the first
batch has two errors, the next has one and the last has none. The same
vector holds `[404, 503]`, then `[404]`, then `[]`. No stale result remains.

Use `filter_into` to keep matching rows. Use `filter_map_into` to produce
a different type or borrow part of each row. If you already have a chain of
maps and filters, end it with `collect_into_vec(&mut output)`. Each call replaces
the old contents. Reserve the expected output size once if you know it.

On main, `collect_into_vec` also works on ranges, indexed records, exact
zips, chunks and windows. The [inventory example](../examples/low_stock.rt)
reuses one list for three counts. The list shrinks from three orders to
one and then clears when every bin is stocked.

For one fallible callback on main, use `try_filter_map_into`. The
[reading batches](../examples/reading_batches.rt) start with `[18, 21]`.
The next batch has a blank, a valid reading and two bad fields. The call
reports index 2 and leaves `[18, 21]` intact. The next valid batch replaces
it with `[23]`. An empty or all-blank batch clears the vector.

For multiple checks on main, chain `try_filter_map` stages after
`par_iter`. The [validation example](../examples/validated_readings.rt)
skips offline devices and blanks, parses unsigned readings, then checks
the percentage range. A zero reading survives. The value 101 at index 3
wins over a malformed field at index 4. The last good batch stays in place.

The destination can keep its allocation while the workers still need
temporary space. On indexed pipelines the pool stages one optional result
per position. For parallel slice filters, workers accumulate matches in
private vectors and the caller gathers them in order. In a
[one-million-row benchmark](../benches/search.md#reusing-a-filtered-vector)
with about half the rows kept, the four-worker timing ranges overlapped
for new and reused vectors.

## Index files in an archive

On main, run the [archive example](../examples/file_extents.rt).

```sh
./run examples/file_extents.rt
```

For file sizes of 3, 0, 5 and 2 bytes the half-open ranges are
`[0, 3)`, `[3, 3)`, `[3, 8)` and `[8, 10)`. The largest file has five
bytes. The [two proved functions](../examples/total/src/lib.rt) use
`sum_with` to fold sizes with `max` and `flat_map_pooled` to produce
`[0, 3, 3, 3, 3, 8, 8, 10]`. Keeping the repeated offsets makes it
possible to read the range at positions `2*i` and `2*i+1` for every file,
including an empty one.

The example also checks the empty input and 8,193 files against a serial
loop with budgets of one, two and four. See [when to reuse workers](../API.md#reuse-workers-main)
for callback requirements and [timings](../benches/pooled.md).

## Keep results in order

The pool can finish partitions in any order. Collection puts them back in
input order. In the [word index](../examples/index.rt), `flat_map` reads
lines independently and expands each line into words. The stable key sort
then groups identical words while retaining ascending line numbers.

To expand selected rows on main, add `flat_map` after a filter and finish
with `collect()`. The [pick list](../examples/pick_list.rt) skips held orders
before reading their items. Released orders stay in their original order,
and two pens on one order appear as two consecutive picks.

The [expedite example](../examples/expedite.rt) filters out canceled
lines after expansion, numbers each line and finds the first large ink
request. `find_first` searches in order after the expanded items and
transforms have been collected.

For a total, finish the expansion with `reduce_with` or `reduce`.
The [shipment example](../examples/shipment.rt) totals the weights of
released packages. Each partition keeps a running total, including when
one order contains many packages.

Write to a file or emit events **after** collecting if their order matters.
In the [parser](../examples/parse.rt), failures at indices 2 and 4 produce an
error at index 2. An action at index 4 might already have happened.

For [optional readings](../examples/optional_readings.rt), return `Ok(None)`
for a blank field and `Ok(Some(value))` for a valid one. With `try_filter_map`
on main, an invalid field after two readings and two blanks has index 4.

In the [sensor example](../examples/search.rt), the hottest readings come
from offline sensors. The pipeline filters those out before checking the
temperature. Two searches find the earliest and latest valid alerts.
The second search scans from the end, so neither search needs to collect
a vector of all the alerts.

Workers can skip blocks of input once a better match is known. Use
`find_first` or `find_last` for a particular item.
Use `any` or `all` when you only need a yes or no. A predicate can still run
in another worker after a decisive result.

If a cheap predicate usually matches the first row, try a serial search.
In the [search comparison](../benches/blocks.md#other-searches),
a hit at index zero took a median of 0.006 µs with one Rattle worker
and 5.825 µs with four. A reverse miss on one million items took 203 µs
with one worker and 267 µs with four. In the [repeated searches](../benches/traversal.md#what-happened-with-one-worker)
on a warm pool, four workers had the lower median. Test with your own
predicate, typical match positions and number of calls per batch.

## Choose the grouping for a reduction

Call `par_iter` to fuse a chain of filters and maps. Only the final operation
schedules the work. A filter borrows the current item. On a fresh slice
iterator, the item is already a reference, so the predicate takes `&&T`.
The next map receives the retained `&T`.

For a custom accumulator, `fold` returns one partial value per partition.
Combine these partials in a final pass. Supply a two-sided identity to
`map_reduce` or the scans, such as zero for addition. A sum can regroup
terms at partition boundaries. If a calculation needs a specific
floating-point order, collect mapped values and add them sequentially.

On main, use [`try_map_reduce`](../examples/byte_total.rt) when parsing can
fail and you only need the total. Each block adds valid byte counts directly
to its accumulator. If two fields are invalid, the earlier field's index
and parse error reach the caller. No vector of parsed sizes is needed.

When blanks are valid, [`try_filter_map_reduce`](../examples/optional_readings.rt)
on main can compute a maximum in one pass. Missing readings leave the current
maximum alone. An all-blank batch yields `Ok(None)`, so it remains distinct
from a batch whose maximum is zero or negative.

## Set a thread budget

`Pool::new(4)` includes the calling thread. Read `pool.threads()` to see the
available budget. The default grain is 1,024 items. If a slice has fewer
than 2,048 elements, ordinary map and balanced partition operations run
serially. Use `Pool::with_min_len(4, 32)` to try smaller partitions for
expensive callbacks. Explicit chunk widths determine batch boundaries.

Measure with representative data. In a [six-size comparison](../benches/sizes.md)
with 65,536 items, increasing the budget from one to four workers reduced
the compute-and-sum median from 2.87 ms to 0.84 ms. Ordinary map had a
lower median with one worker at the same size. When you repeat a transform
over batches of equal length, try `map_into` to reuse the destination.

Within `join` or `try_join`, either closure can call into the same pool.
Keep the tasks independent. One task waiting for a signal from the other
can deadlock if the pool runs them sequentially.

On main, [`try_join`](../examples/try_join.rt) waits for both callbacks.
If both columns contain bad data, the left column's error wins even when
the right column fails on an earlier row. Use `join` to keep both results.

To reuse an existing Threads pool for balanced slices and nested binary
joins, see the optional [shared worker adapter](../examples/adapter/README.md)
on main. It keeps the compiler-pool baseline in a separate comparison
path. Each partition gets its own result, including any error.

For a fixed list of borrowed jobs, the optional
[shipment example](../examples/scoped/README.md) on main uses Parallel's
partition planner with a single Threads pool. The first failing batch
wins. Changing the grain can change which error reaches the caller.
