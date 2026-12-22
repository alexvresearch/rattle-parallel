# Rattle Parallel and Rust Rayon on one million values

[Search samples](blocks.json) · [Search experiments](traversal.md)

The comparison uses [Rattle Parallel at 1a5846e](https://github.com/alexvresearch/rattle-parallel/tree/1a5846e7da2bd1399fe7a1394e394d43a33a997c),
[Rayon 1.12.0](rayon/Cargo.lock) and Rust's sequential iterators.
Tables show **median (minimum–maximum)** where ranges are included.
Lower is faster.

## Reverse search

These times are **microseconds** per `position_last` call over 20
rounds on one million pseudorandom `u64` values. The marker is absent. Every counted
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

## Reproduce

These runs used Linux x86-64 Docker under Rosetta on an Apple M4 Pro,
with guest CPUs 4–7 available to every process. Translation can affect the
implementations differently. Native x86-64
performance remains unmeasured. Rattle used `-O3 --unproved`. Rust 1.100.1
used the locked dependencies, release mode, thin LTO and x86-64-v3.
The JSON reports include image digests and hashes of the executables.

Each round reversed the previous order. Every visit started a new
process and warmed up once before timing. The clock includes dispatch
and collection. It excludes input generation, pool setup and checking
the answer. See the [timing protocol](protocol.md#timing-boundaries)
for early-hit batching and the separate profiling and visit-count runs.

The driver checked 3,956 answers including warmups and profiling,
with 430 separately counted searches. All 1,720 timed samples passed.

Run from a full clone at `1a5846e`. Docker must expose at least four
logical CPUs. The command below rebuilds the workers.

```sh
RATTLE_SEARCH_BASELINE=1f0f36f ./run benchmark --baseline --input random \
  --seed 42 --threads 1 2 4 --rounds 20 --size 1000000 \
  --cases first_early first_middle first_late first_miss \
          last_early last_miss any_early any_miss > blocks.json
```
