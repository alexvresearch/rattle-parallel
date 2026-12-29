# Mapping batches with uneven work

[Raw samples](balance.csv) · [Rattle caller](balance.rt) · [Driver](balance.py)

When you control batch order, spread expensive records across blocks.
On this translated Linux host, four workers took a median **7.856 ms**
to compute and sum evenly spaced heavy records and **19.904 ms** when
they were clustered. With clustered work, the one-, two- and four-worker
ranges overlapped for all three operations. If order matters, account for
the cost of restoring it before choosing to rearrange a batch.

For light records and an available destination, consider `map_into`.
At four workers its median was 0.060 ms against 0.190 ms for `map`.
This comparison excludes preparing the destination. The uniform heavy
case had overlapping ranges, so reuse alone is no clear timing win there.

## Same IDs, different order

Each batch contains IDs 1 through 262,144 once. The light control computes
`3 * id + 7`. The other two batches add 1,024 iterations of the
[collection benchmark](query.rt) recurrence
`x = x * 48271 % 2147483647` for each ID divisible by 32. That gives
8,192 expensive records and 8,388,608 updates per operation. Uniform
input is in ID order. Clustered input puts all expensive records first,
preserving order within both groups.

Median (minimum–maximum) milliseconds for five measured calls per cell.
Map returns a new vector. Map into overwrites an initialized 2 MiB
destination. Compute and sum uses `map_reduce` with integer addition.

| Layout | Workers | Map | Map into | Compute and sum |
| --- | ---: | ---: | ---: | ---: |
| Light | 1 | 0.204 (0.200–0.209) | 0.102 (0.099–0.106) | 0.216 (0.212–0.309) |
| Light | 2 | 0.205 (0.184–0.221) | 0.065 (0.062–0.071) | 0.073 (0.072–0.085) |
| Light | 4 | 0.190 (0.176–0.219) | 0.060 (0.049–0.067) | 0.075 (0.046–0.085) |
| Uniform | 1 | 20.212 (20.180–23.096) | 20.034 (19.986–22.365) | 20.203 (20.165–23.190) |
| Uniform | 2 | 10.419 (10.387–11.838) | 10.442 (10.279–11.804) | 10.318 (10.279–11.615) |
| Uniform | 4 | 6.341 (6.040–7.973) | 7.885 (5.784–8.059) | 7.856 (7.844–8.056) |
| Clustered | 1 | 20.014 (20.008–22.610) | 19.985 (19.932–22.369) | 20.052 (20.038–22.476) |
| Clustered | 2 | 19.988 (19.979–21.127) | 19.889 (19.861–21.796) | 19.838 (19.832–21.238) |
| Clustered | 4 | 20.071 (19.995–20.370) | 19.869 (19.862–21.070) | 19.904 (19.861–21.829) |

## What the controls tell us

The [map into](../src/chunks.rt) and [reduction](../src/reduce.rt) paths
divide the input into contiguous blocks. Two workers get 16 blocks of
16,384 rows, four get 32 of 8,192. With uniform work, the busiest block
has 512 or 256 expensive records respectively. With clustered work,
**one block contains all 8,192** in both cases. That block alone performs
every expensive update. One worker processes one block in all layouts.
The caller checks block width and the maximum heavy count against
the driver. [Allocating map](../mapping/src/lib.rt) passes individual
items to the compiler pool on its parallel path. The block counts cannot
be used to infer the schedule of that operation.

Control times in microseconds, median (minimum–maximum) across all 15
processes at each worker count.

| Workers | Dispatch proxy | Allocation and fill |
| ---: | ---: | ---: |
| 1 | 0.500 (0.208–1.167) | 29.917 (28.459–55.500) |
| 2 | 4.916 (4.292–8.666) | 31.750 (28.958–45.334) |
| 4 | 10.166 (7.584–15.250) | 36.541 (29.875–42.750) |

The initialization control times allocating and filling the destination
with `u64::MAX`, then checks the sentinel outside the timer. The dispatch
control times `map_partitions` returning each block's start, length and
first ID. This includes building the jobs, scheduling, joining and
allocating a small result vector. Neither control is a component that can
be subtracted directly from a map time. Their code paths and memory access
patterns differ. The light batch shows how much time the full traversal
takes with the expensive loop disabled.

## Reproduce

Use the same command on a native x86-64 Linux host with Docker and CPUs
0 through 3 available. Cache the pinned Python image from
[profile.sh](profile.sh) before starting. Keep competing builds off the
machine. Record the host CPU and whether translation is active alongside
the output.

```sh
sh benches/balance.sh > balance.csv
```

These samples used [this library revision](https://github.com/alexvresearch/rattle-parallel/tree/39f5f54e10ac0f5dce7ff1f13ff76cdfd4d25ca8),
`./run build-balance` with `-O3 --unproved` and the
[pinned compiler](../toolchain.sh). The caller supplies runtime checks.
The translated Linux amd64 process ran on an Apple M4 Pro with affinity
to four virtual CPUs. Worker counts include the caller. One-minute guest
load was 2.29 before sampling and 2.19 afterward. Native x86-64 performance
remains unmeasured. This compares worker budgets within Rattle only.

Each sample starts a fresh process and warms up all five operations
once on the same pool. Rounds alternate forward and reverse case order.
The first timed collection operation rotates through map, map into and
reduce (CSV `first` values 0, 1, 2). Times exclude startup, input
generation, validation, printing and dropping the result.

For both warmup and measurement, the caller checks every mapped value
in input order using a multiplier calculated independently with modular
exponentiation. The driver checks the total from the arithmetic series
plus an adjustment for each multiple of 32. It must equal 103,081,443,328
for light inputs and 8,895,972,835,664 for either heavy layout.
