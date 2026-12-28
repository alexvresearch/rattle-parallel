# Move a Rayon dispatch queue to Rattle

Two callers share a local Bazel module. [Triage](triage/src/lib.rt) groups
tickets by priority and keeps arrival order within a priority. [Intake](intake/src/lib.rt)
replaces the queue with the present ticket IDs from a decoded batch. A bad
row leaves the previous queue intact.

| Rayon 1.12 idiom | Parallel v0.3.1 | Parallel on main |
| --- | --- | --- |
| [`par_sort_by_key`](https://docs.rs/rayon/1.12.0/rayon/slice/trait.ParallelSliceMut.html#method.par_sort_by_key) | `pool.sort_by_key(&mut tickets, key)` keeps ties stable | Same |
| `par_iter().filter_map(f).collect()` | `pool.filter_map(&rows, f)` keeps retained items in input order | Same |
| Fallible mapping with a reusable destination | Use `try_map` to stage optional IDs, then flatten and replace only on success | `try_filter_map_into` handles both steps |
| [`try_reduce`](https://docs.rs/rayon/1.12.0/rayon/iter/trait.ParallelIterator.html#method.try_reduce) with fallible mapping | Stage with `try_map` before reducing | `try_map_reduce` accepts a fallible map and an infallible associative combine |

Rayon can return any of several competing errors in `try_reduce`.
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
git -C rattle-parallel checkout 2a916b985c30d66abcdc59028a90319d7086e34d
cd dispatch
export RATTLE="$PWD/../upstream/rattle"
bazel build --override_module=rattle="$RATTLE" \
    //triage:triage //intake:intake //queue:queue //load:load
./bazel-bin/queue/queue
./bazel-bin/load/load
```

The first program compares 513 tickets against a serial scan for each
priority. It prints `513 tickets in priority and arrival order`.
The second program prints `queue replacement and original error indices match serial loading`.
It checks the full queue and error after every batch, including an empty
batch, skipped tickets, ticket zero, competing errors and a late failure.

Build the library targets explicitly to check the AnTT contracts. Triage
proves a stable permutation by priority. Intake proves ordered replacement
or the original error index and unchanged destination. The binaries use
`proved = False` for runtime assertions with one, two and three requested
threads. Building the binaries alone runs no proof checks.

## Try the stable sort with v0.3.1

The priority queue also ran against v0.3.1 and reproduced the same order
for all 513 tickets. The caller proofs were checked against the main
revision above. On v0.3.1 the separate proof build remains unverified.
The release lacks `try_filter_map_into`, so build just the priority queue
from the same application directory.

```sh
git -C ../rattle-parallel checkout 278191467d9c008f739502002d8f487b140d3ad3
bazel build --override_module=rattle="$RATTLE" //triage:triage //queue:queue
./bazel-bin/queue/queue
```
