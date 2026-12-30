# Should I reuse workers for sums and expansion?

[Calling the two methods](../API.md#reuse-workers-main) · [Example](../examples/file_extents.rt) · [Limits of the proofs](../CONTRIBUTING.md#proof-coverage)

For 8,192 inputs on this host, both operations took less time on the
existing four-worker pool than their counterparts that start threads
for each split call. These are comparisons **at the same worker count**.
For cheap sums, the second call took 2.0–2.1 µs with one worker
and 11.0–12.9 µs with four at 8,192 rows. Try a single worker first
if there is little work per row.

Each cell spans the smallest and largest of four medians (two caller
shapes in each of two runs). Each median covers 12 timings in microseconds. The last
column counts wins in matched pairs. Time starts with the pool and input
already available. The second call follows a full check of the first.

## Mid-sized inputs

| Operation | Workers | Rows | Steps | Call | Original (µs) | Shared (µs) | Shared faster |
| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| Sum | 4 | 8,192 | 0 | First | 2366.7–2547.0 | 1079.4–1108.6 | 48/48 |
| Sum | 4 | 8,192 | 0 | Second | 344.5–364.0 | 11.0–12.9 | 48/48 |
| Sum | 4 | 8,192 | 64 | First | 2799.3–2914.3 | 1121.0–1207.0 | 48/48 |
| Sum | 4 | 8,192 | 64 | Second | 1324.1–1457.6 | 501.1–669.9 | 48/48 |
| Even expansion | 4 | 8,192 | 0 | First | 3633.7–4015.2 | 1166.4–1191.2 | 48/48 |
| Even expansion | 4 | 8,192 | 0 | Second | 741.9–926.2 | 106.9–117.9 | 48/48 |
| Even expansion | 4 | 8,192 | 64 | First | 3742.4–3838.7 | 1235.5–1262.6 | 48/48 |
| Even expansion | 4 | 8,192 | 64 | Second | 1048.0–1059.2 | 438.6–730.4 | 48/48 |
| Clustered expansion | 4 | 8,192 | 0 | First | 2928.3–3186.7 | 1123.4–1168.9 | 48/48 |
| Clustered expansion | 4 | 8,192 | 0 | Second | 659.0–785.7 | 81.5–90.8 | 48/48 |
| Clustered expansion | 4 | 8,192 | 64 | First | 2839.9–3014.5 | 1265.3–1328.1 | 48/48 |
| Clustered expansion | 4 | 8,192 | 64 | Second | 1211.0–1380.4 | 508.4–689.6 | 48/48 |

## Single worker and larger batches

For one worker the first cheap sum was slower in every pair. At
65,536 rows with 64 steps and four workers, the second sum took longer
in 32 of 48 pairs. The second clustered expansion lost in 26 of 48.
Keep the original methods for those workloads unless a local comparison
shows a benefit.

| Operation | Workers | Rows | Steps | Call | Original (µs) | Shared (µs) | Shared faster |
| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| Sum | 1 | 8,192 | 0 | First | 235.8–239.8 | 406.4–420.4 | 0/48 |
| Sum | 1 | 8,192 | 0 | Second | 4.8–4.9 | 2.0–2.1 | 48/48 |
| Sum | 1 | 8,192 | 64 | First | 1327.9–1333.0 | 1487.8–1502.3 | 0/48 |
| Sum | 1 | 8,192 | 64 | Second | 1100.4–1111.7 | 1083.5–1093.9 | 38/48 |
| Sum | 1 | 65,536 | 0 | First | 264.7–271.1 | 429.0–433.3 | 0/48 |
| Sum | 1 | 65,536 | 0 | Second | 34.8–34.9 | 11.9–12.8 | 48/48 |
| Sum | 1 | 65,536 | 64 | First | 8811.2–9132.7 | 8957.8–9219.5 | 14/48 |
| Sum | 1 | 65,536 | 64 | Second | 8585.9–8864.5 | 8533.2–8746.6 | 36/48 |
| Even expansion | 1 | 8,192 | 0 | First | 903.7–918.8 | 571.3–577.8 | 48/48 |
| Even expansion | 1 | 8,192 | 0 | Second | 33.1–36.9 | 18.1–18.3 | 48/48 |
| Even expansion | 1 | 8,192 | 64 | First | 2065.7–2095.8 | 1686.6–1713.8 | 48/48 |
| Even expansion | 1 | 8,192 | 64 | Second | 1196.3–1224.8 | 1144.1–1155.3 | 42/48 |
| Even expansion | 1 | 65,536 | 0 | First | 1433.8–1472.0 | 1032.9–1049.9 | 48/48 |
| Even expansion | 1 | 65,536 | 0 | Second | 232.6–263.9 | 119.1–122.2 | 48/48 |
| Even expansion | 1 | 65,536 | 64 | First | 10494.2–10980.2 | 10007.3–10217.8 | 46/48 |
| Even expansion | 1 | 65,536 | 64 | Second | 9384.3–9804.7 | 9007.7–9130.0 | 46/48 |
| Clustered expansion | 1 | 8,192 | 0 | First | 878.8–888.0 | 563.1–575.2 | 48/48 |
| Clustered expansion | 1 | 8,192 | 0 | Second | 24.3–27.6 | 17.3–17.6 | 48/48 |
| Clustered expansion | 1 | 8,192 | 64 | First | 1986.7–2016.9 | 1641.2–1669.6 | 48/48 |
| Clustered expansion | 1 | 8,192 | 64 | Second | 1125.6–1146.6 | 1103.0–1113.5 | 41/48 |
| Clustered expansion | 1 | 65,536 | 0 | First | 1297.1–1325.2 | 1014.5–1053.2 | 48/48 |
| Clustered expansion | 1 | 65,536 | 0 | Second | 179.0–202.4 | 112.4–113.5 | 48/48 |
| Clustered expansion | 1 | 65,536 | 64 | First | 9967.1–10268.1 | 9621.4–9796.0 | 47/48 |
| Clustered expansion | 1 | 65,536 | 64 | Second | 8811.9–9130.8 | 8789.0–8859.4 | 37/48 |

## Larger batches with four workers

| Operation | Workers | Rows | Steps | Call | Original (µs) | Shared (µs) | Shared faster |
| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| Sum | 4 | 65,536 | 0 | First | 2597.6–2896.5 | 1077.2–1107.4 | 48/48 |
| Sum | 4 | 65,536 | 0 | Second | 175.6–228.2 | 76.0–89.1 | 46/48 |
| Sum | 4 | 65,536 | 64 | First | 5496.2–5678.6 | 3279.3–3343.1 | 48/48 |
| Sum | 4 | 65,536 | 64 | Second | 2759.6–2978.7 | 3207.3–3860.1 | 16/48 |
| Even expansion | 4 | 65,536 | 0 | First | 4014.6–4397.7 | 1296.3–1357.2 | 48/48 |
| Even expansion | 4 | 65,536 | 0 | Second | 488.8–827.3 | 158.7–196.2 | 46/48 |
| Even expansion | 4 | 65,536 | 64 | First | 6107.8–6275.1 | 3612.3–3640.3 | 47/48 |
| Even expansion | 4 | 65,536 | 64 | Second | 2949.6–2966.1 | 2564.8–2632.7 | 39/48 |
| Clustered expansion | 4 | 65,536 | 0 | First | 3288.3–3578.9 | 1573.5–1596.1 | 48/48 |
| Clustered expansion | 4 | 65,536 | 0 | Second | 462.2–615.2 | 163.8–224.4 | 42/48 |
| Clustered expansion | 4 | 65,536 | 64 | First | 5190.1–5453.2 | 3486.8–3536.7 | 48/48 |
| Clustered expansion | 4 | 65,536 | 64 | Second | 2616.8–2750.4 | 2505.8–3494.5 | 22/48 |

## Workload

The builds used Rattle with `-O3` in local Docker on an Apple M4 Pro,
running Linux x86-64 under translation with guest CPUs 0–3 available.
The compiler image digest was
`sha256:63a26ab8cb51849f2247d9e47f4b2af3a6fcb786e558e908f761bcdba9cdddc8`.
Native x86-64 timings remain open.

1. Use IDs from 1 through the row count as unsigned 64-bit integers.
   Construct `Pool::new(workers)` with the default grain. Check the
   realized pool size and partition count. Four workers split these
   two inputs into 8 and 32 partitions respectively.
2. For each ID, repeat multiplication by 48,271 modulo 2,147,483,647
   for zero or 64 steps. The timed sum compares `sum()` with
   `sum_with(|| 0u64, |a, b| a.wrapping_add(b))`. All values and totals
   fit in 64 bits. One caller uses `map`, the other `filter_map` with
   every row present.
3. Expand each ID into a consecutive range starting at its transformed
   value. For even work the length is `id % 4`. For clustered work it
   is 48 in the first 1/32 of the input after the midpoint and zero
   elsewhere. Both emit 1.5 values per input on average. Compare
   `pool.flat_map` and a separate `par_iter(...).flat_map(...).collect()`
   caller with `pool.flat_map_pooled`. Include construction of the output
   and inspect every element in order after the timer stops.
4. For every case run three processes in each of the six possible orders
   twice. Two use the original calls, one built from [35ccb54](https://github.com/alexvresearch/rattle-parallel/commit/35ccb5405bc014b609744ed2bfe979f95d0f431d)
   and one from the updated sources. These controls produced byte-identical
   executables for each caller. The third uses the updated sources and
   new calls. The tables compare the last two builds. Process startup,
   pool construction, validation and dropping outputs are outside the
   timed regions. Each process also checks floating-point cancellation
   across a cut and the sign of a negative-zero sum.
