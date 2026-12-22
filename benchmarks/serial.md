# One-worker reverse search

[Paired measurements](serial.json) · [Size comparison](serial-sizes.json) ·
[Diagnostic measurements](serial-diagnosis.json) · [Protocol](protocol.md)

With one worker, a missing value in one million `u64` items took
**197 µs** to rule out, down from **851 µs**. That is a **4.32×**
speedup on this Docker host. Rayon's `position_last` took **560 µs**.
Every counted miss visited all one million items. The difference came
from how the loop traversed them.

## What changed

[Cooperative search](https://github.com/alexvresearch/rattle-parallel/commit/a227411ca5cb69ab22c0c8c815255501aead767b)
lets workers stop when a different worker has found a better match.
The same loop ran even with a single partition. On a miss it checked the
cutoff once per block of up to 64 items, translated each reverse rank
into an index and used that index to read the slice. With one worker
there was nobody else to lower the cutoff.

[The fix](https://github.com/alexvresearch/rattle-parallel/commit/098a03ee6ae5ca395c544414a362cf9119913c14)
applies when the pool has one worker or the input has fewer than two
grains. The search takes the index and item together from the slice.
It enumerates before reversing, so a hit returns the original index.
Both [slice methods](../src/indexed.rt) and [iterator pipelines](../src/iter.rt)
use this path. Searches with multiple partitions still share a cutoff.

## One million items with no match

Times are median microseconds per `position_last` call over ten rounds,
with the observed minimum and maximum in parentheses. Lower is faster.
The comparison uses [70e10fe](https://github.com/alexvresearch/rattle-parallel/tree/70e10fe4e2e67a7166bba40fa2393b18a6b77c8f)
as the pre-fix version. The two Rayon columns use `position_last` and
`rev().position_first()` with conversion back to the original index.

| Workers | 70e10fe | Fixed | Rayon last | Rayon reversed |
| --- | ---: | ---: | ---: | ---: |
| 1 | 850.918 (816.918–1,111.961) | 196.958 (171.834–220.542) | 559.876 (518.709–787.460) | 568.480 (517.459–592.626) |
| 2 | 394.272 (344.251–637.626) | 364.334 (334.376–424.209) | 323.022 (297.334–376.585) | 320.272 (297.501–394.126) |
| 4 | 404.479 (261.417–482.668) | 378.084 (229.042–477.210) | 258.293 (214.459–380.709) | 285.729 (221.459–416.293) |

With two and four workers, Rayon had lower medians. Its ranges overlapped
Rattle's, and the two Rattle versions also overlapped. These results give
no clear evidence of a speedup on partitioned searches. A later
[block traversal experiment](traversal.md) measured that path separately.

## Comparison with the original implementation

A separate run compared the fix with
[de9da4d](https://github.com/alexvresearch/rattle-parallel/tree/de9da4d6e3e18b424c800f2371b1c375282ea634),
the last version before cooperative search. These are one-worker
reverse misses, also in microseconds. The fixed version took less time
at every size, with no overlap in the two Rattle ranges.

| Items | Before cutoffs | Fixed | Serial Rust |
| --- | ---: | ---: | ---: |
| 4,096 | 2.312 (1.917–3.166) | 1.250 (1.166–1.334) | 1.230 (1.000–2.167) |
| 65,536 | 27.980 (24.833–36.750) | 13.375 (11.666–18.333) | 18.125 (15.583–21.916) |
| 1,000,000 | 417.293 (389.417–555.918) | 191.312 (180.792–197.584) | 262.104 (236.417–291.625) |

## Where the extra time went

The same search program ran against four library revisions. The slowdown
appeared when cooperative search landed. The later change that introduced
[proved bounds helpers](../CONTRIBUTING.md#proof-coverage) reduced it.
The last two builds produced identical search binaries.

| Revision | Median and range (µs) |
| --- | ---: |
| Before cutoffs (`de9da4d`) | 407.605 (403.626–416.168) |
| Cooperative search (`a227411`) | 1,349.358 (1,316.836–1,483.836) |
| Search layout helpers (`9229893`) | 865.731 (855.751–883.043) |
| Pre-fix revision (`70e10fe`) | 866.960 (851.835–986.293) |

The next experiment varied how the pre-fix loop reads the cutoff,
chooses block boundaries and traverses the slice. Both tables cover
one worker, one million items and no matching value.

| Loop change | Median and range (µs) |
| --- | ---: |
| Unchanged search | 864.564 (851.002–882.877) |
| Use the partition end instead of loading the cutoff | 879.460 (862.585–908.711) |
| Remove the 64-item cap | 795.710 (782.918–808.543) |
| Choose direction once per block and scan backward directly | 598.022 (522.584–606.210) |
| Scan backward directly without the block cap | 512.022 (499.126–546.001) |

Removing the cutoff load alone left the timing ranges overlapping. The
largest isolated improvement came from choosing the direction once per
block and walking backward directly. Removing the block cap helped too.
The differences include changes to generated code. They do not measure
the cost of a single instruction.

A final test compared two serial loops with no blocks. Iterating over
`(0..len).rev()` and fetching each value by index took **534 µs**
(499–577). Iterating over `input.iter().enumerate().rev()` took **203 µs**
(194–211).

The release binary for the old loop computes a reverse index and checks
it before loading an element. The direct slice scan in the fixed binary
compares four adjacent values per loop iteration, branching after each
comparison so the predicate can stop at a match. This unrolling is
specific to the compiled benchmark.

The diagnostic runs used ten rounds in alternating order. Each process
ran a warmup and three timed searches. The tables summarize the ten
per-process medians. The driver checked every answer and ran an additional
counted search per configuration. The [diagnostic data](serial-diagnosis.json)
describes each variant, including slower ones. Its `current` label
refers to the pre-fix revision, `70e10fe`.

## Other search cases

All eight one-worker medians fell. Rayon still had a lower one-worker
median for `any_miss`. Four-worker `last_early` and `any_early` medians
rose slightly, with overlapping ranges. The tables show microseconds per
call. The [raw samples](serial.json) also cover two workers and the
reversed Rayon implementation.

For `last_early`, the only match is at the final index. In the one-worker
counts, Rayon's `position_last` tested every item. Reversing its iterator
before `position_first` reduced that to one predicate call, the same as
Rattle. The reversed Rayon median was 5.294 µs with one worker and
7.488 µs with four. See the [traversal comparison](search.md#comparing-last-match-traversal).

### One worker

| Case | 70e10fe | Fixed | Rayon | Serial Rust |
| --- | ---: | ---: | ---: | ---: |
| `first_early` | 0.016 | 0.007 | 5.343 | 0.003 |
| `first_middle` | 331.043 | 109.021 | 277.271 | 130.875 |
| `first_late` | 632.189 | 211.042 | 509.751 | 261.668 |
| `first_miss` | 625.648 | 216.771 | 523.501 | 254.167 |
| `last_early` | 0.016 | 0.008 | 531.811 | 0.003 |
| `last_miss` | 850.918 | 196.958 | 559.876 | 263.417 |
| `any_early` | 0.016 | 0.010 | 7.936 | 0.003 |
| `any_miss` | 634.189 | 399.292 | 341.105 | 259.584 |

<details>
<summary>Four workers</summary>

| Case | 70e10fe | Fixed | Rayon | Serial Rust |
| --- | ---: | ---: | ---: | ---: |
| `first_early` | 5.801 | 5.448 | 8.323 | 0.003 |
| `first_middle` | 170.583 | 161.792 | 177.250 | 130.875 |
| `first_late` | 230.125 | 227.522 | 252.438 | 261.668 |
| `first_miss` | 228.833 | 204.980 | 232.334 | 254.167 |
| `last_early` | 5.608 | 6.063 | 142.396 | 0.003 |
| `last_miss` | 404.479 | 378.084 | 258.293 | 263.417 |
| `any_early` | 5.818 | 6.922 | 7.691 | 0.003 |
| `any_miss` | 244.605 | 236.542 | 266.188 | 259.584 |

</details>

## Reproduce

The runs used local Linux Docker on an Apple M4 Pro with Colima and
Rosetta, guest CPUs 4–7 and the same pseudorandom input with seed 42.
These measurements apply to translated x86-64. Rust 1.100.1 used
[Rayon 1.12.0](rayon/Cargo.lock) in release mode, x86-64-v3 and thin
LTO. Rattle used the [pinned image](../run) and `-O3 --unproved`.

The [timing protocol](protocol.md#timing-boundaries) excludes pool setup,
data generation and output checks. Each process warmed up before timing.
Immediate hits use 64 calls per sample. The driver checks one answer per
batch. Predicate counts come from separate, instrumented runs.

Across the two runs the driver validated 3,250 sample answers, including
1,250 timed samples, and 625 separately counted searches.

Use a full clone at
[098a03e](https://github.com/alexvresearch/rattle-parallel/tree/098a03ee6ae5ca395c544414a362cf9119913c14)
and run both commands from the repository root.

```sh
RATTLE_SEARCH_BASELINE=70e10fe ./run benchmark --baseline --input random \
  --seed 42 --threads 1 2 4 --rounds 10 --size 1000000 \
  --cases first_early first_middle first_late first_miss \
          last_early last_miss any_early any_miss > serial.json

./run benchmark --baseline --input random --seed 42 --threads 1 2 4 \
  --rounds 10 --size 4096 65536 1000000 --cases last_miss > serial-sizes.json
```
