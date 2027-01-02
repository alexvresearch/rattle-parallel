# API reference

Import `parallel::Pool`. The [library source](src/lib.rt) gives the exact
generic bounds and [contracts](CONTRIBUTING.md#proof-coverage). Unless a method says otherwise, the pool borrows the input
and returns results in slice order. A callback can run on any participating
thread. Do not depend on the order of its side effects.

## Pools and scheduling

| Call | Behavior |
| --- | --- |
| `Pool::new(n)` | Request a budget of `n` including the caller. Zero selects one. The default grain is 1,024 items. |
| `Pool::with_min_len(n, grain)` | Set the minimum logical partition size. Zero grain selects one. |
| `pool.threads()` | Read the available budget. Check this value if a workload needs a specific number of workers. |
| `pool.partitions(len)` | Number of pieces for `map_partitions`. Zero for an empty input. At most eight per available thread. |
| `pool.block_size(len)` (main) | Fixed chunk width for `len` items. Returns `len.div_ceil(pool.partitions(len).max(1))`, zero for empty input. |
| `pool.split_slices(groups, limit)` (main) | Return [borrowed pieces](#when-one-group-contains-most-of-the-work) in input order as `Some(parts)`, or `None` if the combined length exceeds the element limit. |
| `parallel::block_bounds(len, width, i)` (main) | Half-open range of fixed chunk `i`. Returns `(len, len)` for zero width or a block beyond the input. |
| `parallel::bounds(len, parts, i)` | Half-open range `(start, end)` for part `i`. Earlier parts get any remainder. Returns `(len, len)` if `i >= parts`, including zero parts. |
| `pool.map_partitions(xs, f)` | Call `f(start, slice)` once for each nonempty balanced partition. The first argument is an absolute element offset. |
| `pool.join(left, right)` | Invoke two independent `FnOnce` closures, then return their results as a pair in argument order. With one worker, run left first. Nested calls can reuse the same pool. |
| `pool.try_join(left, right)` (main) | Run both jobs returning `Result<A, E>` and `Result<B, E>`. Return `Ok((a, b))` on success or the error on failure. If both fail, return the left error. |

The budget describes active work. The upstream scheduler may keep spare
threads for nested calls. The caller participates. Avoid blocking waits
between callbacks, including in `join` and `try_join`. The pool can execute
jobs sequentially.

An `Err` in [`try_join`](examples/try_join.rt) never cancels the other job.
The pool drops the unused value or error before returning. Neither job
may panic, and dropping either closure, value or error must be panic-free.
`try_join` does not catch panics.

With one worker or less than two grains of input, `map` and the balanced
partition operations take a serial path. Larger plain maps use the upstream
scheduler's own chunk size. Explicit chunk widths take precedence over grain.

Use [`block_size`](examples/block_peaks.rt) to choose the same width for
several passes. Pass `width.max(1)` to `map_chunks` and `for_each_chunk_mut`
so empty slices have a valid width. Fixed chunks can be fewer than balanced
partitions. For example, 17 items and 16 partitions give a width of 2 and
nine chunks, including one final item. Use `block_bounds(17, 2, 8)` to
recover that last range, `(16, 17)`, from a chunk callback's index.
The next block starts and ends at 17. The helper also handles lengths
and indices up to `usize::MAX` without wrapping. Use `bounds` for
balanced offsets.

### When one group contains most of the work

The [shipping example](examples/split_orders.rt) prices 8,195 parcels,
8,192 of them in a single order. On main, pass a slice of slices (`&[&[T]]`) to
`split_slices`. The planner checks the cumulative element count against
`limit` before splitting. Counts above `usize::MAX` also fail, even when
the groups borrow the same data repeatedly.

Each group starts a fresh sequence of pieces at width
`pool.block_size(total)`. Empty groups add no pieces. A final short piece
stays separate from the next group. With four available workers at
the default grain, the example's width is 1,025 and the big order yields
eight pieces. With one worker, each nonempty order stays whole. Reading
the pieces in order gives all the inputs in outer and then inner order.

Planning starts no jobs. To dispatch one piece per callback on the same
pool, use `map_chunks(&parts, 1, ...)`. Each callback receives a one-entry
slice and can access the piece at `job[0]`. Explicit width one avoids
applying the grain again to the much shorter list of pieces. Callbacks can
run serially. The example eagerly collects one vector per piece, then
appends those vectors in order.

For one result per item, the [price sheet](docs/README.md#write-several-orders-into-one-price-sheet)
pairs each piece with a disjoint slice of an existing destination. It checks
for an exact fit before writing.

The plan stores one borrowed slice per piece. A million singleton groups
still require a million entries. For many small groups or general
iterators, consider the existing `flat_map` path.

### Reduce pieces without changing the answer

Keep piece results in plan order. With an associative operation, reduce
each piece from its first item, then combine those answers from left to
right. Skip empty groups. If there are no items anywhere, the result is
`None`. Concatenation is associative even though swapping its arguments
can change the answer. Merging as callbacks finish can change its result.

When every piece starts from a fresh seed, use a two-sided identity. For
addition, a seed of ten per piece adds ten for every piece. Apply any
one-time adjustment once, outside that repeated step.

For subtraction, folding `[10, 4, 3, 1]` from the left gives 2. Reducing
`[10, 4]` and `[3, 1]` separately gives 6 and 2, whose difference is 4.
Use an ordered serial fold for such operations. Floating-point addition
can also change when the grouping changes.

## Option and Result sources (main)

A successful input contributes its single payload at position zero. `None`
and `Err` yield no items, so callbacks never see an error. All six methods
return a [`ParOwned` pipeline](src/owned.rt) that stores the item or reference
until collection or drop. They never clone the payload.

| Input | Move `T` | Borrow `&T` | Borrow `&mut T` |
| --- | --- | --- | --- |
| `Option<T>` | `par_option(input)` | `par_option_ref(&input)` | `par_option_mut(&mut input)` |
| `Result<T, E>` | `par_result(input)` | `par_result_ref(&input)` | `par_result_mut(&mut input)` |

```rust
let mut reading = Ok::<usize, usize>(41);
let changed = pool.par_result_mut(&mut reading).map(|item| {
    *item += 1;
    *item
}).collect();
assert_eq!(changed, vec![42]);
assert_eq!(reading, Ok(42));
```

Owned payloads require `Drop + Send`, shared payloads require `Sync` and
mutable payloads require `Send`. The owned result source drops an error
during construction, so its destructor must be non-panicking. Both borrowed
forms leave errors untouched. [Source tests](tests/optional.rt) check shared
reference identity and changes visible to the caller.

## Generated sources (main)

| Pool method | Lazy result |
| --- | --- |
| `empty::<T>()` | A typed, empty [owned pipeline](src/owned.rt). |
| `once(value)` | An owned pipeline containing just `value`. |
| `repeat_n(value, n)` or `repeatn(value, n)` | A [range pipeline](#collect-a-parrange) with exactly `n` positions. Prefer `repeat_n` for new code. |
| `repeat(value)` | An unbounded [`Repeat`](src/ranges.rt). Set a finite bound with `take(n)` or `zip(slice)` before using a range pipeline. |

```rust
let rows = [1usize, 2];
let pairs = pool.repeat("x").zip(&rows).collect();
assert_eq!(pairs, vec![("x", &rows[0]), ("x", &rows[1])]);
assert!(pool.repeat("x").take(0).collect().is_empty());
```

`empty` and `once` accept `Drop + Send` items. The latter stores the item
in a one-element vector and moves it through the pipeline without cloning.
All sources defer user callbacks until collection.

A repeat stores one `Clone + Drop + Sync` seed. Constructing it, setting its
bound and reading `positions()` never clone it. Collection calls `clone` once
per visited source position, including positions rejected by a later filter.
For a reference this copies the reference. For an owned string it can allocate
a new string each time. Equality with the seed assumes a value-preserving
clone. [The tests](tests/generate.rt) count calls for skipped and empty ranges.

`take(n)` gives exactly `n` positions. `zip(&[U])` gives one pair `(T, &U)`
per slice item in order, with `U: Sync`. Both operations return a `ParRange`.
There is no unbounded collection. Zero positions request no values. As with
other range pipelines, collected items must be `Send`, callbacks and clones
must finish without panicking, and the output must fit in memory.

## Integer ranges

Use a half-open `Range<usize>` such as `100..200`. Workers receive the actual
indices starting at 100. The pool stores only partition boundaries for the
input. A reversed or empty range runs no callbacks.

| Pool method | Result |
| --- | --- |
| `par_range(range)` (main) | Start a lazy [`ParRange`](src/ranges.rt) of absolute indices. |
| `map_range(range, f)` | Return one output per index in ascending index order. |
| `fold_range(range, init, step)` | Return one accumulator per nonempty partition. Each step takes the accumulator and an absolute index. |
| `for_each_range(range, f)` | Run an action once per index in any order. |

Chain `map`, `filter` and `filter_map` after `par_range`. The first `filter`
borrows a `&usize`. The first `map` or `filter_map` takes a `usize` by value.
A rejected item never reaches later stages. In
[`range_alerts.rt`](examples/range_alerts.rt), filtering a suffix retains
the original positions of repeated readings.

Use `map_range` for a single one-to-one transform. For a lazy chain,
choose one of the two collection methods below.

### Collect a ParRange

These methods work on integer ranges, indexed slices, exact zips, chunks
and windows on main. Use `rev()`, `skip(n)`, `take(n)` and `step_by(width)`
to select positions in the current traversal. Each adapter acts on the
previous selection. A stride keeps the first position and then every
`width`th position. A zero stride returns `Err(ZeroWidth)`, even on empty
input. Oversized skips leave no positions and oversized takes keep them all.

```rust
let selected = pool.par_range(0..9).rev().skip(1).step_by(2).unwrap().take(3);
assert_eq!(selected.collect(), vec![7, 5, 3]);
```

For borrowed records use `pool.par_iter_indexed(&rows)` with the same
chain. Each pair still carries the original index. Adapters count positions
even if an earlier filter would reject a value. For example,
`filter(|x| *x != 0).take(3)` on `0..9` retains 1 and 2.

Collection schedules the combined callback once per selected position
and moves retained results into traversal order without cloning. Callbacks
do not run for positions that the adapters leave out. Each terminal uses one
temporary `Option` per selected position.

| Method | Destination |
| --- | --- |
| `collect()` | Return a new vector. |
| `collect_into_vec(&mut output)` | Drop the previous contents and reuse the vector's allocation if the results fit. An empty input or all-skipped batch clears it. |
| `unzip_into_vecs(&mut left, &mut right)` (main) | [Split retained pairs](#collect-pairs-main) into two reusable vectors in source order. |

The [inventory example](examples/low_stock.rt) replaces a list of orders
after each count. The vector may grow if a batch needs more capacity.
Dropping a previous item must not panic.

### Combine indexed pipelines (main)

Combine two `ParRange` pipelines with the same output type. The result
uses the left pool. Neither input runs until collection. The combined
positions start at zero, so you can select, transform or combine them again.

```rust
let left = pool.par_range(1..4);
let right = pool.par_range(8..9);
let selected = left.interleave_shortest(right).unwrap();
assert_eq!(selected.positions(), 3);
assert_eq!(selected.collect(), vec![1, 8, 2]);
```

| Operation on `[1, 2, 3]` with `right = [8]` | Traversal |
| --- | --- |
| `chain(right)` | `[1, 2, 3, 8]` |
| `interleave(right)` | `[1, 8, 2, 3]` |
| `interleave_shortest(right)` | `[1, 8, 2]` |
| `intersperse(0)` | `[1, 0, 2, 0, 3]` |

Both alternating traversals start on the left. The shortest form stops
on the first missing turn. An empty left gives no output and an empty
right allows the first left position, if any. Separators require a
`Copy + Sync` item and appear only between adjacent positions.

`positions()` counts selected positions without running callbacks. Filters
leave holes until collection, so a rejected position still uses its turn
and can leave two consecutive separators. Use
[`collect_intersperse`](#separate-retained-items-main) to skip holes.

Each of the four adapters returns `Err(LengthOverflow)` if its own position
count exceeds `usize::MAX`. The shortest form checks only the positions
it keeps. See the [ordering and boundary cases](tests/combine.rt).

## Separate retained items (main)

Call `collect_intersperse(separator)` on a `ParRange` or `ParIter` to
insert one separator between successive retained items. For example,
filtering out the middle item leaves one gap.

```rust
let selected = pool.par_range(1..4).filter(|x| *x != 2);
assert_eq!(selected.collect_intersperse(0).unwrap(), vec![1, 0, 3]);

let rows = [1usize, 2, 3];
let odd = pool.par_iter(&rows).filter_map(|x| if *x % 2 == 1 { Some(*x) } else { None });
assert_eq!(odd.collect_intersperse(0).unwrap(), vec![1, 0, 3]);
```

This terminal runs the pipeline once using `collect()`, then copies the
retained items and separators into a new vector on the caller. Items must
be `Copy + Send`. With no survivors the output is empty. With one survivor
the output contains only that item. For `n > 0` survivors the result has
`n + (n - 1)` items, or returns `Err(LengthOverflow)` if that count exceeds
`usize::MAX`. See the [filter and callback tests](tests/retained.rt).

## Collect pairs (main)

When a `ParIter`, `ParRange` or `ParOwned` pipeline produces `(A, B)`,
call `unzip_into_vecs(&mut left, &mut right)`. Both vectors are replaced.
At each output position the two items come from the same retained pair.
A skipped record adds nothing to either vector. Empty results clear both.
The [training batch example](examples/training_batch.rt) moves feature
vectors and labels out of owned observations without cloning them.

The terminal stages an ordered vector of retained pairs using `collect()`,
then moves each pair into the two destinations on the caller. Each vector
reuses its own capacity when sufficient. Both item types must be `Send`
and their destructors must not panic.

## Transforming slices

| Method | Result |
| --- | --- |
| `map(xs, f)` | One output per item, in input order. |
| `map_into(xs, output, f)` | Overwrite an initialized slice in input order. Return `Ok(())` on success. A length mismatch reports the input and output lengths. |
| `zip_map_into(left, right, output, f)` | Write one result per pair into an existing slice. Check left against right first, then left against output. |
| `zip_map_into_shortest(left, right, output, f)` (main) | Write the common prefix of all three slices. Return its length and leave any remaining output slots unchanged. |
| `par_owned(values)` (main) | Move a vector into a [lazy owned pipeline](#owned-pipelines). |
| `map_owned(values, f)` | Consume a vector and move each item into its callback. Requires `Send` for inputs. No cloning or shared access to input items. |
| `flat_map_pooled(xs, f)` (main) | Expand into a vector on the existing pool. See [callback requirements](#reuse-workers-main). |
| `flat_map(xs, f)` | Expand each item with an `IntoIterator`. Process inputs in parallel and iterate each expansion locally. Collect in outer and then inner order. When work splits, it starts threads for the call. |
| `par_iter_indexed(xs)` (main) | Start a [lazy indexed pipeline](#indexed-slice-pipelines) of `(usize, &T)` pairs. |
| `map_indexed_into(xs, output, f)` (main) | Write `f(index, &item)` into each initialized slot at the same zero-based index. |
| `par_map_indexed(xs, f)` (main) | Start a [one-to-one pipeline](#one-to-one-pipelines-main) for a slice destination. |
| `map_indexed(xs, f)` | Pass `(index, &item)` to the callback. Indexes start at zero. |
| `par_zip(left, right)`, `par_zip_eq(left, right)` (main) | Check both lengths immediately. Return a [lazy indexed zip](#indexed-slice-pipelines) or `LengthMismatch`. |
| `par_zip_shortest(left, right)`, `par_zip3_shortest(left, right, third)` (main) | Yield indexed references up to the shortest input length. |
| `zip_map(left, right, f)` | Transform matching positions. Returns `Err(LengthMismatch { left, right })` with both lengths before any callback if lengths differ. |
| `filter(xs, keep)` | Clone matching elements into a new vector. |
| `filter_into(xs, output, keep)` | Replace a vector with clones of the matching inputs, in order. |
| `filter_map_into(xs, output, f)` | Replace a vector with the `Some` results of one callback per input. Results may borrow from the input and need only be `Send`. |
| `filter_map(xs, f)` | Keep `Some` outputs and drop `None`. Can return references into the input. |
| `partition(xs, keep)` | Return `(accepted, rejected)`. Both vectors preserve order and contain clones. |
| `try_map(xs, f)` | Collect successful results or return `IndexedError { index, error }` for the lowest failing index. |
| `try_filter_map(xs, f)` (main) | Keep `Ok(Some(value))` in input order and skip `Ok(None)`. An `Err` returns the lowest failing input index and its error. |
| `try_filter_map_into(xs, output, f)` (main) | Replace the vector with the retained values in input order. On error, report the first failing input and keep the old vector intact. |
| `try_for_each(xs, f)` | Like `try_map` for callbacks returning `Result<(), E>`. |

The fixed-size methods `map_into`, `map_indexed_into` and `zip_map_into` check all lengths before
the first callback or write.
On a mismatch they return `Err(LengthMismatch { left, right })` and leave
the destination unchanged. Workers overwrite disjoint chunks directly.
The pool may allocate bookkeeping space for those chunks.

The `filter_into` and `filter_map_into` methods take `&mut Vec<U>` and return
`()`. They replace the entire destination, including when no item survives.
A large enough destination keeps its capacity. Otherwise the vector can grow.
The serial path writes directly. Parallel workers allocate temporary
vectors and move their results into the destination in partition order.
[Repeated batches](examples/filtered_batches.rt) show all three APIs.

Both error types live under `parallel`. Each fallible partition stops at
its first error. On main, `try_map`, `try_for_each`, `try_filter_map` and
`try_filter_map_into` share the lowest failure index between workers.
Before starting another row, a worker can stop if it has reached or passed
that index. Earlier rows still run and an earlier failure takes priority.
Calls already in progress can finish. A failure does not roll back effects.
See [the parsing example](examples/parse.rt).

[`try_filter_map`](examples/optional_readings.rt) takes a callback from
`&T` to `Result<Option<U>, E>` and returns `Result<Vec<U>, IndexedError<E>>`.
The index counts every input, including skipped items. The values and errors
can borrow from the input. An empty slice or a run of only `Ok(None)` gives
an empty vector.

The serial path grows one vector as values arrive. When work splits, each
partition grows a temporary vector only for retained values. On success
the pool allocates the final vector and moves the values into it in order.
Allow space for the temporary vectors, the result and the partition metadata.
On failure the pool drops the partial results and any later errors.

[`try_filter_map_into`](examples/reading_batches.rt) takes the same callback
and a destination of type `&mut Vec<U>`. It returns `Result<(), IndexedError<E>>`.
An `Ok(())` replaces the whole batch. Empty input and all-skipped batches clear
the destination. An `Err` leaves its contents and capacity unchanged. Callback
side effects can still occur.

The pool stages retained values even on one thread so a failed batch leaves
the previous one available. On success it reuses the destination when the
values fit. If a serial result outgrows the destination, the pool transfers
the temporary buffer to the caller. When work splits, it moves the values
from each partition directly into the destination in order.

## One-to-one pipelines (main)

Use `pool.par_map_indexed(xs, f)` to build a lazy [`ParExact`](src/exact.rt)
pipeline. The callback receives the zero-based index in `xs` and a reference
to that item. Each `map` consumes the previous value and produces one new
value. The [calibration example](examples/calibrate.rt) applies channel
offsets and converts readings into the same frame buffer on every pass.

`collect_into_slice(&mut output)` requires one initialized slot per input.
An unequal length returns `Err(LengthMismatch { left, right })` with the
input and destination lengths before running callbacks or writing any slot.
On success, workers write directly to disjoint slots and drop the old values.
The result is `Ok(())`. No intermediate output vector is required. Input
items must be `Sync`, final values must be `Send`, and callbacks and
destructors must not panic.

For a single step, call `map_indexed_into` directly. If rows can be
discarded, use `par_iter_indexed` and `collect_into_vec` instead.
`ParExact` has no filtering adapters.

## Owned pipelines

On main, `pool.par_owned(values)` takes ownership of a vector immediately.
It returns a [`ParOwned`](src/owned.rt) pipeline. Dropping the pipeline
before collection drops the records without calling the adapters.

| Operation | Ownership |
| --- | --- |
| `filter(keep)` | Borrow the current item for the test. Drop a rejected item and skip the remaining stages for it. |
| `map(f)` | Move each retained item into `f`. The result can own fields from that item. |
| `filter_map(f)` | Move each retained item into `f` and pass only `Some` values to later stages. |
| `collect()` | Move the retained outputs into a new vector in source order. |
| `collect_into_vec(&mut output)` | Drop previous contents and replace them in source order, reusing capacity when the result fits. |
| `unzip_into_vecs(&mut left, &mut right)` (main) | [Split retained pairs](#collect-pairs-main) into two reusable vectors in source order. |

Inputs and final outputs must be `Send`. Records need no `Clone` or `Sync`
bound. Callbacks must be `Sync`. Neither callbacks nor destructors may panic. The [label example](examples/dispatch_labels.rt) moves
strings out of released shipments.

Collection runs the composed callback through `map_owned` and stages one
optional result per input before moving retained values into the destination.
Adapters do not allocate intermediate vectors. For a single one-to-one
transform, use `map_owned` directly.

### Check an owned batch (main)

Use [`parallel::try_collect_owned(rows)`](examples/dispatch_labels.rt)
after `pool.map_owned` or `pool.par_owned(values).map(check).collect()`.
Give it a `Vec<Result<Option<T>, E>>`. Each `Ok(Some(value))` contributes
one output. An `Ok(None)` skips the value and still counts as a row.
The first `Err(error)` returns `IndexedError { index, error }` with its
zero-based position in **rows**. To preserve source indices, represent
skips with `Ok(None)` and avoid filtering before this step.

All parallel callbacks finish before this serial check starts. It consumes
the staged vector and moves retained values into a new vector in order.
An error drops the retained prefix and the unconsumed tail, including
later errors. The caller owns the first error. Neither values nor errors
need `Clone`. Destructors must not panic. Allow room for the staged rows
and the growing output at the same time.

## Indexed slice pipelines

On main, `pool.par_iter_indexed(&rows)` pairs each record with its
zero-based position in the supplied slice. Filtering keeps the original
positions, including those of equal records. A subslice starts at zero.
Use [`par_range`](#integer-ranges) with the original slice to start at a
nonzero offset.

The initial `filter` receives `&(usize, &T)`. The initial `map` and
`filter_map` take the pair by value. The [reorder example](examples/reorder.rt)
keeps bin numbers and borrows product codes without cloning records.

For two slices, `pool.par_zip(left, right)` and its explicit spelling
`pool.par_zip_eq(left, right)` return
`Err(LengthMismatch { left, right })` with the supplied lengths if they
differ. Neither truncates a longer input. The check precedes any work,
so a caller can return the error before replacing a previous result.
[Review misclassified samples](examples/misclassified.rt) shows how.

Equal lengths, including two empty inputs, give `Ok(pipeline)`. Each item
is `(index, &left[index], &right[index])`. A filter borrows the triple.
Mapping and filtering preserve source order and the index stays attached
until a transform discards it.

To allow unequal lengths, use `par_zip_shortest(left, right)`. For three
inputs, `par_zip3_shortest(left, right, third)` yields
`(index, &left[index], &right[index], &third[index])`. Both return the
pipeline directly. Its `positions()` is the shortest length, including
zero if any slice is empty. Records stay borrowed and need no copies.

For an initialized destination, `zip_map_into_shortest(left, right, output, f)`
writes `f(&left[i], &right[i])` to `output[i]` in disjoint blocks. It returns
the minimum of the three lengths. With lengths 4, 7 and 6, it replaces four
slots and keeps the last two. Use `zip_map_into` to require all three lengths
to match. See [zip modes](tests/zip_modes.rt).

The lazy sources use [`ParRange` collection](#collect-a-parrange). Callbacks
run at collection, including `unzip_into_vecs`. For one result per position, use `map_indexed` or
`zip_map` directly.

## Iterators

`pool.par_iter(&xs)` creates a lazy [`ParIter`](src/iter.rt) over references.
Each adapter consumes its input pipeline. A terminal operation runs the
chain once. [Example](examples/pipeline.rt)

| Adapter | Callback |
| --- | --- |
| `map(f)` | Transform an item by value. The initial item type is `&T`. |
| `filter(keep)` | Borrow an item to decide whether to keep it. For a fresh slice iterator this is `&&T`. |
| `filter_map(f)` | Transform and optionally discard an item. Later callbacks see only retained items. |
| `try_filter_map(f)` (main) | Start a [validation pipeline](#validate-a-borrowed-pipeline-main). Pass a retained item by value to a callback returning `Result<Option<V>, E>`. |
| `flat_map(f)` (main) | Turn each surviving item into an `IntoIterator`. Returns a lazy `FlatMap` for further transforms, search, collection or reduction. |

| `ParIter` terminal | Result |
| --- | --- |
| `collect()` | A vector in original relative order. The pipeline may borrow from the input. |
| `collect_into_vec(output)` | Replace a mutable vector with surviving items in input order. The vector follows the same reuse rules as `filter_map_into`. |
| `unzip_into_vecs(&mut left, &mut right)` (main) | [Split retained pairs](#collect-pairs-main) into two reusable vectors in source order. |
| `count()` | Number of retained items. |
| `sum_with(init, add)` (main) | Fold partitions on the [existing pool](#reuse-workers-main), then combine subtotals on the caller. |
| `sum()` | Sum of partition sums using the item type's `Sum` implementation. When work splits, it starts threads for the call. |
| `min()`, `max()` | First minimum or last maximum under `Ord`. Empty pipelines yield `None`. |
| `reduce_with(combine)` | Combine items in partition order. Empty pipelines yield `None`. |
| `reduce(identity, combine)` | Same as `reduce_with`, calling `identity()` only when empty. |
| `find_first(matches)`, `find_last(matches)` | Borrow each candidate and return the first or last surviving match in input order, or `None`. |
| `any(matches)`, `all(matches)` | Pass each candidate by value. On an empty pipeline, return false and true respectively. |
| `for_each(f)` | Run an action for each surviving item. Effects are unordered. |

### Reuse workers (main)

Try these operations when several thousand rows are ready at once and
your callbacks can run on the existing pool without panicking. The
[measurements](benches/pooled.md) include cases where `sum()` was faster.

- `pool.flat_map_pooled(xs, f)` drains each expansion locally, stores the
  values per partition, and joins them into a new vector in input order.
  Inner order also survives. The callback, conversion to an iterator,
  iteration, size hints and destructors must be panic-free. Keep inner
  iterators finite. Side effects can interleave. Plan for both the
  partition vectors and the result during collection.
- `pool.par_iter(xs).map(f).sum_with(init, add)` folds each input partition
  from `init()` in encounter order. The caller folds the subtotals in that
  order from a fresh `init()`. An empty input returns `init()`. A block
  that loses every row to a filter still contributes its initial value.
  It keeps one subtotal per partition. The pipeline, `init`, `add` and
  destruction of the accumulator must be panic-free.
- For floating sums use `sum_with(|| -0.0f64, |a, b| a + b)`. The sign of
  the initial zero matters. The grouping can change with pool size and
  grain. To get a grouping-independent result, supply an associative
  operator with a two-sided identity, such as `max` with zero for
  nonnegative sizes. Integer overflow can panic. Choose wrapping addition
  only when modular arithmetic is appropriate.

See the [archive example](examples/file_extents.rt) and [proof boundaries](CONTRIBUTING.md#proof-coverage).
The existing `sum()`, `flat_map` and lazy pipelines retain their behavior.

### Validate a borrowed pipeline (main)

Call `try_filter_map` on a `ParIter` to get a lazy `TryParIter`. Chain
another `try_filter_map` for each additional check. The value type may
change at each stage. All stages share the same error type.

- `Ok(Some(value))` passes the value to the next stage, including zero.
- `Ok(None)` skips later checks for this row.
- `Err(error)` rejects the row. Its later checks do not run.

`collect()` returns `Result<Vec<V>, IndexedError<E>>`. For repeated
batches, `collect_into_vec(&mut output)` returns `Result<(), IndexedError<E>>`.
On success it replaces the contents in source order. Empty input or a
batch of only skips clears the destination. On error the old contents
stay intact. The pool stages retained values until the batch succeeds.

Both terminals report the lowest failing index in the original slice.
Earlier filters and skips still count toward that index. Workers check
for earlier failures before each new source row. A later partition
may have run callbacks before the error is returned, so keep external
side effects out of validation. The [readings example](examples/validated_readings.rt)
shows an earlier range error taking precedence over a later parse error.

Use `collect_batched(width)` or `collect_into_vec_batched(width, &mut output)`
to limit work after a bad row. The pool processes consecutive batches of
`width.max(1)` source rows, counting even filtered and skipped rows. It
finishes the failing batch and skips all subsequent batches. At most
`width.max(1) - 1` rows after the first error can enter the pipeline.
A width of one avoids speculative validation.

The [inventory import](examples/inventory_import.rt) uses a batch size of
three. A bad quantity at row 4 takes precedence over a malformed record
at row 5. Row 6 is never processed. The destination retains its previous
contents, including rows that would have been replaced by earlier batches.
Temporary storage includes one batch of validation results plus the
retained values staged for the entire import. On success, an existing
destination with enough capacity keeps its allocation.

### Expand retained items (main)

In the [pick list](examples/pick_list.rt), only released orders contribute items.

```rust
let picks = pool.par_iter(&orders)
    .filter(|order| order.1)
    .flat_map(|order| order.2.split_whitespace().map(move |sku| (order.0, sku)))
    .collect();
```

After expansion, `map(f)` takes each yielded item by value and `filter(keep)`
borrows it. Both return an `Expanded` pipeline that supports more maps
and filters, followed by any of the four terminals below. The
[order line example](examples/expedite.rt) keeps the order ID and line
number so it can distinguish duplicate products.

| `FlatMap` or `Expanded` terminal | Result |
| --- | --- |
| `collect()` | A vector in outer input order and then inner iterator order, including duplicates. |
| `reduce_with(combine)` | Combine expanded items in the same order. Return `None` when no item survives. |
| `reduce(identity, combine)` | Call `identity()` once if no item survives. Otherwise return the combined value. |
| `find_first(matches)` | Borrow candidates in order. Move the first passing item into `Some` or return `None` if nothing passes. |

All four terminals run the preceding stages and call the expansion once
per surviving item. Empty groups add nothing. Each worker drains an inner
iterator before advancing to its next input. Items can borrow from the
input and must be `Send`. The iterator itself stays on the worker.

Expansion partitions the original input by length. When work
splits, the call starts threads. No intermediate vector holds retained
inputs. Collection joins the output vectors in order. Both `FlatMap` reductions
combine items as they arrive and keep one optional total per partition.
They join these totals in input order. Use an associative operator, as
in the [shipment example](examples/shipment.rt). For immediate expansion
of every input, use `pool.flat_map(&xs, f)`.

Post-expansion transforms stage the expanded items in a vector at the
terminal, run the composed maps and filters in parallel, then compact
one optional result per expanded item in order. The two `Expanded` reductions
pass the compacted vector to `Pool::reduce`. Survivors must also be `Clone + Sync`.
The transform stage partitions by expanded length. Reduction partitions by
survivor count, so adding even an identity map can change how floating-point
sums round. A single survivor yields a clone. Clones must preserve values.
The maps and filters after expansion, cloning, combining and dropping expanded
items or survivors must never panic.

Here the fallback runs only for empty output. When porting from Rayon, keep
the neutral value pure. Rayon can call its initializer more than once.

```rust
let sum = pool.par_iter(&[3usize, 2])
    .flat_map(|n| 0..*n)
    .filter(|i| *i > 0)
    .reduce(|| 0, |a, b| a + b);
assert_eq!(sum, 4);
```

For both `FlatMap` and
`Expanded`, `find_first` collects before testing candidates on the caller.
Only its predicate stops early. Expansion and any transforms run in full,
including when an early item matches.

## Ordered sets (main)

`pool.collect_btree_set(xs)` returns a new `std::collections::BTreeSet<K>`.
`pool.extend_btree_set(xs, &mut keys)` adds to an existing set. Empty input
leaves that set unchanged. Both methods take a slice of keys with
`K: Ord + Copy + Drop + Send + Sync`. Key comparisons and drops must never panic.

```rust
let mut keys = pool.collect_btree_set(&[3usize]);
pool.extend_btree_set(&[2, 3, 2], &mut keys);
assert_eq!(keys.into_iter().collect::<Vec<_>>(), vec![2, 3]);
```

Each partition inserts keys into a local set in parallel. The caller appends
those sets in input order. When keys compare equal, the existing key wins,
followed by the earliest key in the input. Only the partition sets are staged.
See [the set tests](tests/sets.rt) for duplicate and multi-worker cases.

## Custom consumers (main)

Use `pool.consume(input, &consumer)` to build one folder per partition of
a borrowed slice. For example, record just the first reading from each
partition and sum those readings. You can reuse the same consumer across
batches.

```rust
use parallel::{Consumer, Pool};

let pool = Pool::with_min_len(2, 2);
let first = Consumer {
    split: |_: usize, _: usize| None::<usize>,
    full: |state: &Option<usize>| state.is_some(),
    feed: |_: Option<usize>, item: &usize| Some(*item),
    complete: |state: Option<usize>| state.unwrap_or(0),
    merge: |left: usize, right: usize| left.saturating_add(right),
};
let readings = [1usize, 2, 3, 4, 5];
// If the extra worker starts, [1, 2, 3] and [4, 5] contribute 1 and 4.
// A one-thread pool handles all five readings in a single folder.
let expected = if pool.partitions(readings.len()) == 1 { 1 } else { 5 };
assert_eq!(pool.consume(&readings, &first), Some(expected));
assert_eq!(pool.consume(&[], &first), None);
```

For `n` items the pool plans `p = pool.partitions(n)` jobs. Empty input
returns `None` without calling any callback. Otherwise each job gets
`n / p` items, plus one for each of the first `n % p` jobs. The start of job
`i` is `i * (n / p) + min(i, n % p)`.

| Consumer field | When it runs |
| --- | --- |
| `split(start, len) -> A` | Create a fresh folder using its absolute start and exact length. |
| `full(&A) -> bool` | Check before each feed. True skips the rest of this partition, including the current item. |
| `feed(A, &T) -> A` | Consume the next item in source order. |
| `complete(A) -> U` | Finish once per partition, even if it started full. |
| `merge(U, U) -> U` | On the caller, combine the accumulated result on the left with the next partition on the right. |

For a caller-chosen split or a batch of unknown final length, start a
folder yourself and pass it through
`parallel::feed_slice(batch, state, &consumer.full, &consumer.feed)`.
Each call returns the updated state on the calling thread. Use
`consumer.complete` after the last batch. Skipped items remain in the
borrowed slice. See [the two-folder example](tests/consumer.rt) for
a right folder that finishes first.

The pool stages one `U` per partition. Three outputs give
`Some(merge(merge(a, b), c))`. This grouping is fixed for a given plan.
Changing the grain or worker budget can change the answer. Fullness is
local and cannot cancel another job. The driver takes an indexed slice.
It does not split unknown-length streams or arbitrary lazy pipelines.

All callbacks must be shareable, accept their arguments and never panic.
The folder stays local. Only the output must be sendable. The result
contract follows each callback's postcondition, including the first
positive fullness check. Section planning and the empty path terminate.
Nonempty work depends on the callbacks and scheduler returning. The
[consumer tests](tests/consumer.rt) check callback counts and order
against serial slices, including zero capacity and uneven splits.
The tests require the system to start the requested one-, two- and
four-thread pools, counting the caller. They check the actual thread
budget so a fallback cannot pass as a parallel run.

## Reductions, scans and search

Use associative operators whenever grouping can change. Integer overflow
can invalidate that assumption. Floating-point addition can round differently
when the worker count or grain changes. Partition order preserves left-to-right
operand order, including for associative operations such as concatenation.

| Pool method | Result |
| --- | --- |
| `fold(xs, init, step)` | One accumulator per nonempty partition, with `init()` called independently. |
| `reduce(xs, combine)` | Clone and combine the items. Empty slices yield `None`. |
| `map_reduce(xs, identity, map, combine)` | Map and reduce within each partition, then combine partials. Supply a fresh two-sided identity for each fold and the final reduction. |
| `try_reduce_with(xs, combine)` (main) | Clone and combine the items with `combine(T, T) -> Result<T, E>`. Empty slices yield `Ok(None)`. |
| `try_map_fold(xs, initial, map, combine)` (main) | Apply a checked left fold to mapped rows. Return `Ok(initial)` for empty input or the original index and error of the first failed step. |
| `try_map_fold_batched(xs, batch_size, initial, map, combine)` (main) | Check one batch at a time with the same error precedence as `try_map_fold`. A zero batch size means one row. |
| `try_map_reduce(xs, identity, map, combine)` (main) | Return `Ok(total)` or the first mapping error with its original input index. Empty input gives `Ok(identity())`. |
| `try_filter_map_reduce(xs, map, combine)` (main) | Reduce retained values in input order. Return `Ok(None)` if none survive, or report the first mapping error at its original index. |
| `scan_inclusive(xs, identity, combine)` | Prefix totals through each input item. |
| `scan_exclusive(xs, identity, combine)` | Prefix totals before each input item. The first output is the identity when nonempty. |
| `count(xs, matches)` | Number of matches. |
| `position_first(xs, matches)`, `position_last(xs, matches)` | Earliest or latest matching index, or `None`. |
| `any(xs, matches)`, `all(xs, matches)` | Existence or universal test. Empty inputs return false and true respectively. |

Use [`try_map_fold`](examples/ledger_balance.rt) when each step depends on
the balance so far. The pool runs `map(usize, &T) -> Result<U, E>` in
parallel for every row and stages the results in input order, using O(n)
space. Mapping is speculative, so keep side effects out of it. The caller
then reads each result and calls `combine(A, U) -> Result<A, E>` on each
success until either operation fails. An overdraft at row 1 wins over a
parse error at row 3 even if row 3 finished mapping first. The result is
`Result<A, IndexedError<E>>`. The initial value is used once and the
combination need not be associative.

[`try_map_fold_batched`](examples/check_batch.rt) limits speculative work.
Each batch maps at most `batch_size.max(1)` rows in parallel. The caller
checks the batch in order before starting the next one. A failure skips
all later batches, so at most `batch_size.max(1) - 1` extra rows are mapped.
This also bounds the number of staged results by the batch size. Map and
error indices refer to the original slice. A width of one avoids speculation.
For validation alone, return `Ok(())` from the map on valid rows and pass
`()` and `|(), ()| Ok(())` as the initial value and combine function.

Use [`try_reduce_with`](tests/try_map_reduce.rt) when combining itself can
fail, for example checked addition. It returns `Result<Option<T>, E>` and
can fail inside a partition or while merging two partitions. A single item
gives `Ok(Some(item))` without calling `combine`. The result proof requires
cloning to preserve values and the callback to specify a deterministic
merge. That merge must be associative on every partial result, including
empty results and errors. Grouping three partial results either way must
give the same answer. Under these conditions every worker count and grain
gives the left-to-right result.

If two values can produce an error, the error type must have only one
possible value for this proof. Otherwise, merging the values before a
different error could change which error wins. Checked unsigned addition
with a unit error works. Signed addition can overflow in only one grouping.
Errors carry no input index. Other partitions can still call `combine`
after a failure.

```rust
let add = |a: u8, b: u8| a.checked_add(b).ok_or(());
assert_eq!(pool.try_reduce_with(&[250u8, 10], add), Err(()));
assert_eq!(pool.try_reduce_with(&[2u8, 3], add), Ok(Some(5)));
```

In [`try_map_reduce`](examples/byte_total.rt), only `map` is fallible.
It takes `&T` and returns `Result<U, E>`. The pool returns
`Result<U, IndexedError<E>>`. Each block folds its inputs from left to
right. On main, both fallible mapping reductions check the lowest reported error
index before mapping each row. A later block may finish an active callback
but can stop before the next one. Earlier rows still run. The pool
keeps one result per block and combines partials in input order. If any
block fails, the lowest input index wins and the pool drops the remaining
values and errors. Supply a fresh two-sided identity for each fold and an
associative `combine(U, U) -> U`. Commutativity is unnecessary.

[`try_filter_map_reduce`](examples/optional_readings.rt) takes a map from
`&T` to `Result<Option<U>, E>` and returns `Result<Option<U>, IndexedError<E>>`.
Each block skips `Ok(None)` and uses its first retained value as its initial
total. Only pairs of retained values or partial totals reach the associative
`combine(U, U) -> U`. The pool keeps one result per block without collecting
the mapped values. Empty and all-skipped inputs give `Ok(None)`. A single
retained value gives `Ok(Some(value))` without calling `combine`. The error
rules match `try_map_reduce`, including when blanks precede an error.

With one worker or fewer than two grains of input, searches scan the
slice directly. First searches start on the left. Last searches start on
the right and preserve original indices. A serial search stops at its
first decisive result, including in a filtered pipeline.

When work splits across partitions, workers share a cutoff. After a match,
they can skip blocks that could only produce a worse index. For `any` and
`all`, one decisive result can stop all searches. Callbacks in progress can
still run, including pipeline stages. Avoid relying on a particular number
of parallel evaluations.

Scans take an identity value, return a vector of the input length, and
combine local prefixes with offsets from preceding blocks.

## Borrowed lines (main)

`pool.par_lines(text)` returns a `Vec<&str>` in input order. Each entry
borrows from `text` and can outlive the pool. For example,
`pool.par_lines("α\r\nβ\n")` gives `["α", "β"]`.

Like Rayon 1.12, this splits on LF and removes one trailing CR from
each line, including an unterminated final line. Thus `"a\r"` gives
`["a"]` and `"a\r\r\n"` gives `["a\r"]`. Interior CRs stay in the text.
A leading LF or two consecutive LFs
produce an empty line. Empty input yields no lines and a final LF adds
no extra entry. [The caller](tests/lines.rt) exercises short and long
UTF-8 inputs across thread budgets.

Workers scan disjoint byte ranges for LF. Each LF before the last byte
assigns the following line to that worker, even when the line crosses
several ranges. Workers read from the original string and the caller
places its first line before the ordered worker results. The contract
covers the exact line count. No line contents are copied.

The empty string returns before any work is scheduled, so its termination
is proved. For nonempty strings the result still depends on worker progress.
The [mapping helpers](mapping/src/lib.rt) prove termination separately for
operations such as splitting input into blocks and summing counts.

## Mutable slices, windows and sorting

| Pool method | Behavior |
| --- | --- |
| `for_each_mut(xs, f)` | Visit each item once with exclusive access. |
| `for_each_chunk_mut(xs, width, f)` | Visit disjoint mutable chunks with `f(chunk_number, chunk)`. |
| `par_chunks(xs, width)` (main) | Return a lazy source of `(chunk_number, chunk)` pairs. Include a short final chunk. |
| `par_chunks_exact(xs, width)` (main) | Return a lazy source of full chunks and the borrowed remainder at the end. |
| `par_rchunks(xs, width)` (main) | Return a lazy source of chunks starting at the right. Include a short chunk at the left end. |
| `par_rchunks_exact(xs, width)` (main) | Return a lazy source of full chunks starting at the right and the borrowed remainder at the start. |
| `for_each_chunk_exact_mut(xs, width, f)` (main) | Visit full mutable chunks and return the remainder at the end. |
| `for_each_rchunk_mut(xs, width, f)` (main) | Visit mutable chunks numbered from the right. Include a short chunk at the left end. |
| `for_each_rchunk_exact_mut(xs, width, f)` (main) | Visit full mutable chunks numbered from the right and return the remainder at the start. |
| `par_windows(xs, width)` (main) | Return a lazy source of `(start, window)` pairs. Advance by one item and include only complete windows. |
| `map_chunks(xs, width, f)` | Return one result per disjoint chunk. The last chunk may be shorter. |
| `map_windows(xs, width, f)` | Visit overlapping full windows with `f(start, window)`. A width larger than the slice gives no results. |
| `par_chunk_by(xs, same)` (main) | Return a vector of borrowed runs in input order. |
| `par_chunk_by_mut(xs, same)` (main) | Return a vector of disjoint mutable runs after checking all adjacent pairs. |
| `sort(xs)` | Stable in-place sort by `Ord`. |
| `sort_by_key(xs, key)` | Stable in-place sort by a derived key. Keys can be evaluated multiple times. |
| `sort_by_cached_key(xs, key)` (main) | Stable in-place sort with at most one key evaluation per input item. |
| `sort_by(xs, compare)` | Stable in-place sort with a comparator returning `Ordering`. |

With `pool.par_chunk_by(&[2, 2, 3, 2], |a, b| a == b)`, the run lengths
are 2, 1 and 1. Each pair is tested once, left item first. The pool may
test pairs in any order, including pairs that straddle worker blocks.
A false result starts a run at the right item. Empty input gives no runs.
Both methods store one flag per pair and split the slice in a single
ordered pass. No item is cloned. To process mutable runs in parallel,
call `pool.for_each_mut(&mut runs, |run| ...)` on the returned vector.
The contracts cover ordered reconstruction and mutable writeback.
[The caller](tests/adjacent.rt) checks boundary decisions and visit counts.

The lazy constructors return `Err(ZeroWidth)` for width zero, even on
empty input. An empty input produces no pairs. A width larger than a
nonempty input gives one short chunk from `par_chunks` or `par_rchunks`,
no windows, and no exact chunks. The eager `map_chunks`, `map_windows`,
`for_each_chunk_mut`, `for_each_chunk_exact_mut`, `for_each_rchunk_mut` and
`for_each_rchunk_exact_mut` assert that width is positive.

The exact constructors return `Ok((pipeline, remainder))`. The others
return `Ok(pipeline)`. Reverse constructors number chunks from the right
and keep the item order inside each chunk. With `[1, 2, 3, 4, 5]` and
width two:

| Method | Chunks in order | Remainder |
| --- | --- | --- |
| `par_chunks_exact` | `[1, 2]`, `[3, 4]` | `[5]` |
| `par_rchunks` | `[4, 5]`, `[2, 3]`, `[1]` | None returned |
| `par_rchunks_exact` | `[4, 5]`, `[2, 3]` | `[1]` |

`for_each_chunk_exact_mut` borrows the input until the returned remainder
is no longer used. The remainder is returned after all chunk visits finish.
`for_each_rchunk_exact_mut` does the same with the remainder at the start.
`for_each_rchunk_mut` passes that remainder to `f` as the last chunk number,
after all full chunks finish. It makes no call for an empty remainder.
Both number chunks as in the table above, but chunks may be visited in any
order among the full ones.
[The caller](tests/exact_chunks.rt) compares these methods with serial loops.

All lazy pipelines borrow immutable slices. With five items and width three,
`par_chunks` starts chunks 0 and 1 at positions 0 and 3. Windows start at
0, 1 and 2.
`filter` borrows the pair. `map` and `filter_map` take it by value.
Both [collection methods](#collect-a-parrange) preserve order and use
one temporary slot per chunk or window. See [rolling load](examples/rolling_load.rt).

The [helper functions](inplace/src/lib.rt) for `map_chunks` and
`map_windows` have termination proofs for specific steps. For `map_chunks`,
the proof covers splitting the input. When `map_windows` divides the work,
the proofs cover planning ranges, counting results and joining them in
order.

[Mutable slice preparation](inplace/src/lib.rt) terminates when splitting
a slice into jobs and constructing each job. The serial runners terminate
when the slice is empty or the job has already given up its part.

The [search helpers](searching/src/lib.rt) prove that `any_hit` finishes
scanning borrowed reports, including those with no hits. For `try_block`
and `try_until` the proof covers an empty range. For `position_each` and
`any_each` it covers an empty slice. For `settle` it requires both zero
reports and zero positions.

Public functions that take ownership of a callback must also drop it.
The current contracts cannot guarantee that step finishes, even on an
empty slice or mismatched lengths. For nonempty work, callback execution,
worker progress and lock acquisition have separate termination requirements.
The window visitation loop remains outside the checked guarantees.

Sorting moves the original items and can
allocate temporary storage. Use a consistent total order. Equal keys keep
their original relative order. [Batch example](examples/batches.rt) ·
[Sort tests](tests/sort.rt)

Use `pool.sort_by_cached_key(&mut rows, key)` for an expensive projection.
Empty and singleton slices skip the callback. Longer slices evaluate it
once per row. Workers read shared references to the rows, so rows must be `Sync` and
the callback must be `Sync` and panic-free. Evaluation order can vary.
The pool stores a sendable key and the original index for each row,
sorts those pairs by key, then rearranges the rows on the caller.
Rows need no `Clone` implementation. The cache costs linear space.

The contracts cover the ordered key and index pairs before sorting and
preservation of the input items. The rearrangement loops count down the
remaining rows and the distance to the current destination. The pool
operations still use partial correctness. [Cached sort tests](tests/cached_sort.rt)
check final order, stability and per-item call counts.
