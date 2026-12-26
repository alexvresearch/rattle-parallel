# How the comparison runs

Run `./run benchmark --smoke` to check parity on 8,193 inputs. Run
`./run benchmark > results.json` to measure the default workload. The runner
prints progress to stderr. Both builds target Linux x86-64-v3. The Docker
images are pinned by digest and Cargo uses the checked-in lockfile.

With [`RATTLE_SOURCE`](../docs/install.md#use-a-compiler-that-you-built), the
current Rattle workers are built locally. The report sets `rattle_image` to
`null` and records the compiler binary digest in `sha256.rattle_compiler`.
The Rust build and Python timing driver still run in Docker. With
`--baseline`, the historical runner always uses its own pinned Docker image.
The report records that image separately in `baseline_rattle_image`.

- `--size N` chooses 1 to 10,000,000 inputs. The default is 1,000,000.
  Pass multiple lengths, such as `--size 1024 8192 65536`, to reuse the
  binaries for a series. One size prints a JSON object. Multiple sizes
  print a JSON array in the requested order.
- `--threads 1 2 4` selects worker counts. Docker must expose at least the
  highest count. All processes share the same CPU affinity mask and run in turn.
  The mask uses the last N allowed CPUs, where N is the largest worker count.
  The Rattle worker checks the available pool size before starting the clock.
- `--rounds N` sets repetitions per configuration. The default is 10 and the
  minimum is 5.
- `--seed N` offsets the input sequence. The default is 42, with a range
  from 0 to 1,000,000.
- `--cases` selects one or more names from the workload tables. The
  default runs every case. For example, `--cases first_middle first_miss`
  compares a mid-slice match and a full scan.
- `--baseline` builds the same [search worker](search.rt) with
  [the library before cooperative cutoffs](https://github.com/alexvresearch/rattle-parallel/tree/de9da4d6e3e18b424c800f2371b1c375282ea634).
  Set `RATTLE_SEARCH_BASELINE` to compare against another local commit.
  The runner builds the current search program with the selected library
  sources in a temporary directory. The report records the full commit
  ID in `baseline_revision` and labels its results `before`. The selected
  commit must support the search methods in the current program.

For example, compare one-worker reverse misses against
[70e10fe](https://github.com/alexvresearch/rattle-parallel/tree/70e10fe4e2e67a7166bba40fa2393b18a6b77c8f).

```sh
RATTLE_SEARCH_BASELINE=70e10fe ./run benchmark --baseline --input random \
  --threads 1 --cases last_miss > miss.json
```

## Inputs and outputs

Both binaries generate the same unsigned 64-bit values. At zero-based
position `i`, the default `--input regular` value is `((i + seed) * 2654435761) % 1000003`.
For `--input random`, start with `s = seed + 1`. For each value, set
`s = (s * 48271) % 2147483647` and emit `s % 1000003`.
The second distribution tests an irregular sequence with repeated keys.

| Workload | Timed operation |
| --- | --- |
| `map` | Materialize `3 * x + 7` in input order. |
| `map_into` | Write the same projection to a preallocated slice. Reuse it from warmup through the timed call. |
| `filter` | Keep `x < 500000`, project `3 * x + 7` and materialize in input order. |
| `filter_into` | Repeat the filter and projection into a vector reused from warmup. The reset, collection and writes are timed. |
| `reduce` | Apply `x = (x * 48271) % 2147483647` 32 times to each input and sum the results. |
| `sort` | Stably sort by `x % 4096`. The fresh input copy precedes the timer. |
| `pipeline` | Filter and project as above, then stably sort the projected values in ascending order. |

An independent Python reference checks each sample, including warmups
and profiling runs. It compares the output length and the sum of each
value times its one-based position, modulo 2^64. A reduction counts as one
output.
Python uses modular exponentiation to compute the reference reduction.
These checks can catch order changes, including many stability errors.
They do not establish element-by-element equality.

## Search cases

Every generated value is smaller than 1,000,003. The workers place that
marker at exactly one position before the timer for successful searches.
For misses they leave the input untouched.

| Case | Query | Marker position | Expected answer |
| --- | --- | --- | --- |
| `first_early` | First matching index | 0 | 0 |
| `first_middle` | First matching index | `n / 2` rounded down | `n / 2` rounded down |
| `first_late` | First matching index | `n - 1` | `n - 1` |
| `first_miss` | First matching index | Absent | `n` |
| `last_early` | Last matching index | `n - 1` | `n - 1` |
| `last_miss` | Last matching index | Absent | `n` |
| `any_early` | Any match | 0 | 1 |
| `any_miss` | Any match | Absent | 0 |

For both `last_` cases, the driver times Rayon's `position_last` and a
second implementation, `rayon_rev`, in the same rounds. The second runs
`rev().position_first(predicate)` and converts a successful reverse rank
to the original index with `n - 1 - rank`. Both return `n` for a miss.
The Rust worker accepts `rev_last_early` and `rev_last_miss` internally.
The runner requests both implementations when you select the ordinary
`last_early` or `last_miss` case.

Each search returns one scalar, so the driver can compare the answer
exactly. The workers time 64 calls per `_early` sample to reduce clock
quantization. They report total nanoseconds and the average of the integer
answers. The driver divides elapsed time by the batch size. The JSON
`ns` arrays contain per-call times. All other samples time one call.

Predicate counts come from a separate worker process with the optional
`visits` argument. It runs five searches per configuration, or one during
a smoke check. Each prints `1 answer predicate_calls`. A relaxed atomic
counter records calls in this mode only. Each count must be positive and
at most the input length. Misses visit every item. Ordered forward hits
must visit the prefix through the answer. Instrumentation can change
scheduling, so these counts describe the instrumented searches.

## Timing boundaries

A round visits serial Rust and each Rayon and Rattle worker count. The
order reverses each round. Each visit launches a fresh process, initializes
its worker pool and input, runs a warmup sample, then times one sample.
An early search sample includes 64 calls. Each other sample includes one.
The timer includes dispatch and collection. It excludes startup, warmup,
input generation, output validation and printing. The `map_into` destination
is initialized once before warmup. The ordinary `map` includes creating
its result vector. Both cases include worker dispatch and all writes.

The worker protocol is `PROGRAM THREADS LENGTH ROUNDS CASE SEED INPUT [visits]`. Rust
accepts zero threads to select sequential iterators. In timing mode each worker prints
`elapsed_ns count digest`, first with zero elapsed time for warmup, then
one line per timed sample. A missing line, nonpositive sample time,
failure status or reference mismatch aborts the run.

The report contains raw nanoseconds, medians, ranges and a separate process
profile for each configuration. The profile divides child CPU time by wall
time for one warmup and five additional samples, including initialization
and validation. It estimates CPU use across that process. Its timings stay
out of the benchmark samples. A guest running under instruction translation
can affect each implementation differently.
