# How the comparison runs

Run `./run benchmark --smoke` to check parity on 8,193 inputs. Run
`./run benchmark > results.json` to measure the default workload. The runner
prints progress to stderr. Both builds target Linux x86-64-v3. The Docker
images are pinned by digest and Cargo uses the checked-in lockfile.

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
- `--cases map map_into filter reduce sort pipeline` selects workloads.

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
| `reduce` | Apply `x = (x * 48271) % 2147483647` 32 times to each input and sum the results. |
| `sort` | Stably sort by `x % 4096`. The fresh input copy precedes the timer. |
| `pipeline` | Filter and project as above, then stably sort the projected values in ascending order. |

The harness checks every warmup and sample against an independent Python
reference. It checks output length and the sum of each value times its
one-based position, modulo 2^64. A reduction counts as one output.
Python uses modular exponentiation to compute the reference reduction.
These checks can catch order changes, including many stability errors.
They do not establish element-by-element equality.

## Timing boundaries

A round visits serial Rust and each Rayon and Rattle worker count. The
order reverses each round. Each visit launches a fresh process, initializes
its worker pool and input, runs one warmup, then times one complete operation.
The timer includes dispatch and collection. It excludes startup, warmup,
input generation, output validation and printing. The `map_into` destination
is initialized once before warmup. The ordinary `map` includes creating
its result vector. Both cases include worker dispatch and all writes.

The worker protocol is `PROGRAM THREADS LENGTH ROUNDS CASE SEED INPUT`. Rust
accepts zero threads to select sequential iterators. Each worker prints
`elapsed_ns count digest`, first with zero elapsed time for warmup, then
one line per measured operation. A missing line, nonpositive sample time,
failure status or reference mismatch aborts the run.

The report contains raw nanoseconds, medians, ranges and a separate process
profile for each configuration. The profile divides child CPU time by wall
time for one warmup and five additional operations, including initialization
and validation. It estimates CPU use across that process. Its timings stay
out of the benchmark samples. A guest running under instruction translation
can affect each implementation differently.
