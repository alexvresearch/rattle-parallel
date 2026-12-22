# Version 0.2.0 on one million values

[Collection samples](collections.json) · [Repeat run](collections-repeat.json) ·
[Search samples](search.json) · [Earlier measurements](../blocks.md)

The library is [Rattle Parallel at 805abff](https://github.com/alexvresearch/rattle-parallel/tree/805abfff16b3b63f0b2fc34092eca5eedbef1677).
The workloads, inputs and rules match the [earlier comparison](../blocks.md)
and the [timing protocol](../protocol.md). Tables show
**median (minimum–maximum)**. Lower is faster.

## Collections

Times are **milliseconds** over ten rounds, with four workers in the
parallel columns.

| Workload | Serial Rust | Rayon (4 workers) | Rattle (4 workers) |
| --- | ---: | ---: | ---: |
| Map | 1.161 (1.087–1.396) | 0.549 (0.490–0.920) | 0.725 (0.601–1.425) |
| Map into a buffer | 0.270 (0.248–0.297) | 0.215 (0.155–0.327) | 0.160 (0.122–0.205) |
| Filter and map | 2.838 (2.806–3.485) | 2.070 (1.718–2.329) | 0.982 (0.945–1.307) |
| Filter and map into a buffer | 2.475 (2.450–2.621) | 1.464 (1.280–1.623) | 0.979 (0.912–1.109) |
| Compute and sum | 38.851 (38.692–39.938) | 11.437 (11.229–14.007) | 11.051 (10.469–11.696) |
| Stable sort by key | 8.362 (8.070–8.519) | 16.289 (15.833–16.696) | 6.243 (6.111–6.544) |
| Filter, map and sort | 9.952 (9.830–10.250) | 8.580 (8.251–9.134) | 4.645 (4.487–4.921) |

A second run right after the first gave these results.

| Workload | Serial Rust | Rayon (4 workers) | Rattle (4 workers) |
| --- | ---: | ---: | ---: |
| Map | 1.111 (1.068–1.294) | 0.530 (0.457–0.787) | 0.604 (0.568–0.978) |
| Map into a buffer | 0.260 (0.248–0.281) | 0.171 (0.148–0.231) | 0.171 (0.133–0.247) |
| Filter and map | 2.842 (2.825–2.918) | 2.098 (1.854–2.218) | 1.000 (0.958–1.122) |
| Filter and map into a buffer | 2.484 (2.418–2.643) | 1.518 (1.271–1.591) | 0.999 (0.958–1.289) |
| Compute and sum | 38.691 (38.589–39.063) | 11.436 (10.872–15.426) | 11.034 (10.432–11.332) |
| Stable sort by key | 8.377 (8.300–8.684) | 16.466 (15.763–16.623) | 6.206 (6.131–6.442) |
| Filter, map and sort | 10.129 (9.888–10.614) | 8.426 (8.221–8.822) | 4.562 (4.525–4.748) |

## Searches

Times are **microseconds** over 20 rounds with four workers.
The names give the search and where the match is.

| Search | Rayon | Rattle |
| --- | ---: | ---: |
| `first_early` | 7.281 (6.187–12.035) | 5.928 (5.471–6.416) |
| `first_middle` | 163.562 (135.417–199.333) | 161.270 (117.209–191.124) |
| `first_late` | 235.145 (219.791–304.041) | 204.125 (129.208–243.417) |
| `first_miss` | 240.853 (223.000–341.708) | 225.188 (126.291–311.000) |
| `last_early` | 139.583 (131.381–144.628) | 6.106 (5.089–6.872) |
| `last_miss` | 236.354 (221.625–329.041) | 165.750 (123.500–245.375) |
| `any_early` | 7.955 (5.910–11.339) | 5.924 (5.314–6.325) |
| `any_miss` | 230.395 (131.791–304.499) | 207.375 (121.167–296.083) |

## Slower than 0.1.1

- `sum` and `flat_map` start threads for each call that splits. That adds
  about 0.1 ms per call. These workloads do not use either method.
- A stable sort of 20,000 items with four workers rose from about 0.19 to
  0.32 ms. A single worker took about 0.19 ms in both versions.
- `scan_inclusive` over a million items with four workers rose from about
  0.45 to 0.56 ms.
- A reverse search with one worker and no match had a median of 311 µs here
  and 203 µs in the earlier comparison.

The first three come from a separate comparison with 0.1.1 on the same
machine.

## Reproduce

These runs used Linux x86-64 Docker under Rosetta on an Apple M4 Pro, with
guest CPUs 4–7 available to every process. Native x86-64 performance
remains unmeasured. The driver validated 5,400 sample answers and
310 separate searches with predicate counters.

```sh
./run benchmark --input random --seed 42 --threads 1 2 4 --rounds 10 \
  --size 1000000 --cases map map_into filter filter_into reduce sort pipeline \
  > collections.json

./run benchmark --input random --seed 42 --threads 1 2 4 --rounds 20 \
  --size 1000000 --cases first_early first_middle first_late first_miss \
          last_early last_miss any_early any_miss > search.json
```
