# How match position affects parallel search

[Raw measurements](search.json) · [Benchmark protocol](protocol.md) · [Other workloads](README.md)

These measurements predate the [serial search fix](serial.md). The
follow-up compares the fix with both search implementations below.

With four workers, the median time to find the first match at index zero
fell from **72.72 µs** to **5.65 µs** after Rattle introduced a shared
cutoff. Rayon took **7.43 µs**. The ranges for Rattle and Rayon overlapped.
For a first match at the final index, both Rattle versions had to check
every item. The median rose from **192.04 µs** to **225.83 µs**,
with overlapping ranges.

The [traversal comparison](#comparing-last-match-traversal) shows how
reversing the Rayon iterator reduced the number of predicate calls for a
last match at the final index.

## Search latency

Times are medians in **microseconds per call** over ten rounds on one
million pseudorandom `u64` values. Lower is faster. The Rust serial column
uses standard iterators. The other columns use four workers.

| Search | Rust serial | Before | Rattle | Rayon |
| --- | ---: | ---: | ---: | ---: |
| First at index 0 | 0.003 | 72.717 | 5.651 | 7.434 |
| First at midpoint | 128.063 | 195.167 | 144.562 | 141.812 |
| First at final index | 269.667 | 192.042 | 225.834 | 240.146 |
| First, absent | 259.042 | 190.188 | 212.792 | 231.458 |
| Last at final index | 0.003 | 79.553 | 5.585 | 143.602 |
| Last, absent | 269.272 | 170.062 | 261.043 | 234.646 |
| Any at index 0 | 0.003 | 77.215 | 5.517 | 8.706 |
| Any, absent | 261.897 | 187.958 | 154.667 | 238.813 |

“Before” runs the same [search program](search.rt) with
[the earlier library](https://github.com/alexvresearch/rattle-parallel/tree/de9da4d6e3e18b424c800f2371b1c375282ea634).
“Rattle” uses [88bdd0c](https://github.com/alexvresearch/rattle-parallel/tree/88bdd0c6751a9d49a7cbc9140ee0b0f7e8bb4491).
The comparison covers all changes between those revisions, including
the traversal order for last-match searches.

A single worker showed the largest cost on a reverse miss. The median
rose from 405.98 µs (397.79–422.38) to 864.02 µs (842.17–923.13). Both
versions visited all one million items. The measurements do not isolate
the cost of checking the cutoff from the other changes to the loop.

<details>
<summary>Four workers, median and range in microseconds</summary>

| Search | Before | Rattle | Rayon |
| --- | ---: | ---: | ---: |
| First at index 0 | 72.717 (65.328–76.128) | 5.651 (5.316–7.154) | 7.434 (5.661–8.430) |
| First at midpoint | 195.167 (124.708–311.584) | 144.562 (109.167–494.167) | 141.812 (123.750–165.583) |
| First at final index | 192.042 (160.334–300.875) | 225.834 (118.375–369.251) | 240.146 (223.500–320.875) |
| First, absent | 190.188 (133.584–254.625) | 212.792 (147.250–245.500) | 231.458 (191.626–241.458) |
| Last at final index | 79.553 (74.335–83.699) | 5.585 (5.319–6.202) | 143.602 (138.043–147.882) |
| Last, absent | 170.062 (110.834–266.001) | 261.043 (205.875–424.668) | 234.646 (207.334–241.209) |
| Any at index 0 | 77.215 (67.744–163.612) | 5.517 (4.906–8.583) | 8.706 (6.370–14.578) |
| Any, absent | 187.958 (120.417–432.125) | 154.667 (129.334–334.001) | 238.813 (194.042–292.542) |

</details>

<details>
<summary>One, two and four workers, median microseconds</summary>

| Search | Rust serial | Rayon 1 | Rattle 1 | Rayon 2 | Rattle 2 | Rayon 4 | Rattle 4 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| First at index 0 | 0.003 | 6.363 | 0.016 | 8.798 | 2.498 | 7.434 | 5.651 |
| First at midpoint | 128.063 | 281.938 | 332.980 | 184.480 | 116.979 | 141.812 | 144.562 |
| First at final index | 269.667 | 539.230 | 652.043 | 306.209 | 192.875 | 240.146 | 225.834 |
| First, absent | 259.042 | 513.584 | 619.001 | 306.875 | 187.980 | 231.458 | 212.792 |
| Last at final index | 0.003 | 532.353 | 0.016 | 290.452 | 2.736 | 143.602 | 5.585 |
| Last, absent | 269.272 | 531.147 | 864.023 | 309.459 | 372.793 | 234.646 | 261.043 |
| Any at index 0 | 0.003 | 6.187 | 0.017 | 10.073 | 2.432 | 8.706 | 5.517 |
| Any, absent | 261.897 | 536.188 | 655.273 | 306.000 | 191.083 | 238.813 | 154.667 |

| Search | Before 1 | Before 2 | Before 4 |
| --- | ---: | ---: | ---: |
| First at index 0 | 0.016 | 98.417 | 72.717 |
| First at midpoint | 245.417 | 129.730 | 195.167 |
| First at final index | 502.856 | 155.645 | 192.042 |
| First, absent | 489.459 | 153.750 | 190.188 |
| Last at final index | 0.015 | 103.622 | 79.553 |
| Last, absent | 405.981 | 158.833 | 170.062 |
| Any at index 0 | 0.018 | 101.604 | 77.215 |
| Any, absent | 488.959 | 155.958 | 187.958 |

</details>

## How much work did each search do?

The earlier implementation checked each partition up to its own first
match. With four workers it split the million items into 32 partitions.
A hit at index zero skipped the rest of the first partition, leaving
968,750 other items to check. The [current search](../src/indexed.rt)
shares the best known position and checks it at least every 64 items.
A worker can still be running a predicate when another worker finds a hit.

These are median predicate calls for four workers across five separate
searches. Parentheses give the range where counts varied. Counting uses a
shared atomic that can change scheduling. The timed runs omit that counter.

| Search | Before | Rattle | Rayon |
| --- | ---: | ---: | ---: |
| First at index 0 | 968,751 | 1 (1–126,839) | 1 |
| First at midpoint | 968,751 | 500,001 | 500,001 |
| First at final index | 1,000,000 | 1,000,000 | 1,000,000 |
| First, absent | 1,000,000 | 1,000,000 | 1,000,000 |
| Last at final index | 968,751 | 1 (1–45,011) | 994,087 (668,512–999,997) |
| Last, absent | 1,000,000 | 1,000,000 | 1,000,000 |
| Any at index 0 | 968,751 | 1 (1–119,031) | 1 |
| Any, absent | 1,000,000 | 1,000,000 | 1,000,000 |

The last-index hit is sensitive to traversal order. Rattle starts at
the right. Rayon's [`position_last`](https://docs.rs/rayon/1.12.0/src/rayon/iter/mod.rs.html#3075-3086)
maps the predicate and uses `find_last` on the indexed results. The
median for that method was 994,087 calls.

## Comparing last-match traversal

In a [second run](reverse.json), the [Rust worker](rayon/src/main.rs)
compared Rayon's `position_last` with `rev().position_first(predicate)`.
The second method converts a successful rank to `n - 1 - rank`. Both return
the same original index, including when the input contains multiple matches.
The worker tests check that conversion on duplicate values.

For a hit at the final index, reversing the Rayon iterator reduced the
median from **149.81 µs to 8.08 µs**. The median predicate count fell
from 973,152 to one. That closes most of the gap with Rattle (5.86 µs).
Rattle and reversed Rayon had overlapping ranges. On a miss all three
searched the entire input and their timing ranges overlapped.

These four-worker times are medians and ranges in microseconds per call.
The engines ran in the same rounds.

| Search | Rattle | Rayon last | Rayon reversed |
| --- | ---: | ---: | ---: |
| Last at final index | 5.856 (4.278–7.591) | 149.811 (142.889–152.612) | 8.080 (6.408–13.012) |
| Last, absent | 311.543 (200.084–398.334) | 265.542 (224.251–437.500) | 252.772 (220.667–516.168) |

These are the median counts and ranges from five instrumented searches.

| Search | Rattle | Rayon last | Rayon reversed |
| --- | ---: | ---: | ---: |
| Last at final index | 1 (1–101,093) | 973,152 (931,639–999,617) | 1 |
| Last, absent | 1,000,000 | 1,000,000 | 1,000,000 |

This follow-up used [1898e44](https://github.com/alexvresearch/rattle-parallel/tree/1898e44cd40c867d0e7e36f3a8d1506b988e8103)
with the same Rattle executables, CPU mask, input and sampling protocol.
The driver checked 676 sample outputs and 130 additional searches with
counters. One attempt overlapped another container and was discarded.
The raw results include one and two workers, serial Rust and the earlier
Rattle version.

## Reusing a filtered vector

Both cases kept 500,579 values below 500,000 and mapped each to
`3 * x + 7` in input order. The first collected into a fresh vector.
The second reused the vector from warmup, including the cost of clearing
it. Rattle used [`filter_map_into`](../src/select.rt) and Rayon used
[`par_extend`](rayon/src/main.rs) after clearing the vector.

The first table shows median microseconds for each worker budget.
The second gives the four-worker medians and ranges.

| Collection | Rust serial | Rayon 1 | Rattle 1 | Rayon 2 | Rattle 2 | Rayon 4 | Rattle 4 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Filter and project | 3,128.506 | 4,267.217 | 2,597.880 | 3,135.173 | 1,557.399 | 2,188.108 | 1,102.149 |
| Reuse filter output | 2,731.735 | 3,541.486 | 2,659.193 | 2,455.526 | 1,468.461 | 1,584.358 | 1,037.481 |

| Collection | Rattle | Rayon |
| --- | ---: | ---: |
| Filter and project | 1,102.149 (956.752–1,456.878) | 2,188.108 (1,711.587–2,495.796) |
| Reuse filter output | 1,037.481 (949.835–1,327.669) | 1,584.358 (1,299.127–1,984.546) |

Rattle's four-worker median moved from 1.102 ms to 1.037 ms with reuse.
The ranges overlapped. With one worker the median increased slightly.
Reuse preserves capacity when the result fits. Parallel workers still
build temporary vectors.

## Measurement conditions

- Local Docker on an Apple M4 Pro with Colima and Rosetta. Each process
  shared the same affinity mask on x86-64 Linux guest CPUs 4–7. Translation
  can affect each implementation differently. Native x86-64 remains untested.
- Rust 1.100.1 and [Rayon 1.12.0](rayon/Cargo.lock) used release mode,
  thin LTO and x86-64-v3. Rattle used the [pinned image](../run) with
  `-O3 --unproved`. Rattle includes the calling thread in its budget.
- The order of the engines reversed each round. Timing includes dispatch
  and result construction. Pool creation,
  input preparation, warmup and result checks are outside the timer.
  Serial Rust avoids dispatch altogether.
- The three immediate-hit cases used 64 calls per sample. The driver
  checked one answer per batch and divided elapsed time by 64. All other
  cases used one call per sample.
- In the original ten cases, the [driver](compare.py) checked 940 timed
  samples, 940 warmups and 564 profiling outputs. It also checked 400
  searches with counters enabled.
  Searches used an exact index, absence sentinel or Boolean result. Filters
  used length and a position-weighted checksum. [Separate tests](../tests/reuse.rt)
  compare every element and check retained capacity.
- Each case used the first complete run with no competing Docker container
  starts after an idle check. This excluded 35 overlapping attempts across
  the original ten cases. All ten reports have identical executable hashes.

## Reproduce

From a checkout with [the tested revision](https://github.com/alexvresearch/rattle-parallel/tree/88bdd0c6751a9d49a7cbc9140ee0b0f7e8bb4491)
and full Git history, run the following with Docker.

```sh
./run benchmark --baseline --input random --size 1000000 --seed 42 \
  --threads 1 2 4 --rounds 10 \
  --cases first_early first_middle first_late first_miss \
          last_early last_miss any_early any_miss filter filter_into > results.json
```

This command groups all cases in one report. The [saved data](search.json)
contains an array of ten reports, one per case. The measurements reused
the same binaries across those containers.

To reproduce the [traversal comparison](reverse.json), use
[1898e44](https://github.com/alexvresearch/rattle-parallel/tree/1898e44cd40c867d0e7e36f3a8d1506b988e8103).
The driver includes both Rayon implementations for these two cases.

```sh
./run benchmark --baseline --input random --size 1000000 --seed 42 \
  --threads 1 2 4 --rounds 10 --cases last_early last_miss > reverse.json
```
