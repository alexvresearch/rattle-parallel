# Rattle Parallel and Rust Rayon on one million values

[Collection samples](collections.json) · [Search samples](blocks.json) ·
[Size comparison](block-sizes.json) · [Search experiments](traversal.md)

The comparison uses [Rattle Parallel at 1a5846e](https://github.com/alexvresearch/rattle-parallel/tree/1a5846e7da2bd1399fe7a1394e394d43a33a997c),
[Rayon 1.12.0](rayon/Cargo.lock) and Rust's sequential iterators.
Tables show **median (minimum–maximum)** where ranges are included.
Lower is faster.

## Collections

Times are **milliseconds** per operation over ten rounds, with four
workers in the parallel columns. The filter keeps 500,579 of one million
pseudorandom `u64` values by selecting those below 500,000. Filtering
preserves input order, including when reusing a vector. The stable key
sort compares values modulo 4,096.

| Workload | Serial Rust | Rayon (4 workers) | Rattle (4 workers) |
| --- | ---: | ---: | ---: |
| Map | 1.327 (1.275–1.502) | 0.555 (0.516–0.742) | 0.736 (0.665–1.144) |
| Map into a buffer | 0.286 (0.280–0.302) | 0.178 (0.141–0.452) | 0.238 (0.195–0.305) |
| Filter and map | 3.231 (3.163–3.647) | 2.305 (1.908–2.634) | 1.029 (0.972–1.147) |
| Filter and map into a buffer | 2.749 (2.719–2.878) | 1.558 (1.363–1.911) | 1.104 (0.968–1.473) |
| Compute and sum | 41.176 (40.279–42.148) | 11.181 (10.733–13.966) | 12.539 (11.986–16.163) |
| Stable sort by key | 9.038 (8.851–9.234) | 16.512 (16.239–16.742) | 5.956 (5.779–6.201) |
| Filter, map and sort | 11.249 (11.059–11.533) | 8.839 (8.348–12.694) | 4.641 (4.509–5.001) |

Rattle had lower four-worker medians than Rayon for filtering, stable
sorting and the combined pipeline. Rayon had lower medians for both maps
and the compute-and-sum workload. The Rayon and Rattle ranges overlapped
on each of those three workloads.

In Rattle, reusing a destination slice reduced the map median from 0.736
to 0.238 ms. Reusing a vector for filtering still leaves temporary
per-partition vectors, and the two filtering ranges overlap.

The key sort also illustrates the difference between speed and scaling.
Going from one worker to four, Rattle went from 9.728 to 5.956 ms.
Rayon went from 63.356 to 16.512 ms. Sequential Rust took 9.038 ms.

The [workload definitions](protocol.md#inputs-and-outputs) specify which
allocations and writes are timed. The raw samples also include one and
two workers. The [earlier comparison](README.md) covers a previous
version on regular and pseudorandom inputs.

## Reverse search

These times are **microseconds** per `position_last` call over 20
rounds on the same pseudorandom data. The marker is absent. Every counted
search visited all one million values. The driver checked the exact result
for every sample.

| Workers | Rattle before | Rattle now | Rayon | Rayon reversed |
| --- | ---: | ---: | ---: | ---: |
| 1 | 206.167 (180.501–348.293) | 202.896 (173.084–403.793) | 557.753 (510.919–700.377) | 557.586 (512.210–651.628) |
| 2 | 372.751 (350.251–463.126) | 273.668 (221.626–503.002) | 333.897 (299.710–963.712) | 314.168 (291.001–428.001) |
| 4 | 312.335 (234.042–399.544) | 267.188 (170.334–654.795) | 269.147 (236.501–373.459) | 282.605 (222.793–418.960) |

“Before” uses the same search program with
[1f0f36f](https://github.com/alexvresearch/rattle-parallel/tree/1f0f36ff6a7c851273d90dc133fca589513c9065).
“Rayon reversed” runs `rev().position_first()` and converts successful
matches back to their original indices.

At two workers the median fell **26.6%** against the previous Rattle
version. Rattle took less time than Rayon in 18 of 20 paired rounds.
At four workers the median fell **14.5%** against the previous version.
Rattle beat Rayon in 11 of 20 rounds and the ranges overlapped widely.
Treat the four-worker comparison as a tie here.

With this inexpensive equality check, one Rattle worker had the lowest
median. The [repeated-call experiment](traversal.md#what-happened-with-one-worker)
gives a different ordering. It timed seven calls on the same pool after
warmup, and the four-worker median was lower there. Test the pool reuse
pattern your application uses.

The [loop experiments](traversal.md) show why direction and index
conversion mattered. The worker translates the boundaries of a block
once, then visits a slice backward. It still checks for a better result
between blocks. The serial and partitioned loops compile separately.

## Other searches

Medians in microseconds per call. A first search starts on the left.
A last search starts on the right. In an early hit the first item at that
end matches. The [case definitions](protocol.md#search-cases) list the
marker position and expected answer for every query.

| Search | Before 1 | Now 1 | Before 2 | Now 2 | Before 4 | Now 4 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `first_early` | 0.008 | 0.006 | 2.528 | 2.459 | 6.053 | 5.825 |
| `first_middle` | 110.543 | 97.043 | 115.042 | 118.791 | 178.542 | 193.230 |
| `first_late` | 219.792 | 186.875 | 218.584 | 199.917 | 239.022 | 245.480 |
| `first_miss` | 217.980 | 182.501 | 217.314 | 210.125 | 216.959 | 242.417 |
| `last_early` | 0.008 | 0.006 | 2.979 | 2.641 | 6.223 | 6.100 |
| `last_miss` | 206.167 | 202.896 | 372.751 | 273.668 | 312.335 | 267.188 |
| `any_early` | 0.010 | 0.007 | 2.564 | 2.396 | 5.927 | 6.045 |
| `any_miss` | 404.481 | 167.126 | 215.481 | 213.418 | 213.960 | 236.585 |

The change also lowered the one-worker median for `any_miss`. Several
four-worker medians rose, including `first_miss` and `any_miss`. Their
ranges overlapped the previous version, which won 11 and 12 of the
20 paired rounds, respectively.

## Input size

A separate run used regular inputs and 12 rounds. Each cell shows median
microseconds per reverse miss. The [raw timings](block-sizes.json)
also include one worker, serial Rust, the earlier Rattle implementation
and the reversed Rayon iterator.

| Items | Rayon 2 | Rattle 2 | Rayon 4 | Rattle 4 |
| --- | ---: | ---: | ---: | ---: |
| 65,536 | 61.417 | 51.834 | 107.793 | 79.334 |
| 262,144 | 116.605 | 91.355 | 176.126 | 152.522 |
| 1,000,000 | 303.252 | 248.626 | 268.085 | 243.251 |
| 4,194,304 | 1,118.069 | 869.068 | 818.442 | 809.985 |

At two workers Rattle beat Rayon in 47 of 48 paired rounds across
the four sizes. At 65,536 items the Rattle median rose from 42.021 to
51.834 µs compared with the earlier implementation, with overlapping
ranges. Four-worker results varied. At 4,194,304 items Rattle had a
slightly lower median than Rayon, but won only five of 12 rounds.
Reversing the Rayon iterator also gave a lower four-worker median than
Rattle at 262,144 and one million items.

## Reproduce

These runs used Linux x86-64 Docker under Rosetta on an Apple M4 Pro,
with guest CPUs 4–7 available to every process. Translation can affect the
implementations differently. Native x86-64 performance remains unmeasured.
Rattle used `-O3 --unproved`. Rust 1.100.1
used the locked dependencies, release mode, thin LTO and x86-64-v3.
The JSON reports include image digests and hashes of the executables.

Each round reversed the previous order. Every visit started a new
process and warmed up once before timing. The clock includes dispatch
and output writes. It excludes input generation, pool setup, copying
the input for sorting and checking the answer. See the [timing protocol](protocol.md#timing-boundaries)
for early-hit batching and the separate profiling and visit-count runs.

Across the three runs the driver validated 6,790 sample answers,
including 2,834 timed samples. It also checked 690 separate searches
with predicate counters. The collection checks use lengths and
position-weighted checksums. Different vectors can have the same
checksum. The separate [sort tests](../tests/sort.rt) compare full
records, including equal keys.

Run from a full clone at `1a5846e`. Docker must expose at least four
logical CPUs. The measurements reused the same release binaries
across all three runs. Each command below rebuilds the workers.

```sh
./run benchmark --input random --seed 42 --threads 1 2 4 --rounds 10 \
  --size 1000000 --cases map map_into filter filter_into reduce sort pipeline \
  > collections.json

RATTLE_SEARCH_BASELINE=1f0f36f ./run benchmark --baseline --input random \
  --seed 42 --threads 1 2 4 --rounds 20 --size 1000000 \
  --cases first_early first_middle first_late first_miss \
          last_early last_miss any_early any_miss > blocks.json

RATTLE_SEARCH_BASELINE=1f0f36f ./run benchmark --baseline --input regular \
  --seed 42 --threads 1 2 4 --rounds 12 --size 65536 262144 1000000 4194304 \
  --cases last_miss > block-sizes.json
```
