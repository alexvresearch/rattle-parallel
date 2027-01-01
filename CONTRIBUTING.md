# Contributing to Rattle Parallel

## Run the checks

Use Docker with Linux x86-64 and AVX2. Run commands from the checkout root.
The [runner](run) pins the Rattle image. It streams the source into each
container, so the Docker daemon does not need a host directory mount.

To check with your own build of the compiler instead of the pinned image,
set [`RATTLE_SOURCE`](docs/install.md#use-a-compiler-that-you-built).

| Command | What it checks |
| --- | --- |
| `./run tests/sort.rt` | One program, including assertions about stable ties and uneven splits |
| `./run test` | All runtime suites, including layout and gather |
| `./run test-optimized` | Run the same tests with `-O3` and check their assertions. |
| `./run prove` | AnTT contracts for the whole library |
| `./run check` | Runtime suites, all examples, then the proofs |
| `./run benchmark --smoke` | Cross-language result checks on 8,193 elements |

The compiler prints a notice for unproved builds. The runtime suites and
examples use this mode. Check the exit status of the proof command for the
library itself.

The [dispatch application](examples/dispatch/README.md) is a separate
Bazel module. Run `./run examples/dispatch/load/src/main.rt` and
`./run examples/dispatch/queue/src/main.rt` for the serial comparisons.
Follow its Bazel instructions to check the caller proofs. The library's
`./run prove` command does not include these downstream targets.

## Change an operation

1. Add an assertion to the relevant [test program](tests), or add a new
   `tests/*.rt` file with a `main` function. Compare complete results with a
   sequential reference. Cover empty inputs, one worker and uneven splits.
2. For an ordered result, use repeated values with distinct original indices.
   For callbacks with side effects, check the number of invocations without
   assuming which thread ran first.
3. Update the [API reference](API.md) and run `./run check`. For changes to
   partitioning or collection, read the proof contracts below.
4. For performance changes, run the [benchmark protocol](benches/protocol.md)
   on the old and new revisions. Keep the host, CPU budget and inputs fixed.
   Include sample ranges, worker counts and slower cases with the results.

## Proof coverage

The library is plain Rattle and every target is proved, including the
public [library target](BUILD.bazel). The proofs rule out bad indices and
arithmetic overflow in the library's own code. Its contracts also describe
the results.

| Part | What its contracts say |
| --- | --- |
| [Layout](layout/src/lib.rt) | Endpoints and sizes of balanced partitions and fixed-width chunks, search block endpoints and reverse indices |
| [Gather](gather/src/lib.rt) | Worker vectors joined in order, into a new or an existing vector |
| [Mapping](mapping/src/lib.rt) | Maps, filters, partitions, counts, folds, reductions, scans, range visits and the first failure of `try_map`, `try_map_reduce`, `try_filter_map` and `try_filter_map_into` |
| [In place](inplace/src/lib.rt) | Chunks, windows, mutable access and writes into existing slices |
| [Owning](owning/src/lib.rt) | `map_owned` and `join` |
| [Pipelines](streams/src/lib.rt) | `for_each`, `flat_map`, `sum`, `flat_map_pooled` and `sum_with` |
| [Searching](searching/src/lib.rt) | First and last matches, `any` and `all` |
| [Sorting](sorting/src/lib.rt) | The result is a permutation in sorted order, and equal items keep their order |

Some contracts depend on the callback. Reductions and scans need an
associative operator. Searches and filters need a predicate that gives the
same answer for the same item. Sorts need a total order. Results that clone
items need clones equal to the originals.

The [public functions](src) restate these results. On an iterator, `map`,
`filter`, `filter_map` and `flat_map` link the combined step to the callbacks
passed in, so a whole pipeline can be followed from `par_iter` to its result.
`FlatMap::collect` joins the inner sequences in input order. A skipped input
contributes an empty sequence. With an associative operator,
`FlatMap::reduce_with` and `FlatMap::reduce` give the serial reduction of that
same sequence. The first returns `None` for empty output and the second uses
the supplied fallback. With maps or filters after expansion, the two
`Expanded` reductions apply that guarantee to the surviving values.
The proof requires value-preserving clones and an associative combiner
that implements the specified operation.

`min` and `max` need no condition on the order, since `Ord` already promises
a total one. `sum` is exact when the type's own sum adds with an associative operator
from its identity, as it does for integers. For other types, such as floats,
the contract gives the sum of each partition and the order they are added in.
`for_each` and `for_each_range` state that every item had its call.
The [proved callers](examples/total/src/lib.rt) use these contracts to
compute an exact sum and to find the largest decoded size or report the
first decoding error.

The termination proofs cover partition and block sizing on an existing
pool, construction of indexed, zipped, chunk, window and range iterators,
and splitting borrowed groups. The group loops count the remaining groups.
Within each group, the remaining slice shrinks by at least one item per step.
These guarantees exclude worker startup. Both pool constructors call
`pool::Pool::new` directly or indirectly, and its contract allows divergence.

The shared-worker paths prove their results on return. They inherit the
scheduler and iterator termination limits. `sum_with` specifies the
ordered fold over contiguous input partitions for callbacks with the
stated values. The implementation chooses balanced cuts. The theorem
does not fix those cut points. The [consumer proof](examples/total/proofs/Lib.antt)
shows that `peak_size` returns the serial maximum for any valid cuts and
`extent_offsets` emits both ends of each pair in order. The [runtime tests](tests/pooled.rt)
check specific cuts, callback counts, cancellation and signed zero.
Worker progress and side-effect order remain outside these guarantees.

For `try_map_reduce`, the proof records the mapped values in input order.
With an associative operator and two-sided identity, the result equals a
serial fold over those values. The first failing input and its error are
determined independently of those algebraic laws.

For `try_filter_map_reduce`, the proof lifts the associative operation to
optional values. Skips act as a two-sided identity. The [proved maximum](examples/total/src/lib.rt)
distinguishes an absent size from a zero-byte file and preserves the first
decoding error with its original index.

For `try_filter_map_into`, success gives the exact retained sequence and
bounds its length by the input length. Failure leaves the vector unchanged
and reports the earliest failing input with an index inside the slice.

The unbatched fallible collectors treat the shared index as a hint.
A worker reports its first failure or hands back the retained prefix
and the slice it has yet to visit. The caller processes reports in order,
finishing each unvisited suffix until it encounters a failure. This proves
the same ordered result for any cutoff reads. The [callback tests](tests/try_iter_cutoff.rt)
measure extra visits and exercise overlapping failures.

A new pool has at least one thread and at most the budget. The system can
refuse to start some of them, so no contract promises the full budget.
`partitions` gives the exact number of pieces for the pool's settings.
`block_size` rounds up so those pieces suffice to cover the input.
For a positive width, `block_bounds` uses the same capped boundary for
one chunk's end and the next chunk's start. The first boundary is zero.
All boundaries at or beyond the input length equal that length.

No contract says how often a callback runs, how much capacity a vector keeps
or how fast anything is. Runtime tests cover the first two.

The proofs rely on the toolchain, its standard library and the compiler's
worker pool. The tests, examples and benchmarks are plain Rattle too, but
they are built without proofs.
