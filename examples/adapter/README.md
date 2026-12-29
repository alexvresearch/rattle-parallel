# Dispatch balanced partitions on a Threads pool

Use this optional Bazel module when an application already owns a
[Threads](https://github.com/alexvresearch/rattle-threads) pool and needs
Parallel's balanced slice boundaries. The [adapter](shared/src/lib.rt)
depends on Parallel's worker-free `layout` crate. It borrows the caller's
Threads pool for all scheduling. The normal Parallel library and its
compiler pool are unchanged.

## Check a shipment batch

The [comparison program](compare/src/main.rt) checks each partition for
empty and overweight shipments. It keeps both the absolute offset and
the partition length, even on failure. Its Threads path uses one pool
for the outer dispatch and both nested checks.

```rust
let actual = shared::map_partitions(&pool, rows, grain, |base, block| {
    let result = shared::try_join(&pool, || pieces(block, &calls), || weight(block, &calls));
    (base, block.len(), result)
});
```

- `shared::Pool` is the Threads pool. Use its `join` to keep both answers.
  `shared::try_join` waits for both and selects the left error if both fail.
  With one worker the jobs can run serially. Neither may wait for the other.
- `shared::partitions(&pool, len, grain)` uses the caller-inclusive
  budget. Empty input produces no jobs. A grain of zero means one.
  Nonempty input gets one job with one worker or fewer than two whole
  grains. Otherwise the smaller of eight times the budget and the number
  of whole grains determines the count. Worker creation can fall short
  without changing the logical plan.
- `shared::map_partitions` gives earlier blocks one extra item when
  necessary. It returns a vector of results in partition order. An error
  inside one result leaves the other results in place. For `[12, 0]` in
  one partition, both checks fail and the left check reports `empty`.
  Two one-item partitions give `heavy` followed by `empty`.
- A block may be borrowed from the input. It is never copied by the
  adapter. The callback must be `Sync` and results must be `Send`.
  Join closures and their outputs must be `Send`. Keep callbacks and
  destructors nonpanicking. Collection is eager and requires one output
  slot per partition in addition to the scheduler's temporary storage.

## Keep arrival order when priorities tie

The [ticket queue](tickets/src/lib.rt) uses one `shared::Pool`. Each row
holds either a released `(priority, ticket_id)` or `None` for a cancellation.
Filter first, then sort on the calling thread.

```rust
let mut queue = tickets::released(&pool, &rows);
tickets::prioritize(&mut queue);
```

For `[(3, 90), canceled, (1, 7), (3, 6), (1, 4), (3, 2)]`, the filtered
IDs are `90, 7, 6, 4, 2`. After sorting they are `7, 4, 90, 6, 2`.
Both priority groups keep their original order. The comparator projects
each ticket to its priority and uses that key's total order. Transitivity
follows from the key comparison. The ID never breaks ties.

This path is eager. Threads' `filter_map` first stages an optional decision
for every row and then allocates the retained vector. The caller sorts
that vector in place with the standard stable sort, which may use extra
scratch space. No second worker pool is created. The original lazy
`parallel::Pool::par_iter` chains still run on the compiler pool. When
porting a lazy filter and map, combine both decisions in the callback
before collection. Later consumers see a materialized vector.

## Build the independent consumer

Start in a fresh directory with a [bootstrapped Rattle checkout](../../docs/install.md#use-a-compiler-that-you-built)
at `3237c1496bb7566637d2bacf51c67d8c984d4e56` named `upstream`. Copy
this module before switching Parallel revisions. The
[module overrides](MODULE.bazel) select the two sibling checkouts.

```sh
git clone https://github.com/alexvresearch/rattle-parallel.git
cp -R rattle-parallel/examples/adapter adapter
git -C rattle-parallel checkout --detach 406a07227fc41f4b0ca7a2c0764a307e69a4e7b4
git clone https://github.com/alexvresearch/rattle-threads.git
git -C rattle-threads checkout --detach 74812e3549d886509a8fb07e2a9daba3d5a713d2
cd adapter
bazel build --override_module=rattle="$PWD/../upstream/rattle" \
    //shared:shared //compare:compare
timeout 120s ./bazel-bin/compare/compare
```

Expected output is `shared worker joins and balanced partitions match serial and Parallel`.

Build `//shared:shared` explicitly for the AnTT checks. Its contracts
cover the grain rule, each callback's exact slice and absolute offset,
the ordered vector and the left error rule. The two worker calls use
partial correctness, so these contracts describe outcomes when the calls
return. They do not establish termination, simultaneous execution or
the number of threads that start.

Only the runtime comparison links the full Parallel library. It finishes
each compiler-pool baseline before running the Threads path at the
baseline's reported budget. It checks complete results against a serial
scan, borrowed slices and the combined callback count. It exercises
requested budgets 0, 1, 2 and 4, seven grains, empty and uneven inputs,
competing errors and lengths up to `usize::MAX` for planning only.
The binary uses `proved = False`. Its checks do not measure speed or
prove worker confinement. Sorting and lazy pipelines still use their
original backends.

From the same directory, check the ticket library and run its
[serial comparison](dispatch_test/src/main.rt).

```sh
bazel build --override_module=rattle="$PWD/../upstream/rattle" \
    //shared:shared //tickets:tickets //dispatch_test:dispatch_test
timeout 120s ./bazel-bin/dispatch_test/dispatch_test
```

Expected output is `shared ticket filtering and stable priorities match serial order`.
The `tickets` library has separate result contracts for the exact retained
sequence and a stable permutation of that sequence. These guarantees
assume the calls return. The runtime program checks both stages against
a serial insertion scan. It covers empty input, all cancellations,
duplicate and extreme keys, and two nested collections with one shared
worker budget. The executable uses `proved = False` and makes no timing
or helper-count claims.
