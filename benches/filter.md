# Memory during checked vector replacement

[Raw samples](filter.csv) · [Rattle caller](filter.rt) · [Linux driver](filter.py)

At full retention with four workers, `Pool::try_filter_map_into` needed
an estimated 51.53 MiB of simultaneous output and staging capacity with
either destination. Median process peak RSS was 310.2 MiB cold and
319.1 MiB reused. Even with **no** matches, retaining a previous full
batch cost 19.5 MiB of peak RSS here. Size a reusable destination for the
batches whose contents you need to preserve on error.

## What stays live

A batch has 2,560,000 consecutive zero-based IDs. Each ID occupies eight
bytes on Linux x86-64. Keep the first 0, 1, 50 or 100 IDs in every hundred
and return each retained ID plus one. A cold destination starts empty
with zero capacity. A reused destination holds a full previous batch of
distinct IDs, even when the incoming batch retains nothing.

[Checked replacement](../mapping/src/lib.rt) must keep the previous batch
available until every block succeeds. With one worker a nonempty temporary
vector becomes the cold destination directly. If the result fits, including
the empty case, the caller clears the old vector and appends the result.

Four workers produce 32 ordered blocks. The destination reserves space
for the total while all 32 block vectors are still live. Those vectors
are the staging area. Gathering their handles adds no second flat array
of retained IDs.

Each RSS entry shows the median (minimum–maximum) of five process peaks.
The other columns estimate capacity at handoff in MiB.

| Workers | Kept | Estimated staging (MiB) | Cold with staging (MiB) | Reused with staging (MiB) | Cold RSS (MiB) | Reused RSS (MiB) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 0% | 0.00 | 0.00 | 19.53 | 276.8 (276.8–276.8) | 296.3 (296.3–296.3) |
| 1 | 1% | 0.25 | 0.25 | 19.78 | 277.3 (277.3–277.3) | 296.8 (296.8–296.8) |
| 1 | 50% | 16.00 | 16.00 | 35.53 | 297.5 (297.5–297.5) | 317.0 (317.0–317.0) |
| 1 | 100% | 32.00 | 32.00 | 51.53 | 307.2 (307.2–307.2) | 326.7 (326.7–326.7) |
| 4 | 0% | 0.00 | 0.00 | 19.53 | 277.0 (277.0–277.0) | 296.5 (296.5–296.5) |
| 4 | 1% | 0.25 | 0.45 | 19.78 | 277.5 (277.3–277.5) | 296.8 (296.6–296.8) |
| 4 | 50% | 16.00 | 25.77 | 35.53 | 293.1 (293.0–293.1) | 307.5 (307.5–307.5) |
| 4 | 100% | 32.00 | 51.53 | 51.53 | 310.2 (309.9–310.3) | 319.1 (319.1–319.5) |

The capacity estimate describes the handoff before any block is drained.
It adds the final capacities of all staged blocks to the destination
capacity and counts a moved buffer just once. The input adds 20,480,000
bytes to every case. The driver observes destination capacities directly.
It estimates block capacities by replaying pushes into a zero-capacity
vector in another process, then multiplying by the number of equal blocks.
Every block has the same number of matches. This excludes vector headers,
temporary allocations during growth, allocator overhead and thread stacks.

## Throughput during replacement

Median (minimum–maximum) million **input** IDs per second over five calls,
computed as 2,560,000 × 1,000 divided by elapsed nanoseconds.

| Kept | Cold, 1 worker | Cold, 4 workers | Reused, 1 worker | Reused, 4 workers |
| ---: | ---: | ---: | ---: | ---: |
| 0% | 1117 (1072–1129) | 1615 (1489–1626) | 1112 (1085–1128) | 1339 (1323–1450) |
| 1% | 912 (833–916) | 1215 (1045–1414) | 841 (738–871) | 1249 (1133–1308) |
| 50% | 333 (332–355) | 394 (361–408) | 313 (291–328) | 512 (494–580) |
| 100% | 264 (262–275) | 279 (260–286) | 239 (220–241) | 428 (411–448) |

Four workers had higher medians in every case. At full retention with a
cold destination the ranges overlap. One worker can move the staged
buffer there, while the parallel path still appends the retained IDs on
the caller. These timings include dispatch, validation by the callback,
allocation and committing the output. They exclude preparing the old
batch, pool construction and checking the result. They do not measure
sustained throughput across successive calls or isolate the cost of copying.

## Reproduce

From the repository root, with Docker configured for Linux x86-64 and
CPUs 0 through 3 available, cache the Python image pinned in
[profile.sh](profile.sh) and run

```sh
sh benches/filter.sh > filter.csv
```

The script uses `./run build-filter` to stream a release binary built with
`-O3` and the [pinned compiler](../toolchain.sh). The benchmark caller
runs with `--unproved`. These are runtime checks. The recorded run used
[this library revision](https://github.com/alexvresearch/rattle-parallel/tree/bc6b8c546f866444cf56f00f3922cc7e9f1897cc)
under Linux amd64 translation on an Apple M4 Pro, with four of eight
virtual CPUs available to the process. Worker budgets include the caller.
One-minute guest load was 3.02 before the checks and 2.71 after them.
Translation and runtime overhead are included in RSS. Even the cold,
one-worker case with no matches reached 276.8 MiB.

Each sample runs one replacement in a fresh process, with no in-process
warmup. Five rounds alternate forward and reverse case order. Linux
`wait4` reports peak resident memory in KiB for each child, including
startup, input generation, the previous destination and output checks.
Capacity can include untouched pages. Resident memory can include freed
pages retained by the allocator. The two measures need not agree.

The caller checks the length and every value in order. Separate runs
reject the last input in every case, check its index and error value and
verify the entire previous destination and capacity. The CSV also records
elapsed nanoseconds around the replacement alone and process CPU time
including setup and validation. Use those as diagnostics. The earlier
[Rayon comparison](search.md) measured infallible filtering.
