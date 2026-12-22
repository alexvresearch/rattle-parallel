# When do more workers help?

[Raw samples](sizes.json) · [Workload definitions](protocol.md) · [Using the pool](../docs/README.md#set-a-thread-budget)

Computation per item made a difference. With 65,536 items, increasing the
Rattle budget from one to four reduced the compute-and-sum median from
2,871 to 840 µs. For a simple map at the same size, the four-worker
median was higher and the ranges overlapped. Writing into an existing
slice reduced the four-worker map median from 138 to 34 µs.

At one million items, four-worker Rattle took 805 µs to create a new
vector and 233 µs to overwrite an existing slice. Rayon took 561 and
166 µs respectively. On that input the Rattle and Rayon four-worker
ranges overlapped for each operation, including compute-and-sum.

These are medians in **microseconds** over ten interleaved rounds for
each configuration. Lower is faster. The tables cover six specific
input sizes. They do not establish a universal cutoff.

## Map to a new vector

| Items | Rust serial | Rayon 1 | Rattle 1 | Rayon 2 | Rattle 2 | Rayon 4 | Rattle 4 |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,024 | 0.645 | 56.209 | 2.521 | 38.896 | 3.979 | 38.896 | 1.834 |
| 2,048 | 1.145 | 61.208 | 3.542 | 38.667 | 11.938 | 39.313 | 15.521 |
| 8,192 | 2.646 | 62.000 | 13.000 | 53.083 | 16.417 | 50.875 | 53.688 |
| 65,536 | 80.854 | 194.730 | 93.896 | 112.250 | 91.312 | 120.000 | 137.980 |
| 262,144 | 303.751 | 524.063 | 432.230 | 319.813 | 256.542 | 206.521 | 248.897 |
| 1,000,000 | 1336.816 | 1732.713 | 1554.754 | 973.627 | 829.252 | 561.251 | 805.273 |

<details>
<summary>Four-worker medians and ranges in microseconds</summary>

| Items | Rattle 4 (min–max) | Rayon 4 (min–max) |
| ---: | ---: | ---: |
| 1,024 | 1.834 (1.750–6.417) | 38.896 (36.541–97.334) |
| 2,048 | 15.521 (13.500–18.917) | 39.313 (34.334–190.667) |
| 8,192 | 53.688 (23.084–86.167) | 50.875 (44.791–182.167) |
| 65,536 | 137.980 (87.917–295.626) | 120.000 (98.292–290.501) |
| 262,144 | 248.897 (200.626–368.001) | 206.521 (190.250–290.292) |
| 1,000,000 | 805.273 (727.585–1458.045) | 561.251 (517.251–905.211) |

</details>

## Map to a reusable slice

| Items | Rust serial | Rayon 1 | Rattle 1 | Rayon 2 | Rattle 2 | Rayon 4 | Rattle 4 |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,024 | 0.708 | 59.167 | 1.875 | 35.188 | 4.083 | 36.729 | 5.542 |
| 2,048 | 1.208 | 66.000 | 3.625 | 33.417 | 6.125 | 37.042 | 8.209 |
| 8,192 | 3.021 | 61.604 | 13.709 | 34.667 | 10.812 | 36.208 | 17.188 |
| 65,536 | 20.688 | 83.021 | 107.896 | 54.208 | 36.521 | 52.730 | 33.605 |
| 262,144 | 73.667 | 144.709 | 417.856 | 83.395 | 98.271 | 71.312 | 81.333 |
| 1,000,000 | 287.022 | 317.209 | 1671.608 | 198.397 | 332.397 | 166.105 | 232.667 |

<details>
<summary>Four-worker medians and ranges in microseconds</summary>

| Items | Rattle 4 (min–max) | Rayon 4 (min–max) |
| ---: | ---: | ---: |
| 1,024 | 5.542 (1.791–6.250) | 36.729 (26.583–40.584) |
| 2,048 | 8.209 (5.666–12.667) | 37.042 (35.542–41.750) |
| 8,192 | 17.188 (13.708–64.167) | 36.208 (32.334–95.875) |
| 65,536 | 33.605 (29.625–47.709) | 52.730 (45.916–106.751) |
| 262,144 | 81.333 (59.458–123.084) | 71.312 (65.542–76.292) |
| 1,000,000 | 232.667 (180.501–259.584) | 166.105 (153.292–204.084) |

</details>

## Compute and sum

| Items | Rust serial | Rayon 1 | Rattle 1 | Rayon 2 | Rattle 2 | Rayon 4 | Rattle 4 |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,024 | 45.897 | 109.604 | 46.188 | 67.751 | 44.542 | 56.688 | 44.792 |
| 2,048 | 88.396 | 155.250 | 92.292 | 86.084 | 99.876 | 73.105 | 94.772 |
| 8,192 | 357.397 | 408.376 | 359.875 | 238.125 | 235.458 | 188.521 | 176.875 |
| 65,536 | 2724.131 | 2934.361 | 2870.506 | 1458.649 | 1503.504 | 1087.440 | 839.898 |
| 262,144 | 10784.942 | 11292.548 | 11390.611 | 5977.181 | 5761.284 | 4138.447 | 3080.945 |
| 1,000,000 | 40925.118 | 41824.328 | 42820.393 | 21395.842 | 21142.091 | 11498.298 | 11252.340 |

<details>
<summary>Four-worker medians and ranges in microseconds</summary>

| Items | Rattle 4 (min–max) | Rayon 4 (min–max) |
| ---: | ---: | ---: |
| 1,024 | 44.792 (42.292–50.417) | 56.688 (52.250–139.583) |
| 2,048 | 94.772 (87.708–112.791) | 73.105 (71.000–301.501) |
| 8,192 | 176.875 (148.375–484.376) | 188.521 (172.375–353.875) |
| 65,536 | 839.898 (789.210–1244.003) | 1087.440 (967.086–1152.128) |
| 262,144 | 3080.945 (2944.257–4153.051) | 4138.447 (2959.007–4487.635) |
| 1,000,000 | 11252.340 (10374.983–15526.328) | 11498.298 (10756.067–12044.279) |

</details>

## What the comparison measures

The [tested revision](https://github.com/alexvresearch/rattle-parallel/tree/a3599cab883a513a8bb01f03a2410d52acc1e649)
uses Rattle at [3237c14](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56)
with `-O3 --unproved`, Rust 1.100.1 in release mode and Rayon 1.12.0.
All programs ran in Linux x86-64 Docker on an Apple M4 Pro through
Colima and Rosetta. All configurations shared guest CPUs 4–7 and ran in
turn. Translation and the host scheduler affect these short operations.
Measure your own workload before choosing a thread count.

- **Map** computes `3 * x + 7` in order. The timer includes allocating the
  result vector. **Map into** writes the same values into an initialized
  slice reused from warmup. Both include dispatch. The different code paths
  also affect scheduling and memory access, so their difference cannot
  isolate the allocator's cost.
- **Compute and sum** applies 32 modular multiplications per item, then
  reduces the results. It does more work per input and returns one number.
- The Rattle worker budget includes the calling thread. Below 2,048
  elements, the default grain makes all three Rattle operations serial.
  The Rayon timer includes entering its pool with `install`. These costs
  matter even at a budget of one. Serial Rust uses no pool.
- Each measured invocation follows a warmup in the same process.
  The order of configurations reverses each round. Every sample, warmup
  and separate profiling invocation checks output length and a weighted
  checksum against Python. The 1,260 samples, 1,260 warmups and 756
  profiling outputs passed. Identical checksums can hide collisions.
  [The buffer tests](../tests/buffers.rt) check individual results.

The first sweep overlapped other Docker jobs. For the published runs,
the VM had no active containers at the start. We kept the first complete
run for each size and workload with no other container starts in Docker's
event log. We excluded the original sweep and ten further attempts on
that basis. All accepted runs used identical binary hashes.

## Reproduce

Run the full comparison from the checkout root with Docker. All sizes
share the same compiled binaries. The [raw data](sizes.json) contains
16 reports. The 1,024-item run grouped all three operations together.
For the other sizes, each operation ran in a separate container to fit
shorter idle periods. The command below groups them into one session.

```sh
./run benchmark --size 1024 2048 8192 65536 262144 1000000 \
  --threads 1 2 4 --cases map map_into reduce --rounds 10 > sizes.json
```

See the [protocol](protocol.md) for the input generator, timers and
validation. The [five-workload comparison](README.md) also covers
filtering, stable sorting and an end-to-end pipeline.
