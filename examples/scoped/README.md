# Check shipments on shared workers

This optional [example](main.rt) on main uses the partition planner from
Parallel and one [Threads](https://github.com/alexvresearch/rattle-threads)
pool. From the root of a Parallel main checkout, use the
[usual toolchain](../../docs/install.md) and a sibling checkout of Threads.
If you already have Threads there, use a fresh directory for this copy.

```sh
git clone https://github.com/alexvresearch/rattle-threads.git ../rattle-threads &&
  git -C ../rattle-threads checkout --detach a1af295b3e656701971fffae08d3ccd8965dd237 &&
  THREADS_SOURCE="$PWD/../rattle-threads" ./run examples/scoped/main.rt
```

Expected output is `shipment checks passed`. The command reads the Threads
source tree directly. The normal build has no Threads dependency.

## Choose the work before submitting it

Pass the caller-inclusive budget from `pool.threads()` to
`layout::partition_count(len, threads, grain)`. Empty input has no jobs.
A zero budget or grain counts as one. For nonempty input, one worker or
fewer than two whole grains means one job. Otherwise the count is
the smaller of the number of whole grains and eight times the budget.
Use `layout::bounds` to get consecutive slices, with any extra items at
the front. Nine packages at grain two with two workers give four batches
of lengths 3, 2, 2 and 2.

Each job borrows its slice and two counters. The parent submits jobs in
slice order to `try_join_all`. Each job uses `try_join` on the same pool
to check for weights of zero and weights above ten. Both checks finish, even if
one fails. If both fail, the zero-weight error wins. The parent waits
for every job and reports the first failing **zero-based batch index** in submission
order. A failure leaves the counters updated. Success gives the starting
offset and weight of each batch in that same order. Jobs must be independent
because they can all run serially.

The grain and worker budget can change both the batch index and the
reported error. With weights `[12, 0]` in one batch, the left check
reports the empty shipment. With two one-item batches, the heavy
shipment in batch 0 wins even if batch 1 finishes first. Keep the
partition plan fixed if callers need to compare errors across runs.

## What this checks

The [layout](../../layout/src/lib.rt) proof covers the count and boundaries
used by Parallel.
Threads supplies the ordered batch and binary error contracts. The example
runs with `--unproved` and checks its results and borrowed counters after
return. It does not prove the composition, termination or borrow confinement
for arbitrary jobs.

This is a handoff for a fixed batch. It allocates the job list and counters
up front and collects results eagerly. Only Threads dispatches the jobs.
Parallel still uses its own backend for sorting and lazy iterators. The
example provides no API for submitting new children into a running scope.
