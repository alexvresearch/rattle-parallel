# Move a dispatch queue, shipping manifest and account ledger to Rattle

Two callers share a local Bazel module. [Triage](triage/src/lib.rt) groups
tickets by priority and keeps arrival order within a priority. [Intake](intake/src/lib.rt)
replaces the queue with the present ticket IDs from a decoded batch. A bad
row leaves the previous queue intact. The same intake library checks a
shipping manifest against a truck's remaining capacity and posts signed
amounts to an account.

From the main checkout, run both applications in the pinned image.

```sh
./run examples/dispatch/load/src/main.rt
./run examples/dispatch/queue/src/main.rt
```

## Refresh a short queue on either revision

For a Rayon `par_iter().map(decode).collect()` that returns a fallible
vector of optional tickets, keep the old queue until decoding succeeds.
[`refresh`](queue/src/main.rt) uses `try_map` to stage one optional ticket
per input. On success it moves the present tickets into a new vector,
sorts by priority and replaces the queue. Two tickets with priority 2
arrive as IDs 8 then 3. They stay in that order. On failure even skipped
rows count toward the error index. The example checks every possible
first failure in a 17-row batch and keeps the last good queue.

Reuse one `Pool::with_min_len(threads, 1)` across batches. Grain one lets a
short batch split when workers are available. It does not guarantee a
speedup. The default grain of 1,024 would keep these small maps serial.
During compaction, allow room for the old queue, the decoded vector
and the next queue. Parallel mapping can also hold per-block vectors.
On main, if you only need the retained IDs in arrival order,
[`replace`](intake/src/lib.rt) combines filtering and transactional
replacement in one call.

## Migrate a serial shipping check

The [serial loop](load/src/main.rt) takes decoded weights in arrival order.
`Ok(None)` skips a canceled shipment. `Ok(Some(0))` is a real shipment
that takes no space. A decoding error reports `Some(code)`, even for
code zero. A shipment that does not fit reports `None`. Both failures
include the original zero-based row.

Keep the decoder and replace the loop with this call on main.

```rust
let remaining = intake::remaining(&pool, &entries, capacity, batch_size);
```

[`remaining`](intake/src/lib.rt) uses `pool.try_map_fold_batched` to
normalize one batch in parallel and deduct each weight on the caller
in order. With capacity 10, loads of 5, a cancellation, 6 and a malformed
weight, row 2 exceeds capacity before the error at row 3. Summing all
valid loads first would lose that distinction.

The mapping callback must be `Sync`. Its result and errors must be `Send`.
Keep callbacks and destructors nonpanicking and defer side effects until
the operation succeeds. In addition to the decoded input, the fold stages
up to `batch_size.max(1)` results plus worker bookkeeping. Later rows in
the failing batch may already have run. Width one avoids speculative work.
Queue replacement separately stages retained ticket IDs before committing.

## Post signed amounts in order on main

The [account example](load/src/main.rt) starts at 40 and posts 20, −70,
90 and a malformed amount. The debit on row 1 would leave −10. The
later credit and decoder error must not change that outcome. A parallel
sum followed by a single balance check would miss the overdraft.

Keep the decoder and pass one `Result<i64, usize>` per original row.
Use integer minor units, such as cents, for the opening balance and
every posting. [`intake::balance`](intake/src/lib.rt) applies checked
addition before testing for an overdraft. It returns the closing balance
or the first failing row's zero-based index and one of these reasons.

| Reason | Meaning |
| --- | --- |
| `Some(Err(code))` | The decoder rejected this row. Code zero is valid. |
| `Some(Ok(debt))` | The sum fits in `i64` and is negative. `debt` is that signed balance. |
| `None` | The sum exceeds either signed 64-bit limit. |

The opening value is supplied by the caller. Only postings are checked,
so an empty batch returns the opening value unchanged. The input stays
borrowed. The same staging bounds and callback restrictions as the
shipping check apply. Update the stored balance only after success.

## Choose a replacement for a Rayon operation

| Rayon 1.12 idiom | Parallel v0.3.1 | Parallel on main |
| --- | --- | --- |
| [`par_sort_by_key`](https://docs.rs/rayon/1.12.0/rayon/slice/trait.ParallelSliceMut.html#method.par_sort_by_key) | `pool.sort_by_key(&mut tickets, key)` keeps ties stable | Same |
| `par_iter().filter_map(f).collect()` | `pool.filter_map(&rows, f)` keeps retained items in input order | Same |
| Fallible mapping with a reusable destination | Use `try_map` to stage optional IDs, then flatten and replace only on success | `try_filter_map_into` handles both steps |
| [`try_reduce`](https://docs.rs/rayon/1.12.0/rayon/iter/trait.ParallelIterator.html#method.try_reduce) with fallible mapping | Stage with `try_map` before reducing | `try_map_reduce` accepts a fallible map and an infallible associative combine |
| Checked serial `try_fold` after parallel mapping | Stage decoded rows and fold on the caller | `try_map_fold_batched` checks each update and skips later batches |

Rayon can return any of several competing errors in `try_reduce` or
[collection into a `Result`](https://docs.rs/rayon/1.12.0/rayon/iter/trait.FromParallelIterator.html).
Parallel's fallible maps report the lowest failing source index. Skips
still count. In the [load check](load/src/main.rt), a skip and a ticket
precede two errors. The error at index 2 wins even if the later job finishes
first. Other jobs may still run. Keep irreversible side effects outside
the callback.

## Build as a separate application

Start in a directory containing a full [upstream checkout](../../docs/install.md#import-the-bazel-library)
at `3237c1496bb7566637d2bacf51c67d8c984d4e56` named `upstream`.
Use a fresh clone and copy the application out of the checkout so switching
revisions leaves the application in place. The [module override](MODULE.bazel) selects the
local checkout. Both revisions declare module version `0.3.1`.

```sh
git clone https://github.com/alexvresearch/rattle-parallel.git
cp -R rattle-parallel/examples/dispatch dispatch
git -C rattle-parallel checkout 406a07227fc41f4b0ca7a2c0764a307e69a4e7b4
cd dispatch
export RATTLE="$PWD/../upstream/rattle"
bazel build --override_module=rattle="$RATTLE" \
    //triage:triage //queue:queue //intake:intake //load:load
./bazel-bin/queue/queue
./bazel-bin/load/load
```

The first program checks the short queue batches, then compares 513
tickets against a serial scan for each priority. It prints
`513 tickets in priority and arrival order`.

The second program compares 1,458 signed account results with a serial
loop and checks that the input rows stay unchanged. It requests one,
two and three threads, grains of 1, 4 and 1,024, and six batch sizes.
For shipping, it checks remaining capacity and the first failure
against `checked_sub` in 2,340 cases. It prints
`queue replacement and original error indices match serial loading`.
It checks the full queue and error after every batch, including an empty
batch, skipped tickets, ticket zero, competing errors and a late failure.

Build `//triage:triage` and `//intake:intake` explicitly to check the
AnTT contracts on main. Triage proves a stable permutation by priority.
Intake proves ordered replacement or the original error index and
unchanged destination. Its
[proofs](intake/proofs/Lib.antt) check both success and failure against
the [serial queue, manifest and account rules](intake/specs/Lib.antt).
For the account, the result contract assumes the pool call returns.
The proof starts with decoded rows and excludes text parsing. The binaries use
`proved = False` for runtime assertions with one, two and three requested
threads. The `refresh` staging loop has runtime checks only. Its call to
`triage::order` uses the proved sort. Building the binaries alone runs
no proof checks.

## Try the stable sort with v0.3.1

The same triage proof and queue program passed on v0.3.1 and the main
revision above. Both revisions produced the same order for 513 tickets
and preserved the previous queue in every failing short batch.

The release lacks `try_filter_map_into` and `try_map_fold_batched`, so build
just the priority queue and triage library from the same application
directory.

```sh
git -C ../rattle-parallel checkout 278191467d9c008f739502002d8f487b140d3ad3
bazel build --override_module=rattle="$RATTLE" //triage:triage //queue:queue
./bazel-bin/queue/queue
```
